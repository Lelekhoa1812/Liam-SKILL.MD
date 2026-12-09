"""Tests for skills/incident-response/scripts/timeline.py.

Positive and negative fixtures are built in temporary directories. The CLI is run
as a subprocess so exit codes and file writes are checked as an agent would see them.

Run from the repository root:
    python3 -m unittest discover -s evals/incident-response -t evals/incident-response
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "incident-response" / "scripts" / "timeline.py"

_spec = importlib.util.spec_from_file_location("timeline", SCRIPT)
timeline = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = timeline
assert _spec.loader is not None
_spec.loader.exec_module(timeline)

GOOD_EVENTS = [
    {"ts": "2026-12-09T01:00:00+00:00", "kind": "impact_start", "text": "Checkout errors begin"},
    {"ts": "2026-12-09T01:10:00+00:00", "kind": "detected", "text": "Error-rate alert", "who": "on-call"},
    {"ts": "2026-12-09T01:15:00+00:00", "kind": "declared", "text": "Declared, IC named", "who": "IC"},
    {"ts": "2026-12-09T01:20:00+00:00", "kind": "comms", "text": "Internal update 1"},
    {"ts": "2026-12-09T01:45:00+00:00", "kind": "comms", "text": "Internal update 2"},
    {"ts": "2026-12-09T02:00:00+00:00", "kind": "mitigated", "text": "Flag turned off"},
    {"ts": "2026-12-09T02:30:00+00:00", "kind": "resolved", "text": "Error rate back to normal"},
]


def write_log(directory: Path, events, name: str = "log.jsonl") -> Path:
    path = directory / name
    lines = []
    for event in events:
        lines.append(event if isinstance(event, str) else json.dumps(event))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def run_cli(*args: str):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class TimelineFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="incident-timeline-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def log(self, events, name: str = "log.jsonl") -> Path:
        return write_log(self.dir, events, name)

    def with_event(self, index: int, **changes) -> list:
        events = [dict(event) for event in GOOD_EVENTS]
        events[index].update(changes)
        return events

    def without(self, kind: str) -> list:
        return [dict(event) for event in GOOD_EVENTS if event["kind"] != kind]


class PositiveTests(TimelineFixture):
    def test_closed_log_is_valid_and_exits_zero(self) -> None:
        result = run_cli(str(self.log(GOOD_EVENTS)), "--phase", "closed")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("# Incident timeline (UTC)", result.stdout)

    def test_durations_are_measured_from_the_documented_anchors(self) -> None:
        payload = json.loads(run_cli(str(self.log(GOOD_EVENTS)), "--phase", "closed", "--json").stdout)
        self.assertEqual(payload["durations"]["time_to_detect_s"], 600)
        self.assertEqual(payload["durations"]["time_to_declare_s"], 300)
        self.assertEqual(payload["durations"]["time_to_mitigate_s"], 3600)
        self.assertEqual(payload["durations"]["time_to_resolve_s"], 5400)

    def test_timestamps_with_offsets_are_shown_in_utc(self) -> None:
        events = self.with_event(4, ts="2026-12-09T11:45:00+10:00")  # 01:45Z
        payload = json.loads(run_cli(str(self.log(events)), "--json").stdout)
        times = [e["ts"] for e in payload["events"]]
        self.assertTrue(all(t.endswith("Z") for t in times))
        self.assertIn("2026-12-09T01:45:00Z", times)

    def test_z_suffix_is_accepted(self) -> None:
        events = self.with_event(0, ts="2026-12-09T01:00:00Z")
        self.assertEqual(run_cli(str(self.log(events))).returncode, 0)

    def test_unsorted_log_is_valid_with_a_warning(self) -> None:
        events = list(reversed(GOOD_EVENTS))
        result = run_cli(str(self.log(events)), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(any("out of order" in w for w in payload["warnings"]))
        self.assertEqual(payload["events"][0]["kind"], "impact_start")

    def test_comms_gap_longer_than_cadence_is_reported(self) -> None:
        payload = json.loads(run_cli(str(self.log(GOOD_EVENTS)), "--json").stdout)
        gaps = payload["comms_gaps"]
        # Last comms at 01:45, resolved at 02:30: 45 minutes, over the default 30.
        self.assertEqual(len(gaps), 1)
        self.assertEqual(gaps[0]["from"], "2026-12-09T01:45:00Z")
        self.assertEqual(gaps[0]["minutes"], 45.0)

    def test_larger_cadence_hides_the_gap(self) -> None:
        payload = json.loads(run_cli(str(self.log(GOOD_EVENTS)), "--json", "--cadence", "60").stdout)
        self.assertEqual(payload["comms_gaps"], [])

    def test_open_incident_without_resolved_is_valid(self) -> None:
        events = GOOD_EVENTS[:5]
        result = run_cli(str(self.log(events)), "--phase", "open")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not recorded", result.stdout)

    def test_postmortem_skeleton_is_prefilled_and_leaves_placeholders(self) -> None:
        result = run_cli(str(self.log(GOOD_EVENTS)), "--phase", "closed", "--postmortem")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("## Contributing factors", result.stdout)
        self.assertIn("## Action items", result.stdout)
        self.assertIn("Time to mitigate (impact start to mitigated)", result.stdout)
        self.assertIn("2026-12-09T02:30:00Z", result.stdout)
        self.assertIn("<owner>", result.stdout)

    def test_out_file_is_written_only_for_valid_logs(self) -> None:
        target = self.dir / "timeline.md"
        result = run_cli(str(self.log(GOOD_EVENTS)), "--phase", "closed", "--out", str(target))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(target.exists())
        self.assertIn("# Incident timeline (UTC)", target.read_text(encoding="utf-8"))


class NegativeTests(TimelineFixture):
    def assertInvalid(self, events, *args: str, phrase: str = "") -> None:
        result = run_cli(str(self.log(events)), *args)
        self.assertEqual(result.returncode, 1, f"stdout={result.stdout!r} stderr={result.stderr!r}")
        if phrase:
            self.assertIn(phrase, result.stderr)

    def test_no_declared_event_fails(self) -> None:
        self.assertInvalid(self.without("declared"), phrase="exactly one 'declared'")

    def test_two_declared_events_fail(self) -> None:
        events = GOOD_EVENTS + [{"ts": "2026-12-09T01:30:00+00:00", "kind": "declared", "text": "Again"}]
        self.assertInvalid(events, phrase="found 2")

    def test_detected_after_declared_fails(self) -> None:
        events = self.with_event(1, ts="2026-12-09T01:30:00+00:00")
        self.assertInvalid(events, phrase="'detected' is later than 'declared'")

    def test_mitigated_after_resolved_fails(self) -> None:
        events = self.with_event(5, ts="2026-12-09T03:00:00+00:00")
        self.assertInvalid(events, phrase="'mitigated' is later than 'resolved'")

    def test_detected_before_impact_fails(self) -> None:
        events = self.with_event(1, ts="2026-12-09T00:30:00+00:00")
        self.assertInvalid(events, phrase="earlier than 'impact_start'")

    def test_unknown_kind_fails(self) -> None:
        events = self.with_event(3, kind="update")
        self.assertInvalid(events, phrase="kind must be one of")

    def test_timestamp_without_offset_fails(self) -> None:
        events = self.with_event(0, ts="2026-12-09T01:00:00")
        self.assertInvalid(events, phrase="must include a UTC offset")

    def test_malformed_timestamp_fails(self) -> None:
        events = self.with_event(0, ts="yesterday at one")
        self.assertInvalid(events, phrase="line 1")

    def test_invalid_json_line_fails(self) -> None:
        path = self.dir / "bad.jsonl"
        path.write_text(json.dumps(GOOD_EVENTS[0]) + "\n{not json\n", encoding="utf-8")
        result = run_cli(str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("line 2: not valid JSON", result.stderr)

    def test_empty_text_fails(self) -> None:
        self.assertInvalid(self.with_event(2, text="   "), phrase="text must be a non-empty string")

    def test_closed_phase_requires_mitigated_and_resolved(self) -> None:
        events = [e for e in GOOD_EVENTS if e["kind"] not in ("mitigated", "resolved")]
        self.assertInvalid(events, "--phase", "closed", phrase="requires a 'mitigated' event")

    def test_empty_log_fails(self) -> None:
        self.assertInvalid([], phrase="no events")

    def test_invalid_log_writes_no_out_file(self) -> None:
        target = self.dir / "should-not-exist.md"
        result = run_cli(str(self.log(self.without("declared"))), "--out", str(target))
        self.assertEqual(result.returncode, 1)
        self.assertFalse(target.exists())


class UsageTests(TimelineFixture):
    def test_help_exits_zero(self) -> None:
        self.assertEqual(run_cli("--help").returncode, 0)

    def test_missing_file_is_usage_error(self) -> None:
        self.assertEqual(run_cli(str(self.dir / "absent.jsonl")).returncode, 2)

    def test_zero_cadence_is_usage_error(self) -> None:
        self.assertEqual(run_cli(str(self.log(GOOD_EVENTS)), "--cadence", "0").returncode, 2)

    def test_unknown_phase_is_usage_error(self) -> None:
        self.assertEqual(run_cli(str(self.log(GOOD_EVENTS)), "--phase", "later").returncode, 2)

    def test_out_pointing_at_a_directory_is_usage_error(self) -> None:
        self.assertEqual(run_cli(str(self.log(GOOD_EVENTS)), "--out", str(self.dir)).returncode, 2)


class FunctionTests(unittest.TestCase):
    def test_parse_ts_converts_to_utc(self) -> None:
        self.assertEqual(timeline.iso(timeline.parse_ts("2026-12-09T11:00:00+10:00")), "2026-12-09T01:00:00Z")

    def test_fmt_duration(self) -> None:
        self.assertEqual(timeline.fmt_duration(3725), "1:02:05")
        self.assertEqual(timeline.fmt_duration(None), "not recorded")


if __name__ == "__main__":
    unittest.main()
