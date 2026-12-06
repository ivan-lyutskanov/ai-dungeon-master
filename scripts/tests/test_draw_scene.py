#!/usr/bin/env python3
"""Tests for scripts/draw-scene.py (ticket #16) — Python 3 stdlib only.

Run:  python3 -m unittest discover -s scripts/tests -t scripts/tests
      (from the repo root; or -s/-t with absolute paths from anywhere)

No network: every urllib call is mocked. This script needs NO key and NEVER
reads .env.local — a test below guards that hermeticity by asserting the
script source contains no env-file loading at all.
"""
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


def run_main(argv, stdin_text=None):
    """Call ds.main() with argv/stdin stubbed; return (exit_code, out, err)."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(ds.sys, "argv", ["draw-scene.py", *argv]), \
         mock.patch.object(ds.sys, "stdin", new=io.StringIO(stdin_text or "")) as fake_in, \
         mock.patch.object(ds.sys.stdin, "isatty", return_value=True), \
         redirect_stdout(out), redirect_stderr(err):
        code = ds.main()
    return code, out.getvalue(), err.getvalue()


def _composed_prompt(url):
    """Decode the prompt portion of a Pollinations request URL (tests)."""
    from urllib.parse import unquote
    return unquote(url.split("/prompt/", 1)[1].split("?", 1)[0])


class _FakeHeaders(dict):
    """Just enough of http.client's message headers for fetch_image."""
    def get_content_type(self):
        return self["Content-Type"].split(";")[0].strip()


class _FakeResponse:
    """urlopen stand-in: yields bytes with a Content-Type header."""
    def __init__(self, data=b"fake-jpeg-bytes", content_type="image/jpeg"):
        self._data = data
        self.headers = _FakeHeaders({"Content-Type": content_type})

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _FakeHttpError(OSError):
    """Minimal shape of urllib.error.HTTPError that fetch_image categorizes
    (real HTTPError carries .code/.reason and subclasses URLError→OSError;
    the body is never echoed)."""
    def __init__(self, code, body=""):
        super().__init__(code)
        self.code = code
        self.body = body
        self.reason = "service says no"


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


class RequestBuilderTest(unittest.TestCase):
    """The PROVIDERS registry: pure request builders, (url, params) out."""

    def test_prompt_is_url_encoded_in_path(self):
        url, params = ds.PROVIDERS["pollinations"]["request"](
            "The lighthouse flickers: go/see?", 768, 432, None)
        self.assertTrue(url.startswith("https://image.pollinations.ai/prompt/"))
        path_part = url.split("/prompt/", 1)[1]
        self.assertNotIn(" ", path_part)
        self.assertNotIn(":", path_part)
        self.assertNotIn("/", path_part)
        self.assertIn("%20", path_part)  # spaces encoded

    def test_url_encoding_round_trips(self):
        prompt = "weird & chars ?=+%/ 'quotes' ä"
        url, _ = ds.PROVIDERS["pollinations"]["request"](prompt, 768, 432, None)
        from urllib.parse import unquote
        self.assertEqual(unquote(url.split("/prompt/", 1)[1]), prompt)

    def test_default_query_params(self):
        url, params = ds.PROVIDERS["pollinations"]["request"]("x", 768, 432, None)
        self.assertEqual(params["width"], 768)
        self.assertEqual(params["height"], 432)
        self.assertEqual(params["nologo"], "true")
        self.assertNotIn("seed", params)

    def test_seed_param_when_given(self):
        _, params = ds.PROVIDERS["pollinations"]["request"]("x", 768, 432, 42)
        self.assertEqual(params["seed"], 42)

    def test_registry_is_the_only_provider_knowledge(self):
        src = inspect.getsource(ds.build_request)
        self.assertNotIn("pollinations", src)  # generic path never names the provider
        self.assertIn("PROVIDERS", inspect.getsource(ds.build_request))


