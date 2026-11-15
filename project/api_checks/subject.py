"""1. 교과목 검색 API: 강의명 → 학수번호·분반."""

from uos_api import SUBJECT_URL
from .common import ApiSession, parser_for, run_cli


def fetch(session: ApiSession, year: str, term: str, subject: str, sample: int = 3):
    return session.call(
        SUBJECT_URL, {"year": year, "term": term, "subjectNm": subject.strip()},
        "subjectList", ("SUBJECT_NO", "SUBJECT_NM", "DVCL_NO"), sample,
    )


def check(session, args):
    rows = fetch(session, args.year, args.term, args.subject, args.sample)
    return {"ok": bool(rows), "test": "subject",
            "note": "교과목 검색 성공" if rows else "검색 결과 없음 (빈 응답 배열)"}


def main(argv=None):
    return run_cli(parser_for("교과목 검색 API 단독 테스트", semester=True, subject=True), check, argv)


if __name__ == "__main__":
    raise SystemExit(main())
