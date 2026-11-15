"""Check a running Flask backend over HTTP without reading or printing secrets."""

import argparse
import json
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000/v1")
    args = parser.parse_args()

    def call(path, body=None):
        request = Request(args.url.rstrip("/") + path, data=None if body is None else json.dumps(body).encode(),
                          headers={} if body is None else {"Content-Type": "application/json"})
        started = perf_counter()
        with urlopen(request, timeout=90) as response:
            result = json.load(response)
        return result, round((perf_counter() - started) * 1000, 1)

    try:
        meta, _ = call("/meta")
        query = urlencode({"name": "창공기설"})
        first, first_ms = call("/courses/sections?" + query)
        second, second_ms = call("/courses/sections?" + query)
        assert first["sections"] and first["resolvedNames"] == ["창의공학기초설계"]
        assert first["cachedAt"] == second["cachedAt"]
        assert first == second
        assert (first["year"], first["term"]) == (meta["currentTerm"]["year"], meta["currentTerm"]["term"])
        search, _ = call("/search?" + urlencode({"type": "course", "q": "창공기설"}))
        assert search["items"]
        rooms, _ = call("/buildings/19/rooms?q=101")
        route, _ = call("/routes?includeGeometry=true", {
            "mapVersion": meta["mapVersion"], "origin": {"kind": "node", "nodeId": 38},
            "destination": {"kind": "node", "nodeId": 44}})
        assert route["edges"] and route["geometry"]["type"] == "LineString"
        health, _ = call("/health")
        assert health["wiseApiReachable"] is True
        meetings = [m for s in first["sections"] for m in s["meetings"]]
        print(json.dumps({"ok": True, "currentTerm": meta["currentTerm"], "sectionCount": len(first["sections"]),
                          "meetingCount": len(meetings), "roomMetadataCount": sum(bool(m.get("spaceName")) for m in meetings),
                          "firstLookupMs": first_ms, "cachedLookupMs": second_ms,
                          "sameCachedAt": True, "roomMatches": len(rooms["items"]),
                          "routeDistanceM": route["distanceM"], "wiseApiReachable": True}, ensure_ascii=False, indent=2))
        return 0
    except HTTPError as exc:
        print(json.dumps({"ok": False, "httpStatus": exc.code}))
    except (URLError, OSError):
        print(json.dumps({"ok": False, "error": "서버 연결 또는 응답 지연"}, ensure_ascii=False))
    except (AssertionError, KeyError, ValueError):
        print(json.dumps({"ok": False, "error": "응답 내용 검증 실패"}, ensure_ascii=False))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
