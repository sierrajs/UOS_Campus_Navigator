"""3. 건물·강의실 API: 전체 공간 조회 후 건물명·호실 확인."""

from uos_api import BUILDING_URL
from .common import ApiSession, parser_for, run_cli


def fetch(session: ApiSession, sample: int = 3):
    return session.call(
        BUILDING_URL, {}, "INFO",
        ("BUILDING", "BUILDING_NM", "ROOM_CD", "ROOM_NM", "SPCE_NM"), sample,
    )


def check(session, args):
    rows = fetch(session, args.sample)
    matches = [row for row in rows
               if str(row.get("BUILDING_NM") or "").strip() == args.building.strip()
               and str(row.get("ROOM_NM") or "").strip() == args.room.strip()]
    return {"ok": bool(matches), "test": "buildings",
            "filter": {"building": args.building, "room": args.room},
            "matched_count": len(matches),
            "matched_sample": [{key: row.get(key) for key in
                                ("BUILDING", "BUILDING_NM", "ROOM_CD", "ROOM_NM", "SPCE_NM")}
                               for row in matches[:args.sample]],
            "note": "BUILDING은 캠퍼스 지도 번호와 다른 내부 코드"}


def main(argv=None):
    parser = parser_for("건물·강의실 API 단독 테스트")
    parser.add_argument("--building", default="전농관")
    parser.add_argument("--room", default="105")
    return run_cli(parser, check, argv)


if __name__ == "__main__":
    raise SystemExit(main())
