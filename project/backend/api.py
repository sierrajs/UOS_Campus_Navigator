"""HTTP adapters for the version-one OpenAPI contract."""

import copy
import hashlib
import json
import re
from datetime import datetime

from flask import Blueprint, Response, current_app, request, url_for
from werkzeug.exceptions import BadRequest

from project.course_catalog import korean_initials, normalize_search_text, _is_subsequence
from project.uos_api import parse_class_locations
from .data import KIOSK_ID_PATTERN
from .errors import ApiError, invalid, not_found
from .wise_cache import timetable_catalog

api = Blueprint("v1", __name__)


def data():
    return current_app.extensions["campus"]


def wise():
    return current_app.extensions["wise"]


def active_term():
    return current_app.config["ACTIVE_YEAR"], current_app.config["ACTIVE_TERM"]


def search_source():
    source = request.args.get("source")
    if source is not None and source not in ("cache", "live"):
        invalid("source", "cache 또는 live를 입력하세요.")
    return source or current_app.config["WISE_SEARCH_SOURCE"]


def search_snapshot(source, *, allow_bundled_catalog=False):
    if source == "live":
        return None
    snapshot = current_app.extensions["wise_cache"].read()
    if snapshot is None and source == "cache" and not (allow_bundled_catalog and data().catalog):
        raise ApiError(503, "CACHE_UNAVAILABLE", "현재 학기의 검색 캐시가 준비되지 않았습니다.")
    return snapshot


def boolean(name, default=False):
    value = request.args.get(name)
    if value is None:
        return default
    if value not in ("true", "false"):
        invalid(name, "true 또는 false를 입력하세요.")
    return value == "true"


def text(name, maximum, required=True):
    value = request.args.get(name)
    if value is None:
        if required:
            invalid(name, "필수 값입니다.")
        return ""
    if len(value) > maximum or (required and not value.strip()):
        invalid(name, f"1~{maximum}자 이내로 입력하세요.")
    return value.strip()


def building_id(value):
    if not re.fullmatch(r"[1-9][0-9]{0,2}", value):
        invalid("buildingId", "앞자리 0 없는 건물 번호를 입력하세요.")
    return value


def kiosk_id(value):
    if not KIOSK_ID_PATTERN.fullmatch(value):
        invalid("kioskId", "영문 소문자·숫자·하이픈 1~40자를 입력하세요.")
    return value


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def cached_response(body, mimetype="application/json"):
    raw = encoded(body)
    digest = hashlib.sha256(raw).hexdigest()
    response = Response(status=304) if request.if_none_match.contains_weak(digest) or request.if_none_match.star_tag else Response(raw, mimetype=mimetype)
    response.set_etag(digest)
    response.headers["Cache-Control"] = "no-cache"
    return response


@api.get("/health")
def health():
    result = {"status": "ok"}
    if wise().reachable is not None:
        result["wiseApiReachable"] = wise().reachable
    return result


@api.get("/meta")
def meta():
    year, term = active_term()
    c = data().catalog_data
    catalog = ({"year": c["year"], "term": c["term"], "courseCount": c["course_count"],
                "offeringCount": c["offering_count"], "generatedAt": c["generated_at"]} if c else {})
    snapshot = current_app.extensions["wise_cache"].read()
    cache = {"ready": snapshot is not None, "defaultSource": current_app.config["WISE_SEARCH_SOURCE"]}
    if snapshot is not None:
        cache["cachedAt"] = snapshot.fetched_at
    return {"currentTerm": {"year": year, "term": term}, "catalog": catalog,
            "mapVersion": data().version, "wiseCache": cache}


def course_match(query, course):
    needle = normalize_search_text(query)
    name = normalize_search_text(course.name)
    aliases = [normalize_search_text(a) for a in course.aliases]
    if not needle:
        return None
    if needle == name:
        return "exact"
    if needle in aliases:
        return "alias_exact"
    if name.startswith(needle):
        return "name_prefix"
    if needle in name:
        return "name_contains"
    if any(a.startswith(needle) for a in aliases):
        return "alias_prefix"
    if any(needle in a for a in aliases):
        return "alias_contains"
    if len(needle) >= 2 and _is_subsequence(needle, name):
        return "subsequence"
    return None


