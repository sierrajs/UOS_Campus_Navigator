"""Offline tests; no real API key or network needed."""

import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from api_checks import buildings, search, subject, timetable
from api_checks.common import ApiSession, parser_for, redact, run_cli
from uos_api import BUILDING_URL, SUBJECT_URL, TIMETABLE_URL, UosApiError


class ApiChecksTest(unittest.TestCase):
    def setUp(self):
        self.subjects = [{"SUBJECT_NO": "30000", "DVCL_NO": "01", "SUBJECT_NM": "창의공학기초설계"}]
        self.times = [{**self.subjects[0], "CLASS_NM": "금[6,7,8,9]/1-105", "SUB_DEPT": "신소재공학과"}]
        self.rooms = [{"BUILDING": "0001", "BUILDING_NM": "전농관", "ROOM_NM": "105",
                       "ROOM_CD": "00105", "SPCE_NM": "강의실"}]

    @patch("api_checks.common._post_json")
    def test_three_individual_requests(self, post):
        post.side_effect = [{"subjectList": self.subjects}, {"INFO": self.times}, {"INFO": self.rooms}]
        session = ApiSession("dummy-secret")
        subject.fetch(session, "2026", "20", "창의공학기초설계")
        timetable.fetch(session, "2026", "20")
        buildings.fetch(session)
        self.assertEqual([call.args[0] for call in post.call_args_list],
                         [SUBJECT_URL, TIMETABLE_URL, BUILDING_URL])
        self.assertEqual(post.call_args_list[0].args[1]["subjectNm"], "창의공학기초설계")
        self.assertNotIn("subjectNm", post.call_args_list[1].args[1])
        self.assertEqual(post.call_args_list[2].args[1], {"apiKey": "dummy-secret"})
        self.assertNotIn("dummy-secret", json.dumps(session.calls))

    @patch("api_checks.common._post_json")
    def test_invalid_response_rejected(self, post):
        for response in ({"error": "bad key"}, [], {"INFO": {}}, {"INFO": ["bad"]},
                         {"INFO": [{"error": "bad"}]}, {"INFO": [{"BUILDING_NM": "전농관"}]}):
            with self.subTest(response=response):
                post.return_value = response
                with self.assertRaises(UosApiError):
                    buildings.fetch(ApiSession("dummy"))

    @patch("api_checks.common._post_json", return_value={"INFO": []})
    def test_empty_array_is_valid_response_not_test_pass(self, _post):
        result = buildings.check(ApiSession("dummy"), argparse.Namespace(sample=3, building="전농관", room="105"))
        self.assertFalse(result["ok"])

    def test_join_and_internal_building_code(self):
        result = search.combine(self.subjects, self.times, self.rooms, "창의공학기초설계")
        self.assertTrue(result["ok"])
        self.assertEqual(result["section_count"], 1)
        row = result["results"][0]
        self.assertEqual((row["building_number"], row["building_code"], row["room"]), ("1", "0001", "105"))
        self.assertTrue(row["room_metadata_found"])

    def test_join_requires_course_and_section_and_title(self):
        unrelated = [{**self.times[0], "SUBJECT_NO": "99999"},
                     {**self.times[0], "DVCL_NO": "02"},
                     {**self.times[0], "SUBJECT_NM": "다른과목"}]
        self.assertFalse(search.combine(self.subjects, unrelated, self.rooms, "창의공학기초설계")["ok"])

    def test_exact_name_preferred_to_partial(self):
        other = {"SUBJECT_NO": "40000", "DVCL_NO": "01", "SUBJECT_NM": "창의공학기초설계실습"}
        result = search.combine(self.subjects + [other], self.times + [{**other, "CLASS_NM": "월[1]/1-105"}],
                                self.rooms, "창의공학기초설계")
        self.assertEqual(result["resolved_names"], ["창의공학기초설계"])
        self.assertEqual(result["location_count"], 1)

    def test_partial_name_from_api_supported(self):
        self.assertTrue(search.combine(self.subjects, self.times, self.rooms, "창의공학")["ok"])

    def test_multiple_locations_are_not_multiple_sections(self):
        times = [{**self.times[0], "CLASS_NM": "월[1]/1-105,수[2]/25-401"}]
        result = search.combine(self.subjects, times, self.rooms, "창의공학기초설계")
        self.assertEqual((result["location_count"], result["section_count"]), (2, 1))
        media_row = next(row for row in result["results"] if row["building_number"] == "25")
        self.assertFalse(media_row["room_metadata_found"])

    def test_missing_or_online_location_reported(self):
        for value in (None, "온라인"):
            result = search.combine(self.subjects, [{**self.times[0], "CLASS_NM": value}], [], "창의공학기초설계")
            self.assertFalse(result["ok"])
            self.assertEqual(len(result["missing_locations"]), 1)

    def test_unknown_building_retains_number_without_false_metadata(self):
        result = search.combine(self.subjects, [{**self.times[0], "CLASS_NM": "월[1]/999-105"}], self.rooms, "창의공학기초설계")
        self.assertEqual(result["results"][0]["building_name"], "미확인 건물")
        self.assertFalse(result["results"][0]["room_metadata_found"])

    def test_recursive_redaction(self):
        result = redact({"apiKey": "secret", "items": ["echo secret", {"secret": "secret"}]}, "secret")
        self.assertNotIn("secret", json.dumps(result))

    @patch("api_checks.common.load_api_key", return_value="dummy-secret")
    def test_cli_json_output_redacts_echoed_key(self, _load):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "result.json"
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                code = run_cli(parser_for("test"), lambda session, args: {"ok": True, "echo": session.api_key},
                               ["--output", str(output)])
            self.assertEqual(code, 0)
            self.assertNotIn("dummy-secret", stream.getvalue() + output.read_text(encoding="utf-8"))
            self.assertTrue(json.loads(output.read_text(encoding="utf-8"))["ok"])

    @patch("api_checks.common.load_api_key", return_value="dummy-secret")
    def test_error_output_no_traceback_or_secret(self, _load):
        stream = io.StringIO()
        def fail(session, args):
            raise UosApiError("echo dummy-secret")
        with contextlib.redirect_stderr(stream):
            self.assertEqual(run_cli(parser_for("test"), fail, []), 1)
        self.assertNotIn("dummy-secret", stream.getvalue())
        self.assertFalse(json.loads(stream.getvalue())["ok"])

    @patch("api_checks.common.load_api_key", return_value="dummy-secret")
    def test_cannot_overwrite_env(self, _load):
        with contextlib.redirect_stderr(io.StringIO()):
            code = run_cli(parser_for("test"), lambda session, args: self.fail("must not call"),
                           ["--env-file", "same.env", "--output", "same.env"])
        self.assertEqual(code, 1)

    @patch("api_checks.search.buildings.fetch")
    @patch("api_checks.search.timetable.fetch")
    @patch("api_checks.search.subject.fetch")
    def test_integration_calls_each_api_once_and_checks_expected_sections(self, sub, times, rooms):
        sub.return_value, times.return_value, rooms.return_value = self.subjects, self.times, self.rooms
        args = argparse.Namespace(year="2026", term="20", subject="창의공학기초설계", sample=3, expect_sections=8)
        result = search.check(ApiSession("dummy"), args)
        self.assertFalse(result["ok"])
        self.assertFalse(result["section_count_matches"])
        sub.assert_called_once()
        times.assert_called_once()
        rooms.assert_called_once()


if __name__ == "__main__":
    unittest.main()
