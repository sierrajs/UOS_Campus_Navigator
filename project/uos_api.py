"""Small client for the University of Seoul WISE Open APIs."""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


BASE_URL = "https://wise.uos.ac.kr/COM"
SUBJECT_URL = f"{BASE_URL}/ApiSubject/list.do"
TIMETABLE_URL = f"{BASE_URL}/ApiTimeTable/list.do"
BUILDING_URL = f"{BASE_URL}/ApiBldg/list.do"

# CLASS_NM uses the campus-map number, while ApiBldg uses an internal code.
# Building names provide the stable join between the two APIs.
CAMPUS_BUILDINGS = {
    "1": "전농관",
    "3": "건설공학관",
    "4": "창공관",
    "5": "인문학관",
    "6": "배봉관",
    "7": "본관",
    "8": "자연과학관",
    "10": "경농관",
    "11": "창의혁신관(舊 제2공학관)",
    "12": "학생회관",
    "13": "시대인재관(舊 언무관)",
    "14": "과학기술관",
    "15": "21세기관",
    "16": "조형관",
    "18": "자작마루",
    "19": "정보기술관",
    "20": "법학관",
    "21": "중앙도서관",
    "22": "생활관",
    "25": "미디어관",
    "27": "대강당",
    "33": "미래관",
    "35": "음악관(신관)",
    "37": "100주년 기념관",
    "39": "시대융합관",
}

LOCATION_RE = re.compile(
    r"(?P<schedule>[월화수목금토일]\[[^\]]+\])\s*/\s*"
    r"(?P<building>\d+)\s*-\s*(?P<room>[^,;/]+)"
)


class UosApiError(RuntimeError):
    """A user-safe WISE API error."""


@dataclass(frozen=True)
class CourseLocation:
    subject_no: str
    section: str
    subject_name: str
    department: str
    professor: str
    schedule: str
    building_number: str
    building_name: str
    room: str
    space_name: str = ""
    room_code: str = ""


def load_api_key(env_path: str | Path = ".env") -> str:
    """Read apiKey without adding a third-party dotenv dependency."""
    path = Path(env_path)
    if not path.exists():
        raise UosApiError(f"API 키 파일을 찾을 수 없습니다: {path}")

    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        if name.strip() == "apiKey":
            key = value.strip().strip("\"'")
            if key:
                return key
    raise UosApiError(".env에 apiKey 값이 없습니다.")


def _post_json(url: str, params: dict[str, str], timeout: int = 45) -> dict[str, Any]:
    payload = urlencode(params).encode("utf-8")
    request = Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
            "User-Agent": "UOS-Campus-Course-Finder/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return json.loads(response.read().decode(charset))
    except HTTPError as exc:
        raise UosApiError(f"학교 API가 HTTP {exc.code} 오류를 반환했습니다.") from exc
    except URLError as exc:
        raise UosApiError("학교 API에 연결할 수 없습니다. 네트워크를 확인해 주세요.") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise UosApiError("학교 API 응답을 해석할 수 없습니다.") from exc


def parse_class_locations(class_name: str | None) -> list[tuple[str, str, str]]:
    """Return (schedule, campus building number, room) tuples from CLASS_NM."""
    if not class_name:
        return []
    return [
        (
            match.group("schedule").strip(),
            str(int(match.group("building"))),
            match.group("room").strip(),
        )
        for match in LOCATION_RE.finditer(class_name)
    ]


