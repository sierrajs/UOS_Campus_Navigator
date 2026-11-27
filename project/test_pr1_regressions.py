"""Regressions found while reviewing the Flask backend PR."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from threading import Event

from project.backend import create_app
from project.test_backend import FakeWise


class ReviewRegressionTests(unittest.TestCase):
    def setUp(self):
        self.upstream = FakeWise()
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.app = create_app({"TESTING": True, "WISE_API_KEY": "", "WISE_CLIENT": self.upstream,
                               "ACTIVE_YEAR": "2026", "ACTIVE_TERM": "20", "RATE_LIMIT_PER_MINUTE": 0,
                               "WISE_CACHE_DIR": temporary.name, "WISE_SEARCH_SOURCE": "auto"})
        self.client = self.app.test_client()

    def test_long_limit_returns_400_instead_of_500(self):
        response = self.client.get("/v1/search", query_string={"type": "course", "q": "공학", "limit": "9" * 5000})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["code"], "INVALID_PARAMETER")

    def test_limit_with_many_leading_zeros_remains_valid(self):
        response = self.client.get("/v1/search", query_string={"type": "course", "q": "공학", "limit": "0" * 5000 + "1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json["items"]), 1)

    def test_canonical_selection_does_not_mix_normalized_name_collisions(self):
        names = ["상속세 및 증여세법", "상속세및증여세법"]
        def timetable(year, term):
            return [{"SUBJECT_NO": str(index), "DVCL_NO": "01", "SUBJECT_NM": name, "CLASS_NM": "월[1]/19-101"}
                    for index, name in enumerate(names, 1)]
        self.upstream.timetable_rows = timetable
        for name in names:
            with self.subTest(name=name):
                response = self.client.get("/v1/courses/sections", query_string={"name": name})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json["resolvedNames"], [name])
                self.assertEqual([s["subjectName"] for s in response.json["sections"]], [name])

    def test_cached_rooms_not_blocked_by_slow_timetable_refresh(self):
        service = self.app.extensions["wise"]
        expected = service.rooms()
        entered, release = Event(), Event()
        original = self.upstream.timetable_rows
        def blocked_timetable(year, term):
            entered.set()
            if not release.wait(5):
                raise RuntimeError("test refresh was not released")
            return original(year, term)
        self.upstream.timetable_rows = blocked_timetable
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = pool.submit(service.timetable, "2026", "20")
            try:
                self.assertTrue(entered.wait(2))
                warm = pool.submit(service.rooms)
                self.assertEqual(warm.result(timeout=1), expected)
            finally:
                release.set()
            pending.result(timeout=2)

    def test_independent_room_cache_miss_not_blocked_by_timetable(self):
        service = self.app.extensions["wise"]
        entered, release = Event(), Event()
        original = self.upstream.timetable_rows
        def blocked_timetable(year, term):
            entered.set()
            if not release.wait(5):
                raise RuntimeError("test refresh was not released")
            return original(year, term)
        self.upstream.timetable_rows = blocked_timetable
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = pool.submit(service.timetable, "2026", "20")
            try:
                self.assertTrue(entered.wait(2))
                rooms = pool.submit(service.rooms)
                self.assertTrue(rooms.result(timeout=1)[0])
            finally:
                release.set()
            pending.result(timeout=2)

    def test_upstream_timeout_and_rate_limit_are_documented(self):
        self.upstream.error = TimeoutError()
        for url, path in [("/v1/search?type=room&q=101", "/search"),
                          ("/v1/buildings/19/rooms", "/buildings/{buildingId}/rooms")]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 504)
            self.assertIn("504", self.app.extensions["openapi_spec"]["paths"][path]["get"]["responses"])
        self.app.config["RATE_LIMIT_PER_MINUTE"] = 1
        self.assertEqual(self.client.get("/v1/meta").status_code, 200)
        for url, path in [("/v1/map/graph", "/map/graph"), ("/v1/map/buildings", "/map/buildings"),
                          ("/v1/kiosks/kiosk-01", "/kiosks/{kioskId}")]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 429)
                self.assertIn("429", self.app.extensions["openapi_spec"]["paths"][path]["get"]["responses"])

    def test_query_validation_errors_are_documented(self):
        for url, path in [("/v1/buildings?includeGeometry=bad", "/buildings"),
                          ("/v1/buildings/019", "/buildings/{buildingId}"),
                          ("/v1/buildings/19/entrances?includeClosed=bad", "/buildings/{buildingId}/entrances"),
                          ("/v1/buildings/19/rooms?q=" + "x" * 51, "/buildings/{buildingId}/rooms"),
                          ("/v1/map/buildings?campusOnly=bad", "/map/buildings"),
                          ("/v1/kiosks/INVALID", "/kiosks/{kioskId}"),
                          ("/v1/notices?kioskId=INVALID", "/notices")]:
            with self.subTest(path=path):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 400)
                self.assertIn("400", self.app.extensions["openapi_spec"]["paths"][path]["get"]["responses"])


if __name__ == "__main__":
    unittest.main()
