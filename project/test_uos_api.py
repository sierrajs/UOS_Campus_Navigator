import unittest
from pathlib import Path

from course_catalog import CourseCatalog, CatalogCourse, generate_aliases, korean_initials
from uos_api import CAMPUS_BUILDINGS, _room_index, parse_class_locations


class ParseClassLocationsTest(unittest.TestCase):
    def test_single_location(self):
        self.assertEqual(
            parse_class_locations("금[6,7,8,9]/1-105"),
            [("금[6,7,8,9]", "1", "105")],
        )

    def test_multiple_locations(self):
        self.assertEqual(
            parse_class_locations("월[1,2]/25-401,수[3,4]/37-나601"),
            [("월[1,2]", "25", "401"), ("수[3,4]", "37", "나601")],
        )

    def test_empty_location(self):
        self.assertEqual(parse_class_locations(None), [])
        self.assertEqual(parse_class_locations("온라인"), [])

    def test_building_names_for_integration_fixture(self):
        self.assertEqual(CAMPUS_BUILDINGS["1"], "전농관")
        self.assertEqual(CAMPUS_BUILDINGS["25"], "미디어관")
        self.assertEqual(CAMPUS_BUILDINGS["37"], "100주년 기념관")

    def test_room_index(self):
        index = _room_index(
            [{"BUILDING_NM": "미디어관", "ROOM_NM": "401", "SPCE_NM": "디자이너스스튜디오Ⅲ"}]
        )
        self.assertEqual(index[("미디어관", "401")]["SPCE_NM"], "디자이너스스튜디오Ⅲ")

    def test_korean_abbreviations(self):
        aliases = generate_aliases("창의공학기초설계")
        self.assertIn("창공기설", aliases)
        self.assertIn("ㅊㅇㄱㅎㄱㅊㅅㄱ", aliases)
        self.assertEqual(korean_initials("창의공학기초설계"), "ㅊㅇㄱㅎㄱㅊㅅㄱ")

    def test_catalog_resolves_abbreviation(self):
        catalog = CourseCatalog(
            [
                CatalogCourse("창의공학기초설계", tuple(generate_aliases("창의공학기초설계"))),
                CatalogCourse("공학수학", tuple(generate_aliases("공학수학"))),
            ],
            "2026",
            "20",
        )
        self.assertEqual(catalog.resolve("창공기설"), ["창의공학기초설계"])
        self.assertEqual(catalog.resolve("ㅊㅇㄱㅎㄱㅊㅅㄱ"), ["창의공학기초설계"])

    def test_generated_catalog_contains_all_course_metadata(self):
        path = Path(__file__).with_name("data") / "courses_2026_20.json"
        catalog = CourseCatalog.load(path)
        self.assertEqual((catalog.year, catalog.term), ("2026", "20"))
        self.assertGreaterEqual(len(catalog.courses), 1700)
        self.assertEqual(catalog.resolve("창공기설"), ["창의공학기초설계"])


if __name__ == "__main__":
    unittest.main()