def _room_index(rows: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    index: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        building_name = str(row.get("BUILDING_NM") or "").strip()
        room = str(row.get("ROOM_NM") or "").strip()
        if building_name and room:
            index[(building_name, room)] = row
    return index


def _response_rows(data: Any, key: str) -> list[dict[str, Any]]:
    """Do not mistake an upstream JSON error object for an empty success."""
    if not isinstance(data, dict) or not isinstance(data.get(key), list):
        raise UosApiError("학교 API 응답 형식이 올바르지 않습니다.")
    rows = data[key]
    if any(not isinstance(row, dict) for row in rows):
        raise UosApiError("학교 API 응답 형식이 올바르지 않습니다.")
    return rows


class UosApiClient:
    def __init__(self, api_key: str, timeout: int = 45):
        self.api_key = api_key
        self.timeout = timeout

    def _subject_rows(self, year: str, term: str, subject_name: str) -> list[dict[str, Any]]:
        data = _post_json(
            SUBJECT_URL,
            {
                "apiKey": self.api_key,
                "year": year,
                "term": term,
                "subjectNm": subject_name,
            },
            self.timeout,
        )
        return _response_rows(data, "subjectList")

    def _timetable_rows(self, year: str, term: str) -> list[dict[str, Any]]:
        data = _post_json(
            TIMETABLE_URL,
            {"apiKey": self.api_key, "year": year, "term": term},
            self.timeout,
        )
        return _response_rows(data, "INFO")

    def timetable_rows(self, year: str, term: str) -> list[dict[str, Any]]:
        """Public read-only access used to refresh the offline course catalog."""
        return self._timetable_rows(year, term)

    def _building_rows(self) -> list[dict[str, Any]]:
        data = _post_json(BUILDING_URL, {"apiKey": self.api_key}, self.timeout)
        return _response_rows(data, "INFO")

    def search_locations(self, year: str, term: str, subject_name: str) -> list[CourseLocation]:
        subject_name = subject_name.strip()
        if not subject_name:
            raise UosApiError("교과목명을 입력해 주세요.")

        # These endpoints are independent and noticeably faster when requested together.
        with ThreadPoolExecutor(max_workers=3) as pool:
            subject_future = pool.submit(self._subject_rows, year, term, subject_name)
            timetable_future = pool.submit(self._timetable_rows, year, term)
            building_future = pool.submit(self._building_rows)
            subjects = subject_future.result()
            timetable = timetable_future.result()
            buildings = building_future.result()

        if not subjects:
            return []

        exact_names = {
            str(row.get("SUBJECT_NM") or "").strip()
            for row in subjects
            if str(row.get("SUBJECT_NM") or "").strip() == subject_name
        }
        if not exact_names:
            # WISE can return partial-name matches. Keep those only when there is no exact title.
            exact_names = {
                str(row.get("SUBJECT_NM") or "").strip() for row in subjects
            }

        valid_sections = {
            (str(row.get("SUBJECT_NO") or ""), str(row.get("DVCL_NO") or ""))
            for row in subjects
            if str(row.get("SUBJECT_NM") or "").strip() in exact_names
        }
        return self._locations_from_rows(timetable, buildings, exact_names, valid_sections)

    def search_locations_for_names(
        self, year: str, term: str, subject_names: list[str]
    ) -> list[CourseLocation]:
        """Look up canonical names resolved from the local abbreviation catalog."""
        names = {name.strip() for name in subject_names if name.strip()}
        if not names:
            return []
        with ThreadPoolExecutor(max_workers=2) as pool:
            timetable_future = pool.submit(self._timetable_rows, year, term)
            building_future = pool.submit(self._building_rows)
            timetable = timetable_future.result()
            buildings = building_future.result()
        return self._locations_from_rows(timetable, buildings, names)

    @staticmethod
    def _locations_from_rows(
        timetable: list[dict[str, Any]],
        buildings: list[dict[str, Any]],
        names: set[str],
        valid_sections: set[tuple[str, str]] | None = None,
    ) -> list[CourseLocation]:
        room_lookup = _room_index(buildings)
        results: list[CourseLocation] = []

        for row in timetable:
            title = str(row.get("SUBJECT_NM") or "").strip()
            section_key = (
                str(row.get("SUBJECT_NO") or ""),
                str(row.get("DVCL_NO") or ""),
            )
            if title not in names or (valid_sections is not None and section_key not in valid_sections):
                continue

            for schedule, building_number, room in parse_class_locations(row.get("CLASS_NM")):
                building_name = CAMPUS_BUILDINGS.get(building_number, "미확인 건물")
                room_row = room_lookup.get((building_name, room), {})
                results.append(
                    CourseLocation(
                        subject_no=section_key[0],
                        section=section_key[1],
                        subject_name=title,
                        department=str(row.get("SUB_DEPT") or ""),
                        professor=str(row.get("PROF_KOR_NM") or ""),
                        schedule=schedule,
                        building_number=building_number,
                        building_name=building_name,
                        room=room,
                        space_name=str(room_row.get("SPCE_NM") or ""),
                        room_code=str(room_row.get("ROOM_CD") or ""),
                    )
                )

        return sorted(
            results,
            key=lambda item: (int(item.building_number), item.room, item.section, item.schedule),
        )
