#!/usr/bin/env python3
"""Tests for scripts/draw-scene.py (tickets #16 + #23) — Python 3 stdlib only.

Run:  python3 -m unittest discover -s scripts/tests -t scripts/tests
      (from the repo root; or -s/-t with absolute paths from anywhere)

No network, no real config: every urllib call is mocked, and env values in
tests are decoys. Secrets are never printed — assertions below also guard
that the API token never reaches stdout/stderr (it travels only in the
request headers).
"""
import base64
import importlib.util
import inspect
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent.parent
_SCRIPT = REPO / "scripts" / "draw-scene.py"
_spec = importlib.util.spec_from_file_location("draw_scene", _SCRIPT)
ds = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ds)

DECOY_ACCOUNT = "decoy-account-id"
DECOY_TOKEN = "decoy-secret-token"
_ENV_DECOYS = {"CLOUDFLARE_ACCOUNT_ID": DECOY_ACCOUNT,
               "CLOUDFLARE_API_TOKEN": DECOY_TOKEN}


def run_main(argv, stdin_text=None):
    """Call ds.main() with argv/stdin stubbed; return (exit_code, out, err).
    Env loading is NOT stubbed here — tests patch ds.load_env_file themselves
    (see DrawCliTest.setUp for the decoy-value pattern)."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(ds.sys, "argv", ["draw-scene.py", *argv]), \
         mock.patch.object(ds.sys, "stdin", new=io.StringIO(stdin_text or "")) as fake_in, \
         mock.patch.object(ds.sys.stdin, "isatty", return_value=True), \
         redirect_stdout(out), redirect_stderr(err):
        code = ds.main()
    return code, out.getvalue(), err.getvalue()


class _FakeResponse:
    """urlopen stand-in: yields raw response-body bytes."""
    def __init__(self, data):
        self._data = data

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _FakeHttpError(OSError):
    """Minimal shape of urllib.error.HTTPError that fetch_image categorizes
    (real HTTPError carries .code/.reason, subclasses URLError→OSError, and
    supports .read() for the body — which is never echoed)."""
    def __init__(self, code, body=b""):
        super().__init__(code)
        self.code = code
        self._body = body
        self.reason = "service says no"

    def read(self):
        return self._body


def _ok_payload(b64_image="QUJDREVGRw==", success=True):
    """A successful Cloudflare REST body: 'ABCDEFG' base64-encoded."""
    return b'{"success": ' + (b"true" if success else b"false") + \
        b', "errors": [], "result": {"image": "' + b64_image.encode() \
        + b'", "usage": {"steps": 4}}}'


class _TmpTestCase(unittest.TestCase):
    """self.tmp: a fresh temp dir, cleaned up afterwards."""
    def setUp(self):
        import shutil
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="img-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)


class ComposePromptTest(unittest.TestCase):
    def test_theme_prefix_joined_with_comma(self):
        self.assertEqual(ds.compose_prompt("A storm hits the pier",
                                           "dark fantasy oil painting"),
                         "dark fantasy oil painting, A storm hits the pier")

    def test_default_theme_used_when_none(self):
        composed = ds.compose_prompt("a tavern brawl", None)
        self.assertTrue(composed.startswith(ds.DEFAULT_THEME + ", "))
        self.assertTrue(composed.endswith(", a tavern brawl"))

    def test_scene_text_never_modified(self):
        scene = "The lighthouse, half-drowned, flickers: 'come in?'"
        self.assertTrue(ds.compose_prompt(scene, "noir").endswith(scene))


class ThemeOverrideTest(_TmpTestCase):
    """Theme resolution: per-campaign preferences frontmatter wins over the
    global DEFAULT_THEME. Fixture lives under a temp LEDGER — ledger/ is
    READ-ONLY for this script and never touched by tests."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(ds._ledger, "LEDGER", self.tmp / "ledger")
        p.start()
        self.addCleanup(p.stop)
        self.camp = self.tmp / "ledger" / "campaigns" / "test-camp"
        self.camp.mkdir(parents=True)
        (self.camp / "preferences").mkdir()

    def test_no_prefs_file_falls_back_to_default(self):
        self.assertEqual(ds.load_theme("test-camp"), ds.DEFAULT_THEME)

    def test_frontmatter_image_theme_wins(self):
        (self.camp / "preferences" / "campaign.md").write_text(
            "---\nscope: campaign\ncampaign: test-camp\n"
            "image_theme: 'bleak nautical watercolor'\n---\n\n# Prefs\n")
        self.assertEqual(ds.load_theme("test-camp"), "bleak nautical watercolor")

    def test_prefs_without_theme_key_falls_back_to_default(self):
        (self.camp / "preferences" / "campaign.md").write_text(
            "---\nscope: campaign\n---\n\n# Prefs\n- tone: gritty\n")
        self.assertEqual(ds.load_theme("test-camp"), ds.DEFAULT_THEME)

    def test_double_quoted_theme_value_supported(self):
        (self.camp / "preferences" / "campaign.md").write_text(
            "---\nimage_theme: \"dark fantasy oil painting\"\n---\n")
        self.assertEqual(ds.load_theme("test-camp"), "dark fantasy oil painting")