@api.get("/search")
def search():
    kind = text("type", 20)
    if kind not in ("course", "building", "room"):
        invalid("type", "course, building, room 중 하나를 입력하세요.")
    query = text("q", 50)
    raw_limit = request.args.get("limit", "20")
    significant_limit = raw_limit.lstrip("0")
    if not re.fullmatch(r"[0-9]{1,2}", significant_limit) or not 1 <= int(significant_limit) <= 50:
        invalid("limit", "1~50 사이의 정수를 입력하세요.")
    limit = int(significant_limit)
    needle = normalize_search_text(query)
    source = search_source()
    items = []
    cached_at = None
    if kind == "course":
        snapshot = search_snapshot(source, allow_bundled_catalog=True)
        if source == "live":
            year, term = active_term()
            timetable, cached_at = wise().timetable(year, term, fresh=True)
            catalog, course_rows = timetable_catalog(timetable, year, term)
        elif snapshot is not None:
            catalog, course_rows = snapshot.catalog, snapshot.course_rows
            cached_at = snapshot.fetched_at
        else:
            catalog, course_rows = data().catalog, data().course_rows
            cached_at = (data().catalog_data or {}).get("generated_at")
        courses = {course.name: course for course in catalog.courses} if catalog else {}
        for name in catalog.resolve(query, limit=limit) if catalog else []:
            row, course = course_rows[name], courses[name]
            items.append({"type": kind, "name": name, "aliases": list(course.aliases),
                          "departments": row.get("departments", []), "sectionCount": row.get("section_count", 0),
                          "matchType": course_match(query, course)})
    elif kind == "building":
        ranks = {"exact": 0, "building_number": 0, "alias_exact": 1, "name_prefix": 2, "alias_prefix": 3, "name_contains": 4}
        for bid, b in data().buildings.items():
            name = normalize_search_text(b["name"])
            aliases = [*b["aliases"], korean_initials(b["name"]), *[korean_initials(a) for a in b["aliases"]]]
            alias = next((a for a in aliases if normalize_search_text(a) == needle), None) if needle else None
            match = None
            if query == bid:
                match = "building_number"
            elif needle and name == needle:
                match = "exact"
            elif alias:
                match = "alias_exact"
            elif needle and name.startswith(needle):
                match = "name_prefix"
            elif needle:
                alias = next((a for a in aliases if normalize_search_text(a).startswith(needle)), None)
                if alias:
                    match = "alias_prefix"
                elif needle in name:
                    match = "name_contains"
            if match:
                items.append({"type": kind, "building": data().ref(bid), "matchedAlias": alias, "matchType": match})
        items.sort(key=lambda x: (ranks[x["matchType"]], int(x["building"]["id"])))
    else:
        snapshot = search_snapshot(source)
        rows, cached_at = (snapshot.rooms, snapshot.fetched_at) if snapshot else wise().rooms(fresh=source == "live")
        for bid, room in data().room_rows(rows):
            b = data().buildings[bid]
            candidates = [room["room"], f"{bid}-{room['room']}",
                          *[f"{n} {room['room']}" for n in [b["name"], *b["aliases"]]]]
            keys = [normalize_search_text(c) for c in candidates]
            match = "exact" if needle and needle in keys else "room_prefix" if needle and any(k.startswith(needle) for k in keys) else None
            if match is None and needle and needle in normalize_search_text(room["spaceName"] or ""):
                match = "space_name"
            if match:
                items.append({"type": kind, "building": data().ref(bid), "room": room["room"],
                              "spaceName": room["spaceName"], "matchType": match})
        items.sort(key=lambda x: (("exact", "room_prefix", "space_name").index(x["matchType"]), int(x["building"]["id"]), x["room"]))
    result = {"type": kind, "query": query, "items": items[:limit]}
    if cached_at is not None:
        result["cachedAt"] = cached_at
    return result


