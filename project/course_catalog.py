"""Offline subject-name catalog and Korean abbreviation search."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


KOREAN_INITIALS = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"

# Frequent semantic chunks in UOS subject names. Taking the first syllable of
# recognized chunks produces familiar aliases such as 창의+공학+기초+설계 -> 창공기설.
ABBREVIATION_TERMS = tuple(
    sorted(
        {
            "프로그래밍", "인공지능", "소프트웨어", "데이터베이스", "마이크로프로세서",
            "커뮤니케이션", "캡스톤디자인", "디지털", "컴퓨터", "알고리즘", "네트워크",
            "창의", "공학", "기초", "설계", "개론", "원론", "입문", "실험", "실습",
            "세미나", "프로젝트", "연구", "분석", "응용", "시스템", "이론", "구조",
            "재료", "에너지", "통계", "수학", "물리", "화학", "생물", "환경", "도시",
            "건축", "전자", "전기", "과학", "융합", "경제", "경영", "행정", "법학",
            "사회", "문화", "역사", "철학", "영어", "한국어", "글쓰기", "회계", "재무",
            "국제", "정책", "디자인", "교육", "심리", "기술", "정보", "통신", "제어",
            "역학", "공정", "측량", "교통", "조경", "부동산", "금융", "무역", "리더십",
        },
        key=lambda value: (-len(value), value),
    )
)


def normalize_search_text(value: str) -> str:
    return "".join(char for char in value.casefold() if char.isalnum() or "ㄱ" <= char <= "ㅎ")


def korean_initials(value: str) -> str:
    result: list[str] = []
    for char in value:
        code = ord(char) - 0xAC00
        if 0 <= code < 11172:
            result.append(KOREAN_INITIALS[code // 588])
        elif char.isalnum():
            result.append(char.casefold())
    return "".join(result)


def _semantic_abbreviation(compact_name: str) -> str:
    positions: list[tuple[int, int, str]] = []
    occupied: set[int] = set()
    for term in ABBREVIATION_TERMS:
        start = 0
        while True:
            index = compact_name.find(term, start)
            if index < 0:
                break
            span = range(index, index + len(term))
            if not any(position in occupied for position in span):
                positions.append((index, index + len(term), term))
                occupied.update(span)
            start = index + 1

    positions.sort()
    if len(positions) < 2 or len(occupied) / max(len(compact_name), 1) < 0.6:
        return ""
    return "".join(term[0] for _, _, term in positions)


def generate_aliases(subject_name: str) -> list[str]:
    """Generate deterministic aliases without claiming they are official names."""
    base = re.sub(r"\([^)]*\)|\[[^]]*\]", "", subject_name).strip()
    compact = normalize_search_text(base)
    aliases: set[str] = set()

    no_space = re.sub(r"\s+", "", base)
    if no_space and no_space != subject_name:
        aliases.add(no_space)

    initials = korean_initials(base)
    if len(initials) >= 2:
        aliases.add(initials)

    semantic = _semantic_abbreviation(compact)
    if 2 <= len(semantic) < len(compact):
        aliases.add(semantic)

    words = re.findall(r"[가-힣A-Za-z0-9]+", base)
    if len(words) >= 2:
        word_initials = "".join(word[0] for word in words)
        if len(word_initials) >= 2:
            aliases.add(word_initials.casefold())

    # Useful fallback for long, unspaced Korean compound names.
    if len(compact) >= 6:
        alternating = compact[::2]
        if len(alternating) >= 3:
            aliases.add(alternating)

    aliases.discard(subject_name)
    aliases.discard(compact)
    return sorted(aliases, key=lambda value: (len(value), value))


@dataclass(frozen=True)
class CatalogCourse:
    name: str
    aliases: tuple[str, ...]


class CourseCatalog:
    def __init__(self, courses: Iterable[CatalogCourse], year: str, term: str):
        self.courses = tuple(courses)
        self.year = str(year)
        self.term = str(term)
        self.names = tuple(course.name for course in self.courses)

    @classmethod
    def load(cls, path: str | Path) -> "CourseCatalog":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        courses = [
            CatalogCourse(
                name=str(row["name"]),
                aliases=tuple(str(alias) for alias in row.get("aliases", [])),
            )
            for row in data.get("courses", [])
        ]
        return cls(courses, str(data["year"]), str(data["term"]))

    def applies_to(self, year: str, term: str) -> bool:
        return self.year == str(year) and self.term == str(term)

    def resolve(self, query: str, limit: int = 20) -> list[str]:
        needle = normalize_search_text(query)
        if not needle:
            return []

        canonical = [course.name for course in self.courses if normalize_search_text(course.name) == needle]
        if canonical:
            return canonical

        exact_aliases = [
            course.name
            for course in self.courses
            if any(normalize_search_text(alias) == needle for alias in course.aliases)
        ]
        if exact_aliases:
            return exact_aliases[:limit]

        ranked: list[tuple[int, int, str]] = []
        for course in self.courses:
            name_key = normalize_search_text(course.name)
            alias_keys = [normalize_search_text(alias) for alias in course.aliases]
            score: int | None = None
            if name_key.startswith(needle):
                score = 0
            elif needle in name_key:
                score = 1
            elif any(alias.startswith(needle) for alias in alias_keys):
                score = 2
            elif any(needle in alias for alias in alias_keys):
                score = 3
            elif len(needle) >= 2 and _is_subsequence(needle, name_key):
                score = 4
            if score is not None:
                ranked.append((score, len(course.name), course.name))
        ranked.sort()
        return [name for _, _, name in ranked[:limit]]


def _is_subsequence(needle: str, haystack: str) -> bool:
    iterator = iter(haystack)
    return all(any(char == candidate for candidate in iterator) for char in needle)