class CloudflareRequestTest(unittest.TestCase):
    """The PROVIDERS registry: pure request builders → (url, body, headers)."""

    def test_url_shape(self):
        url, _, _ = ds.PROVIDERS["cloudflare"]["request"](
            "x", 1024, 576, 4, _ENV_DECOYS)
        self.assertTrue(url.startswith(
            "https://api.cloudflare.com/client/v4/accounts/decoy-account-id/ai/run/"))
        self.assertIn("@cf/black-forest-labs/flux-1-schnell", url)
        self.assertNotIn(DECOY_TOKEN, url)  # token only in the header

    def test_body_is_json_prompt_and_steps_only(self):
        # Cloudflare's flux-1-schnell schema (verified 2026-12-05) accepts only
        # prompt + steps; width/height/max_steps must NOT be sent.
        import json as _json
        _, body, _ = ds.PROVIDERS["cloudflare"]["request"](
            "a pier at dusk", 1024, 576, 6, _ENV_DECOYS)
        parsed = _json.loads(body.decode("utf-8"))
        self.assertEqual(parsed, {"prompt": "a pier at dusk", "steps": 6})
        self.assertNotIn("width", parsed)
        self.assertNotIn("height", parsed)
        self.assertNotIn("max_steps", parsed)

    def test_headers_carry_bearer_token_and_content_type(self):
        _, _, headers = ds.PROVIDERS["cloudflare"]["request"](
            "x", 1024, 576, 4, _ENV_DECOYS)
        self.assertEqual(headers["Authorization"], f"Bearer {DECOY_TOKEN}")
        self.assertEqual(headers["Content-Type"], "application/json")

    def test_parse_decodes_base64_image_bytes(self):
        raw = base64.b64encode(b"\x89PNG-ISH-BYTES").decode()
        data = ds.PROVIDERS["cloudflare"]["parse"](_ok_payload(b64_image=raw))
        self.assertEqual(data, b"\x89PNG-ISH-BYTES")

    def test_parse_rejects_unexpected_shape(self):
        for bad in (b"not json", b'{"result": {}}', b'{"success": false, "errors": []}',
                    b'{"result": {"image": 42}}'):
            with self.assertRaises(ds.ImageError):
                ds.PROVIDERS["cloudflare"]["parse"](bad)

    def test_ext_is_jpeg_without_content_sniffing(self):
        # FLUX schnell returns JPEG — extension is fixed, not derived.
        self.assertEqual(ds.PROVIDERS["cloudflare"]["ext"], ".jpg")

    def test_registry_is_the_only_provider_knowledge(self):
        for generic in (ds.generate, ds.fetch_image):
            src = inspect.getsource(generic)
            self.assertNotIn("cloudflare", src.lower())
            self.assertNotIn("pollinations", src.lower())
        self.assertIn("PROVIDERS", inspect.getsource(ds.generate))