@api.get("/courses/sections")
def sections():
    name = text("name", 100)
    year, term = active_term()
    source = search_source()
    snapshot = search_snapshot(source)
    timetable = cached_at = None
    catalog, course_rows = data().catalog, data().course_rows
    if snapshot is not None:
        timetable, cached_at = snapshot.timetable, snapshot.fetched_at
        catalog, course_rows = snapshot.catalog, snapshot.course_rows
    elif source == "live":
        timetable, cached_at = wise().timetable(year, term, fresh=True)
        catalog, course_rows = timetable_catalog(timetable, year, term)
    # A selection from /search supplies the exact canonical spelling. Resolve
    # aliases only when it isn't a canonical title, otherwise names differing
    # only in whitespace/punctuation can leak unrelated sections into results.
    resolved = [name] if name in course_rows else catalog.resolve(name) if catalog else []
    approved = None
    if not resolved and snapshot is None and source == "auto":
        subjects, _ = wise().subjects(year, term, name)
        resolved = sorted({str(r.get("SUBJECT_NM") or "").strip() for r in subjects} - {""})
        if name in resolved:
            resolved = [name]
        approved = {(str(r.get("SUBJECT_NO") or ""), str(r.get("DVCL_NO") or "")) for r in subjects
                    if str(r.get("SUBJECT_NM") or "").strip() in resolved}
    if not resolved:
        result = {"year": year, "term": term, "resolvedNames": [], "sections": []}
        if cached_at is not None:
            result["cachedAt"] = cached_at
        return result
    if timetable is None:
        timetable, cached_at = wise().timetable(year, term)
    rooms = snapshot.rooms if snapshot else wise().rooms(fresh=source == "live")[0]
    room_index = {(bid, r["room"]): r for bid, r in data().room_rows(rooms)}
    grouped = {}
    for row in timetable:
        title = str(row.get("SUBJECT_NM") or "").strip()
        key = (str(row.get("SUBJECT_NO") or ""), str(row.get("DVCL_NO") or ""))
        if title not in resolved or (approved is not None and key not in approved):
            continue
        section = grouped.setdefault(key, {"subjectNo": key[0], "section": key[1], "subjectName": title,
                                           "department": str(row.get("SUB_DEPT") or ""),
                                           "professor": str(row.get("PROF_KOR_NM") or ""), "meetings": []})
        for schedule, bid, room in parse_class_locations(row.get("CLASS_NM")):
            detail = room_index.get((bid, room), {})
            meeting = {"schedule": schedule, "building": data().ref(bid), "room": room,
                       "spaceName": detail.get("spaceName"), "roomCode": detail.get("roomCode")}
            parsed = re.fullmatch(r"([월화수목금토일])\[([0-9,\s]+)\]", schedule)
            if parsed:
                periods = [int(p.strip()) for p in parsed[2].split(",") if p.strip()]
                meeting.update(day=parsed[1], periods=periods)
            if meeting not in section["meetings"]:
                section["meetings"].append(meeting)
    return {"year": year, "term": term, "resolvedNames": resolved, "cachedAt": cached_at,
            "sections": [grouped[k] for k in sorted(grouped)]}


@api.get("/buildings")
def buildings():
    geometry = boolean("includeGeometry")
    return {"items": [data().building(bid, geometry) for bid in sorted(data().buildings, key=int)]}


@api.get("/buildings/<bid>")
def building(bid):
    return data().building(building_id(bid), boolean("includeGeometry", True))


@api.get("/buildings/<bid>/entrances")
def entrances(bid):
    data().building(building_id(bid))
    closed = boolean("includeClosed", True)
    return {"building": data().ref(bid), "items": [e for e in data().entrances
            if e["buildingId"] == bid and (closed or e["accessStatus"] != "closed")]}


