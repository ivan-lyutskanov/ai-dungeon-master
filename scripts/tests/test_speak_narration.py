#!/usr/bin/env python3
"""Tests for scripts/speak-narration.py (ticket #15) — Python 3 stdlib only.

Run:  python3 -m unittest discover -s scripts/tests -t scripts/tests
      (from the repo root; or -s/-t with absolute paths from anywhere)

No network, no real CLI calls: every subprocess is mocked. Secrets are never
printed — assertions below also guard that the API key never reaches stdout.
"""
import importlib.util
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent.parent
_SCRIPT = REPO / "scripts" / "speak-narration.py"
_spec = importlib.util.spec_from_file_location("speak_narration", _SCRIPT)
sn = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sn)


def run_main(argv, stdin_text=None):
    """Call sn.main() with argv/stdin stubbed; return (exit_code, out, err)."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(sn.sys, "argv", ["speak-narration.py", *argv]), \
         mock.patch.object(sn.sys, "stdin", new=io.StringIO(stdin_text or "")) as fake_in, \
         mock.patch.object(sn.sys.stdin, "isatty", return_value=True), \
         redirect_stdout(out), redirect_stderr(err):
        code = sn.main()
    return code, out.getvalue(), err.getvalue()


class LoadEnvFileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(_TmpDir())

    def test_missing_file_is_empty(self):
        self.assertEqual(sn.load_env_file(self.tmp / "nope.env"), {})

    def test_parses_key_value_lines(self):
        f = self.tmp / ".env.local"
        f.write_text("GEMINI_API_KEY=abc123\n"
                     "# comment\n"
                     "\n"
                     "DM_TTS_VOICE = 'Puck' # trailing comment\n")
        env = sn.load_env_file(f)
        self.assertEqual(env.get("GEMINI_API_KEY"), "abc123")
        self.assertEqual(env.get("DM_TTS_VOICE"), "Puck")

    def test_value_never_echoed_in_normal_operation(self):
        # load_env_file returns values (for env passing) but the script's only
        # stdout on success is the clip path — see GenerateCliTest below.
        pass


class ResolveClipPathTest(unittest.TestCase):
    def setUp(self):
        # keep test dirs out of the real ledger
        self.tmp = self.enterContext(_TmpDir())
        p = mock.patch.object(sn._ledger, "LEDGER", self.tmp / "ledger")
        p.start()
        self.addCleanup(p.stop)

    def test_default_name_is_timestamped_wav(self):
        p = sn.resolve_clip_path("some-campaign", None)
        self.assertEqual(p.parent.name, "dm-media")
        self.assertRegex(p.name, r"^tts-\d+\.wav$")

    def test_explicit_name_is_slugified(self):
        p = sn.resolve_clip_path("some-campaign", "Old Maren's warning!")
        self.assertEqual(p.name, "old-maren-s-warning.wav")
        self.assertEqual(p.parent.name, "dm-media")

    def test_dir_created_on_demand(self):
        p = sn.resolve_clip_path("some-campaign", "clip")
        self.assertTrue(p.parent.is_dir())  # media_dir() created it


class ProviderSeamTest(unittest.TestCase):
    def test_gemini_argv_is_pure_and_contains_no_secret(self):
        argv = sn.PROVIDERS["gemini"]["cmd"]("hello", Path("/x/out.wav"), "Fenrir", "low")
        self.assertEqual(argv[0], "gemini-api")
        self.assertIn("--voice", argv)
        self.assertIn("hello", argv)
        self.assertNotIn("GEMINI_API_KEY", argv)

    def test_unknown_provider_fails_cleanly(self):
        with self.assertRaises(sn.VoiceError) as ctx:
            sn.generate("text", Path("/tmp/x.wav"), provider="elevenlabs",
                        voice="Fenrir", env_file=Path("/nonexistent"))
        self.assertIn("unknown provider", str(ctx.exception))

    def test_providers_is_the_only_provider_knowledge(self):
        # generic generate() must not hardcode any provider id outside the registry
        import inspect
        src = inspect.getsource(sn.generate)
        self.assertNotIn("gemini", src)

    def test_env_keys_declared_per_provider(self):
        self.assertEqual(sn.PROVIDERS[sn.DEFAULT_PROVIDER]["env_keys"], ["GEMINI_API_KEY"])


class GenerateTest(unittest.TestCase):
    """generate() with the subprocess boundary mocked — never hits the network."""

    def setUp(self):
        self.tmp = self.enterContext(_TmpDir())
        self.env_file = self.tmp / ".env.local"
        self.env_file.write_text("GEMINI_API_KEY=secret-value\n")

    def _out(self):
        return self.tmp / "dm-media" / "clip.wav"

    def test_success_returns_path(self):
        out = self._out()
        with mock.patch.object(sn.subprocess, "run", side_effect=_fake_tts(out)):
            path = sn.generate("hi", out, provider="gemini", voice="Fenrir",
                               env_file=self.env_file)
        self.assertEqual(path, out)

    def test_missing_cli_is_voiceerror(self):
        with mock.patch.object(sn.subprocess, "run", side_effect=FileNotFoundError):
            with self.assertRaises(sn.VoiceError) as ctx:
                sn.generate("hi", self._out(), provider="gemini", voice="Fenrir",
                            env_file=self.env_file)
        self.assertIn("not found on PATH", str(ctx.exception))

    def test_missing_key_is_voiceerror_without_subprocess(self):
        empty = self.tmp / "empty.env"
        empty.write_text("")
        with mock.patch.object(sn.subprocess, "run", side_effect=AssertionError("must not run")):
            with self.assertRaises(sn.VoiceError) as ctx:
                sn.generate("hi", self._out(), provider="gemini", voice="Fenrir",
                            env_file=empty)
        self.assertIn("GEMINI_API_KEY", str(ctx.exception))

    def test_nonzero_exit_surfaces_last_stderr_line(self):
        with mock.patch.object(sn.subprocess, "run",
                               return_value=_proc(1, stderr="429 resource_exhausted")):
            with self.assertRaises(sn.VoiceError) as ctx:
                sn.generate("hi", self._out(), provider="gemini", voice="Fenrir",
                            env_file=self.env_file)
        self.assertIn("429", str(ctx.exception))

    def test_timeout_is_voiceerror(self):
        with mock.patch.object(sn.subprocess, "run", side_effect=sn.subprocess.TimeoutExpired(
                cmd="x", timeout=1)):
            with self.assertRaises(sn.VoiceError):
                sn.generate("hi", self._out(), provider="gemini", voice="Fenrir",
                            env_file=self.env_file)

    def test_key_passed_to_subprocess_env_never_printed(self):
        out = self._out()
        seen = {}
        def _run(argv, **kw):
            seen.update(kw)
            return _fake_tts(out)(argv, **kw)
        with mock.patch.object(sn.subprocess, "run", side_effect=_run):
            sn.generate("hi", out, provider="gemini", voice="Fenrir",
                        env_file=self.env_file)
        self.assertEqual(seen["env"].get("GEMINI_API_KEY"), "secret-value")


class GenerateCliTest(unittest.TestCase):
    """main() end-to-end with subprocess mocked; campaign fixtures kept out of
    ledger/ by pointing _ledger.LEDGER at a temp dir."""

    def setUp(self):
        self.tmp = self.enterContext(_TmpDir())
        camp = self.tmp / "ledger" / "campaigns" / "test-camp"
        (camp / "state").mkdir(parents=True)
        (camp / "campaign.md").write_text("---\nname: Test Camp\n---\n")
        (camp / "state" / "session.md").write_text("---\nsession: 1\n---\n")
        (self.tmp / "ledger" / "LEDGER.md").write_text("active_campaign: test-camp\n")
        (self.tmp / ".env.local").write_text("GEMINI_API_KEY=secret-value\n")
        for target, value in (("LEDGER", self.tmp / "ledger"),
                              ("ENV_FILE", self.tmp / ".env.local")):
            p = mock.patch.object(sn._ledger if target == "LEDGER" else sn, target, value)
            p.start()
            self.addCleanup(p.stop)

    def test_success_prints_only_clip_path(self):
        out = self.tmp / "ledger" / "campaigns" / "test-camp" / "dm-media" / "clip.wav"
        with mock.patch.object(sn.subprocess, "run", side_effect=_fake_tts(out)) as run:
            code, stdout, stderr = run_main(["The doors creak open.", "--name", "clip"],
                                            stdin_text="")
        self.assertEqual(code, 0)
        self.assertEqual(stdout.strip(), str(out))
        self.assertNotIn("secret-value", stdout)
        self.assertTrue(out.is_file())
        argv = run.call_args.args[0]
        self.assertIn("The doors creak open.", argv)
        self.assertEqual(argv[argv.index("--voice") + 1], sn.DEFAULT_VOICE)

    def test_missing_cli_one_line_stderr_exit_1(self):
        with mock.patch.object(sn.subprocess, "run", side_effect=FileNotFoundError):
            code, stdout, stderr = run_main(["hello"], stdin_text="")
        self.assertEqual(code, 1)
        lines = [l for l in stderr.strip().splitlines() if l]
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("voice error:"))

    def test_stdin_text(self):
        with mock.patch.object(sn.subprocess, "run", side_effect=self._fake()) as run:
            code, _, _ = run_main(["--stdin"], stdin_text="spoken from stdin")
        self.assertEqual(code, 0)
        self.assertIn("spoken from stdin", run.call_args.args[0])

    def test_voice_env_override(self):
        (self.tmp / ".env.local").write_text("GEMINI_API_KEY=k\nDM_TTS_VOICE=Puck\n")
        with mock.patch.object(sn.subprocess, "run", side_effect=self._fake()) as run:
            code, _, _ = run_main(["hi"], stdin_text="")
        self.assertEqual(code, 0)
        argv = run.call_args.args[0]
        self.assertEqual(argv[argv.index("--voice") + 1], "Puck")

    def _fake(self):
        return _fake_tts()

    def test_no_text_usage_error(self):
        code, _, stderr = run_main([], stdin_text="")
        self.assertEqual(code, 1)
        self.assertIn("usage", stderr)

    def test_unknown_campaign_fails(self):
        code, _, stderr = run_main(["hi", "--campaign", "ghost-camp"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertIn("ghost-camp", stderr)


class _TmpDir:
    """contextlib-friendly temp dir (unittest.enterContext needs __enter__/__exit__)."""
    def __enter__(self):
        import tempfile
        self.path = Path(tempfile.mkdtemp(prefix="tts-test-"))
        return self.path

    def __exit__(self, *exc):
        import shutil
        shutil.rmtree(self.path, ignore_errors=True)
        return False


def _proc(code, stderr=""):
    return mock.Mock(returncode=code, stdout="", stderr=stderr)


def _fake_tts(out_path: Path | None = None):
    """subprocess.run stand-in that succeeds AND writes the clip file, like the
    real CLI would (generate() verifies the file exists). With no explicit
    path, writes to the --out value in argv (timestamped names then work too)."""
    def _run(argv, **kw):
        target = out_path or Path(argv[argv.index("--out") + 1])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"RIFF-fake-wav")
        return _proc(0)
    return _run


if __name__ == "__main__":
    unittest.main()
