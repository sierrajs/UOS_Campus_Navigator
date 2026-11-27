"""Refreshable, term-specific WISE data shared by the web server and worker."""

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from project.course_catalog import CatalogCourse, CourseCatalog, generate_aliases


TIMETABLE_FIELDS = ("SUBJECT_NO", "DVCL_NO", "SUBJECT_NM", "SUB_DEPT", "PROF_KOR_NM", "CLASS_NM")
ROOM_FIELDS = ("BUILDING_NM", "ROOM_NM", "ROOM_CD", "SPCE_NM")


def timetable_catalog(timetable, year, term):
    courses = {}
    for row in timetable:
        name = str(row.get("SUBJECT_NM") or "").strip()
        if not name:
            continue
        course = courses.setdefault(name, {"departments": set(), "sections": set()})
        department = str(row.get("SUB_DEPT") or "").strip()
        if department:
            course["departments"].add(department)
        course["sections"].add((str(row.get("SUBJECT_NO") or ""), str(row.get("DVCL_NO") or "")))
    catalog = CourseCatalog(
        (CatalogCourse(name, tuple(generate_aliases(name))) for name in sorted(courses)), year, term,
    )
    rows = {name: {"departments": sorted(course["departments"]), "section_count": len(course["sections"])}
            for name, course in courses.items()}
    return catalog, rows


@dataclass(frozen=True)
class Snapshot:
    fetched_at: str
    timetable: list
    rooms: list
    catalog: CourseCatalog
    course_rows: dict


class WiseCache:
    def __init__(self, directory, year, term):
        self.path = Path(directory) / f"{year}_{term}.json"
        self.year = year
        self.term = term
        self.lock = Lock()
        self.signature = None
        self.snapshot = None

    def read(self):
        with self.lock:
            try:
                stat = self.path.stat()
            except FileNotFoundError:
                self.signature, self.snapshot = None, None
                return None
            except OSError:
                return self.snapshot
            signature = (stat.st_ino, stat.st_mtime_ns, stat.st_size)
            if signature == self.signature:
                return self.snapshot
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if (data["year"], data["term"]) != (self.year, self.term):
                    raise ValueError("Unexpected cache term")
                stamp = data["fetchedAt"]
                if datetime.fromisoformat(stamp).utcoffset() is None:
                    raise ValueError("Cache timestamp must include a timezone")
                timetable, rooms = data["timetable"], data["rooms"]
                if any(not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows)
                       for rows in (timetable, rooms)):
                    raise ValueError("Invalid cached rows")
                catalog, course_rows = timetable_catalog(timetable, self.year, self.term)
            except (OSError, ValueError, TypeError, KeyError):
                return self.snapshot
            self.snapshot = Snapshot(stamp, timetable, rooms, catalog, course_rows)
            self.signature = signature
            return self.snapshot

    def refresh(self, service):
        timetable, _ = service.timetable(self.year, self.term, fresh=True)
        rooms, _ = service.rooms(fresh=True)
        fetched_at = datetime.now(timezone.utc).isoformat()
        payload = {
            "year": self.year, "term": self.term, "fetchedAt": fetched_at,
            "timetable": [{field: row[field] for field in TIMETABLE_FIELDS if field in row} for row in timetable],
            "rooms": [{field: row[field] for field in ROOM_FIELDS if field in row} for row in rooms],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        output = NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent, delete=False)
        pending = Path(output.name)
        try:
            with output:
                json.dump(payload, output, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            pending.replace(self.path)
        finally:
            pending.unlink(missing_ok=True)
        return fetched_at, len(timetable), len(rooms)
