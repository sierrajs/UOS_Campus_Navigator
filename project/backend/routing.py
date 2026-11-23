"""Shortest-distance routing with edge identity and actual traversal direction."""

import heapq
import math
from collections import Counter, defaultdict

from .errors import ApiError, not_found


def route_coordinates(steps):
    coordinates = []
    for start, _, edge in steps:
        line = edge["geometry"]["coordinates"]
        if start != edge["from"]:
            line = list(reversed(line))
        coordinates.extend(line if not coordinates else line[1:])
    return coordinates


class Router:
    def __init__(self, data):
        self.data = data
        if len(data.nodes) != len(data.graph["nodes"]):
            raise ValueError("Duplicate node ID")
        self.adj = defaultdict(list)
        edge_ids = set()
        degrees = Counter()
        for e in data.graph["edges"]:
            if e["id"] in edge_ids or e["from"] not in data.nodes or e["to"] not in data.nodes:
                raise ValueError("Duplicate edge ID or unknown node")
            edge_ids.add(e["id"])
            if not math.isfinite(e["distanceM"]) or e["distanceM"] < 0 or e["timeSec"] < 0:
                raise ValueError("Invalid edge weight")
            for nid, coordinate in [(e["from"], e["geometry"]["coordinates"][0]),
                                    (e["to"], e["geometry"]["coordinates"][-1])]:
                n = data.nodes[nid]
                if coordinate != [n["longitude"], n["latitude"]]:
                    raise ValueError("Graph edge endpoint mismatch")
                degrees[nid] += 1
            self.adj[e["from"]].append((e["to"], e))
            self.adj[e["to"]].append((e["from"], e))
        if any(n["degree"] != degrees[n["id"]] for n in data.graph["nodes"]):
            raise ValueError("Graph degree mismatch")

    def resolve(self, waypoint):
        kind = waypoint["kind"]
        if kind == "node":
            nid = waypoint["nodeId"]
            if nid not in self.data.nodes:
                not_found("해당 포인트를 찾을 수 없습니다.")
            return [(nid, {"kind": kind, "label": f"{nid}번 포인트", "nodeId": nid})]
        if kind == "kiosk":
            kiosk = self.data.kiosks.get(waypoint["kioskId"])
            if kiosk is None:
                not_found("해당 키오스크를 찾을 수 없습니다.")
            nid = kiosk.get("nodeId")
            if nid is None:
                raise ApiError(422, "NO_ROUTING_NODE", "키오스크의 출발 포인트가 아직 등록되지 않았습니다.")
            return [(nid, {"kind": kind, "label": kiosk["name"], "nodeId": nid})]
        bid = waypoint["buildingId"]
        b = self.data.building(bid)
        if not b["routingNodeIds"]:
            raise ApiError(422, "NO_ROUTING_NODE", "건물에 연결된 보행 포인트가 아직 등록되지 않았습니다.")
        candidates = self.data.open_nodes(bid)
        if not candidates:
            raise ApiError(422, "DESTINATION_CLOSED", "건물의 출입구가 모두 닫혀 있습니다.")
        return [(nid, {"kind": kind, "label": b["name"], "nodeId": nid,
                       "buildingId": bid, "entranceId": e["id"] if e else None}) for nid, e in candidates]

    def shortest(self, starts, ends, allowed, *, initial_costs=None, closed_edge_ids=frozenset()):
        goals = {n: resolved for n, resolved in ends}
        dist, previous, sources, queue = {}, {}, {}, []
        for nid, resolved in starts:
            cost = 0 if initial_costs is None else initial_costs[nid]
            dist[nid] = cost
            sources[nid] = resolved
            heapq.heappush(queue, (cost, nid))
        while queue:
            cost, u = heapq.heappop(queue)
            if cost != dist[u]:
                continue
            if u in goals:
                steps = []
                v = u
                while v in previous:
                    parent, edge = previous[v]
                    steps.append((parent, v, edge))
                    v = parent
                return sources[u], goals[u], list(reversed(steps))
            for v, e in self.adj[u]:
                if e["id"] in closed_edge_ids or e.get("accessStatus", "unknown") == "closed" or not allowed(e):
                    continue
                candidate = cost + e["distanceM"]
                if candidate < dist.get(v, float("inf")):
                    dist[v], previous[v], sources[v] = candidate, (u, e), sources[u]
                    heapq.heappush(queue, (candidate, v))
        return None

    def route(self, request, geometry=False):
        if request["mapVersion"] != self.data.version:
            raise ApiError(409, "MAP_VERSION_MISMATCH", "지도 데이터가 갱신되었습니다. 새 지도를 받은 뒤 다시 시도해 주세요.",
                           extra={"requestedMapVersion": request["mapVersion"], "currentMapVersion": self.data.version})
        starts, ends = self.resolve(request["origin"]), self.resolve(request["destination"])
        closed_edge_ids = self.data.closed_edge_ids()
        avoid = request.get("preferences", {}).get("avoidStairs", False)
        applied, reason = False, None
        found = None
        if avoid:
            found = self.shortest(starts, ends, lambda e: e.get("hasStairs") is False,
                                  closed_edge_ids=closed_edge_ids)
            applied = found is not None
            if found is None:
                uncertain = self.shortest(starts, ends, lambda e: e.get("hasStairs") is not True,
                                          closed_edge_ids=closed_edge_ids)
                reason = "STAIRS_DATA_INCOMPLETE" if uncertain else "NO_STAIR_FREE_ROUTE"
        if found is None:
            found = self.shortest(starts, ends, lambda e: True, closed_edge_ids=closed_edge_ids)
        if found is None:
            raise ApiError(422, "ROUTE_NOT_FOUND", "두 지점을 잇는 길을 찾지 못했습니다.")
        origin, destination, steps = found
        warnings = set()
        if any(e.get("hasStairs") is not False for _, _, e in steps):
            warnings.add("MAY_INCLUDE_STAIRS")
        if any(e.get("accessStatus", "unknown") == "unknown" for _, _, e in steps):
            warnings.add("ACCESS_STATUS_UNKNOWN")
        for endpoint in (origin, destination):
            if endpoint["kind"] != "building":
                continue
            entrance = next((e for e in self.data.entrances if e["id"] == endpoint.get("entranceId")), None)
            if entrance is None:
                warnings.add("BUILDING_ENTRANCE_UNKNOWN")
            else:
                if entrance["verificationStatus"] != "field_verified":
                    warnings.add("ENTRANCE_POSITION_UNVERIFIED")
                if entrance["accessStatus"] in ("unknown", "restricted"):
                    warnings.add("ACCESS_STATUS_UNKNOWN")
        edges = [{"id": e["id"], "from": a, "to": b, "distanceM": e["distanceM"],
                  "timeSec": e["timeSec"], "timeSource": e["timeSource"]} for a, b, e in steps]
        sources = {e["timeSource"] for e in edges}
        result = {"mapVersion": self.data.version, "origin": origin, "destination": destination,
                  "nodeIds": [origin["nodeId"]] + [b for _, b, _ in steps], "edges": edges,
                  "distanceM": round(sum(e["distanceM"] for e in edges), 3),
                  "estimatedDurationSec": sum(e["timeSec"] for e in edges),
                  "timeSourceSummary": "partially_measured" if len(sources) > 1 else next(iter(sources), "estimated"),
                  "destinationEntranceId": destination.get("entranceId"),
                  "preferences": {"avoidStairs": {"requested": avoid, "applied": applied, "reason": reason}},
                  "warnings": sorted(warnings)}
        if geometry:
            coordinates = route_coordinates(steps)
            if not coordinates:
                n = self.data.nodes[origin["nodeId"]]
                coordinates = [[n["longitude"], n["latitude"]]] * 2
            result["geometry"] = {"type": "LineString", "coordinates": coordinates}
        return result