class ClampSizeTest(unittest.TestCase):
    def test_default_size_passes_through(self):
        self.assertEqual(ds.clamp_size(1024, 576), (1024, 576))

    def test_overcap_scaled_down_keeping_aspect(self):
        w, h = ds.clamp_size(2048, 1152)  # area > 1024*1024
        self.assertLessEqual(w * h, 1024 * 1024)
        self.assertAlmostEqual(w / h, 2048 / 1152, places=2)

    def test_at_cap_untouched(self):
        self.assertEqual(ds.clamp_size(1024, 1024), (1024, 1024))

    def test_minimums_enforced(self):
        self.assertEqual(ds.clamp_size(1, 1), (ds.MIN_WIDTH, ds.MIN_HEIGHT))

    def test_nonpositive_clamped_to_minimum(self):
        self.assertEqual(ds.clamp_size(0, -5), (ds.MIN_WIDTH, ds.MIN_HEIGHT))


class ScenePairTest(_TmpTestCase):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(ds._ledger, "LEDGER", self.tmp / "ledger")
        p.start()
        self.addCleanup(p.stop)

    def test_same_slug_side_by_side_pairing(self):
        prompt_path, image_path = ds.scene_pair("some-campaign", "The drowned pier!")
        self.assertEqual(prompt_path.name, "the-drowned-pier.prompt.txt")
        self.assertEqual(image_path.name, "the-drowned-pier")  # ext added later
        self.assertEqual(prompt_path.parent, image_path.parent)
        self.assertEqual(prompt_path.parent.name, "dm-media")

    def test_default_name_is_timestamped(self):
        prompt_path, image_path = ds.scene_pair("some-campaign", None)
        self.assertRegex(prompt_path.name, r"^scene-\d+\.prompt\.txt$")
        self.assertRegex(image_path.name, r"^scene-\d+$")

    def test_traversal_attempts_collapse_to_slug(self):
        prompt_path, _ = ds.scene_pair("some-campaign", "../../etc/passwd")
        self.assertNotIn("/", prompt_path.name)
        self.assertEqual(prompt_path.parent.name, "dm-media")

    def test_dir_created_on_demand(self):
        ds.scene_pair("some-campaign", "p")
        self.assertTrue((self.tmp / "ledger" / "campaigns" /
                         "some-campaign" / "dm-media").is_dir())


class LoadEnvFileTest(_TmpTestCase):
    def test_missing_file_is_empty(self):
        self.assertEqual(ds.load_env_file(self.tmp / "nope.env"), {})

    def test_parses_key_value_lines(self):
        f = self.tmp / ".env.local"
        f.write_text("CLOUDFLARE_ACCOUNT_ID=abc123\n"
                     "# comment\n"
                     "\n"
                     "CLOUDFLARE_API_TOKEN = 'tok en' # trailing comment\n")
        env = ds.load_env_file(f)
        self.assertEqual(env.get("CLOUDFLARE_ACCOUNT_ID"), "abc123")
        self.assertEqual(env.get("CLOUDFLARE_API_TOKEN"), "tok en")

    def test_quoted_value_may_contain_hash(self):
        f = self.tmp / ".env.local"
        f.write_text("CLOUDFLARE_API_TOKEN='tok #2'\n")
        self.assertEqual(ds.load_env_file(f).get("CLOUDFLARE_API_TOKEN"), "tok #2")

    def test_unquoted_value_comment_is_stripped(self):
        f = self.tmp / ".env.local"
        f.write_text("CLOUDFLARE_API_TOKEN=tok # secret\n")
        self.assertEqual(ds.load_env_file(f).get("CLOUDFLARE_API_TOKEN"), "tok")


