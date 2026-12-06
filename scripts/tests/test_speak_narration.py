#!/usr/bin/env python3
"""Tests for scripts/speak-narration.py (ticket #15) — Python 3 stdlib only.

Run:  python3 -m unittest discover -s scripts/tests -t scripts/tests
      (from the repo root; or -s/-t with absolute paths from anywhere)

No network, no real CLI calls: every subprocess is mocked. Secrets are never
printed — assertions below also guard that the API key never reaches stdout
or a provider argv, and that provider stderr is never echoed verbatim.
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


class _TmpTestCase(unittest.TestCase):
    """self.tmp: a fresh temp dir, cleaned up afterwards."""
    def setUp(self):
        import shutil
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="tts-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)


class LoadEnvFileTest(_TmpTestCase):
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

    def test_quoted_value_may_contain_hash(self):
        f = self.tmp / ".env.local"
        f.write_text("DM_TTS_VOICE='Puck #2'\n")
        self.assertEqual(sn.load_env_file(f).get("DM_TTS_VOICE"), "Puck #2")

    def test_unquoted_value_comment_is_stripped(self):
        f = self.tmp / ".env.local"
        f.write_text("DM_TTS_VOICE=Puck # the trickster\n")
        self.assertEqual(sn.load_env_file(f).get("DM_TTS_VOICE"), "Puck")


class ResolveClipPathTest(_TmpTestCase):
    def setUp(self):
        super().setUp()
        # keep test dirs out of the real ledger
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

    def test_traversal_attempts_collapse_to_slug(self):
        p = sn.resolve_clip_path("some-campaign", "../../etc/passwd")
        self.assertEqual(p.parent.name, "dm-media")
        self.assertTrue(p.name.isalnum() or "-" in p.name)
        self.assertNotIn("/", p.name)

    def test_dir_created_on_demand(self):
        p = sn.resolve_clip_path("some-campaign", "clip")
        self.assertTrue(p.parent.is_dir())  # resolve_clip_path created it


class ProviderSeamTest(unittest.TestCase):
    def test_gemini_argv_is_pure_and_contains_no_secret(self):
        argv = sn.PROVIDERS["gemini"]["cmd"]("hello", Path("/x/out.wav"), "Fenrir", "low")
        self.assertEqual(argv[0], "gemini-api")
        self.assertIn("--voice", argv)
        self.assertIn("hello", argv)
        self.assertNotIn("GEMINI_API_KEY", argv)

    def test_text_after_double_dash_separator(self):
        argv = sn.PROVIDERS["gemini"]["cmd"]("--out sneaky text", Path("/x/out.wav"),
                                             "Fenrir", None)
        self.assertGreater(argv.index("--"), argv.index("--out"))
        self.assertEqual(argv[-1], "--out sneaky text")

    def test_unknown_provider_fails_cleanly(self):
        with self.assertRaises(sn.VoiceError) as ctx:
            sn.generate("text", Path("/tmp/x.wav"), provider="elevenlabs",
                        voice="Fenrir", env_values={})
        self.assertIn("unknown provider", str(ctx.exception))

    def test_providers_is_the_only_provider_knowledge(self):
        # generic generate() must not hardcode any provider id outside the registry
        import inspect
        src = inspect.getsource(sn.generate)
        self.assertNotIn("gemini", src)

    def test_env_keys_declared_per_provider(self):
        self.assertEqual(sn.PROVIDERS[sn.DEFAULT_PROVIDER]["env_keys"], ["GEMINI_API_KEY"])

    def test_no_env_value_reaches_provider_argv(self):
        env = sn.load_env_file(self._env_file_with_secret())
        argv = sn.PROVIDERS["gemini"]["cmd"]("hi", Path("/x/out.wav"), "Fenrir", None)
        for value in env.values():
            self.assertNotIn(value, argv)

    @staticmethod
    def _env_file_with_secret():
        import tempfile
        f = Path(tempfile.mkdtemp(prefix="tts-env-")) / ".env.local"
        f.write_text("GEMINI_API_KEY=super-secret-value\nSOME_OTHER_KEY=hush\n")
        return f


class GenerateTest(_TmpTestCase):
    """generate() with the subprocess boundary mocked — never hits the network."""

    def setUp(self):
        super().setUp()
        self.env_values = {"GEMINI_API_KEY": "secret-value"}

    def _out(self):
        return self.tmp / "dm-media" / "clip.wav"

    def test_success_returns_path(self):
        out = self._out()
        with mock.patch.object(sn.subprocess, "run", side_effect=_fake_tts(out)):
            path = sn.generate("hi", out, provider="gemini", voice="Fenrir",
                               env_values=self.env_values)
        self.assertEqual(path, out)

    def test_missing_cli_is_voiceerror(self):
        with mock.patch.object(sn.subprocess, "run", side_effect=FileNotFoundError):
            with self.assertRaises(sn.VoiceError) as ctx:
                sn.generate("hi", self._out(), provider="gemini", voice="Fenrir",
                            env_values=self.env_values)
        self.assertIn("not found on PATH", str(ctx.exception))

    def test_missing_key_is_voiceerror_without_subprocess(self):
        with mock.patch.object(sn.subprocess, "run", side_effect=AssertionError("must not run")):
            with self.assertRaises(sn.VoiceError) as ctx:
                sn.generate("hi", self._out(), provider="gemini", voice="Fenrir",
                            env_values={})
        self.assertIn("GEMINI_API_KEY", str(ctx.exception))

    def test_rate_limited_maps_to_category(self):
        proc = _proc(1, stderr="429 RESOURCE_EXHAUSTED — quota details and key info")
        with mock.patch.object(sn.subprocess, "run", return_value=proc):
            with self.assertRaises(sn.VoiceError) as ctx:
                sn.generate("hi", self._out(), provider="gemini", voice="Fenrir",
                            env_values=self.env_values)
        self.assertIn("rate limited", str(ctx.exception))

    def test_provider_stderr_never_echoed(self):
        proc = _proc(1, stderr="SECRET-BEARING-TRACE GEMINI_API_KEY=leaked")
        with mock.patch.object(sn.subprocess, "run", return_value=proc):
            with self.assertRaises(sn.VoiceError) as ctx:
                sn.generate("hi", self._out(), provider="gemini", voice="Fenrir",
                            env_values=self.env_values)
        self.assertNotIn("SECRET-BEARING-TRACE", str(ctx.exception))
        self.assertNotIn("leaked", str(ctx.exception))

    def test_unrecognized_failure_is_bare_exit_code(self):
        proc = _proc(3, stderr="something unusual happened")
        with mock.patch.object(sn.subprocess, "run", return_value=proc):
            with self.assertRaises(sn.VoiceError) as ctx:
                sn.generate("hi", self._out(), provider="gemini", voice="Fenrir",
                            env_values=self.env_values)
        self.assertIn("exit 3", str(ctx.exception))

    def test_timeout_is_voiceerror(self):
        with mock.patch.object(sn.subprocess, "run", side_effect=sn.subprocess.TimeoutExpired(
                cmd="x", timeout=1)):
            with self.assertRaises(sn.VoiceError):
                sn.generate("hi", self._out(), provider="gemini", voice="Fenrir",
                            env_values=self.env_values)

    def test_only_declared_env_keys_reach_subprocess(self):
        out = self._out()
        seen = {}
        extra = dict(self.env_values, SOME_OTHER_KEY="hush")
        def _run(argv, **kw):
            seen.update(kw)
            return _fake_tts(out)(argv, **kw)
        with mock.patch.object(sn.subprocess, "run", side_effect=_run):
            sn.generate("hi", out, provider="gemini", voice="Fenrir",
                        env_values=extra)
        self.assertEqual(seen["env"].get("GEMINI_API_KEY"), "secret-value")
        self.assertNotIn("SOME_OTHER_KEY", seen["env"])

    def test_key_passed_via_env_never_argv(self):
        out = self._out()
        seen = {}
        def _run(argv, **kw):
            seen["argv"] = argv
            seen.update(kw)
            return _fake_tts(out)(argv, **kw)
        with mock.patch.object(sn.subprocess, "run", side_effect=_run):
            sn.generate("hi", out, provider="gemini", voice="Fenrir",
                        env_values=self.env_values)
        self.assertEqual(seen["env"].get("GEMINI_API_KEY"), "secret-value")
        for arg in seen["argv"]:
            self.assertNotIn("secret-value", str(arg))


class ParseArgsTest(unittest.TestCase):
    def test_unknown_flag_rejected(self):
        with self.assertRaises(sn.VoiceError) as ctx:
            sn.parse_args(["hi", "--nmae", "clip"])
        self.assertIn("unknown flag", str(ctx.exception))

    def test_value_flag_needs_value(self):
        with self.assertRaises(sn.VoiceError) as ctx:
            sn.parse_args(["--voice"])
        self.assertIn("needs a value", str(ctx.exception))

    def test_known_flags_parse(self):
        positional, flags = sn.parse_args(
            ["one two", "--voice", "Puck", "--stdin"])
        self.assertEqual(positional, ["one two"])
        self.assertEqual(flags, {"--voice": "Puck", "--stdin": True})


class GenerateCliTest(_TmpTestCase):
    """main() end-to-end with subprocess mocked; campaign fixtures kept out of
    ledger/ by pointing _ledger.LEDGER at a temp dir. ENV_FILE is patched too —
    and main() must resolve env AT CALL TIME so the patch takes effect."""

    def setUp(self):
        super().setUp()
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

    def test_env_resolved_from_patched_env_file_not_real_one(self):
        # hermeticity: the mocked subprocess env must come from the FIXTURE
        # .env.local, never the developer's real one at the repo root.
        out = self.tmp / "ledger" / "campaigns" / "test-camp" / "dm-media" / "e.wav"
        seen = {}
        def _run(argv, **kw):
            seen.update(kw)
            return _fake_tts(out)(argv, **kw)
        with mock.patch.object(sn.subprocess, "run", side_effect=_run):
            code, _, _ = run_main(["hi", "--name", "e"], stdin_text="")
        self.assertEqual(code, 0)
        self.assertEqual(seen["env"].get("GEMINI_API_KEY"), "secret-value")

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

    def test_multiword_positional_text_is_joined(self):
        with mock.patch.object(sn.subprocess, "run", side_effect=self._fake()) as run:
            code, _, _ = run_main(["The", "doors", "creak", "open."], stdin_text="")
        self.assertEqual(code, 0)
        self.assertIn("The doors creak open.", run.call_args.args[0])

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

    def test_unknown_flag_rejected_by_main(self):
        code, _, stderr = run_main(["hi", "--voise", "Puck"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertIn("unknown flag", stderr)

    def test_unknown_campaign_fails(self):
        code, _, stderr = run_main(["hi", "--campaign", "ghost-camp"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertIn("ghost-camp", stderr)


def _proc(code, stderr=""):
    return mock.Mock(returncode=code, stdout="", stderr=stderr)


def _fake_tts(out_path=None):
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
