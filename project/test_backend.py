"""Offline API contracts and routing behavior; never uses the real .env key."""

import hashlib
import json
import shutil
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import URLError

import yaml
from openapi_schema_validator import OAS30Validator, oas30_format_checker
from openapi_spec_validator import validate

from project.backend import create_app
from project.backend.data import read_json
from project.backend.routing import Router
from project.uos_api import UosApiClient, UosApiError

ROOT = Path(__file__).resolve().parents[1]
SPEC = yaml.safe_load((ROOT / "aaa/uos-campus-navigator.openapi.v1.yaml").read_text(encoding="utf-8"))


class FakeWise:
    def __init__(self):
        self.calls = Counter()
        self.error = None

    def timetable_rows(self, year, term):
        self.calls["timetable"] += 1
        if self.error:
            raise self.error
        return [
            {"SUBJECT_NO": "30000", "DVCL_NO": "01", "SUBJECT_NM": "창의공학기초설계", "SUB_DEPT": "공과대학",
             "PROF_KOR_NM": "테스트교수", "CLASS_NM": "월[1,2]/19-101,수[3,4]/19-101"},
            {"SUBJECT_NO": "30000", "DVCL_NO": "02", "SUBJECT_NM": "창의공학기초설계", "CLASS_NM": "온라인"},
            {"SUBJECT_NO": "NEW", "DVCL_NO": "01", "SUBJECT_NM": "신규테스트과목", "CLASS_NM": "금[1]/19-101"},
        ]

    def _building_rows(self):
        self.calls["rooms"] += 1
        if self.error:
            raise self.error
        return [{"BUILDING": "9999", "BUILDING_NM": "정보기술관", "ROOM_NM": "101",
                 "ROOM_CD": "r101", "SPCE_NM": "강의실"}]

    def _subject_rows(self, year, term, name):
        self.calls["subjects"] += 1
        if self.error:
            raise self.error
        if name == "신규테스트과목":
            return [{"SUBJECT_NO": "NEW", "DVCL_NO": "01", "SUBJECT_NM": name}]
        return []


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.upstream = FakeWise()
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.app = create_app({"TESTING": True, "WISE_API_KEY": "", "WISE_CLIENT": self.upstream,
                               "ACTIVE_YEAR": "2026", "ACTIVE_TERM": "20", "RATE_LIMIT_PER_MINUTE": 0,
                               "WISE_CACHE_DIR": temporary.name, "WISE_SEARCH_SOURCE": "auto"})
        self.client = self.app.test_client()
        self.data = self.app.extensions["campus"]

    def contract(self, response, path, method="get", status=200):
        self.assertEqual(response.status_code, status, response.get_data(as_text=True))
        op = SPEC["paths"][path][method]
        definition = op["responses"][str(status)]
        if "$ref" in definition:
            definition = SPEC["components"]["responses"][definition["$ref"].rsplit("/", 1)[1]]
        schema = definition["content"][response.mimetype]["schema"]
        # Retain components at the schema root so local JSON pointers resolve
        # without the deprecated jsonschema.RefResolver API.
        OAS30Validator({"components": SPEC["components"], **schema},
                       format_checker=oas30_format_checker).validate(response.json)
        self.assertTrue(response.headers.get("X-Request-Id"))
        if status >= 400:
            self.assertEqual(response.json["requestId"], response.headers["X-Request-Id"])
        return response.json

    def request_route(self, start=1, end=4, **fields):
        body = {"mapVersion": self.data.version, "origin": {"kind": "node", "nodeId": start},
                "destination": {"kind": "node", "nodeId": end}, **fields}
        return self.client.post("/v1/routes?includeGeometry=true", json=body)

    def small_graph(self, edges=None):
        nodes = [{"id": i, "kind": "junction", "degree": 1, "latitude": 37.0,
                  "longitude": 127 + i / 1000} for i in range(1, 5)]
        if edges is None:
            # Two parallel 1->2 edges; Dijkstra must retain the shorter edge ID.
            edges = [("E001", 1, 2, 10, None), ("E002", 1, 2, 2, False),
                     ("E003", 2, 4, 3, False), ("E004", 1, 3, 1, True), ("E005", 3, 4, 1, True)]
        index = {n["id"]: n for n in nodes}
        records = []
        for eid, a, b, distance, stairs in edges:
            records.append({"id": eid, "from": a, "to": b, "distanceM": distance, "timeSec": distance,
                            "timeSource": "estimated", "hasStairs": stairs, "accessStatus": "open",
                            "geometry": {"type": "LineString", "coordinates": [
                                [index[a]["longitude"], 37.0], [index[b]["longitude"], 37.0]]}})
        for n in nodes:
            n["degree"] = sum(n["id"] in (e["from"], e["to"]) for e in records)
        self.data.graph = {"mapVersion": self.data.version, "nodes": nodes, "edges": records}
        self.data.nodes = index
        self.app.extensions["router"] = Router(self.data)

    def test_specification_is_valid(self):
        validate(SPEC)

    def test_all_operations_registered(self):
        actual = {(r.rule.replace("<bid>", "{buildingId}").replace("<kid>", "{kioskId}").removeprefix("/v1"),
                   method.lower()) for r in self.app.url_map.iter_rules() if r.rule.startswith("/v1/")
                  for method in r.methods - {"OPTIONS", "HEAD"}}
        expected = {(path, method) for path, op in SPEC["paths"].items() for method in op if method in {"get", "post"}}
        self.assertEqual(actual, expected)

    def test_swagger_ui_and_local_assets(self):
        self.assertEqual(self.client.get("/").headers["Location"], "/docs")
        for url in ("/docs", "/docs/"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, "text/html")
            html = response.get_data(as_text=True)
            self.assertIn('url: "/openapi.json"', html)
            self.assertIn('supportedSubmitMethods: ["get", "post"]', html)
            self.assertIn('validatorUrl: null', html)
            self.assertNotIn("cdn.jsdelivr.net", html)
            self.assertNotIn("unpkg.com", html)
        for asset, mimetype in (("swagger-ui.css", "text/css"), ("swagger-ui-bundle.js", "text/javascript")):
            response = self.client.get("/docs/assets/" + asset)
            try:
                self.assertEqual(response.status_code, 200)
                self.assertIn(response.mimetype, (mimetype, "application/javascript"))
                self.assertGreater(len(response.data), 10000)
            finally:
                response.close()

    def test_public_spec_uses_single_source_and_same_origin(self):
        response = self.client.get("/openapi.yaml")
        try:
            self.assertEqual(response.data, (ROOT / "aaa/uos-campus-navigator.openapi.v1.yaml").read_bytes())
        finally:
            response.close()
        spec = self.client.get("/openapi.json", base_url="http://kiosk.example:9876").json
        validate(spec)
        self.assertEqual(spec["paths"], SPEC["paths"])
        self.assertEqual(spec["components"], SPEC["components"])
        self.assertEqual(spec["servers"][0]["url"], "/v1")
        self.assertNotIn("apiKey", spec["components"].get("securitySchemes", {}))
        prefixed = self.client.get("/openapi.json", environ_overrides={"SCRIPT_NAME": "/navigator"}).json
        self.assertEqual(prefixed["servers"][0]["url"], "/navigator/v1")

    def test_docs_do_not_consume_api_rate_limit_or_expose_files(self):
        self.app.config["RATE_LIMIT_PER_MINUTE"] = 1
        for path in ("/docs", "/docs/", "/openapi.json"):
            self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get("/v1/meta").status_code, 200)
        self.assertEqual(self.client.get("/v1/meta").status_code, 429)
        self.assertEqual(self.client.get("/docs/assets/../../../.env").status_code, 404)

    def test_docs_never_serialize_wise_key(self):
        app = create_app({"WISE_API_KEY": "PRIVATE_TEST_KEY_DO_NOT_EXPOSE", "RATE_LIMIT_PER_MINUTE": 0})
        client = app.test_client()
        for path in ("/docs", "/openapi.json", "/openapi.yaml"):
            response = client.get(path)
            try:
                self.assertNotIn("PRIVATE_TEST_KEY_DO_NOT_EXPOSE", response.get_data(as_text=True))
            finally:
                response.close()

    def test_local_endpoint_contracts(self):
        for path in ("/health", "/meta", "/buildings", "/map/manifest", "/map/graph", "/map/buildings", "/notices"):
            with self.subTest(path=path):
                self.contract(self.client.get("/v1" + path), path)
        for suffix, path in [("", "/buildings/{buildingId}"), ("/entrances", "/buildings/{buildingId}/entrances"),
                             ("/rooms", "/buildings/{buildingId}/rooms")]:
            self.contract(self.client.get("/v1/buildings/19" + suffix), path)

    def test_search_contracts(self):
        for kind, query in [("course", "창공기설"), ("course", "ㅊㅇㄱ"), ("building", "언무"),
                            ("building", "19"), ("building", "ㅈㅂㄱㅅㄱ"), ("room", "19-101"), ("room", "정보기술관 101")]:
            with self.subTest(kind=kind, query=query):
                body = self.contract(self.client.get("/v1/search", query_string={"type": kind, "q": query}), "/search")
                self.assertTrue(body["items"])
        r = self.client.get("/v1/search?type=building&q=19").json
        self.assertEqual(r["items"][0]["building"]["name"], "정보기술관")
        self.assertTrue(r["items"][0]["building"]["routable"])

    def test_sections_group_multiple_meetings_and_cache(self):
        first = self.client.get("/v1/courses/sections?name=창공기설")
        body = self.contract(first, "/courses/sections")
        self.assertEqual(body["resolvedNames"], ["창의공학기초설계"])
        self.assertEqual(len(body["sections"]), 2)
        self.assertEqual(len(body["sections"][0]["meetings"]), 2)
        self.assertEqual(body["sections"][0]["meetings"][0]["periods"], [1, 2])
        self.assertEqual(body["sections"][0]["meetings"][0]["spaceName"], "강의실")
        self.assertEqual(body["sections"][1]["meetings"], [])
        again = self.client.get("/v1/courses/sections?name=창의공학기초설계").json
        self.client.get("/v1/buildings/19/rooms")
        self.assertEqual(body["cachedAt"], again["cachedAt"])
        self.assertEqual(self.upstream.calls, {"timetable": 1, "rooms": 1})
        self.assertTrue(self.client.get("/v1/health").json["wiseApiReachable"])

    def test_data_communications_section_can_route_from_kiosk(self):
        rows = [{"SUBJECT_NO": "test-data", "SUBJECT_NM": "데이터통신", "DVCL_NO": "01",
                 "CLASS_NM": "금[6,7,8]/19-112"}]
        with patch.object(self.upstream, "timetable_rows", return_value=rows):
            response = self.client.get("/v1/courses/sections", query_string={"name": "데이터통신"})
        meeting = self.contract(response, "/courses/sections")["sections"][0]["meetings"][0]
        self.assertEqual(meeting["room"], "112")
        self.assertEqual(meeting["building"], {"id": "19", "name": "정보기술관", "routable": True})

        route = self.contract(self.request_route(
            origin={"kind": "kiosk", "kioskId": "kiosk-01"},
            destination={"kind": "building", "buildingId": meeting["building"]["id"], "room": meeting["room"]},
        ), "/routes", "post")
        self.assertEqual(route["nodeIds"][0], 38)
        entrance = next(e for e in self.data.entrances if e["id"] == route["destinationEntranceId"])
        self.assertEqual(entrance["buildingId"], "19")
        location = entrance["location"]
        self.assertEqual(route["geometry"]["coordinates"][-1], [location["longitude"], location["latitude"]])

    def test_new_course_falls_back_to_wise_subject_search(self):
        body = self.contract(self.client.get("/v1/courses/sections?name=신규테스트과목"), "/courses/sections")
        self.assertEqual(body["sections"][0]["subjectNo"], "NEW")
        self.assertEqual(self.upstream.calls["subjects"], 1)

    def test_no_results_is_empty_success(self):
        body = self.contract(self.client.get("/v1/courses/sections?name=존재하지않는과목XYZ"), "/courses/sections")
        self.assertEqual(body["sections"], [])

    def test_no_matching_catalog_in_other_semester(self):
        app = create_app({"WISE_CLIENT": self.upstream, "ACTIVE_YEAR": "2025", "ACTIVE_TERM": "10"})
        body = app.test_client().get("/v1/meta").json
        self.assertEqual(body["currentTerm"], {"year": "2025", "term": "10"})
        self.assertEqual(body["catalog"], {})

    def test_room_filters_and_internal_code_not_used_as_id(self):
        body = self.client.get("/v1/buildings/19/rooms?q=101").json
        self.assertEqual(body["building"]["id"], "19")
        self.assertEqual(body["items"][0]["roomCode"], "r101")
        self.assertEqual(self.client.get("/v1/buildings/19/rooms?q=999").json["items"], [])

    def test_manifest_hashes_match_exact_downloads(self):
        body = self.client.get("/v1/map/manifest").json
        for f in body["files"]:
            response = self.client.get(f["url"])
            self.assertEqual(f["sha256"], hashlib.sha256(response.data).hexdigest())
            self.assertEqual(f["sizeBytes"], len(response.data))
            self.assertEqual(f["contentType"], response.mimetype)
            self.assertEqual(response.json["mapVersion"], body["mapVersion"])

    def test_etags_and_not_modified(self):
        for path in ("/map/manifest", "/map/graph", "/map/buildings", "/notices"):
            first = self.client.get("/v1" + path)
            for etag in (first.headers["ETag"], "W/" + first.headers["ETag"], "*"):
                same = self.client.get("/v1" + path, headers={"If-None-Match": etag})
                self.assertEqual(same.status_code, 304)
                self.assertEqual(same.data, b"")
                self.assertEqual(same.headers["ETag"], first.headers["ETag"])

    def test_geometry_defaults_and_building_sort(self):
        items = self.client.get("/v1/buildings").json["items"]
        self.assertEqual([int(b["id"]) for b in items], sorted(int(b["id"]) for b in items))
        self.assertNotIn("geometry", items[0])
        self.assertIn("geometry", self.client.get("/v1/buildings/19").json)
        self.assertNotIn("geometry", self.client.get("/v1/buildings/19?includeGeometry=false").json)
        local = self.client.get("/v1/map/buildings").json["features"]
        context = self.client.get("/v1/map/buildings?campusOnly=false").json["features"]
        self.assertTrue(all(f["properties"]["buildingId"] for f in local))
        self.assertGreater(len(context), len(local))

    def test_information_technology_entrances_remain_unverified(self):
        body = self.client.get("/v1/buildings/19/entrances").json
        self.assertEqual(len(body["items"]), 3)
        for e in body["items"]:
            self.assertEqual(e["buildingId"], "19")
            self.assertIn(e["connectedNodeId"], self.data.nodes)
            self.assertEqual(e["verificationStatus"], "unverified")

    def test_mapped_building_routes_reach_the_shortest_entrance(self):
        from project.backend.data import read_json

        mapped = read_json(ROOT / "project/data/building_entrances.json")
        building_ids = {b["osmId"]: bid for bid, b in self.data.buildings.items()}
        changgong_choices = set()
        groups = [{**mapped["building"], "points": mapped["points"]}, *mapped["additional_buildings"]]
        for building in groups:
            bid = building_ids[building["osm_id"]]
            items = self.client.get(f"/v1/buildings/{bid}/entrances").json["items"]
            by_id = {item["id"]: item for item in items}
            for point in building["points"]:
                item = by_id[point["id"]]
                location = item["location"]
                self.assertEqual(point["coordinates"], [location["longitude"], location["latitude"]])
                if item["connectedNodeId"] is not None:
                    node = self.data.nodes[item["connectedNodeId"]]
                    self.assertEqual(point["coordinates"], [node["longitude"], node["latitude"]])
            candidates = [item for item in items if item["connectedNodeId"] is not None]
            self.assertTrue(candidates, building["name"])
            for start in (24, 27, 60):
                with self.subTest(building=bid, start=start):
                    alternatives = {
                        item["id"]: self.request_route(start, item["connectedNodeId"]).json["distanceM"]
                        for item in candidates
                    }
                    result = self.contract(self.request_route(start, destination={
                        "kind": "building", "buildingId": bid,
                    }), "/routes", "post")
                    chosen = by_id[result["destinationEntranceId"]]
                    location = chosen["location"]
                    self.assertEqual(result["distanceM"], min(alternatives.values()))
                    self.assertEqual(result["geometry"]["coordinates"][-1],
                                     [location["longitude"], location["latitude"]])
                    self.assertIn("ENTRANCE_POSITION_UNVERIFIED", result["warnings"])
                    if bid == "4":
                        changgong_choices.add(chosen["id"])
        self.assertGreater(len(changgong_choices), 1)

    def test_real_graph_route_and_reversed_geometry(self):
        forward = self.contract(self.request_route(38, 44), "/routes", "post")
        reverse = self.contract(self.request_route(44, 38), "/routes", "post")
        self.assertEqual(forward["distanceM"], reverse["distanceM"])
        self.assertEqual(forward["geometry"]["coordinates"], list(reversed(reverse["geometry"]["coordinates"])))
        self.assertEqual(forward["distanceM"], round(sum(e["distanceM"] for e in forward["edges"]), 3))

    def test_parallel_edges_direction_and_stair_free_detour(self):
        self.small_graph()
        normal = self.request_route().json
        self.assertEqual([e["id"] for e in normal["edges"]], ["E004", "E005"])
        route = self.request_route(4, 1, preferences={"avoidStairs": True}).json
        self.assertEqual([e["id"] for e in route["edges"]], ["E003", "E002"])
        self.assertEqual(route["nodeIds"], [4, 2, 1])
        self.assertEqual(route["edges"][0]["from"], 4)
        self.assertTrue(route["preferences"]["avoidStairs"]["applied"])
        self.assertEqual(route["distanceM"], 5)

    def test_incomplete_stairs_avoids_known_stairs_and_reports_uncertainty(self):
        self.small_graph([("E001", 1, 4, 2, True), ("E002", 1, 2, 3, None), ("E003", 2, 4, 3, False)])
        self.assertEqual(self.request_route().json["nodeIds"], [1, 4])
        body = self.contract(self.request_route(preferences={"avoidStairs": True}), "/routes", "post")
        self.assertEqual(body["nodeIds"], [1, 2, 4])
        self.assertFalse(body["preferences"]["avoidStairs"]["applied"])
        self.assertEqual(body["preferences"]["avoidStairs"]["reason"], "STAIRS_DATA_INCOMPLETE")
        self.assertIn("MAY_INCLUDE_STAIRS", body["warnings"])

    def test_no_stair_free_path_falls_back_with_reason(self):
        self.small_graph([("E001", 1, 4, 2, True)])
        body = self.request_route(preferences={"avoidStairs": True}).json
        self.assertEqual(body["nodeIds"], [1, 4])
        self.assertEqual(body["preferences"]["avoidStairs"]["reason"], "NO_STAIR_FREE_ROUTE")

    def test_closed_edge_and_disconnected_graph(self):
        self.small_graph([("E001", 1, 4, 2, False)])
        self.data.graph["edges"][0]["accessStatus"] = "closed"
        body = self.contract(self.request_route(), "/routes", "post", 422)
        self.assertEqual(body["code"], "ROUTE_NOT_FOUND")

    def test_map_version_conflict(self):
        response = self.request_route(mapVersion="old")
        body = self.contract(response, "/routes", "post", 409)
        self.assertEqual(body["extra"]["currentMapVersion"], self.data.version)

    def test_same_node_valid_geometry(self):
        body = self.contract(self.request_route(40, 40), "/routes", "post")
        self.assertEqual(body["nodeIds"], [40])
        self.assertEqual(body["distanceM"], 0)
        self.assertEqual(len(body["geometry"]["coordinates"]), 2)

    def test_unregistered_and_missing_destinations(self):
        self.data.buildings["1"]["routingNodeIds"] = []
        response = self.request_route(destination={"kind": "building", "buildingId": "1"})
        self.assertEqual(self.contract(response, "/routes", "post", 422)["code"], "NO_ROUTING_NODE")
        missing_kiosk = "missing-kiosk-test"
        self.data.kiosks.pop(missing_kiosk, None)
        self.contract(self.request_route(destination={"kind": "kiosk", "kioskId": missing_kiosk}),
                      "/routes", "post", 404)
        self.contract(self.request_route(end=99999), "/routes", "post", 404)

    def test_set_kiosk_by_node_and_use_it_after_restart(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            for relative in ("aaa/map_graph.json", "aaa/uos-campus-navigator.openapi.v1.yaml",
                             "project/data/campus_map.json",
                             "project/data/backend_config.json"):
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
            config = {**self.app.config, "DATA_ROOT": root}
            app = create_app(config)
            runner = app.test_cli_runner()
            config_file = root / "project/data/backend_config.json"
            original = config_file.read_bytes()
            invalid_node = runner.invoke(args=["set-kiosk", "kiosk-node-test", "999999", "--name", "안내"])
            self.assertNotEqual(invalid_node.exit_code, 0)
            self.assertEqual(config_file.read_bytes(), original)

            for node_id in (38, 44):
                update = runner.invoke(args=["set-kiosk", "kiosk-node-test", str(node_id), "--name", "안내"])
                self.assertEqual(update.exit_code, 0, update.output)
                restarted_app = create_app(config)
                client = restarted_app.test_client()
                campus = restarted_app.extensions["campus"]
                self.assertEqual(sum(e["id"] == "kiosk-node-test" for e in campus.mapping["kiosks"]), 1)
                point = campus.nodes[node_id]
                kiosk = self.contract(client.get("/v1/kiosks/kiosk-node-test"), "/kiosks/{kioskId}")
                self.assertEqual(kiosk["nodeId"], node_id)
                self.assertEqual(kiosk["location"], {key: point[key] for key in ("latitude", "longitude")})

                request = {"mapVersion": campus.version,
                           "origin": {"kind": "kiosk", "kioskId": "kiosk-node-test"},
                           "destination": {"kind": "building", "buildingId": "13"}}
                route = self.contract(client.post("/v1/routes?includeGeometry=true", json=request),
                                      "/routes", "post")
                self.assertEqual(route["nodeIds"][0], node_id)
                self.assertEqual(route["geometry"]["coordinates"][0], [point["longitude"], point["latitude"]])

    def test_kiosk_and_nearest_usable_building_entrance(self):
        self.small_graph()
        self.data.kiosks["kiosk-01"] = {"id": "kiosk-01", "name": "테스트 키오스크",
                                      "location": {"latitude": 37, "longitude": 127.001}, "nodeId": 1}
        self.contract(self.client.get("/v1/kiosks/kiosk-01"), "/kiosks/{kioskId}")
        b = self.data.buildings["19"]
        b["routingNodeIds"] = [2, 4]
        entrances = self.data.entrances
        for e, nid in zip(entrances, [2, 4, None]):
            e["connectedNodeId"] = nid
        entrances[0]["accessStatus"] = "closed"
        body = self.contract(self.request_route(origin={"kind": "kiosk", "kioskId": "kiosk-01"},
                             destination={"kind": "building", "buildingId": "19", "room": "101"}), "/routes", "post")
        self.assertEqual(body["destination"]["nodeId"], 4)
        self.assertEqual(body["destinationEntranceId"], entrances[1]["id"])
        self.assertIn("ENTRANCE_POSITION_UNVERIFIED", body["warnings"])
        entrances[1]["accessStatus"] = "closed"
        response = self.request_route(destination={"kind": "building", "buildingId": "19"})
        self.assertEqual(self.contract(response, "/routes", "post", 422)["code"], "DESTINATION_CLOSED")

    def test_notice_window_target_sort_and_etag(self):
        now = datetime.now(timezone.utc)
        def notice(nid, start, end, targets):
            return {"id": nid, "title": nid, "startsAt": (now + timedelta(days=start)).isoformat(),
                    "endsAt": (now + timedelta(days=end)).isoformat() if end else None,
                    "updatedAt": now.isoformat(), "kioskIds": targets}
        self.data.notices = [notice("global", -2, 2, []), notice("target", -1, 1, ["kiosk-01"]),
                             notice("expired", -3, -1, []), notice("future", 1, 2, [])]
        first = self.client.get("/v1/notices")
        self.assertEqual([n["id"] for n in self.contract(first, "/notices")["items"]], ["global"])
        targeted = self.client.get("/v1/notices?kioskId=kiosk-01", headers={"If-None-Match": first.headers["ETag"]})
        self.assertEqual([n["id"] for n in targeted.json["items"]], ["target", "global"])

    def test_notice_closure_timing_detours_and_display_scope(self):
        self.small_graph()
        start = datetime(2026, 12, 1, tzinfo=timezone.utc)
        end = start + timedelta(hours=9)
        self.data.notices = [{
            "id": "maintenance", "title": "보행 구간 통제", "startsAt": start.isoformat(),
            "endsAt": end.isoformat(), "updatedAt": start.isoformat(), "kioskIds": ["kiosk-01"],
            "closedEdgeIds": ["E004"],
        }]
        with patch("project.backend.data.datetime", wraps=datetime) as clock:
            clock.now.return_value = start - timedelta(seconds=1)
            self.assertEqual(self.request_route().json["nodeIds"], [1, 3, 4])

            clock.now.return_value = start
            self.assertEqual(self.request_route().json["nodeIds"], [1, 2, 4])
            self.assertEqual(self.request_route(start=4, end=1).json["nodeIds"], [4, 2, 1])
            unfiltered = self.client.get("/v1/notices").json
            self.assertEqual(unfiltered["items"], [])
            self.assertEqual(unfiltered["closedEdgeIds"], ["E004"])
            targeted = self.contract(self.client.get("/v1/notices?kioskId=kiosk-01"), "/notices")
            self.assertEqual(targeted["items"][0]["closedEdgeIds"], ["E004"])

            self.data.notices.append({
                **self.data.notices[0], "id": "stairs-free-closure", "closedEdgeIds": ["E003"], "endsAt": None,
            })
            error = self.request_route(preferences={"avoidStairs": True})
            self.assertEqual(self.contract(error, "/routes", "post", 422)["code"], "ROUTE_NOT_FOUND")

            clock.now.return_value = end
            self.assertEqual(self.request_route().json["nodeIds"], [1, 3, 4])
            self.assertEqual(self.client.get("/v1/notices").json["closedEdgeIds"], ["E003"])

    def test_saved_notices_update_a_running_app_and_its_routes(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            for relative in ("aaa/map_graph.json", "aaa/uos-campus-navigator.openapi.v1.yaml",
                             "project/data/campus_map.json"):
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
            path = root / "project/data/backend_config.json"
            mapping = read_json(ROOT / "project/data/backend_config.json")

            def save(notices):
                replacement = path.with_suffix(".tmp")
                replacement.write_text(json.dumps({**mapping, "notices": notices}), encoding="utf-8")
                replacement.replace(path)

            save([])
            client = create_app({**self.app.config, "DATA_ROOT": root}).test_client()
            notice_url = "/v1/notices?kioskId=kiosk-01"
            route_request = {"mapVersion": mapping["mapVersion"],
                             "origin": {"kind": "kiosk", "kioskId": "kiosk-01"},
                             "destination": {"kind": "building", "buildingId": "19"}}

            def route():
                return self.contract(client.post("/v1/routes", json=route_request), "/routes", "post")

            baseline = route()
            self.assertIn("E287", [edge["id"] for edge in baseline["edges"]])
            first = client.get(notice_url)
            now = datetime.now(timezone.utc).isoformat()
            notice = {"id": "maintenance", "title": "보행 구간 통제", "startsAt": now,
                      "updatedAt": now, "closedEdgeIds": ["E287"], "kioskIds": ["kiosk-02"]}
            save([notice])

            active = client.get(notice_url, headers={"If-None-Match": first.headers["ETag"]})
            self.assertEqual(self.contract(active, "/notices"), {"items": [], "closedEdgeIds": ["E287"]})
            detour = route()
            self.assertNotIn("E287", [edge["id"] for edge in detour["edges"]])
            self.assertGreater(detour["distanceM"], baseline["distanceM"])

            path.write_text('{"notices":', encoding="utf-8")
            with self.assertLogs("project.backend.data", level="WARNING"):
                self.assertEqual(client.get(notice_url, headers={"If-None-Match": active.headers["ETag"]}).status_code, 304)
            self.assertEqual(route()["edges"], detour["edges"])

            notice = {**notice, "title": "보행로 통행 재개", "closedEdgeIds": [], "kioskIds": []}
            save([notice])
            self.assertEqual(client.get(notice_url).json, {"items": [notice], "closedEdgeIds": []})
            self.assertEqual(route()["edges"], baseline["edges"])
            save([])
            self.assertEqual(client.get(notice_url).json, {"items": [], "closedEdgeIds": []})

    def test_notice_rejects_invalid_closed_edges_on_startup(self):
        cases = [
            ("E001", "list of edge ID strings"),
            ([1], "list of edge ID strings"),
            (["E001", "E001"], "duplicate closed edge ID"),
            (["unknown"], "unknown closed edge IDs"),
        ]
        for edge_ids, message in cases:
            def read_config(path):
                value = read_json(path)
                if path.name == "backend_config.json":
                    value["notices"][0]["closedEdgeIds"] = edge_ids
                return value

            with self.subTest(edge_ids=edge_ids), patch("project.backend.data.read_json", side_effect=read_config):
                with self.assertRaisesRegex(ValueError, message):
                    create_app(self.app.config)

    def test_notice_cli_toggles_a_prepared_closure_on_a_running_app(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "backend_config.json"
            self.data.config_path = path
            now = datetime.now(timezone.utc).isoformat()
            unrelated = {"id": "unrelated", "title": "다른 공지", "startsAt": now, "updatedAt": now}
            original = {**self.data.mapping, "notices": [unrelated]}
            path.write_text(json.dumps(original), encoding="utf-8")
            presets_path = path.with_name("notice_presets.json")
            shutil.copyfile(ROOT / "project/data/notice_presets.json", presets_path)
            preset_id = "demo-it-west-closure"
            runner = self.app.test_cli_runner()
            route_request = {"mapVersion": self.data.version,
                             "origin": {"kind": "kiosk", "kioskId": "kiosk-01"},
                             "destination": {"kind": "building", "buildingId": "19"}}

            def route():
                return self.contract(self.client.post("/v1/routes", json=route_request), "/routes", "post")

            baseline = route()
            for state in ("ON", "on", "off", "off"):
                result = runner.invoke(args=["set-notice", preset_id, state])
                self.assertEqual(result.exit_code, 0, result.output)
                payload = self.client.get("/v1/notices").json
                if state.lower() == "on":
                    self.assertEqual([n["id"] for n in payload["items"]], [preset_id, "unrelated"])
                    self.assertEqual(payload["closedEdgeIds"], ["E287"])
                    self.assertGreater(route()["distanceM"], baseline["distanceM"])
                else:
                    self.assertEqual(payload, {"items": [unrelated], "closedEdgeIds": []})
                    self.assertEqual(route()["edges"], baseline["edges"])

            presets = read_json(presets_path)
            presets[preset_id]["closedEdgeIds"] = ["unknown"]
            presets_path.write_text(json.dumps(presets), encoding="utf-8")
            result = runner.invoke(args=["set-notice", preset_id, "on"])
            self.assertNotEqual(result.exit_code, 0)
            self.assertIn("unknown closed edge IDs", result.output)
            self.assertEqual(read_json(path), original)
            self.assertFalse(path.with_suffix(".json.tmp").exists())

    def test_invalid_parameters_are_problem_details(self):
        for url in ("/v1/search?type=course", "/v1/search?type=bad&q=x", "/v1/search?type=course&q=x&limit=51",
                    "/v1/search?type=course&q=x&limit=1.5", "/v1/search?type=course&q=%20", "/v1/buildings?includeGeometry=1",
                    "/v1/buildings/019", "/v1/notices?kioskId=BAD"):
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 400)
                self.assertEqual(r.mimetype, "application/problem+json")
                self.assertEqual(r.json["requestId"], r.headers["X-Request-Id"])
        for fields in ({"origin": {"kind": "node", "nodeId": True}}, {"origin": None}, {"preferences": None},
                       {"preferences": {"avoidStairs": "true"}}, {"mapVersion": None}):
            self.contract(self.request_route(**fields), "/routes", "post", 400)
        for body in ("{bad", "null", "[]"):
            self.contract(self.client.post("/v1/routes", data=body, content_type="application/json"), "/routes", "post", 400)

    def test_framework_errors_are_json(self):
        for response, status in [(self.client.get("/v1/missing"), 404), (self.client.get("/v1/routes"), 405),
                                 (self.client.post("/v1/routes", data="x" * 70000, content_type="application/json"), 413)]:
            self.assertEqual(response.status_code, status)
            self.assertEqual(response.mimetype, "application/problem+json")

    def test_cors_allows_configured_preflight_and_api_responses(self):
        origin = "http://localhost:5173"
        second_origin = "https://frontend.example.com"
        with patch("dotenv.dotenv_values", return_value={"CORS_ALLOWED_ORIGINS": f"{origin}, {second_origin}/"}), \
                patch.dict("os.environ") as environ:
            environ.pop("CORS_ALLOWED_ORIGINS", None)
            app = create_app({"TESTING": True, "WISE_API_KEY": "", "RATE_LIMIT_PER_MINUTE": 1})
        client = app.test_client()
        preflight = client.options("/v1/routes", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        self.assertEqual(preflight.status_code, 200)
        self.assertEqual(preflight.headers["Access-Control-Allow-Origin"], origin)
        self.assertEqual(preflight.headers["Access-Control-Allow-Methods"], "POST")
        self.assertIn("Content-Type", preflight.headers["Access-Control-Allow-Headers"])
        self.assertIn("If-None-Match", preflight.headers["Access-Control-Allow-Headers"])
        self.assertIn("Origin", preflight.vary)

        body = {"mapVersion": app.extensions["campus"].version,
                "origin": {"kind": "node", "nodeId": 38}, "destination": {"kind": "node", "nodeId": 44}}
        result = client.post("/v1/routes", headers={"Origin": origin}, json=body)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers["Access-Control-Allow-Origin"], origin)
        self.assertIn("X-Request-Id", result.headers["Access-Control-Expose-Headers"])
        limited = client.post("/v1/routes", headers={"Origin": second_origin}, json=body)
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.headers["Access-Control-Allow-Origin"], second_origin)
        self.assertIn("Retry-After", limited.headers["Access-Control-Expose-Headers"])

    def test_cors_uses_exact_origins_and_stays_on_api_paths(self):
        origin = "http://localhost:5173"
        with patch("dotenv.dotenv_values", return_value={"CORS_ALLOWED_ORIGINS": "https://old.example.com"}), \
                patch.dict("os.environ", {"CORS_ALLOWED_ORIGINS": origin}):
            app = create_app({"TESTING": True, "WISE_API_KEY": "", "RATE_LIMIT_PER_MINUTE": 0})
        client = app.test_client()
        for other in ("https://old.example.com", "http://127.0.0.1:5173", "http://localhost:5174", "null"):
            with self.subTest(origin=other):
                response = client.get("/v1/health", headers={"Origin": other})
                self.assertNotIn("Access-Control-Allow-Origin", response.headers)
                self.assertIn("Origin", response.vary)
        doc = client.get("/openapi.json", headers={"Origin": origin})
        self.assertNotIn("Access-Control-Allow-Origin", doc.headers)
        wrong_method = client.options("/v1/routes", headers={
            "Origin": origin, "Access-Control-Request-Method": "DELETE",
        })
        self.assertNotIn("Access-Control-Allow-Methods", wrong_method.headers)
        disabled = create_app({"WISE_API_KEY": "", "CORS_ALLOWED_ORIGINS": ""}).test_client()
        response = disabled.get("/v1/health", headers={"Origin": origin})
        self.assertNotIn("Access-Control-Allow-Origin", response.headers)

    def test_rate_limit(self):
        self.app.config["RATE_LIMIT_PER_MINUTE"] = 1
        self.assertEqual(self.client.get("/v1/meta").status_code, 200)
        response = self.client.get("/v1/meta")
        self.contract(response, "/meta", status=429)
        self.assertEqual(response.headers["Retry-After"], "60")
        self.assertEqual(self.client.get("/v1/health").status_code, 200)

    def test_upstream_errors_and_no_secret_disclosure(self):
        for error, status, code in [(UosApiError("secret-key-in-error"), 502, "UPSTREAM_ERROR"),
                                    (TimeoutError("secret-key-in-error"), 504, "UPSTREAM_TIMEOUT"),
                                    (URLError(TimeoutError()), 504, "UPSTREAM_TIMEOUT")]:
            self.upstream.error = error
            response = self.client.get("/v1/courses/sections?name=창공기설")
            self.assertEqual(self.contract(response, "/courses/sections", status=status)["code"], code)
            self.assertNotIn("secret-key", response.get_data(as_text=True))
            self.assertFalse(self.client.get("/v1/health").json["wiseApiReachable"])

    def test_missing_key_still_serves_local_endpoints(self):
        app = create_app({**self.app.config, "WISE_CLIENT": None})
        client = app.test_client()
        self.assertEqual(client.get("/v1/map/graph").status_code, 200)
        self.assertEqual(client.get("/v1/buildings/19/rooms").status_code, 502)

    def test_cache_search_before_refresh_never_calls_wise(self):
        self.app.config["WISE_SEARCH_SOURCE"] = "cache"
        course = self.contract(self.client.get("/v1/search?type=course&q=창공기설"), "/search")
        self.assertEqual(course["items"][0]["name"], "창의공학기초설계")
        for query, operation in (
            ("/v1/search?type=room&q=19-101", "/search"),
            ("/v1/courses/sections?name=창공기설", "/courses/sections"),
            ("/v1/buildings/19/rooms", "/buildings/{buildingId}/rooms"),
        ):
            with self.subTest(operation=operation):
                body = self.contract(self.client.get(query), operation, status=503)
                self.assertEqual(body["code"], "CACHE_UNAVAILABLE")
        bad = self.client.get("/v1/search?type=course&q=창공기설&source=invalid")
        self.assertEqual(self.contract(bad, "/search", status=400)["errors"][0]["field"], "source")
        self.assertFalse(self.client.get("/v1/meta").json["wiseCache"]["ready"])
        self.assertFalse(self.upstream.calls)

    def test_refresh_is_shared_and_live_bypasses_cached_results(self):
        worker = create_app(self.app.config).test_cli_runner()
        refresh = worker.invoke(args=["refresh-wise-cache"])
        self.assertEqual(refresh.exit_code, 0, refresh.output)
        calls_from_refresh = self.upstream.calls.copy()
        self.upstream.error = TimeoutError()
        course = self.contract(
            self.client.get("/v1/search?type=course&q=신규테스트&source=cache"), "/search",
        )
        self.assertEqual(course["items"][0]["name"], "신규테스트과목")
        sections = self.contract(self.client.get(
            "/v1/courses/sections?name=신규테스트과목&source=cache"), "/courses/sections")
        self.assertEqual(sections["sections"][0]["meetings"][0]["spaceName"], "강의실")
        room = self.contract(self.client.get("/v1/search?type=room&q=19-101&source=cache"), "/search")
        self.assertEqual(room["items"][0]["room"], "101")
        meta = self.contract(self.client.get("/v1/meta"), "/meta")["wiseCache"]
        self.assertEqual(meta, {"ready": True, "defaultSource": "auto", "cachedAt": course["cachedAt"]})
        self.assertEqual(sections["cachedAt"], course["cachedAt"])
        self.assertEqual(self.upstream.calls, calls_from_refresh)

        self.upstream.error = None
        service = self.app.extensions["wise"]
        service.timetable("2026", "20")
        changed = [{"SUBJECT_NO": "CHANGED", "DVCL_NO": "01", "SUBJECT_NM": "실시간과목",
                    "CLASS_NM": "금[1]/19-101"}]
        with patch.object(self.upstream, "timetable_rows", return_value=changed) as live:
            found = self.contract(
                self.client.get("/v1/search?type=course&q=실시간&source=live"), "/search",
            )
            self.assertEqual(found["items"][0]["name"], "실시간과목")
            sections = self.contract(self.client.get(
                "/v1/courses/sections?name=실시간과목&source=live"), "/courses/sections")
            self.assertEqual(sections["sections"][0]["subjectNo"], "CHANGED")
            self.assertEqual(live.call_count, 2)
        still_cached = self.client.get("/v1/search?type=course&q=실시간&source=cache")
        self.assertEqual(still_cached.json["items"], [])

    def test_periodic_refresh_preserves_previous_file_on_partial_failure(self):
        worker = create_app({**self.app.config, "WISE_CACHE_REFRESH_INTERVAL_SECONDS": 300}).test_cli_runner()
        self.assertEqual(worker.invoke(args=["refresh-wise-cache"]).exit_code, 0)
        path = self.app.extensions["wise_cache"].path
        original = path.read_bytes()
        original_rooms = self.client.get("/v1/buildings/19/rooms?source=cache").json
        changed_rooms = [{"BUILDING_NM": "정보기술관", "ROOM_NM": "102", "ROOM_CD": "r102", "SPCE_NM": "새 강의실"}]

        def between_runs(seconds):
            self.assertEqual(seconds, 300)
            if sleep.call_count == 1:
                self.assertEqual(path.read_bytes(), original)
                self.assertEqual(self.client.get("/v1/buildings/19/rooms?source=cache").json, original_rooms)
                return
            raise StopIteration

        with patch.object(self.upstream, "_building_rows", side_effect=[TimeoutError(), changed_rooms]), \
             patch("project.backend.wise_cache_cli.time.sleep", side_effect=between_runs) as sleep:
            watched = worker.invoke(args=["refresh-wise-cache", "--watch"])
        self.assertIsInstance(watched.exception, StopIteration, watched.output)
        self.assertEqual(sleep.call_count, 2)
        self.assertIn("updated at", watched.output)
        self.assertEqual(self.client.get("/v1/buildings/19/rooms?source=cache").json["items"][0]["room"], "102")
        self.assertNotEqual(path.read_bytes(), original)

    def test_expired_cache_refetches_and_failures_are_not_cached(self):
        service = self.app.extensions["wise"]
        service.rooms()
        key = ("rooms",)
        _, rows, stamp = service.cache[key]
        service.cache[key] = (0, rows, stamp)
        service.rooms()
        self.assertEqual(self.upstream.calls["rooms"], 2)
        service.cache.clear()
        self.upstream.error = UosApiError("no")
        self.client.get("/v1/buildings/19/rooms")
        self.upstream.error = None
        self.assertEqual(self.client.get("/v1/buildings/19/rooms").status_code, 200)
        self.assertEqual(self.upstream.calls["rooms"], 4)

    def test_concurrent_cache_refresh_fetches_once(self):
        service = self.app.extensions["wise"]
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: service.rooms(), range(16)))
        self.assertEqual(self.upstream.calls["rooms"], 1)
        self.assertTrue(all(result[1] == results[0][1] for result in results))

    @patch("project.uos_api._post_json", return_value={"error": "invalid key"})
    def test_upstream_json_error_not_empty_success(self, post):
        client = UosApiClient("dummy")
        with self.assertRaises(UosApiError):
            client.timetable_rows("2026", "20")


if __name__ == "__main__":
    unittest.main()
