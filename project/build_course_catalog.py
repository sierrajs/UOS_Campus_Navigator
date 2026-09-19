"""Build data/courses_2026_20.json from the live WISE timetable API."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from course_catalog import generate_aliases
from uos_api import UosApiClient, load_api_key


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "data" / "courses_2026_20.json"


def main() -> None:
    client = UosApiClient(load_api_key(ROOT / ".env"), timeout=60)
    rows = client.timetable_rows("2026", "20")
    grouped: dict[str, dict[str, set[str] | int]] = defaultdict(
        lambda: {"subject_nos": set(), "departments": set(), "section_count": 0}
    )
    for row in rows:
        name = str(row.get("SUBJECT_NM") or "").strip()
        if not name:
            continue
        grouped[name]["subject_nos"].add(str(row.get("SUBJECT_NO") or ""))
        grouped[name]["departments"].add(str(row.get("SUB_DEPT") or ""))
        grouped[name]["section_count"] += 1

    courses = []
    for name in sorted(grouped):
        info = grouped[name]
        courses.append(
            {
                "name": name,
                "aliases": generate_aliases(name),
                "subject_nos": sorted(value for value in info["subject_nos"] if value),
                "departments": sorted(value for value in info["departments"] if value),
                "section_count": info["section_count"],
            }
        )

    payload = {
        "year": "2026",
        "term": "20",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "https://wise.uos.ac.kr/COM/ApiTimeTable/list.do",
        "offering_count": len(rows),
        "course_count": len(courses),
        "alias_policy": [
            "공백 제거",
            "한글 초성",
            "주요 교과 용어의 첫 음절 조합",
            "띄어쓰기 단어의 첫 글자 조합",
            "긴 복합명의 교차 음절 조합",
        ],
        "courses": courses,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"offerings={len(rows)} unique_courses={len(courses)} output={OUTPUT}")


if __name__ == "__main__":
    main()