class RetryTest(_TmpTestCase):
    """fetch_image with urlopen + time.sleep mocked: no network, no real waits.
    Default discipline: ONE quick retry on transient failures only."""

    def setUp(self):
        super().setUp()
        self.sleeps = []
        p = mock.patch.object(ds.time, "sleep", side_effect=self.sleeps.append)
        p.start()
        self.addCleanup(p.stop)

    def _urlopen(self, results):
        calls = iter(results)
        def _call(req, timeout=None):
            item = next(calls)
            if isinstance(item, Exception):
                raise item  # real urlopen raises on HTTP/network errors
            return item
        return _call

    def _request(self):
        return mock.Mock(spec=["get_full_url"])

    def test_success_first_try_no_sleep(self):
        payload = ds.fetch_image(self._request(),
                                 urlopen=self._urlopen([_FakeResponse(b"json")]))
        self.assertEqual(payload, b"json")
        self.assertEqual(self.sleeps, [])

    def test_transient_500_retried_once_then_success(self):
        results = [_FakeHttpError(500), _FakeResponse(_ok_payload())]
        payload = ds.fetch_image(self._request(),
                                 urlopen=self._urlopen(results), wait_s=0)
        self.assertIn(b"image", payload)
        self.assertEqual(self.sleeps, [0])  # exactly ONE quick retry

    def test_three_transients_exhaust_the_single_retry(self):
        results = [_FakeHttpError(500)] * 3
        with self.assertRaises(ds.ImageError) as ctx:
            ds.fetch_image(self._request(), urlopen=self._urlopen(results),
                           tries=3, wait_s=0)
        self.assertIn("HTTP 500", str(ctx.exception))
        self.assertEqual(self.sleeps, [0, 0])  # never sleeps after the last try

    def test_network_error_retried(self):
        import urllib.error
        results = [urllib.error.URLError("conn refused"), _FakeResponse(b"ok")]
        payload = ds.fetch_image(self._request(), urlopen=self._urlopen(results),
                                 wait_s=0)
        self.assertEqual(payload, b"ok")
        self.assertEqual(self.sleeps, [0])

    def test_quota_429_fails_fast_no_retry(self):
        with self.assertRaises(ds.ImageError) as ctx:
            ds.fetch_image(self._request(),
                           urlopen=self._urlopen([_FakeHttpError(429)]),
                           tries=3, wait_s=0)
        self.assertIn("quota", str(ctx.exception))
        self.assertIn("00:00 UTC", str(ctx.exception))
        self.assertEqual(self.sleeps, [])

    def test_quota_insufficient_body_fails_fast(self):
        body = b'{"success": false, "errors": [{"message": "insufficient quota"}]}'
        with self.assertRaises(ds.ImageError) as ctx:
            ds.fetch_image(self._request(),
                           urlopen=self._urlopen([_FakeHttpError(400, body)]),
                           tries=3, wait_s=0)
        self.assertIn("quota", str(ctx.exception))
        self.assertEqual(self.sleeps, [])

    def test_deterministic_4xx_fails_fast_no_sleep(self):
        with self.assertRaises(ds.ImageError) as ctx:
            ds.fetch_image(self._request(),
                           urlopen=self._urlopen([_FakeHttpError(403)]),
                           tries=3, wait_s=0)
        self.assertIn("HTTP 403", str(ctx.exception))
        self.assertEqual(self.sleeps, [])

    def test_empty_body_is_retried(self):
        results = [_FakeResponse(b""), _FakeResponse(b"data")]
        payload = ds.fetch_image(self._request(), urlopen=self._urlopen(results),
                                 wait_s=0)
        self.assertEqual(payload, b"data")
        self.assertEqual(self.sleeps, [0])

    def test_http_error_body_never_leaks(self):
        results = [_FakeHttpError(500, body=b"SERVER SECRET TRACE")]
        with self.assertRaises(ds.ImageError) as ctx:
            ds.fetch_image(self._request(), urlopen=self._urlopen(results),
                           tries=1)
        self.assertNotIn("SERVER SECRET TRACE", str(ctx.exception))


