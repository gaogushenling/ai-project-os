"""Client-shaped stdin events in a real disposable checkout, no installed hooks."""
import json
import unittest

import test_feedback as fixtures


class HookTests(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.FeedbackTests()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.start = {"cwd": str(self.f.root), "hook_event_name": "SessionStart",
                      "session_id": "opaque", "source": "startup", "transcript_path": "ignored"}
        self.stop = {**self.start, "hook_event_name": "Stop", "stop_hook_active": False}

    def send(self, event, *extra, plan=None, code=0):
        data = event if isinstance(event, bytes) else json.dumps(event).encode()
        selector = ["--plan", str(plan)] if plan else ["--task", fixtures.TASK]
        result = self.f.invoke("hook", "--target", str(self.f.root), *selector, *extra, data=data, code=code)
        self.assertNotIn("private-", str(result))
        return result

    def test_fixed_configuration_and_message_only(self):
        events = json.loads((fixtures.ROOT / "examples/hooks.json").read_text("utf8"))["hooks"]
        self.assertEqual({"SessionStart", "Stop"}, set(events))
        for item in events.values():
            self.assertNotIn("--block-once", item[0]["hooks"][0]["command"])
        out = self.send({**self.start, "task": "private-injected", "command": "private-shell"},
                        "--lang", "en")["hookSpecificOutput"]
        self.assertEqual("SessionStart", out["hookEventName"])
        self.assertIn("1 still need", out["additionalContext"])
        self.assertEqual({"systemMessage"}, self.send(self.stop, "--block-once").keys())

    def test_stop_does_not_loop_or_suppress_new_failures(self):
        binding = self.f.summary()["bind"]
        self.f.capture("native", binding, 0)
        self.f.capture("docs", binding, 0)
        self.assertEqual({}, self.send(self.stop))
        self.f.capture("docs", binding, 1)
        self.assertEqual({"systemMessage"}, self.send(self.stop).keys())
        self.assertEqual("block", self.send(self.stop, "--block-once")["decision"])
        self.assertNotIn("decision", self.send({**self.stop, "stop_hook_active": True}, "--block-once"))

    def test_board_requires_measurements(self):
        path = self.f.root.parent / "plan.json"
        path.write_text(json.dumps({"schema_version": 1, "task": "ALL", "goal": "Review", "tasks": [
            {"id": fixtures.TASK, "owner": "owner", "check": "private-check", "files": ["Guide.md"],
             "writes": []}]}), encoding="utf8")
        self.assertIn("systemMessage", self.send(self.stop, plan=path))
        binding = self.f.summary()["bind"]
        for key in ("native", "docs"):
            self.f.capture(key, binding, 0)
        self.assertEqual({}, self.send(self.stop, plan=path))
        self.f.capture("docs", binding, 1)
        self.assertEqual("block", self.send(self.stop, "--block-once", plan=path)["decision"])

    def test_failed_handoff_and_configuration_error_are_distinct(self):
        self.f.record("failed")
        self.f.commit()
        self.assertEqual("block", self.send(self.stop, "--block-once")["decision"])
        for options in ((), ("--task", ""), ("--plan", "/path", "--task", fixtures.TASK), ("--typo",)):
            self.assertIsNone(self.f.invoke("hook", "--target", str(self.f.root), *options, code=1,
                                            data=json.dumps(self.stop).encode()))

    def test_malformed_events_fail_without_a_control_directive(self):
        for event in ({**self.stop, "stop_hook_active": 0}, {**self.start, "cwd": str(self.f.root.parent)},
                      {**self.start, "hook_event_name": "Run"}, b'{"cwd":"a","cwd":"b"}', b"x" * 1048577):
            self.assertIsNone(self.send(event, code=1))
        self.assertIsNone(self.send(self.start, plan="relative", code=1))
