import json
import math
import unittest
from pathlib import Path


DATA = Path(__file__).with_name("data")


def distance_to_segment_m(point, start, end):
    latitude = math.radians(point[1])
    scale_x = 111_320 * math.cos(latitude)
    scale_y = 111_320
    px, py = point[0] * scale_x, point[1] * scale_y
    ax, ay = start[0] * scale_x, start[1] * scale_y
    bx, by = end[0] * scale_x, end[1] * scale_y
    dx, dy = bx - ax, by - ay
    if dx == dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


class BuildingEntranceDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        campus = json.loads((DATA / "campus_map.json").read_text(encoding="utf-8"))
        cls.data = json.loads((DATA / "building_entrances.json").read_text(encoding="utf-8"))
        building = next(
            feature for feature in campus["features"]
            if feature["properties"].get("osm_id") == cls.data["building"]["osm_id"]
        )
        cls.ring = building["geometry"]["coordinates"][0]

    def test_expected_point_types(self):
        types = [point["type"] for point in self.data["points"]]
        self.assertEqual(types.count("direct_exit"), 3)
        self.assertNotIn("stair_route", types)

    def test_osm_aligned_exit_is_on_building_edge(self):
        for point in self.data["points"]:
            if point["confidence"] == "user_corrected":
                continue
            distance = min(
                distance_to_segment_m(point["coordinates"], start, end)
                for start, end in zip(self.ring, self.ring[1:])
            )
            self.assertLess(distance, 0.25, point["name"])

    def test_user_corrected_coordinates(self):
        corrected = {
            point["id"]: point["coordinates"]
            for point in self.data["points"]
            if point["confidence"] == "user_corrected"
        }
        self.assertEqual(corrected["it-e2-courtyard"], [127.0609350, 37.5829670])
        self.assertEqual(corrected["it-e3-north"], [127.0609920, 37.5831218])

    def test_stairwell_is_not_mapped(self):
        marker_coordinates = [point["coordinates"] for point in self.data["points"]]
        self.assertNotIn([127.0610037, 37.5833053], marker_coordinates)


if __name__ == "__main__":
    unittest.main()