class ClampSizeTest(unittest.TestCase):
    def test_default_size_passes_through(self):
        self.assertEqual(ds.clamp_size(768, 432), (768, 432))

    def test_overcap_scaled_down_keeping_aspect(self):
        w, h = ds.clamp_size(1600, 900)  # area 1440000 > 768*768
        self.assertLessEqual(w * h, 768 * 768)
        self.assertAlmostEqual(w / h, 1600 / 900, places=2)

    def test_at_cap_untouched(self):
        self.assertEqual(ds.clamp_size(768, 768), (768, 768))

    def test_minimums_enforced(self):
        self.assertEqual(ds.clamp_size(1, 1), (ds.MIN_WIDTH, ds.MIN_HEIGHT))

    def test_nonpositive_clamped_to_minimum(self):
        self.assertEqual(ds.clamp_size(0, -5), (ds.MIN_WIDTH, ds.MIN_HEIGHT))


class ExtForContentTypeTest(unittest.TestCase):
    def test_known_types(self):
        self.assertEqual(ds.ext_for_content_type("image/jpeg"), ".jpg")
        self.assertEqual(ds.ext_for_content_type("image/png"), ".png")
        self.assertEqual(ds.ext_for_content_type("image/webp"), ".webp")
        self.assertEqual(ds.ext_for_content_type("image/gif"), ".gif")

    def test_charset_suffix_ignored(self):
        self.assertEqual(ds.ext_for_content_type("image/jpeg; charset=binary"),
                         ".jpg")

    def test_unknown_type_defaults_to_jpg(self):
        self.assertEqual(ds.ext_for_content_type("image/x-fancy"), ".jpg")
        self.assertEqual(ds.ext_for_content_type(""), ".jpg")


class ScenePathTest(_TmpTestCase):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(ds._ledger, "LEDGER", self.tmp / "ledger")
        p.start()
        self.addCleanup(p.stop)

    def test_explicit_name_is_slugified_with_ext(self):
        p = ds.scene_path("some-campaign", "The drowned pier!", ".png")
        self.assertEqual(p.name, "the-drowned-pier.png")
        self.assertEqual(p.parent.name, "dm-media")

    def test_default_name_is_timestamped(self):
        p = ds.scene_path("some-campaign", None, ".jpg")
        self.assertRegex(p.name, r"^scene-\d+\.jpg$")
        self.assertEqual(p.parent.name, "dm-media")

    def test_traversal_attempts_collapse_to_slug(self):
        p = ds.scene_path("some-campaign", "../../etc/passwd", ".jpg")
        self.assertNotIn("/", p.name)
        self.assertEqual(p.parent.name, "dm-media")


class RetryTest(_TmpTestCase):
    """fetch_image with urlopen + time.sleep mocked: no network, no real waits."""

    # local aliases keep the test readable
    _HttpErrorLike = _FakeHttpError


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

    def test_success_first_try_no_sleep(self):
        body, ctype = ds.fetch_image("https://x/prompt/hi", {"a": 1},
                                     urlopen=self._urlopen([_FakeResponse()]))
        self.assertEqual(body, b"fake-jpeg-bytes")
        self.assertEqual(ctype, "image/jpeg")
        self.assertEqual(self.sleeps, [])

    def test_retries_spaced_by_wait_seconds(self):
        results = [_FakeHttpError(429), _FakeHttpError(503), _FakeResponse()]
        with mock.patch.object(ds, "RETRY_MAX", 3):
            body, _ = ds.fetch_image("https://x/p", {}, urlopen=self._urlopen(results))
        self.assertEqual(body, b"fake-jpeg-bytes")
        self.assertEqual(self.sleeps, [ds.RETRY_WAIT_S, ds.RETRY_WAIT_S])

    def test_exhausted_retries_raise_imageerror(self):
        results = [_FakeHttpError(429)] * 3
        with mock.patch.object(ds, "RETRY_MAX", 3):
            with self.assertRaises(ds.ImageError) as ctx:
                ds.fetch_image("https://x/p", {}, urlopen=self._urlopen(results))
        self.assertIn("rate limited", str(ctx.exception))
        self.assertEqual(self.sleeps, [ds.RETRY_WAIT_S, ds.RETRY_WAIT_S])  # never after last try
        self.assertTrue(hasattr(ctx.exception, "fallback_url"))  # ready-made URL attached
        self.assertIn("https://x/p", ctx.exception.fallback_url)

    def test_deterministic_4xx_fails_fast_no_sleep(self):
        results = [_FakeHttpError(404)]
        with mock.patch.object(ds, "RETRY_MAX", 3):
            with self.assertRaises(ds.ImageError) as ctx:
                ds.fetch_image("https://x/p", {}, urlopen=self._urlopen(results))
        self.assertEqual(self.sleeps, [])  # no 15 s waits for deterministic 4xx
        self.assertTrue(hasattr(ctx.exception, "fallback_url"))

    def test_empty_body_is_retried(self):
        results = [_FakeResponse(data=b""), _FakeResponse()]
        with mock.patch.object(ds, "RETRY_MAX", 2):
            body, _ = ds.fetch_image("https://x/p", {}, urlopen=self._urlopen(results))
        self.assertEqual(body, b"fake-jpeg-bytes")
        self.assertEqual(self.sleeps, [ds.RETRY_WAIT_S])

    def test_http_error_never_leaks_raw_body(self):
        results = [_FakeHttpError(500, body="SERVER SECRET TRACE")]
        with mock.patch.object(ds, "RETRY_MAX", 1):
            with self.assertRaises(ds.ImageError) as ctx:
                ds.fetch_image("https://x/p", {}, urlopen=self._urlopen(results))
        self.assertNotIn("SERVER SECRET TRACE", str(ctx.exception))


