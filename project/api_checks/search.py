"""Minimal integration: subject → course/section → timetable → building/room.

No GUI, local course catalog, alias search, or map server is needed.
"""

from uos_api import CAMPUS_BUILDINGS, parse_class_locations
from . import buildings, subject, timetable
from .common import ApiSession, nonnegative_int, parser_for, run_cli


def combine(subject_rows, timetable_rows, building_rows, query: str):
    """Pure function: join only approved course/section pairs, then enrich rooms."""
    names = {str(row.get("SUBJECT_NM") or "").strip() for row in subject_rows}
    names.discard("")
    # Prefer an exact title; otherwise retain partial matches returned by WISE.
    if query.strip() in names:
        names = {query.strip()}
    sections = {
        (str(row.get("SUBJECT_NO") or ""), str(row.get("DVCL_NO") or ""))
        for row in subject_rows if str(row.get("SUBJECT_NM") or "").strip() in names
    }
    room_index = {
        (str(row.get("BUILDING_NM") or "").strip(), str(row.get("ROOM_NM") or "").strip()): row
        for row in building_rows
    }
    results = []
    matched_timetable = 0
    missing_locations = []
    for row in timetable_rows:
        key = (str(row.get("SUBJECT_NO") or ""), str(row.get("DVCL_NO") or ""))
        title = str(row.get("SUBJECT_NM") or "").strip()
        if key not in sections or title not in names:
            continue
        matched_timetable += 1
        locations = parse_class_locations(row.get("CLASS_NM"))
        if not locations:
            missing_locations.append({"subject_no": key[0], "section": key[1],
                                      "subject_name": title, "class_nm": row.get("CLASS_NM")})
        for schedule, number, room in locations:
            name = CAMPUS_BUILDINGS.get(number, "미확인 건물")
            detail = room_index.get((name, room), {})
            results.append({
                "subject_name": title, "subject_no": key[0], "section": key[1],
                "department": str(row.get("SUB_DEPT") or ""),
                "schedule": schedule, "building_number": number, "building_name": name,
                "room": room, "building_code": str(detail.get("BUILDING") or ""),
                "room_code": str(detail.get("ROOM_CD") or ""),
                "space_name": str(detail.get("SPCE_NM") or ""),
                "room_metadata_found": bool(detail),
            })
    results.sort(key=lambda row: (row["subject_no"], row["section"], row["schedule"], row["room"]))
    return {"ok": bool(results), "test": "search", "query": query.strip(),
            "resolved_names": sorted(names), "matched_timetable_rows": matched_timetable,
            "location_count": len(results), "section_count": len({
                (row["subject_no"], row["section"]) for row in results}),
            "room_metadata_matched_count": sum(row["room_metadata_found"] for row in results),
            "missing_locations": missing_locations, "results": results,
            "note": "location_count는 시간·장소 행 수이며 분반 수와 다를 수 있음; "
                    "room_metadata_found=false면 위치는 추출했으나 공간 상세정보는 미확인"}


def check(session: ApiSession, args):
    # Three explicit calls, once each, in report-friendly sequential order.
    subjects = subject.fetch(session, args.year, args.term, args.subject, args.sample)
    times = timetable.fetch(session, args.year, args.term, args.sample)
    rooms = buildings.fetch(session, args.sample)
    result = combine(subjects, times, rooms, args.subject)
    expected = args.expect_sections
    if expected is not None:
        result["expected_sections"] = expected
        result["section_count_matches"] = result["section_count"] == expected
        result["ok"] = result["ok"] and result["section_count_matches"]
    return result


def main(argv=None):
    parser = parser_for("강의명 → 건물 번호·강의실 최소기능 통합 테스트", semester=True, subject=True)
    parser.add_argument("--expect-sections", type=nonnegative_int, help="선택: 예상 분반 수 검증 (기본은 고정하지 않음)")
    return run_cli(parser, check, argv)


if __name__ == "__main__":
    raise SystemExit(main())
