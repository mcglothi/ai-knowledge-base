import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


SERVER_PATH = Path(__file__).resolve().parents[1] / "server.py"
sys.path.insert(0, str(SERVER_PATH.parent))
SPEC = importlib.util.spec_from_file_location("aikb_search_server_runtime_tests", SERVER_PATH)
server = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(server)


class RuntimeToolTests(unittest.TestCase):
    def completed(self, stdout: str = "", returncode: int = 0, stderr: str = ""):
        return SimpleNamespace(stdout=stdout, stderr=stderr, returncode=returncode)

    @mock.patch.object(server.subprocess, "run")
    def test_startup_context_uses_fixed_codex_app_identity(self, run):
        run.return_value = self.completed("compact briefing")

        self.assertEqual(server.aikb_startup_context(), "compact briefing")

        command = run.call_args.args[0]
        self.assertEqual(command[:2], [sys.executable, str(server.RUNTIME_CLI)])
        self.assertEqual(
            command[2:],
            [
                "wake-up",
                "--agent",
                "Codex App",
                "--max-pending",
                "4",
                "--max-inprogress",
                "3",
            ],
        )
        self.assertIs(run.call_args.kwargs["shell"] if "shell" in run.call_args.kwargs else False, False)

    @mock.patch.object(server.subprocess, "run")
    def test_session_claim_passes_an_argument_array(self, run):
        run.return_value = self.completed("[runtime] claimed session")

        result = server.aikb_session_claim("AIKB", "_tools/aikb-search/*", "Add wrappers")

        self.assertEqual(result, "Session claimed for Codex App: AIKB :: _tools/aikb-search/*.")
        command = run.call_args.args[0]
        self.assertEqual(command[2], "claim-session")
        self.assertIn("Codex App", command)
        self.assertIn("Add wrappers", command)

    @mock.patch.object(server.subprocess, "run")
    def test_secret_shaped_claim_is_refused_before_runtime(self, run):
        result = server.aikb_session_claim("AIKB", "docs/*", "api_key=abcdefgh12345678")

        self.assertTrue(result.startswith("Refused:"))
        self.assertNotIn("abcdefgh", result)
        run.assert_not_called()

    @mock.patch.object(server.subprocess, "run")
    def test_session_release_is_idempotent_and_semantic(self, run):
        run.return_value = self.completed("[runtime] release-session: no matching row")

        self.assertEqual(server.aikb_session_release(), "Codex App session no matching session.")

    @mock.patch.object(server.subprocess, "run")
    def test_closeout_returns_only_event_identifier(self, run):
        run.return_value = self.completed(
            "[closeout] captured evt_20260819_012345_000001_ab12cd -> events\n"
            "[closeout] summary: private task detail"
        )

        result = server.aikb_session_closeout(note="Paused after validation", project="AIKB")

        self.assertEqual(result, "Codex App closeout captured: evt_20260819_012345_000001_ab12cd.")
        self.assertNotIn("private task detail", result)

    @mock.patch.object(server.subprocess, "run")
    def test_handoff_restricts_recipient(self, run):
        result = server.aikb_handoff_send("Unknown Agent", "Status")

        self.assertTrue(result.startswith("Refused:"))
        run.assert_not_called()

    @mock.patch.object(server.subprocess, "run")
    def test_handoff_uses_fixed_sender_and_returns_message_id(self, run):
        run.return_value = self.completed(
            "OK: sent 123e4567-e89b-12d3-a456-426614174000 -> Claude Code"
        )

        result = server.aikb_handoff_send(
            "Claude Code",
            "Wrapper ready",
            body="Please review tests.",
            severity="review",
            repo="AIKB",
            scope="_tools/aikb-search",
        )

        self.assertEqual(
            result,
            "Handoff sent from Codex App to Claude Code (123e4567-e89b-12d3-a456-426614174000).",
        )
        command = run.call_args.args[0]
        sender_index = command.index("--from") + 1
        self.assertEqual(command[sender_index], "Codex App")
        self.assertIn("--mirror-sent", command)

    @mock.patch.object(server.subprocess, "run")
    def test_runtime_failures_do_not_echo_stderr(self, run):
        run.return_value = self.completed(returncode=2, stderr="sensitive runtime detail")

        result = server.aikb_session_release()

        self.assertEqual(result, "Refused: AIKB runtime operation failed (exit 2).")
        self.assertNotIn("sensitive", result)

    @mock.patch.object(server.subprocess, "run")
    def test_runtime_timeout_is_concise(self, run):
        run.side_effect = subprocess.TimeoutExpired(cmd=["runtime_cli.py"], timeout=20)

        self.assertEqual(server.aikb_session_release(), "Refused: AIKB runtime operation timed out.")


if __name__ == "__main__":
    unittest.main()