class PromptCapTest(_TmpTestCase):
    def test_oversized_scene_rejected_before_fetch(self):
        with mock.patch.object(ds, "fetch_image",
                               side_effect=AssertionError("must not fetch")):
            with self.assertRaises(ds.ImageError) as ctx:
                ds.generate("x" * 5000, "some-campaign")
        self.assertIn("too long", str(ctx.exception))


class GenerateTest(_TmpTestCase):
    """generate() with fetch mocked at the urlopen boundary."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(ds._ledger, "LEDGER", self.tmp / "ledger")
        p.start()
        self.addCleanup(p.stop)
        self.camp = self.tmp / "ledger" / "campaigns" / "test-camp"
        self.camp.mkdir(parents=True)

    def _ok(self, data=b"IMGDATA", ctype="image/png"):
        return lambda req, timeout=None: _FakeResponse(data, ctype)

    def test_success_writes_file_and_returns_path(self):
        path = ds.generate("the pier at dusk", self.camp.name, name="scene",
                           urlopen=self._ok())
        self.assertEqual(path.name, "scene.png")  # ext from image/png content type
        self.assertTrue(path.is_file())
        self.assertEqual(path.read_bytes(), b"IMGDATA")

    def test_extension_comes_from_content_type(self):
        path = ds.generate("x", self.camp.name, name="scene",
                           urlopen=self._ok(ctype="image/webp"))
        self.assertEqual(path.suffix, ".webp")

    def test_prompt_carries_theme_into_url(self):
        seen = {}
        def _grab(req, timeout=None):
            seen["url"] = getattr(req, "full_url", req)
            return _FakeResponse()
        ds.generate("a storm over the pier", self.camp.name, theme="dark fantasy",
                    name="s", urlopen=_grab)
        from urllib.parse import unquote
        path_part = seen["url"].split("/prompt/", 1)[1].split("?", 1)[0]
        self.assertEqual(unquote(path_part), "dark fantasy, a storm over the pier")

    def test_empty_scene_text_is_imageerror(self):
        with self.assertRaises(ds.ImageError):
            ds.generate("   ", self.camp.name, urlopen=self._ok())

    def test_unknown_provider_is_imageerror(self):
        with self.assertRaises(ds.ImageError) as ctx:
            ds.generate("x", self.camp.name, provider="midjourney",
                        urlopen=self._ok())
        self.assertIn("unknown provider", str(ctx.exception))

    def test_no_env_or_secrets_touched(self):
        # the script has no env-file machinery at all (needs no key)
        src = inspect.getsource(ds)
        self.assertNotIn("load_env_file", src)
        self.assertNotIn("os.environ", src)
        self.assertNotIn("GEMINI_API_KEY", src)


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
            ["a pier", "--width", "640", "--seed", "7", "--stdin"])
        self.assertEqual(positional, ["a pier"])
        self.assertEqual(flags, {"--width": "640", "--seed": "7", "--stdin": True})

    def test_width_must_be_integer(self):
        with self.assertRaises(ds.ImageError):
            ds.parse_args(["--width", "big"])


class DrawCliTest(_TmpTestCase):
    """main() end-to-end with urlopen mocked; fixtures kept out of ledger/."""

    def setUp(self):
        super().setUp()
        camp = self.tmp / "ledger" / "campaigns" / "test-camp"
        (camp / "preferences").mkdir(parents=True)
        (camp / "campaign.md").write_text("---\nname: Test Camp\n---\n")
        (self.tmp / "ledger" / "LEDGER.md").write_text("active_campaign: test-camp\n")
        # a decoy .env.local that the script must NEVER read (needs no key)
        (self.tmp / ".env.local").write_text("GEMINI_API_KEY=decoy-secret\n")
        p = mock.patch.object(ds._ledger, "LEDGER", self.tmp / "ledger")
        p.start()
        self.addCleanup(p.stop)
        self.sleeps = []
        p2 = mock.patch.object(ds.time, "sleep", side_effect=self.sleeps.append)
        p2.start()
        self.addCleanup(p2.stop)
        # the unpatched fetch_image, for helpers that must call the real thing
        self._real_fetch = ds.fetch_image

    def _ok(self, data=b"IMGDATA", ctype="image/jpeg"):
        return lambda req, timeout=None: _FakeResponse(data, ctype)

    def test_success_prints_only_image_path(self):
        out = self.tmp / "ledger" / "campaigns" / "test-camp" / "dm-media" / "pier.jpg"
        with mock.patch.object(ds, "fetch_image", side_effect=lambda *a, **k: (b"I", "image/jpeg")):
            code, stdout, stderr = run_main(["the drowned pier", "--name", "pier"],
                                            stdin_text="")
        self.assertEqual(code, 0)
        self.assertEqual(stdout.strip(), str(out))
        self.assertTrue(out.is_file())
        self.assertEqual(out.read_bytes(), b"I")

    def test_success_uses_real_fetch_and_writes_bytes(self):
        with mock.patch.object(ds, "_urlopen", side_effect=self._ok()) as opener:
            code, stdout, _ = run_main(["a pier", "--name", "pier"], stdin_text="")
        self.assertEqual(code, 0)
        path = Path(stdout.strip())
        self.assertEqual(path.read_bytes(), b"IMGDATA")
        self.assertTrue(opener.called)

    def _fetch_exhausted(self, url, params, **kw):
        """Simulate fetch_image exhaustion through the REAL retry machinery, so
        the raised ImageError carries a genuine fallback_url attribute. Calls
        the UNPATCHED fetch_image (patching ds.fetch_image is what dispatches
        here — calling it again would recurse)."""
        return self._real_fetch(url, params, tries=1, wait_s=0,
                                urlopen=self._fail(_FakeHttpError(429)))

    def _fail(self, exc):
        def _call(req, timeout=None):
            raise exc
        return _call

    def test_fallback_url_on_stdout_when_all_retries_fail(self):
        with mock.patch.object(ds, "fetch_image", side_effect=self._fetch_exhausted):
            code, stdout, stderr = run_main(["a pier", "--name", "pier"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertTrue(stdout.strip().startswith("image fallback: https://image.pollinations.ai/prompt/"))
        lines = [l for l in stderr.strip().splitlines() if l]
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("image error:"))

    def test_fallback_url_encodes_scene_text_and_theme(self):
        with mock.patch.object(ds, "fetch_image", side_effect=self._fetch_exhausted):
            code, stdout, _ = run_main(["the pier & stairs"], stdin_text="")
        self.assertEqual(code, 1)
        url = stdout.strip().split("image fallback: ", 1)[1]
        self.assertIn("the%20pier%20%26%20stairs", url)  # scene text, path-encoded
        self.assertIn("width=768", url)                  # query-encoded params
        self.assertIn("nologo=true", url)
        self.assertTrue(url.startswith("https://image.pollinations.ai/prompt/"))

    def test_usage_error_prints_no_fallback_url(self):
        code, stdout, stderr = run_main([], stdin_text="")
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")  # usage error: no dangling fallback URL
        self.assertIn("usage:", stderr)

    def test_fetch_error_without_fallback_url_prints_no_fallback(self):
        with mock.patch.object(ds, "fetch_image",
                               side_effect=ds.ImageError("boom")):
            code, stdout, _ = run_main(["x"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")

    def test_seed_zero_is_a_real_pinned_seed(self):
        seen = {}
        def _capture(url, params, **kw):
            seen["url"], seen["params"] = url, params
            return (b"IMGDATA", "image/jpeg")
        with mock.patch.object(ds, "fetch_image", side_effect=_capture):
            code, _, _ = run_main(["a pier", "--seed", "0"], stdin_text="")
        self.assertEqual(code, 0)
        self.assertEqual(seen["params"].get("seed"), 0)

    def test_decoy_env_secret_never_reaches_output(self):
        with mock.patch.object(ds, "fetch_image", side_effect=self._fetch_exhausted):
            code, stdout, stderr = run_main(["x"], stdin_text="")
        self.assertNotIn("decoy-secret", stdout + stderr)

    def test_retry_lines_go_to_stderr_not_stdout(self):
        resp_iter = iter([_FakeHttpError(429), _FakeResponse()])
        def _call(req, timeout=None):
            item = next(resp_iter)
            if isinstance(item, Exception):
                raise item
            return item
        with mock.patch.object(ds, "_urlopen", side_effect=_call):
            code, stdout, stderr = run_main(["a pier", "--name", "p"], stdin_text="")
        self.assertEqual(code, 0)
        self.assertEqual(stdout.strip().count("\n"), 0)  # only the path
        self.assertIn("image retry:", stderr)

    def test_stdin_scene_text(self):
        with mock.patch.object(ds, "fetch_image", side_effect=lambda *a, **k: (b"I", "image/jpeg")) as fetch:
            code, _, _ = run_main(["--stdin"], stdin_text="scene from stdin")
        self.assertEqual(code, 0)
        composed = _composed_prompt(fetch.call_args.args[0])
        self.assertTrue(composed.endswith(", scene from stdin"))

    def test_multiword_positional_text_is_joined(self):
        with mock.patch.object(ds, "fetch_image", side_effect=lambda *a, **k: (b"I", "image/jpeg")) as fetch:
            code, _, _ = run_main(["The", "doors", "creak", "open."], stdin_text="")
        self.assertEqual(code, 0)
        self.assertTrue(_composed_prompt(fetch.call_args.args[0])
                        .endswith(", The doors creak open."))

    def test_campaign_theme_override_used(self):
        camp = self.tmp / "ledger" / "campaigns" / "test-camp"
        (camp / "preferences" / "campaign.md").write_text(
            "---\nimage_theme: 'bleak nautical watercolor'\n---\n")
        with mock.patch.object(ds, "fetch_image", side_effect=lambda *a, **k: (b"I", "image/jpeg")) as fetch:
            code, _, _ = run_main(["a pier"], stdin_text="")
        self.assertEqual(code, 0)
        self.assertTrue(_composed_prompt(fetch.call_args.args[0])
                        .startswith("bleak nautical watercolor, "))

    def test_no_scene_text_usage_error(self):
        code, _, stderr = run_main([], stdin_text="")
        self.assertEqual(code, 1)
        self.assertIn("usage", stderr)

    def test_unknown_flag_rejected_by_main(self):
        code, _, stderr = run_main(["hi", "--heigh", "432"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertIn("unknown flag", stderr)

    def test_unknown_campaign_fails(self):
        code, _, stderr = run_main(["hi", "--campaign", "ghost-camp"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertIn("ghost-camp", stderr)

    def test_bad_width_value_fails_cleanly(self):
        code, _, stderr = run_main(["hi", "--width", "abc"], stdin_text="")
        self.assertEqual(code, 1)
        self.assertTrue(stderr.strip().startswith("image error:"))

    def test_help_prints_docstring(self):
        code, stdout, _ = run_main(["--help"], stdin_text="")
        self.assertEqual(code, 0)
        self.assertIn("draw-scene", stdout)


if __name__ == "__main__":
    unittest.main()
