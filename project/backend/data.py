"""Build API-facing records from preserved map data and explicit mappings."""

import copy
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from project.course_catalog import CourseCatalog
from project.uos_api import CAMPUS_BUILDINGS
from .errors import not_found


KIOSK_ID_PATTERN = re.compile(r"[a-z0-9-]{1,40}")
LOGGER = logging.getLogger(__name__)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class CampusData:
    def __init__(self, root, active_year=None, active_term=None):
        self.root = Path(root)
        self.graph = read_json(self.root / "aaa/map_graph.json")
        self.version = self.graph["mapVersion"]
        self.nodes = {n["id"]: n for n in self.graph["nodes"]}
        self.map = read_json(self.root / "project/data/campus_map.json")
        self.config_path = self.root / "project/data/backend_config.json"
        self._notice_lock = Lock()
        self._notice_signature = self._config_signature()
        self.mapping = read_json(self.config_path)
        if self.mapping["mapVersion"] != self.version:
            raise ValueError("backend_config.json mapVersion must match map_graph.json")
        self.catalog_data = self.catalog = None
        if active_year is not None and active_term is not None:
            catalog_path = self.root / f"project/data/courses_{active_year}_{active_term}.json"
            if catalog_path.exists():
                self.catalog_data = read_json(catalog_path)
                self.catalog = CourseCatalog.load(catalog_path)
        self.course_rows = {r["name"]: r for r in (self.catalog_data or {}).get("courses", [])}
        features = {f["properties"].get("osm_id"): f for f in self.map["features"]}
        self.buildings = {}
        for bid, config in self.mapping["buildings"].items():
            f = features.get(config["osmId"])
            if f is None or f["geometry"]["type"] != "Polygon":
                raise ValueError(f"Missing building polygon: {bid}")
            ring = f["geometry"]["coordinates"][0][:-1]
            name = config.get("name", CAMPUS_BUILDINGS.get(bid, "미확인 건물"))
            self.buildings[bid] = {
                "id": bid, "name": name, "wiseName": config.get("wiseName", CAMPUS_BUILDINGS.get(bid)),
                "osmId": config["osmId"], "aliases": config.get("aliases", []),
                "center": {"latitude": sum(p[1] for p in ring) / len(ring),
                           "longitude": sum(p[0] for p in ring) / len(ring)},
                "geometry": f["geometry"], "routingNodeIds": config.get("routingNodeIds", []),
            }
        self.entrances = copy.deepcopy(self.mapping.get("entrances", []))
        self.kiosks = self._load_kiosks()
        self.notices = self.mapping.get("notices", [])
        self._validate_connections()
        self._validate_notices(self.notices)
        for bid, b in self.buildings.items():
            b["entranceCount"] = sum(e["buildingId"] == bid for e in self.entrances)
            b["routingNodeIds"] = sorted(set(b["routingNodeIds"]) | {
                e["connectedNodeId"] for e in self.entrances
                if e["buildingId"] == bid and e.get("connectedNodeId") is not None})
            b["routable"] = bool(self.open_nodes(bid))

    def _load_kiosks(self):
        kiosks = {}
        for record in self.mapping.get("kiosks", []):
            kiosk = copy.deepcopy(record)
            kid = kiosk["id"]
            if not isinstance(kid, str) or not KIOSK_ID_PATTERN.fullmatch(kid):
                raise ValueError(f"Invalid kiosk ID: {kid!r}")
            if kid in kiosks:
                raise ValueError(f"Duplicate kiosk ID: {kid}")
            nid = kiosk.get("nodeId")
            if nid is not None:
                if type(nid) is not int or nid not in self.nodes:
                    raise ValueError(f"Unknown kiosk node: {kid} ({nid!r})")
                if "location" not in kiosk:
                    node = self.nodes[nid]
                    kiosk["location"] = {key: node[key] for key in ("latitude", "longitude")}
            kiosks[kid] = kiosk
        return kiosks

    def _validate_connections(self):
        for b in self.buildings.values():
            if any(n not in self.nodes for n in b["routingNodeIds"]):
                raise ValueError("Unknown building routing node")
        for e in self.entrances:
            if e["buildingId"] not in self.buildings:
                raise ValueError("Unknown entrance building")
            if e.get("connectedNodeId") is not None and e["connectedNodeId"] not in self.nodes:
                raise ValueError("Unknown entrance node")
            datetime.fromisoformat(e["updatedAt"])

    def _validate_notices(self, notices):
        if not isinstance(notices, list):
            raise ValueError("notices must be a list")
        edge_ids = {edge["id"] for edge in self.graph["edges"]}
        notice_ids = set()
        for n in notices:
            if not isinstance(n, dict) or any(
                not isinstance(n.get(field), str) or not n[field]
                for field in ("id", "title", "startsAt", "updatedAt")
            ):
                raise ValueError("Each notice needs an id, title, startsAt and updatedAt")
            if n["id"] in notice_ids:
                raise ValueError(f"Duplicate notice ID: {n['id']}")
            notice_ids.add(n["id"])
            if n.get("body") is not None and not isinstance(n["body"], str):
                raise ValueError(f"Notice {n['id']}: body must be a string or null")
            for field in ("kioskIds", "relatedBuildingIds"):
                values = n.get(field, [])
                if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
                    raise ValueError(f"Notice {n['id']}: {field} must be a list of strings")
            for field in ("startsAt", "endsAt", "updatedAt"):
                if n.get(field) is not None and datetime.fromisoformat(n[field]).utcoffset() is None:
                    raise ValueError("Notice timestamps must include a timezone")
            closed_edges = n.get("closedEdgeIds", [])
            if not isinstance(closed_edges, list) or any(not isinstance(edge_id, str) for edge_id in closed_edges):
                raise ValueError(f"Notice {n['id']}: closedEdgeIds must be a list of edge ID strings")
            if len(set(closed_edges)) != len(closed_edges):
                raise ValueError(f"Notice {n['id']}: duplicate closed edge ID")
            unknown_edges = set(closed_edges) - edge_ids
            if unknown_edges:
                raise ValueError(f"Notice {n['id']}: unknown closed edge IDs: {', '.join(sorted(unknown_edges))}")
            if closed_edges and n.get("endsAt") and (
                datetime.fromisoformat(n["endsAt"]) <= datetime.fromisoformat(n["startsAt"])
            ):
                raise ValueError(f"Notice {n['id']}: invalid closure time window")

    def _config_signature(self):
        stat = self.config_path.stat()
        return stat.st_ino, stat.st_mtime_ns, stat.st_size

    def _reload_notices(self):
        with self._notice_lock:
            try:
                signature = self._config_signature()
                if signature == self._notice_signature:
                    return
                mapping = read_json(self.config_path)
                if not isinstance(mapping, dict) or mapping.get("mapVersion") != self.version:
                    raise ValueError("backend_config.json mapVersion must match the running graph")
                notices = mapping.get("notices", [])
                self._validate_notices(notices)
            except OSError:
                # Editors may temporarily remove or lock the file while saving.
                return
            except (ValueError, TypeError) as exc:
                LOGGER.warning("Keeping the previous notices: %s", exc)
            else:
                self.notices = notices
            self._notice_signature = signature

    def active_notices(self):
        self._reload_notices()
        now = datetime.now(timezone.utc)
        return [
            notice for notice in self.notices
            if datetime.fromisoformat(notice["startsAt"]) <= now
            and (not notice.get("endsAt") or now < datetime.fromisoformat(notice["endsAt"]))
        ]

    def closed_edge_ids(self, notices=None):
        if notices is None:
            notices = self.active_notices()
        return {edge_id for notice in notices for edge_id in notice.get("closedEdgeIds", [])}

    def open_nodes(self, bid):
        b = self.buildings[bid]
        entrances = [e for e in self.entrances if e["buildingId"] == bid]
        # A node with several entrances remains usable if at least one is open
        # or unknown. Explicitly closed entrances never become route candidates.
        result = []
        for nid in b["routingNodeIds"]:
            linked = [e for e in entrances if e.get("connectedNodeId") == nid]
            usable = [e for e in linked if e["accessStatus"] != "closed"]
            if not linked or usable:
                result.append((nid, usable[0] if usable else None))
        return result

    def building(self, bid, geometry=False):
        if bid not in self.buildings:
            not_found("해당 건물을 찾을 수 없습니다.")
        result = copy.deepcopy(self.buildings[bid])
        if not geometry:
            result.pop("geometry", None)
        return result

    def ref(self, bid):
        b = self.buildings.get(bid)
        return {"id": bid, "name": b["name"] if b else CAMPUS_BUILDINGS.get(bid, "미확인 건물"),
                "routable": b["routable"] if b else False}

    def room_rows(self, rows):
        # WISE internal BUILDING codes are deliberately not exposed as campus IDs.
        names = {}
        for bid, b in self.buildings.items():
            for name in [b["wiseName"], b["name"], *b["aliases"]]:
                if name:
                    names[name] = bid
        for row in rows:
            bid = names.get(str(row.get("BUILDING_NM") or "").strip())
            room = str(row.get("ROOM_NM") or "").strip()
            if bid and room:
                yield bid, {"room": room, "spaceName": row.get("SPCE_NM") or None,
                            "roomCode": row.get("ROOM_CD") or None}

    def building_layer(self, campus_only=True):
        ids = {b["osmId"]: bid for bid, b in self.buildings.items()}
        features = []
        for f in self.map["features"]:
            p = f["properties"]
            if p.get("layer") != "building" or f["geometry"]["type"] != "Polygon":
                continue
            bid = ids.get(p.get("osm_id"))
            if campus_only and bid is None:
                continue
            features.append({"type": "Feature", "id": p["osm_id"], "geometry": f["geometry"],
                             "properties": {"buildingId": bid, "name": self.buildings[bid]["name"] if bid else p.get("name")}})
        return {"type": "FeatureCollection", "mapVersion": self.version,
                "attribution": self.map["attribution"], "features": features}