class GenerateTest(_TmpTestCase):
    """generate() with urlopen mocked at the network boundary."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(ds._ledger, "LEDGER", self.tmp / "ledger")
        p.start()
        self.addCleanup(p.stop)
        self.camp = self.tmp / "ledger" / "campaigns" / "test-camp"
        self.camp.mkdir(parents=True)
        self.sleeps = []
        p2 = mock.patch.object(ds.time, "sleep", side_effect=self.sleeps.append)
        p2.start()
        self.addCleanup(p2.stop)

    def _ok(self, payload=None):
        return lambda req, timeout=None: _FakeResponse(payload or _ok_payload())

    def _media(self):
        return self.camp / "dm-media"

    def test_success_writes_image_and_prompt_pair(self):
        path = ds.generate("the pier at dusk", self.camp.name, name="scene",
                           env_values=dict(_ENV_DECOYS), urlopen=self._ok())
        self.assertEqual(path.name, "scene.jpg")  # FLUX schnell → .jpg, fixed
        raw = base64.b64encode(b"IMAGEBYTES").decode()
        path2 = ds.generate("again", self.camp.name, name="scene2",
                            env_values=dict(_ENV_DECOYS),
                            urlopen=self._ok(_ok_payload(raw)))
        self.assertEqual(path2.read_bytes(), b"IMAGEBYTES")
        prompt_file = self._media() / "scene.prompt.txt"
        self.assertTrue(prompt_file.is_file())
        self.assertIn("the pier at dusk", prompt_file.read_text())

    def test_prompt_file_written_before_provider_call(self):
        # prompt file must exist even when the service fails hard
        def _boom(req, timeout=None):
            raise _FakeHttpError(500)
        with self.assertRaises(ds.ImageError):
            ds.generate("a storm", self.camp.name, name="p",
                        env_values=dict(_ENV_DECOYS), urlopen=_boom)
        self.assertTrue((self._media() / "p.prompt.txt").is_file())
        self.assertFalse((self._media() / "p.jpg").exists())

    def test_missing_config_still_persists_prompt(self):
        with self.assertRaises(ds.ImageError) as ctx:
            ds.generate("a storm", self.camp.name, name="p",
                        env_values={}, urlopen=self._ok())
        self.assertIn("CLOUDFLARE_ACCOUNT_ID", str(ctx.exception))
        self.assertIn("CLOUDFLARE_API_TOKEN", str(ctx.exception))
        self.assertIn(".env.local", str(ctx.exception))
        self.assertTrue((self._media() / "p.prompt.txt").is_file())
        self.assertEqual(list(self._media().glob("p.*")),
                         [self._media() / "p.prompt.txt"])

    def test_prompt_carries_theme(self):
        ds.generate("a storm over the pier", self.camp.name, theme="dark fantasy",
                    name="t", env_values=dict(_ENV_DECOYS), urlopen=self._ok())
        content = (self._media() / "t.prompt.txt").read_text()
        self.assertTrue(content.startswith("dark fantasy, "))
        self.assertTrue(content.endswith(", a storm over the pier\n"))

    def test_steps_reach_the_request_body(self):
        seen = {}
        def _grab(req, timeout=None):
            seen["body"] = req.data
            return _FakeResponse(_ok_payload())
        ds.generate("x", self.camp.name, steps=7, name="s",
                    env_values=dict(_ENV_DECOYS), urlopen=_grab)
        self.assertIn(b'"steps": 7', seen["body"])

    def test_only_declared_env_keys_reach_the_request(self):
        seen = {}
        def _grab(req, timeout=None):
            seen["url"] = req.get_full_url()
            seen["headers"] = dict(req.headers)
            seen["body"] = req.data
            return _FakeResponse(_ok_payload())
        env = dict(_ENV_DECOYS)
        env["GEMINI_API_KEY"] = "other-secret"
        env["UNRELATED"] = "nope"
        ds.generate("x", self.camp.name, name="s", env_values=env,
                    urlopen=_grab)
        blob = seen["url"] + str(seen["headers"]) + seen["body"].decode()
        self.assertEqual(seen["headers"].get("Authorization"),
                         f"Bearer {DECOY_TOKEN}")
        self.assertNotIn("other-secret", blob)
        self.assertNotIn("nope", blob)

    def test_token_never_in_url(self):
        seen = {}
        def _grab(req, timeout=None):
            seen["url"] = req.get_full_url()
            return _FakeResponse(_ok_payload())
        ds.generate("x", self.camp.name, name="s",
                    env_values=dict(_ENV_DECOYS), urlopen=_grab)
        self.assertNotIn(DECOY_TOKEN, seen["url"])

    def test_empty_scene_text_is_usage_error_persisting_nothing(self):
        with self.assertRaises(ds.ImageError):
            ds.generate("   ", self.camp.name, urlopen=self._ok())
        self.assertFalse(self._media().exists())

    def test_unknown_provider_is_usage_error_persisting_nothing(self):
        with self.assertRaises(ds.ImageError) as ctx:
            ds.generate("x", self.camp.name, provider="midjourney",
                        env_values=dict(_ENV_DECOYS), urlopen=self._ok())
        self.assertIn("unknown provider", str(ctx.exception))
        self.assertFalse(self._media().exists())

    def test_steps_out_of_range_is_usage_error_persisting_nothing(self):
        for steps in (0, 9, -1):
            with self.assertRaises(ds.ImageError) as ctx:
                ds.generate("x", self.camp.name, steps=steps,
                            env_values=dict(_ENV_DECOYS), urlopen=self._ok())
            self.assertIn("--steps", str(ctx.exception))
        self.assertFalse(self._media().exists())

    def test_prompt_cap_rejected_before_fetch_and_persist(self):
        def _boom(*a, **k):
            raise AssertionError("must not fetch")
        with self.assertRaises(ds.ImageError) as ctx:
            ds.generate("x" * 5000, "some-campaign", urlopen=_boom)
        self.assertIn("too long", str(ctx.exception))


class ParseArgsTest(unittest.TestCase):
    def test_unknown_flag_rejected(self):
        with self.assertRaises(ds.ImageError) as ctx:
            ds.parse_args(["hi", "--widht", "900"])
        self.assertIn("unknown flag", str(ctx.exception))

    def test_value_flag_needs_value(self):
        with self.assertRaises(ds.ImageError):
            ds.parse_args(["--width"])

    def test_known_flags_parse(self):
        positional, flags = ds.parse_args(
            ["a pier", "--width", "640", "--steps", "6", "--stdin"])
        self.assertEqual(positional, ["a pier"])
        self.assertEqual(flags, {"--width": "640", "--steps": "6", "--stdin": True})

    def test_steps_must_be_integer(self):
        with self.assertRaises(ds.ImageError):
            ds.parse_args(["--steps", "many"])


class DrawCliTest(_TmpTestCase):
    """main() end-to-end with urlopen mocked; fixtures kept out of ledger/."""

    def setUp(self):
        super().setUp()
        camp = self.tmp / "ledger" / "campaigns" / "test-camp"
        (camp / "preferences").mkdir(parents=True)
        (camp / "campaign.md").write_text("---\nname: Test Camp\n---\n")
        (self.tmp / "ledger" / "LEDGER.md").write_text("active_campaign: test-camp\n")
        # the .env.local the script reads (decoy values, injected via load_env_file)
        self.env = dict(_ENV_DECOYS)
        p = mock.patch.object(ds._ledger, "LEDGER", self.tmp / "ledger")
        p.start()
        self.addCleanup(p.stop)
        p2 = mock.patch.object(ds, "load_env_file", return_value=self.env)
        p2.start()
        self.addCleanup(p2.stop)
        self.sleeps = []
        p3 = mock.patch.object(ds.time, "sleep", side_effect=self.sleeps.append)
        p3.start()
        self.addCleanup(p3.stop)

    def _ok(self, payload=None):
        return lambda req, timeout=None: _FakeResponse(payload or _ok_payload())

    def _media(self):
        return self.tmp / "ledger" / "campaigns" / "test-camp" / "dm-media"

    def test_success_prints_only_image_path(self):
        image = self._media() / "pier.jpg"
        with mock.patch.object(ds, "_urlopen", side_effect=self._ok()):
            code, stdout, stderr = run_main(["the drowned pier", "--name", "pier"],
                                            stdin_text="")
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertEqual(stdout.strip(), str(image))
        self.assertTrue(image.is_file())
        self.assertTrue((self._media() / "pier.prompt.txt").is_file())

    def test_prompt_path_on_stdout_when_service_fails(self):
        with mock.patch.object(ds, "_urlopen",
                               side_effect=self._ok(b'{"success": false}')):
            code, stdout, stderr = run_main(["a pier", "--name", "pier"],
                                            stdin_text="")
        self.assertEqual(code, 1)
        self.assertTrue(stdout.strip().startswith("image prompt: "))
        self.assertTrue((self._media() / "pier.prompt.txt").is_file())
        lines = [l for l in stderr.strip().splitlines() if l]
        self.assertEqual(len(lines), 1)  # one error line, never a traceback
        self.assertTrue(lines[0].startswith("image error:"))

    def test_prompt_path_on_stdout_when_retry_exhausted(self):
        def _call(req, timeout=None):
            raise _FakeHttpError(503)
        with mock.patch.object(ds, "_urlopen", side_effect=_call):
            code, stdout, stderr = run_main(["a pier", "--name", "pier"],
                                            stdin_text="")
        self.assertEqual(code, 1)
        self.assertTrue(stdout.strip().startswith("image prompt: "))
        self.assertIn("HTTP 503", stderr)

    def test_missing_config_prints_prompt_deliverable(self):
        p = mock.patch.object(ds, "load_env_file", return_value={})
        p.start()
        self.addCleanup(p.stop)
        code, stdout, stderr = run_main(["a pier", "--name", "pier"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertTrue(stdout.strip().startswith("image prompt: "))
        self.assertIn(".env.local", stderr)
        self.assertTrue((self._media() / "pier.prompt.txt").is_file())

    def test_decoy_token_never_reaches_output(self):
        def _call(req, timeout=None):
            raise _FakeHttpError(500)
        with mock.patch.object(ds, "_urlopen", side_effect=_call):
            code, stdout, stderr = run_main(["x", "--name", "s"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertNotIn(DECOY_TOKEN, stdout + stderr)
        self.assertNotIn("Bearer", stderr)

    def test_usage_error_prints_no_prompt_path(self):
        code, stdout, stderr = run_main([], stdin_text="")
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")  # usage error: nothing persisted, nothing printed
        self.assertIn("usage:", stderr)

    def test_steps_flag_reaches_provider(self):
        seen = {}
        def _grab(req, timeout=None):
            seen["body"] = req.data
            return _FakeResponse(_ok_payload())
        with mock.patch.object(ds, "_urlopen", side_effect=_grab):
            code, stdout, _ = run_main(["a pier", "--steps", "8", "--name", "s"],
                                       stdin_text="")
        self.assertEqual(code, 0)
        self.assertIn(b'"steps": 8', seen["body"])

    def test_bad_steps_value_fails_cleanly(self):
        code, stdout, stderr = run_main(["hi", "--steps", "99"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertTrue(stderr.strip().startswith("image error:"))
        self.assertFalse(self._media().exists())

    def test_unknown_campaign_fails(self):
        code, _, stderr = run_main(["hi", "--campaign", "ghost-camp"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertIn("ghost-camp", stderr)

    def test_unknown_flag_rejected_by_main(self):
        code, _, stderr = run_main(["hi", "--seed", "3"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertIn("unknown flag", stderr)

    def test_stdin_scene_text(self):
        seen = {}
        def _grab(req, timeout=None):
            seen["body"] = req.data
            return _FakeResponse(_ok_payload())
        with mock.patch.object(ds, "_urlopen", side_effect=_grab):
            code, _, _ = run_main(["--stdin"], stdin_text="scene from stdin")
        self.assertEqual(code, 0)
        import json as _json
        self.assertEqual(_json.loads(seen["body"])["prompt"],
                         ds.DEFAULT_THEME + ", scene from stdin")

    def test_multiword_positional_text_is_joined(self):
        seen = {}
        def _grab(req, timeout=None):
            seen["body"] = req.data
            return _FakeResponse(_ok_payload())
        with mock.patch.object(ds, "_urlopen", side_effect=_grab):
            code, _, _ = run_main(["The", "doors", "creak", "open."], stdin_text="")
        self.assertEqual(code, 0)
        import json as _json
        self.assertTrue(_json.loads(seen["body"])["prompt"]
                        .endswith(", The doors creak open."))

    def test_campaign_theme_override_used(self):
        camp = self.tmp / "ledger" / "campaigns" / "test-camp"
        (camp / "preferences" / "campaign.md").write_text(
            "---\nimage_theme: 'bleak nautical watercolor'\n---\n")
        seen = {}
        def _grab(req, timeout=None):
            seen["body"] = req.data
            return _FakeResponse(_ok_payload())
        with mock.patch.object(ds, "_urlopen", side_effect=_grab):
            code, _, _ = run_main(["a pier"], stdin_text="")
        self.assertEqual(code, 0)
        import json as _json
        self.assertTrue(_json.loads(seen["body"])["prompt"]
                        .startswith("bleak nautical watercolor, "))

    def test_help_prints_docstring(self):
        code, stdout, _ = run_main(["--help"], stdin_text="")
        self.assertEqual(code, 0)
        self.assertIn("draw-scene", stdout)


if __name__ == "__main__":
    unittest.main()
