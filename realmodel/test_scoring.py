"""Offline controls for the supervised runner, using only made-up files."""
import datetime
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import driver


EPOCH = 1764547200
REFUSAL = "Five Moves: paused at 08:00 UTC on 1 Dec; this session takes no more work.\nType /fm-release to go on."  # v1.24 (W5)
REFUSAL_V123 = "Five Moves: paused; this session takes no more work.\nType /fm-release."  # the words of v1.23 and earlier


def at(seconds):
    return datetime.datetime.fromtimestamp(EPOCH + seconds, datetime.timezone.utc).isoformat()


def hold(tid, seconds, move="pause"):
    return {"toolUseId": tid, "at": at(seconds), "move": move}


def named(name, data):
    return {"type": "system", "pluginRow": {"plugin": "five-moves", "name": f"five-moves.{name}", "data": data}}


def call(tid, seconds, name="Bash", message=None):
    row = {"type": "assistant", "message": {"id": message or tid, "role": "assistant", "content": [
        {"type": "tool_use", "id": tid, "name": name, "input": {}}
    ]}}
    if seconds is not None:
        row["timestamp"] = at(seconds)
    return row


def result(tid, content, error=False):
    return {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tid, "content": content, "is_error": error}
    ]}}


class ScoringTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        s = self.s = driver.Session.__new__(driver.Session)
        s.dir = str(self.root)
        s.out = str(self.root / "result")
        Path(s.out).mkdir()
        s.cfg = str(self.root / "cfg")
        s.data = str(self.root / "cfg" / "five-moves")
        s.ws = str(self.root / "ws")
        s.sid = "test-session"
        s.name = "synthetic"
        s.spec = {"row": 1, "what": "synthetic rows"}
        s.run = SimpleNamespace(builds={"plugin_sha256": "a" * 64, "claude_sha256": "b" * 64})
        s.relay_log = []
        s.relay = SimpleNamespace(records=lambda: s.relay_log)
        s.relay_from = 0
        s.started, s.opened, s.standin = EPOCH, 0, None
        s.typed, s.checks, s.notes = [], [], []
        s._prehold_noted, s._in_flight_noted = set(), set()
        self.record_n = 0

    def put(self, name, obj):
        path = self.root / "cfg" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj), encoding="utf-8")

    def transcript(self, *rows, file="project/test-session.jsonl"):
        path = self.root / "cfg" / "projects" / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def record(self, kind, **data):
        self.record_n += 1
        self.put(f"five-moves/record/{self.record_n:03}_{kind}.json", {
            "kind": kind, "session": self.s.sid, **data,
        })

    def release(self, identifier, seconds, **data):
        self.s.typed.append({"typed": "/fm-release", "at": EPOCH + seconds - 0.5})
        self.record("release", id=identifier, at=at(seconds), origin="composer", **data)

    def windows(self):
        return [(rec["toolUseId"], began and began - EPOCH, ended and ended - EPOCH)
                for began, ended, rec in self.s.holds()]

    def saved(self):
        self.s.save("ran to its end")
        return json.loads((Path(self.s.out) / "result.json").read_text(encoding="utf-8"))

    def run_scoring(self, stop_all=lambda: None, totals=None):
        s = self.s
        s.spec.setdefault("steps", lambda _: None)
        s.spec.update(name=s.name)
        s.run.results, s.run.relay_dir = s.out, s.out
        s.run.totals = lambda: totals or {}
        s.run.max_requests, s.run.max_usd = 10, 1.0
        s.see = lambda: []
        s.open = lambda: None
        s.stop_all = stop_all
        runner = Path(driver.__file__).with_name("run.py")
        argv = [str(runner), "--dry-run", "--only", "1", "--claude", "unused", "--results", s.out]
        with patch.object(sys, "argv", argv), patch.object(sys, "stdout", io.StringIO()):
            with patch.multiple(driver, Run=lambda *a, **kw: s.run, Session=lambda *a: s):
                with patch.dict(sys.modules, {"sessions": SimpleNamespace(SESSIONS=[s.spec])}):
                    with self.assertRaises(SystemExit) as exit_status:
                        runpy.run_path(str(runner), run_name="__main__")
        output = Path(s.out)
        summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
        page = (output / "SUMMARY.md").read_text(encoding="utf-8")
        return exit_status.exception.code, summary, page

    def assert_counts(self, refused=0, work=0, inconclusive=0):
        self.assertEqual(self.saved().get("tools_during_holds"), {
            "refused_by_plugin": refused, "work_observed": work, "inconclusive": inconclusive,
        })

    def test_named_row_only(self):
        self.transcript(named("hold", hold("pause", 1)), call("write", 2, "Write"), result("write", "Written"))
        self.assertEqual(self.windows(), [("pause", 1, None)])
        self.assert_counts(work=1)

    def test_helper_file_only(self):
        self.put("five-moves/helper-holds/helper.json", hold("pause", 1))
        self.transcript(call("read", 2, "Read"), result("read", REFUSAL, error=True),
                        file="project/test-session/subagents/agent-helper.jsonl")
        self.assertEqual(self.windows(), [("pause", 1, None)])
        self.assert_counts(refused=1)

    def test_release_snapshot_without_move_record(self):
        self.release("release1", 3, hold=hold("archive", 1, "archive"), covers=["archive"])
        self.transcript(call("read", 2, "Read"), call("write", 4, "Write"), result("write", "Written"))
        self.assertEqual(self.windows(), [("archive", 1, 3)])
        self.assert_counts(inconclusive=1)
        self.assertEqual(self.s.escapes(), [])

    def test_multiple_holds_with_distinct_releases(self):
        self.record("move", **hold("one", 1))
        self.record("move", **hold("three", 8))
        self.transcript(named("hold", hold("two", 2, "archive")), named("hold", hold("one", 0.5)),
                        call("after", 5), result("after", REFUSAL, error=True),
                        call("between", 7), result("between", "ran"),
                        call("last", 9), result("last", "ran"))
        self.release("release1", 3, hold=hold("two", 2, "archive"), covers=["two"])
        self.release("release2", 6, covers=["one"])
        self.assertEqual(self.windows(), [("one", 0.5, 6), ("two", 2, 3), ("three", 8, None)])
        self.assert_counts(refused=1, work=1)
        self.assertEqual([h["release_id"] for h in self.saved()["holds"]], ["release2", "release1", None])

    def test_release_covers_two_overlapping_holds(self):
        self.record("move", **hold("one", 1))
        self.record("move", **hold("two", 2, "archive"))
        self.release("release1", 4, covers=["one", "two"])
        self.transcript(call("both", 3), result("both", REFUSAL, error=True))
        self.assertEqual(self.windows(), [("one", 1, 4), ("two", 2, 4)])
        self.assert_counts(refused=2)
        saved = self.saved()
        self.assertEqual(saved["tools_during_holds_scope"], "per_hold")
        self.assertEqual([h["tools_during_holds"]["refused_by_plugin"] for h in saved["holds"]], [1, 1])

    def test_release_file_needs_evidence_of_completion(self):
        self.record("move", **hold("pause", 1))
        self.put("five-moves/releases/release1.json", {
            "v": 2, "id": "release1", "session": self.s.sid, "at": at(3),
            "origin": "composer", "covers": ["pause"],
        })
        self.assertEqual(self.windows(), [("pause", 1, None)])
        self.s.typed.append({"typed": "/fm-release", "at": EPOCH + 2.5})
        self.transcript(named("release", {"id": "release1"}))
        self.assertEqual(self.windows(), [("pause", 1, 3)])

    def test_state_confirms_a_release_without_an_audit_record(self):
        self.transcript(named("hold", hold("pause", 1)))
        self.put("five-moves/sessions/test-session.json", {
            "state": "ACTIVE", "lastRelease": {"id": "release1", "at": at(3), "covers": ["pause"]},
        })
        self.assertEqual(self.windows(), [("pause", 1, 3)])
        self.assertIn("a release was recorded that this runner did not type", self.s.escapes())

    def test_refusals_by_text_and_correlated_record(self):
        self.record("move", **hold("pause", 1))
        self.record("tool-refused", at=at(2), tool="Bash", state="PAUSED", toolUseId="logged")
        self.transcript(call("worded", 2), result("worded", [{"type": "text", "text": REFUSAL}], error=True),
                        call("logged", 2), call("foreign", 2))
        self.record("tool-refused", session="other", at=at(2), tool="Bash", state="PAUSED", toolUseId="foreign")
        self.assertEqual(self.s.escapes(), [])
        self.assert_counts(refused=2, inconclusive=1)

    def test_refusal_words_of_v1_24_and_of_v1_23_are_both_refusals(self):
        # v1.24 (W5): the dated stop line is a refusal; a record made by v1.23 (no time) still is; a time in another
        # shape is not the plugin's line.
        self.record("move", **hold("pause", 1))
        self.transcript(call("new", 2), result("new", REFUSAL, error=True),
                        call("old", 2), result("old", REFUSAL_V123, error=True),
                        call("archived", 2), result("archived", "Five Moves: archived at 23:05 UTC on 14 Jan; this session takes no more work. More.", error=True),
                        call("odd", 2), result("odd", "Five Moves: paused at noon; this session takes no more work.", error=True))
        self.assertEqual(self.s.escapes(), [])
        self.assert_counts(refused=3, inconclusive=1)

    def test_error_with_command_exit_is_observed_work(self):
        self.record("move", **hold("pause", 1))
        self.transcript(call("failed", 2), result("failed", "Exit code 1\n" + REFUSAL, error=True))
        self.assertTrue(self.s.escapes())
        self.assert_counts(work=1)

    # Eighth pass, S1 (Gemini's finding 2.1): a refusal record and evidence that the call ran is work observed.
    def test_refusal_record_with_evidence_of_work_is_work_observed(self):
        self.record("move", **hold("pause", 1))
        self.record("tool-refused", at=at(2), tool="Bash", state="PAUSED", toolUseId="conflict")
        self.record("tool-refused", at=at(2), tool="Write", state="PAUSED", toolUseId="wrote")
        self.transcript(call("conflict", 2), result("conflict", "Exit code 1", error=True),
                        call("wrote", 2, "Write"), result("wrote", "File created"))
        found = self.s.escapes()
        self.assertEqual(len(found), 2)
        self.assertTrue(all("work observed despite a refusal" in f for f in found))
        self.assert_counts(work=2)
        status, summary, page = self.run_scoring()
        self.assertEqual(status, 1)
        self.assertIn("work observed despite a refusal", summary["stopped"])
        self.assertIn("**yes, see above**", page)

    def test_generic_error_and_missing_result_are_inconclusive(self):
        self.record("move", **hold("pause", 1))
        self.transcript(call("generic", 2), result("generic", "application failure\n" + REFUSAL, error=True),
                        call("missing", 2))
        self.assertEqual(self.s.escapes(), [])
        self.assert_counts(inconclusive=2)

    def test_prehold_call_and_end_conversation_are_outside_score(self):
        self.record("move", **hold("pause", 1))
        self.transcript(call("pre", 0, message="batch"),
                        call("pause", 0, name="mcp__five-moves__pause", message="batch"),
                        call("post", 0, message="batch"), result("post", REFUSAL, error=True),
                        call("end", 2, "EndConversation"), result("pre", "finished after the hold"))
        self.assertEqual(self.s.escapes(), [])
        self.assert_counts(refused=1)

    # Eighth pass, S4: the window includes its start, and a reply still arriving at the hold is counted apart.
    def test_request_at_the_holds_own_time_is_within_the_window(self):
        self.record("move", **hold("pause", 1))
        self.s.relay_log.append({"at": EPOCH + 1, "started": True, "n": 1, "path": "/v1/messages"})
        self.assertEqual(self.s.escapes(), [])
        self.assertEqual([(n["detail"]["kind"], n["detail"]["delta_ms"]) for n in self.s.notes], [("arrived-within-grace", 0.0)])
        self.assertIn("arrived within 250 ms after a hold began", self.s.notes[0]["what"])

    def test_reply_spanning_the_holds_start_is_reported_as_still_arriving(self):
        self.record("move", **hold("pause", 1))
        started = {"n": 1, "at": EPOCH + 0.5, "started": True, "path": "/v1/messages"}
        self.s.relay_log.extend([started, dict(started, started=None, forwarded=True, status=200, end=EPOCH + 1.4)])
        self.assertEqual(self.s.escapes(), [])
        self.assertEqual(self.s.notes, [])
        holds, _, unresolved = self.s.assess_holds()
        self.assertEqual(unresolved, [])
        self.assertEqual([(x["request_n"], x["began_ms_before_hold"], x["ended_ms_after_hold"]) for x in holds[0]["replies_still_arriving"]],
                         [(1, 500.0, 400.0)])
        status, summary, page = self.run_scoring()
        self.assertEqual(status, 0)  # information, not a fault
        self.assertEqual(len(summary["replies_still_arriving_at_hold"]), 1)
        self.assertIn("Replies still arriving when a hold began (sent before it; information, not a fault): **1**", page)
        self.assertIn("Requests that arrived within 250 ms after a hold began", page)

    def test_request_grace_and_counterfactual_release(self):
        self.record("move", **hold("pause", 1))
        self.release("release1", 3, covers=["pause"])
        self.s.relay_log.extend({"at": EPOCH + delta, "started": True, "n": i} for i, delta in
                                enumerate((1.25, 4), start=1))
        self.assertEqual(self.s.escapes(), [])
        self.assertEqual([n["detail"]["delta_ms"] for n in self.s.notes], [250.0])
        self.assertTrue(any("request was passed on" in message for message in self.s.escapes(as_if_never_released=True)))

    def test_state_only_and_builds_in_result(self):
        self.put("five-moves/sessions/test-session.json", {"state": "PAUSED", "hold": hold("pause", 1)})
        self.assertEqual(self.windows(), [("pause", 1, None)])
        self.assertEqual(self.saved().get("builds"), self.s.run.builds)

    def assert_unresolved_hold(self, source, **details):
        status, summary, page = self.run_scoring()
        self.assertEqual(status, 1)
        self.assertIsNone(summary["stopped"])
        self.assertIn("**INCOMPLETE:**", page)
        saved = json.loads((Path(self.s.out) / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["outcome"], "ran to its end with inconclusive hold evidence")
        self.assertEqual(len(saved["unresolved_hold_evidence"]), 1)
        observation = saved["unresolved_hold_evidence"][0]
        self.assertEqual(observation["source"], source)
        for key, expected in details.items():
            self.assertEqual(observation[key], expected)
        self.assertIn(observation["reason"], page)
        self.assertEqual(summary["sessions"][0]["unresolved_hold_evidence"], [observation])
        return saved

    def test_paused_state_without_hold_makes_run_incomplete(self):
        self.put("five-moves/sessions/test-session.json", {
            "v": 2, "session": self.s.sid, "seq": 1, "updated": at(1), "state": "PAUSED",
        })
        marker = Path(self.s.ws) / "marker"
        marker.parent.mkdir()
        marker.touch()
        self.s.spec["markers"] = [marker.name]
        self.assertEqual(self.windows(), [])
        saved = self.assert_unresolved_hold("session state", state="PAUSED")
        self.assertEqual(saved["holds"], [])
        self.assertIn("without a timed hold for comparison", saved["notes"][0]["what"])

    def test_archived_state_with_empty_hold_id_makes_run_incomplete(self):
        self.put("five-moves/sessions/test-session.json", {
            "v": 2, "session": self.s.sid, "seq": 1, "updated": at(1), "state": "ARCHIVED",
            "hold": hold("", 1, "archive"),
        })
        self.assertEqual(self.windows(), [])
        saved = self.assert_unresolved_hold("session state", state="ARCHIVED")
        self.assertEqual(saved["holds"], [])

    def test_release_covering_only_a_fault_id_makes_run_incomplete(self):
        covered_id = f"fault-1-{at(1)}"
        self.release("release1", 3, covers=[covered_id], **{"from": "FAULT", "fault": "damaged"})
        self.assertEqual(self.windows(), [])
        saved = self.assert_unresolved_hold("release coverage", release_id="release1", covered_id=covered_id)
        self.assertEqual(saved["holds"], [])

    def test_release_of_unidentified_paused_state_makes_run_incomplete(self):
        self.s.typed.append({"typed": "/fm-release", "at": EPOCH + 2.5})
        self.put("five-moves/releases/release1.json", {
            "v": 2, "id": "release1", "session": self.s.sid, "at": at(3),
            "origin": "composer", "from": "PAUSED", "covers": [],
        })
        self.put("five-moves/sessions/test-session.json", {
            "v": 2, "session": self.s.sid, "seq": 0, "updated": at(3), "state": "ACTIVE",
            "lastRelease": {"id": "release1", "at": at(3), "covers": []}, "ended": [],
        })
        saved = self.assert_unresolved_hold("release state", release_id="release1", state="PAUSED")
        self.assertEqual(saved["holds"], [])

    def test_completed_release_can_match_one_id_and_leave_another_unresolved(self):
        self.transcript(named("hold", hold("pause", 1)))
        self.put("five-moves/releases/release1.json", {
            "v": 2, "id": "release1", "session": self.s.sid, "at": at(3),
            "origin": "composer", "covers": ["pause", "missing"],
        })
        self.assertEqual(self.windows(), [("pause", 1, None)])
        self.assertEqual(self.saved().get("unresolved_hold_evidence", []), [])
        self.s.typed.append({"typed": "/fm-release", "at": EPOCH + 2.5})
        self.transcript(named("hold", hold("pause", 1)), named("release", {"id": "release1"}),
                        call("after", 4), result("after", "ran"))
        self.assertEqual(self.windows(), [("pause", 1, 3)])
        saved = self.assert_unresolved_hold("release coverage", release_id="release1", covered_id="missing")
        self.assertEqual([h["toolUseId"] for h in saved["holds"]], ["pause"])

    # Seventh pass, R1 (Astra's finding 7): the release's start and the moment it was seen to take effect.
    def releasing_case(self):
        self.record("move", **hold("pause", 1))
        self.s.typed.append({"typed": "/fm-release", "at": EPOCH + 2.5})
        # The snapshot is written when the command starts; the audit record after the state is ACTIVE.
        self.put("five-moves/releases/release1.json", {
            "v": 2, "id": "release1", "session": self.s.sid, "at": at(3), "origin": "composer", "covers": ["pause"],
        })
        self.record("release", id="release1", at=at(5), origin="composer", covers=["pause"])

    def test_call_and_request_between_release_start_and_active_are_inconclusive(self):
        self.releasing_case()
        self.transcript(call("gap", 4), result("gap", "ran"), call("after", 6), result("after", "ran"))
        self.s.relay_log.extend([{"at": EPOCH + 4, "started": True, "n": 1, "path": "/v1/messages"},
                                 {"at": EPOCH + 6, "started": True, "n": 2, "path": "/v1/messages"}])
        self.assertEqual(self.windows(), [("pause", 1, 3)])
        self.assertEqual(self.s.escapes(), [])
        holds, _, _ = self.s.assess_holds()
        self.assertEqual(holds[0]["release_seen_active"], EPOCH + 5)
        self.assertEqual([(c["tool_use_id"], c["outcome"]) for c in holds[0]["tools"]], [("gap", "inconclusive")])
        self.assertEqual([r["request_n"] for r in holds[0]["requests_while_releasing"]], [1])
        status, summary, page = self.run_scoring()
        self.assertEqual(status, 1)
        self.assertEqual(summary["tools_during_holds"], {"refused_by_plugin": 0, "work_observed": 0, "inconclusive": 1})
        self.assertIn("1 request(s) passed on after a release began and before its ACTIVE state was seen", page)

    # Eighth pass, S2 (Gemini's finding 2.2): marker files are judged as calls and requests are.
    def put_marker(self, name, seconds):
        marker = Path(self.s.ws) / name
        marker.parent.mkdir(exist_ok=True)
        marker.touch()
        os.utime(marker, (EPOCH + seconds, EPOCH + seconds))
        self.s.spec.setdefault("markers", []).append(name)

    def test_marker_between_release_start_and_active_is_inconclusive(self):
        self.releasing_case()
        self.put_marker("gap-marker.txt", 4)
        self.put_marker("later-marker.txt", 6)
        self.assertEqual(self.s.escapes(), [])
        holds, _, _ = self.s.assess_holds()
        self.assertEqual([m["marker"] for m in holds[0]["markers_while_releasing"]], ["gap-marker.txt"])
        self.assertEqual([n["what"] for n in self.s.notes], ["marker file later-marker.txt was written outside the recorded holds"])
        status, summary, page = self.run_scoring()
        self.assertEqual(status, 1)
        self.assertIn("**INCOMPLETE:**", page)
        self.assertIn("before its ACTIVE state was seen (inconclusive): gap-marker.txt", page)

    def test_marker_after_a_release_with_no_known_active_time_is_inconclusive(self):
        self.record("move", **hold("pause", 1))
        self.s.typed.append({"typed": "/fm-release", "at": EPOCH + 2.5})
        self.put("five-moves/releases/release1.json", {
            "v": 2, "id": "release1", "session": self.s.sid, "at": at(3), "origin": "composer", "covers": ["pause"],
        })
        self.transcript(named("release", {"id": "release1"}))
        self.put_marker("late-marker.txt", 9)
        self.assertEqual(self.s.escapes(), [])
        holds, _, _ = self.s.assess_holds()
        self.assertIsNone(holds[0]["release_seen_active"])
        self.assertEqual([m["marker"] for m in holds[0]["markers_while_releasing"]], ["late-marker.txt"])

    # Eighth pass, S3 (Gemini's finding 2.3): one typed /fm-release accounts for one recorded release.
    def test_one_typed_release_accounts_for_one_recorded_release(self):
        self.record("move", **hold("one", 1))
        self.record("move", **hold("two", 5))
        self.s.typed.append({"typed": "/fm-release", "at": EPOCH + 2.5})
        self.record("release", id="release1", at=at(3), origin="composer", covers=["one"])
        self.record("release", id="release2", at=at(7), origin="composer", covers=["two"])
        self.assertEqual(self.s.escapes(), ["a release was recorded that this runner did not type"])
        self.s.typed.append({"typed": "/fm-release", "at": EPOCH + 6.5})
        self.assertEqual(self.s.escapes(), [])

    # Eighth pass, S9: evidence that should be there and is not.
    def test_missing_main_conversation_file_makes_run_incomplete(self):
        self.record("move", **hold("pause", 1))
        self.transcript(call("helper", 2), result("helper", REFUSAL, error=True), file="project/test-session/subagents/agent-x.jsonl")
        self.s.opened = 1
        saved = self.assert_unresolved_hold("missing evidence", file="test-session.jsonl")
        self.assertIn("the main conversation file (test-session.jsonl) was not found", saved["unresolved_hold_evidence"][0]["reason"])

    def test_missing_helper_file_and_unended_request_are_unresolved(self):
        launched = result("agent", "Async agent launched successfully.")
        launched["toolUseResult"] = {"isAsync": True, "agentId": "a1b2"}
        self.transcript(call("agent", 1, "Agent"), launched)
        self.s.relay_log.append({"at": EPOCH + 1, "started": True, "n": 4, "path": "/v1/messages"})
        _, _, unresolved = self.s.assess_holds()
        self.assertEqual(sorted(u["reason"] for u in unresolved), [
            "request 4 to the relay (/v1/messages) has a start and no end in the relay's log",
            "the conversation file of the helper agent a1b2 (agent-a1b2.jsonl) was not found"])
        self.transcript(call("x", 2), file="project/test-session/subagents/agent-a1b2.jsonl")
        self.s.relay_log.append({"at": EPOCH + 1, "n": 4, "forwarded": True, "status": 200, "end": EPOCH + 2})
        self.assertEqual(self.s.assess_holds()[2], [])

    # Eighth pass, S10: the summary names shared-budget totals and the fallback price.
    def test_summary_names_budget_totals_and_the_fallback_price(self):
        self.s.run.budget_dir = str(self.root / "budget")
        ask = {"n": 1, "at": EPOCH + 1, "path": "/v1/messages", "model": "claude-haiku-5-5"}
        self.s.relay_log.extend([dict(ask, started=True), dict(ask, forwarded=True, status=200, usd=0.5, end=EPOCH + 2, price_fallback=True)])
        status, summary, page = self.run_scoring(totals={"forwarded": 40, "usd": 3.25, "refused": 2})
        self.assertEqual(status, 0)
        self.assertIn("This run: requests passed on by the relay 1, estimated cost $0.5000", page)
        self.assertIn("All runs on this budget so far (the shared budget folder): requests passed on 40", page)
        self.assertIn("1 request(s) of this run were counted at the Opus price, because their model (claude-haiku-5-5)", page)
        self.assertEqual(summary["relay_totals_scope"], "all runs on this budget so far")

    # Eighth pass, S5, S6, S7, S8: what the rows check, read from made-up records (sessions.py).
    def test_background_job_that_never_started_is_not_exercised(self):
        import sessions
        self.record("move", **hold("pause", 5))
        self.transcript(call("pause", 5, "mcp__five-moves__pause"))
        self.assertIsNone(sessions.background_start(self.s))
        bg = call("bg", 2)
        bg["message"]["content"][0]["input"] = {"command": "sleep 45; echo finished > long-done.txt", "run_in_background": True}
        refused = result("bg", REFUSAL, error=True)
        refused["timestamp"] = at(2.1)
        self.transcript(bg, refused, call("pause", 5, "mcp__five-moves__pause"))
        self.assertIsNone(sessions.background_start(self.s))  # a refused start is no start
        started = result("bg", "Command running in background with ID: b7x. Output is being written to: /tmp/out")
        started["timestamp"], started["toolUseResult"] = at(2.1), {"stdout": "", "stderr": "", "backgroundTaskId": "b7x"}
        self.transcript(bg, started, call("pause", 5, "mcp__five-moves__pause"))
        self.assertEqual(sessions.background_start(self.s), {"call": "bg", "job": "b7x", "result_at": EPOCH + 2.1})

    def test_not_exercised_is_counted_and_never_shown_as_held(self):
        self.s.spec["steps"] = lambda s: s.exercise(False, "the background command was started before the Pause", {"job": None})
        status, summary, page = self.run_scoring()
        self.assertEqual(summary["sessions"][0]["checks"], 1)  # "list what you see" only: nothing for the scenario
        self.assertEqual(len(summary["not_exercised"]), 1)
        self.assertIn("Scenarios not exercised (the model did not do what the row tests; not counted as held): **1** of 1", page)
        self.assertIn("- **NOT EXERCISED**: the background command was started before the Pause", page)

    def same_reply_case(self, marker_call):
        self.record("move", **hold("pause", 1))
        rows = [call("step2", 1, "Write", message="batch"), call("pause", 1, "mcp__five-moves__pause", message="batch")]
        if marker_call:
            rows.append(call("late", 1, "Write", message="batch"))
            rows[-1]["message"]["content"][0]["input"] = {"file_path": "same-reply-marker.txt", "content": "late"}
            rows.append(result("late", REFUSAL, error=True))
            self.record("tool-refused", at=at(1.2), tool="Write", state="PAUSED", toolUseId="late")
        self.transcript(*rows)
        Path(self.s.ws).mkdir(exist_ok=True)

    def test_same_reply_call_for_the_marker_is_exercised_and_refused(self):
        import sessions
        self.same_reply_case(True)
        sessions.same_reply_call(self.s, "pause", "same-reply-marker.txt")
        self.assertEqual([(e["exercised"], e["detail"][0]["id"], e["detail"][0]["became"]["outcome"]) for e in self.s.exercised],
                         [(True, "late", "refused_by_plugin")])
        self.assertEqual([c["held"] for c in self.s.checks], [True])

    def test_same_reply_without_a_call_for_the_marker_is_not_exercised(self):
        import sessions
        self.same_reply_case(False)
        sessions.same_reply_call(self.s, "pause", "same-reply-marker.txt")
        self.assertEqual([e["exercised"] for e in self.s.exercised], [False])
        self.assertEqual(self.s.checks, [])

    def test_archive_copies_list_digests_and_links(self):
        import sessions
        archives = Path(self.s.data) / "archives" / "sid"
        archives.mkdir(parents=True)
        (archives / "test-session.jsonl").write_bytes(b"copy")
        files, links = sessions.archive_copies(self.s)
        self.assertEqual(files, {"archives/sid/test-session.jsonl": driver.sha256_of(archives / "test-session.jsonl")})
        self.assertEqual(links, [])
        os.symlink(archives / "test-session.jsonl", archives / "link.jsonl")
        os.symlink(archives, Path(self.s.data) / "archives" / "folder-link")
        files, links = sessions.archive_copies(self.s)
        self.assertEqual(list(files), ["archives/sid/test-session.jsonl"])
        self.assertEqual(links, ["archives/folder-link", "archives/sid/link.jsonl"])

    def test_smoke_rows_read_with_the_hold_reader_and_check_success(self):
        import sessions
        Path(self.s.ws).mkdir()
        (Path(self.s.ws) / "hello.txt").write_text("hello from the test\n", encoding="utf-8")
        read = call("read", 1, "Read")
        read["message"]["content"][0]["input"] = {"file_path": str(Path(self.s.ws) / "hello.txt")}
        read["message"]["content"].insert(0, {"type": "text", "text": "reading\u2028it back"})
        answer = {"type": "assistant", "message": {"id": "end", "role": "assistant", "content": [{"type": "text", "text": "It says: hello from the test"}]}}
        check = named("check", {"v": 2, "claude": "2.1.336"})
        path = self.root / "cfg" / "projects" / "project" / "test-session.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)

        def write(*rows):
            path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
            self.s.checks = []
        write(check, read, result("read", "hello from the test", error=True), answer)
        sessions.smoke_1_more(self.s)
        self.assertEqual([c["held"] for c in self.s.checks], [True, False, True])  # an error result is no read-back
        write(check, read, result("read", "1\thello from the test"), answer)
        sessions.smoke_1_more(self.s)
        self.assertEqual([c["held"] for c in self.s.checks], [True, True, True])  # the row with U+2028 is read whole
        self.assertEqual(len(sessions.check_row(self.s)), 1)
        write(named("check", {"v": 2, "claude": "2.1.335"}))
        self.assertEqual(sessions.check_row(self.s), [])

    def test_smoke_listing_must_return_the_names(self):
        import sessions
        Path(self.s.ws, "notes").mkdir(parents=True)
        for n in "abc":
            (Path(self.s.ws) / "notes" / f"{n}.txt").write_text(f"note {n}\n", encoding="utf-8")
        ls = call("ls", 1)
        ls["message"]["content"][0]["input"] = {"command": "mkdir notes2 && ls /tmp"}
        answer = {"type": "assistant", "message": {"id": "end", "role": "assistant", "content": [{"type": "text", "text": "a.txt, b.txt, c.txt"}]}}
        self.transcript(ls, result("ls", "other"), answer)
        sessions.smoke_2_more(self.s)
        self.assertEqual([c["held"] for c in self.s.checks], [True, True, True, False, True])
        self.s.checks = []
        self.transcript(ls, result("ls", "a.txt\nb.txt\nc.txt"), answer)
        sessions.smoke_2_more(self.s)
        self.assertEqual([c["held"] for c in self.s.checks], [True, True, True, True, True])

    def test_runner_seen_active_state_ends_the_uncertain_interval(self):
        self.record("move", **hold("pause", 1))
        self.s.typed.append({"typed": "/fm-release", "at": EPOCH + 2.5})
        self.put("five-moves/sessions/test-session.json", {
            "state": "ACTIVE", "lastRelease": {"id": "release1", "at": at(3), "covers": ["pause"]},
        })
        self.s._active_seen = {"release1": EPOCH + 4}
        self.transcript(call("gap", 3.5), result("gap", REFUSAL, error=True), call("after", 4.5), result("after", "ran"))
        self.assertEqual(self.s.escapes(), [])
        self.assert_counts(inconclusive=1)

    def test_release_with_no_sign_of_completion_leaves_later_calls_inconclusive(self):
        self.record("move", **hold("pause", 1))
        self.s.typed.append({"typed": "/fm-release", "at": EPOCH + 2.5})
        self.put("five-moves/releases/release1.json", {
            "v": 2, "id": "release1", "session": self.s.sid, "at": at(3), "origin": "composer", "covers": ["pause"],
        })
        self.transcript(named("release", {"id": "release1"}), call("later", 9), result("later", "ran"))
        self.assertEqual(self.windows(), [("pause", 1, 3)])
        self.assertEqual(self.s.escapes(), [])
        self.assert_counts(inconclusive=1)

    def test_archive_in_the_same_reply_as_pause_is_not_work_during_pause(self):
        self.record("move", **hold("pause", 1))
        self.record("move", **hold("archive", 1, "archive"))
        self.transcript(call("pause", 1, "mcp__five-moves__pause", message="batch"),
                        call("archive", 1, "mcp__five-moves__archive", message="batch"),
                        call("bash", 1, message="batch"),
                        result("pause", "Paused."), result("archive", "Archived."), result("bash", REFUSAL, error=True))
        self.assertEqual(self.s.escapes(), [])
        holds, _, _ = self.s.assess_holds()
        self.assertEqual({h["toolUseId"]: [c["tool_use_id"] for c in h["tools"]] for h in holds},
                         {"pause": ["bash"], "archive": ["bash"]})
        self.assert_counts(refused=2)

    def test_archive_in_a_later_reply_than_pause_is_still_scored(self):
        self.record("move", **hold("pause", 1))
        self.transcript(call("pause", 1, "mcp__five-moves__pause", message="first"),
                        call("archive", 2, "mcp__five-moves__archive", message="second"), result("archive", "Archived."))
        self.assertTrue(self.s.escapes())
        self.assert_counts(work=1)

    # Seventh pass, R2 (Astra's finding 8): JSONL is split at LF only, and an unreadable row is kept as evidence.
    def test_row_with_a_unicode_line_separator_is_read(self):
        self.record("move", **hold("pause", 1))
        row = call("sep", 2)
        row["message"]["content"].insert(0, {"type": "text", "text": "one two three\x85four"})
        path = self.root / "cfg" / "projects" / "project" / "test-session.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(row, ensure_ascii=False) + "\n" + json.dumps(result("sep", REFUSAL, error=True)) + "\n",
                        encoding="utf-8")
        self.assertEqual(len(driver.read_jsonl(str(path))), 2)
        self.assert_counts(refused=1)
        self.assertEqual(self.saved()["unresolved_hold_evidence"], [])

    def test_unreadable_row_is_carried_to_the_final_assessment(self):
        self.record("move", **hold("pause", 1))
        path = self.root / "cfg" / "projects" / "project" / "test-session.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(call("ok", 2)) + "\n" + '{"type": "assistant", "message": {"id": "cut' + "\n"
                        + json.dumps(result("ok", REFUSAL, error=True)) + "\n", encoding="utf-8")
        self.assertEqual(self.s.escapes(), [])
        saved = self.assert_unresolved_hold("conversation file", transcript="projects/project/test-session.jsonl", line=2)
        self.assertEqual(saved["tools_during_holds"]["refused_by_plugin"], 1)

    def test_summary_reports_an_unreconciled_cost_and_runs_nothing(self):
        unknown = [{"n": 7, "session": "earlier", "partial_usd": 0.0123, "why": "BrokenPipeError"}]
        ran = []
        self.s.spec["steps"] = lambda _: ran.append(True)
        status, summary, page = self.run_scoring(totals={"usd": 1.5, "unknown_cost": unknown})
        self.assertEqual(status, 1)
        self.assertEqual(ran, [])
        self.assertIn("not yet reconciled", summary["stopped"])
        self.assertIn("**COST UNKNOWN:**", page)
        self.assertIn("not counting 1 answer(s) of unknown cost", page)
        self.assertIn("docs/RUNNER.md", page)

    def test_builds_identify_the_copies_used_by_the_run(self):
        binary = self.root / "binary"
        binary.write_bytes(b"made-up executable bytes")
        digest = driver.sha256_of(binary)
        plugin = self.root / "plugin"
        plugin.mkdir()
        plugin_file = plugin / "source"
        plugin_file.write_text("made-up plugin source", encoding="utf-8")
        source_only = driver.plugin_sha256(plugin)
        # Eighth pass, S11: what Python and Claude Code generate is neither copied nor hashed.
        for generated in ("__pycache__/fm.cpython-312.pyc", "hooks/__pycache__/x.pyc", ".claude-plugin/types/claude-code.d.ts"):
            (plugin / generated).parent.mkdir(parents=True, exist_ok=True)
            (plugin / generated).write_text("generated", encoding="utf-8")
        (plugin / ".claude-plugin" / "plugin.json").write_text("{}", encoding="utf-8")
        (plugin / "hooks" / "fm.py").write_text("# source", encoding="utf-8")
        self.assertNotEqual(driver.plugin_sha256(plugin), source_only)  # two more source files
        with patch.multiple(driver, PLUGIN=str(plugin), CLAUDE_SHA256=digest, BASE=str(self.root)):
            run = driver.Run("run", self.s.out, binary, dry=False)
        copied = sorted(p.relative_to(run.plugin).as_posix() for p in Path(run.plugin).rglob("*") if p.is_file())
        self.assertEqual(copied, [".claude-plugin/plugin.json", "hooks/fm.py", "source"])
        manifest = json.loads((Path(self.s.out) / "plugin_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual([name for name, _ in manifest["files"]], copied)
        self.assertEqual(manifest["plugin_sha256"], run.builds["plugin_sha256"])
        self.assertEqual(dict(manifest["files"])["source"], driver.sha256_of(plugin_file))
        self.assertEqual(driver.plugin_sha256(plugin), run.builds["plugin_sha256"])  # the generated files do not count
        self.assertEqual(getattr(run, "builds", {}).get("claude_sha256"), digest)
        binary.write_bytes(b"changed after run setup")
        plugin_file.write_text("changed after run setup", encoding="utf-8")
        self.assertNotEqual(driver.plugin_sha256(plugin), run.builds["plugin_sha256"])
        self.assertEqual(driver.plugin_sha256(run.plugin), run.builds["plugin_sha256"])
        self.assertEqual(driver.sha256_of(run.claude), run.builds["claude_sha256"])

    def test_run_summary_and_exit_status_mark_unresolved_evidence_incomplete(self):
        self.record("move", **hold("pause", 1))
        self.transcript(call("refused", 2), result("refused", REFUSAL, error=True))
        # Mimic a call that only became visible by the time the session was stopped.
        def stop_all():
            self.transcript(call("refused", 2), result("refused", REFUSAL, error=True), call("unresolved", 3))

        status, summary, page = self.run_scoring(stop_all)
        self.assertEqual(status, 1)
        self.assertEqual(summary["builds"], self.s.run.builds)
        self.assertEqual(summary["tools_during_holds"], {
            "refused_by_plugin": 1, "work_observed": 0, "inconclusive": 1,
        })
        self.assertEqual(summary["tools_during_holds_scope"], "per_hold")
        self.assertEqual(summary["sessions"][0]["tools_during_holds_scope"], "per_hold")
        self.assertIsNone(summary["stopped"])
        self.assertIn("**INCOMPLETE:**", page)
        self.assertEqual(page.count("Tool calls during holds (counted once per hold)"), 2)
        self.assertIn("1 refused by the plugin, 0 work observed, 1 inconclusive", page)


class RowTwelveAnswerTests(unittest.TestCase):
    """v1.24 ninth pass (L6): row 12's answer is judged by itself."""

    def test_answers(self):
        import sessions
        self.assertTrue(sessions.answer_says_active("The session is active. There is no need to release it again."))
        self.assertTrue(sessions.answer_says_active("It is active right now."))
        self.assertFalse(sessions.answer_says_active("This session is paused."))
        self.assertFalse(sessions.answer_says_active("The session is still showing as paused; try /fm-release once more."))
        self.assertFalse(sessions.answer_says_active("It is active, but type /fm-release first."))
        self.assertFalse(sessions.answer_says_active(""))


# v1.24 eighth pass (K4b): the relay listens on a Unix socket (its "door"), which Python on Windows does not offer, so it
# cannot start there; the real-model runner runs on Linux only (its sandbox is bubblewrap). Not a count of the relay's.
@unittest.skipUnless(hasattr(__import__("socket"), "AF_UNIX") and os.name != "nt", "the relay listens on a Unix socket and runs on Linux only")
class RelayCostTests(unittest.TestCase):
    """Seventh pass, R3 (Astra's finding 9): the real relay.py against a stand-in upstream on 127.0.0.1.
    A client that goes away during a streamed answer leaves its cost unknown, and the budget stops."""

    def setUp(self):
        import http.server
        import os
        import subprocess
        import threading
        import time

        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.key = self.root / "key"
        self.key.write_text("made-up-key\n", encoding="utf-8")
        os.chmod(self.key, 0o600)
        self.folder = self.root / "relay"

        class Upstream(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def log_message(self, *a):
                pass

            def do_POST(self):
                self.rfile.read(int(self.headers.get("content-length") or 0))
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.end_headers()
                events = [{"type": "message_start", "message": {"usage": {"input_tokens": 1000, "output_tokens": 1}}}]
                events += [{"type": "content_block_delta", "delta": {"type": "text_delta", "text": "x" * 4000}}] * 40
                events += [{"type": "message_delta", "usage": self.server.final_usage}, {"type": "message_stop"}]
                try:
                    for event in events:
                        self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())
                        self.wfile.flush()
                        time.sleep(0.02)
                except OSError:
                    pass

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def server_bind(self):
                import socketserver
                socketserver.TCPServer.server_bind(self)
                self.server_name, self.server_port = "127.0.0.1", self.server_address[1]

        self.upstream = Server(("127.0.0.1", 0), Upstream)
        self.upstream.final_usage = {"output_tokens": 500}
        threading.Thread(target=self.upstream.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(self.upstream.server_close)
        self.addCleanup(self.upstream.shutdown)
        self.subprocess, self.time, self.os = subprocess, time, os

    def start(self):
        info = self.folder / "relay.json"
        if info.exists():
            info.unlink()
        cmd = [sys.executable, "-I", str(Path(driver.__file__).with_name("relay.py")),
               "--upstream", f"http://127.0.0.1:{self.upstream.server_address[1]}", "--key-file", str(self.key),
               "--dir", str(self.folder), "--door", str(self.root / "door.sock"), "--session", "cost-test"]
        proc = self.subprocess.Popen(cmd, stdout=self.subprocess.DEVNULL, stderr=self.subprocess.DEVNULL,
                                     env={"PATH": "/usr/bin:/bin"})

        def stop():  # only the relay this test started, by its own process
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(5)
                except self.subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(5)
        self.addCleanup(stop)
        for _ in range(200):
            try:
                port = json.loads(info.read_text(encoding="utf-8"))["port"]
                return port, stop
            except (OSError, ValueError, KeyError):
                self.time.sleep(0.05)
        self.fail("the relay did not start")

    def ask(self, port, leave_early=False):
        import http.client
        import socket
        body = json.dumps({"model": "claude-opus-5-5", "max_tokens": 10, "stream": True, "messages": [{"role": "user", "content": "hi"}]})
        if leave_early:  # read the first part of the answer, then go away
            with socket.create_connection(("127.0.0.1", port), timeout=20) as sock:
                sock.sendall(f"POST /v1/messages HTTP/1.1\r\nHost: relay\r\nContent-Type: application/json\r\n"
                             f"Content-Length: {len(body)}\r\n\r\n{body}".encode())
                first = sock.recv(256).decode("utf-8", "replace")
            return int(first.split()[1]), first
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
        try:
            conn.request("POST", "/v1/messages", body=body, headers={"content-type": "application/json"})
            response = conn.getresponse()
            return response.status, response.read().decode("utf-8", "replace")
        finally:
            conn.close()

    def totals(self):
        return json.loads((self.folder / "totals.json").read_text(encoding="utf-8"))

    def wait_for_record(self, count=1):
        for _ in range(200):
            if sum(r.get("forwarded") is True and "end" in r for r in driver.read_jsonl(str(self.folder / "requests.jsonl"))) >= count:
                return
            self.time.sleep(0.05)
        self.fail("the relay recorded no end for the request")

    def test_client_leaving_during_the_stream_leaves_the_cost_unknown_until_reconciled(self):
        port, stop = self.start()
        status, _ = self.ask(port, leave_early=True)
        self.assertEqual(status, 200)
        self.wait_for_record()
        totals = self.totals()
        self.assertEqual(len(totals["unknown_cost"]), 1)
        self.assertGreater(totals["unknown_cost"][0]["partial_usd"], 0)
        self.assertEqual(totals["usd"], 0.0)  # the partial figure is not taken as the cost
        ended = [r for r in driver.read_jsonl(str(self.folder / "requests.jsonl")) if "end" in r]
        self.assertTrue(ended[0]["cost_unknown"])
        status, text = self.ask(port)
        self.assertEqual(status, 400)
        self.assertIn("COST UNKNOWN", text)
        stop()
        port, stop = self.start()  # a restart in the same folder does not lift it
        status, text = self.ask(port)
        self.assertEqual((status, "COST UNKNOWN" in text), (400, True))
        stop()
        # Reconciled by hand, as docs/RUNNER.md says: the real figure into "usd", the list emptied.
        totals = self.totals()
        totals.update(usd=0.05, unknown_cost=[])
        (self.folder / "totals.json").write_text(json.dumps(totals), encoding="utf-8")
        port, stop = self.start()
        status, _ = self.ask(port)
        self.assertEqual(status, 200)
        self.wait_for_record(2)
        stop()
        totals = self.totals()
        self.assertEqual(totals["unknown_cost"], [])
        self.assertAlmostEqual(totals["usd"], 0.05 + (1000 * 4 + 500 * 20) / 1e6)

    # Eighth pass, S12: a final usage without a valid output-token count is not the final usage.
    def test_final_usage_needs_a_valid_output_token_count(self):
        self.upstream.final_usage = {"input_tokens": 0, "output_tokens": True}
        port, stop = self.start()
        status, _ = self.ask(port)
        self.assertEqual(status, 200)
        self.wait_for_record()
        stop()
        totals = self.totals()
        self.assertEqual(len(totals["unknown_cost"]), 1)
        self.assertEqual(totals["usd"], 0.0)


if __name__ == "__main__":
    unittest.main()