@api.get("/buildings/<bid>/rooms")
def rooms(bid):
    data().building(building_id(bid))
    needle = normalize_search_text(text("q", 50, False))
    source = search_source()
    snapshot = search_snapshot(source)
    rows, cached_at = (snapshot.rooms, snapshot.fetched_at) if snapshot else wise().rooms(fresh=source == "live")
    items = [room for building, room in data().room_rows(rows) if building == bid and
             (not needle or needle in normalize_search_text(room["room"]) or needle in normalize_search_text(room["spaceName"] or ""))]
    return {"building": data().ref(bid), "cachedAt": cached_at, "items": sorted(items, key=lambda r: r["room"])}


@api.get("/map/graph")
def graph():
    return cached_response(data().graph)


@api.get("/map/buildings")
def building_layer():
    return cached_response(data().building_layer(boolean("campusOnly", True)), "application/geo+json")


@api.get("/map/manifest")
def manifest():
    files = []
    for name, endpoint, body, content_type in [
        ("buildings", "v1.building_layer", data().building_layer(), "application/geo+json"),
        ("graph", "v1.graph", data().graph, "application/json"),
    ]:
        raw = encoded(body)
        files.append({"name": name, "url": url_for(endpoint, _external=True), "contentType": content_type,
                      "sha256": hashlib.sha256(raw).hexdigest(), "sizeBytes": len(raw)})
    return cached_response({"mapVersion": data().version, "generatedAt": data().graph["generatedAt"],
                            "attribution": data().map["attribution"], "license": data().map["license"],
                            "bbox": data().map["bbox"], "files": files})


def waypoint(value, field):
    if not isinstance(value, dict) or value.get("kind") not in ("node", "building", "kiosk"):
        invalid(field, "node, building, kiosk 중 하나의 출발·도착 유형이 필요합니다.")
    kind = value["kind"]
    if kind == "node":
        if type(value.get("nodeId")) is not int or value["nodeId"] < 1:
            invalid(f"{field}.nodeId", "1 이상의 정수 포인트 번호가 필요합니다.")
    elif kind == "building":
        if not isinstance(value.get("buildingId"), str):
            invalid(f"{field}.buildingId", "건물 번호 문자열이 필요합니다.")
        building_id(value["buildingId"])
        if "room" in value and not isinstance(value["room"], str):
            invalid(f"{field}.room", "강의실은 문자열이어야 합니다.")
    else:
        if not isinstance(value.get("kioskId"), str):
            invalid(f"{field}.kioskId", "키오스크 ID가 필요합니다.")
        kiosk_id(value["kioskId"])


@api.post("/routes")
def routes():
    geometry = boolean("includeGeometry")
    if not request.is_json:
        invalid("body", "application/json 요청이 필요합니다.")
    try:
        body = request.get_json()
    except BadRequest:
        invalid("body", "올바른 JSON을 입력하세요.")
    if not isinstance(body, dict):
        invalid("body", "JSON 객체가 필요합니다.")
    if not isinstance(body.get("mapVersion"), str) or not body["mapVersion"]:
        invalid("mapVersion", "지도 버전이 필요합니다.")
    waypoint(body.get("origin"), "origin")
    waypoint(body.get("destination"), "destination")
    preferences = body.get("preferences", {})
    if not isinstance(preferences, dict) or ("avoidStairs" in preferences and type(preferences["avoidStairs"]) is not bool):
        invalid("preferences.avoidStairs", "불리언 값을 입력하세요.")
    return current_app.extensions["router"].route(body, geometry)


@api.get("/kiosks/<kid>")
def kiosk(kid):
    k = data().kiosks.get(kiosk_id(kid))
    if k is None:
        not_found("해당 키오스크를 찾을 수 없습니다.")
    return copy.deepcopy(k)


@api.get("/notices")
def notices():
    kid = request.args.get("kioskId")
    if kid is not None:
        kiosk_id(kid)
    campus = data()
    active = campus.active_notices()
    items = [n for n in active if not n.get("kioskIds") or kid in n["kioskIds"]]
    items.sort(key=lambda n: datetime.fromisoformat(n["startsAt"]), reverse=True)
    return cached_response({"items": items, "closedEdgeIds": sorted(campus.closed_edge_ids(active))})
