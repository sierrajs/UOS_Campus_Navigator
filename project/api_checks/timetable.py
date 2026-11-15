"""2. 시간표 API: 학년도·학기 전체 조회 후 강의명으로 로컬 필터링."""

from uos_api import TIMETABLE_URL
from .common import ApiSession, parser_for, run_cli


def fetch(session: ApiSession, year: str, term: str, sample: int = 3):
    # subjectNm is not sent: this endpoint returns the whole semester.
    return session.call(
        TIMETABLE_URL, {"year": year, "term": term}, "INFO",
        ("SUBJECT_NO", "SUBJECT_NM", "DVCL_NO", "CLASS_NM"), sample,
    )


def check(session, args):
    rows = fetch(session, args.year, args.term, args.sample)
    matches = [row for row in rows if str(row.get("SUBJECT_NM") or "").strip() == args.subject.strip()]
    return {"ok": bool(matches), "test": "timetable", "matched_count": len(matches),
            "matched_sample": [{key: row.get(key) for key in
                                ("SUBJECT_NO", "SUBJECT_NM", "DVCL_NO", "CLASS_NM")}
                               for row in matches[:args.sample]],
            "note": "정식 과목명 완전 일치로 필터링; 위치 미지정 과목도 시간표 행에 포함 가능"}


def main(argv=None):
    return run_cli(parser_for("시간표 API 단독 테스트", semester=True, subject=True), check, argv)


if __name__ == "__main__":
    raise SystemExit(main())
