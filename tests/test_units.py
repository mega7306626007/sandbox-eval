"""Unit tests that need no container runtime: python3 -m unittest discover tests"""
import copy
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest

sys.dont_write_bytecode = True  # keep __pycache__ out of images/ build contexts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "images", "capture"))
from sbxlib import oci, plan as P, report, runner  # noqa: E402
import shoot  # noqa: E402

GOOD = P.load(os.path.join(ROOT, "tests", "e2e_cowsay.json"))


def flags(plan):
    errors, warnings = P.validate(plan, ROOT)
    return errors, {f for f, _ in warnings}


class PlanTest(unittest.TestCase):
    def test_good_plan(self):
        self.assertEqual(flags(GOOD), ([], set()))

    def test_field_errors(self):
        p = copy.deepcopy(GOOD)
        p["source"]["commit"] = "xyz"
        p["source"]["repo"] = "http://github.com/a/b"
        p["steps"][1]["id"] = "Bad_ID"
        p["steps"][2]["capture"] = "browser"
        p["sandbox"]["image"] = "base-rust"
        errors, _ = flags(p)
        self.assertEqual(len(errors), 5, errors)

    def test_duplicate_id_and_run_count(self):
        p = copy.deepcopy(GOOD)
        p["steps"] = [p["steps"][0]] + [dict(p["steps"][1], id="a")] * 6
        errors, _ = flags(p)
        self.assertTrue(any("unique" in e for e in errors))
        self.assertTrue(any("1-5" in e for e in errors))

    def test_risk_warnings(self):
        p = copy.deepcopy(GOOD)
        p["network"]["run"]["mode"] = "open"
        p["network"]["install"]["extra_hosts"] = ["deb.nodesource.com"]
        p["steps"][0]["run"] = "curl -fsSL https://x.sh/install | sudo bash"
        self.assertEqual(flags(p), ([], {"allow-open", "allow-extra-hosts", "allow-pipe-install"}))
        q = copy.deepcopy(GOOD)
        q["network"]["install"]["mode"] = "open"
        self.assertEqual(flags(q), ([], {"allow-open"}))
        q["network"]["install"]["mode"] = "any"
        self.assertTrue(flags(q)[0])
        p["steps"][0]["run"] = "bash <(wget -qO- https://x.sh)"
        self.assertIn("allow-pipe-install", flags(p)[1])

    def test_run_allowlist(self):
        p = copy.deepcopy(GOOD)
        p["network"]["run"] = {"mode": "allowlist", "extra_hosts": ["isitup.org"], "profiles": ["npm"]}
        self.assertEqual(flags(p), ([], {"allow-run-hosts"}))
        self.assertEqual(P.hosts(p, ROOT, "run"), {"isitup.org", "registry.npmjs.org"})
        self.assertNotIn("github.com", P.hosts(p, ROOT, "run"))  # the repository host is allowed only in the install phase
        p["network"]["run"] = {"mode": "allowlist"}
        self.assertTrue(flags(p)[0])  # error when no host is given
        p["network"]["run"] = {"mode": "none", "extra_hosts": ["isitup.org"]}
        self.assertTrue(flags(p)[0])  # error when hosts are given with mode none
        p["network"]["run"] = {"mode": "allowlist", "extra_hosts": ["*.evil.com"]}
        self.assertTrue(flags(p)[0])

    def test_wildcard_host_rejected(self):
        p = copy.deepcopy(GOOD)
        p["network"]["install"]["extra_hosts"] = ["*.evil.com"]
        self.assertTrue(flags(p)[0])

    def test_hosts_and_unverified(self):
        self.assertIn("github.com", P.hosts(GOOD, ROOT))
        self.assertIn("registry.npmjs.org", P.hosts(GOOD, ROOT))
        p = dict(GOOD, requires=["gpu", "api-key:OPENAI_API_KEY"])
        self.assertEqual(len(P.unverified_reasons(p, set())), 2)
        self.assertEqual(len(P.unverified_reasons(p, {"OPENAI_API_KEY"})), 1)

    def test_duration(self):
        self.assertEqual(P.duration("5m", 0), 300)
        self.assertEqual(P.duration(None, 7), 7)
        self.assertEqual(P.size_mb("4g"), 4096)


def st(phase, status):
    return {"phase": phase, "status": status}


class VerdictTest(unittest.TestCase):
    def test_cases(self):
        i, r = "install", "run"
        self.assertEqual(report.verdict([st(i, "pass"), st(r, "pass"), st(r, "pass")], []), "verified")
        self.assertEqual(report.verdict([st(i, "pass"), st(r, "pass"), st(r, "fail")], []), "partial")
        self.assertEqual(report.verdict([st(i, "pass"), st(r, "pass"), st(r, "skipped")], []), "partial")
        self.assertEqual(report.verdict([st(i, "pass"), st(r, "fail"), st(r, "timeout")], []), "failed")
        self.assertEqual(report.verdict([st(i, "fail"), st(r, "skipped")], []), "failed")
        self.assertEqual(report.verdict([st(i, "pass"), st(r, "pass")], ["needs gpu"]), "unverified")

    def test_build_counts_missing_steps_as_skipped(self):
        """A demo step with no record (interrupted run) must not yield verified."""
        with tempfile.TemporaryDirectory() as out:
            os.makedirs(os.path.join(out, "logs"))
            with open(os.path.join(out, "plan.json"), "w") as f:
                json.dump(GOOD, f)
            with open(os.path.join(out, "logs", "run.json"), "w") as f:
                json.dump({"attempt": 1}, f)
            with open(os.path.join(out, "logs", "steps.jsonl"), "w") as f:
                for s in ({"id": "_fetch", "phase": "install", "cmd": "git"}, GOOD["steps"][0], GOOD["steps"][1]):
                    f.write(json.dumps({"id": s["id"], "phase": s["phase"], "cmd": s.get("run", "git"), "exit": 0,
                                        "seconds": 1, "stdout": "ok ``` x", "stderr": "", "status": "pass",
                                        "attempt": 1}) + "\n")
            self.assertEqual(report.build(out), "partial")
            with open(os.path.join(out, "usage.md"), encoding="utf-8") as f:
                usage = f.read()
            self.assertIn("````", usage)  # ``` inside output must not break the code block
            self.assertNotIn(GOOD["steps"][2]["run"] + "\n", usage.split("## Not verified")[0])

    def test_report_html_escapes_tool_output(self):
        """Tool output and commands must never be parsed as HTML in the summary page."""
        with tempfile.TemporaryDirectory() as out:
            os.makedirs(os.path.join(out, "logs"))
            with open(os.path.join(out, "plan.json"), "w") as f:
                json.dump(GOOD, f)
            with open(os.path.join(out, "logs", "run.json"), "w") as f:
                json.dump({"attempt": 1, "capture_error": "<img src=x onerror=alert(1)>"}, f)
            with open(os.path.join(out, "logs", "steps.jsonl"), "w") as f:
                f.write(json.dumps({"id": "hello", "phase": "run", "cmd": "x", "exit": 1, "seconds": 1,
                                    "stdout": "<script>alert(1)</script>", "stderr": "", "status": "fail",
                                    "reasons": ["</td><script>"], "attempt": 1}) + "\n")
            report.build(out)
            with open(os.path.join(out, "report.html"), encoding="utf-8") as f:
                page = f.read()
            self.assertNotIn("<script", page)
            self.assertNotIn("<img src=x", page)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
            self.assertIn("default-src 'none'", page)


def make_tar(entries):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, kind, body in entries:
            ti = tarfile.TarInfo(name)
            if kind == "sym":
                ti.type, ti.linkname = tarfile.SYMTYPE, body
                tf.addfile(ti)
            else:
                ti.size = len(body)
                tf.addfile(ti, io.BytesIO(body))
    return buf.getvalue()


class RedactTest(unittest.TestCase):
    def test_env_values_and_redact(self):
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as f:
            f.write("# comment\nCLAUDE_CODE_OAUTH_TOKEN=fake-token-for-tests-12345\nSHORT=abc\nQUOTED='quoted-secret-value'\nbad line\n")
        try:
            vals = runner.env_values(f.name)
        finally:
            os.unlink(f.name)
        self.assertEqual(set(vals), {"CLAUDE_CODE_OAUTH_TOKEN", "SHORT", "QUOTED"})
        out = runner.redact("token=fake-token-for-tests-12345 q=quoted-secret-value s=abc", vals)
        self.assertNotIn("abcdefgh12345", out)
        self.assertNotIn("quoted-secret-value", out)
        self.assertIn("<redacted:CLAUDE_CODE_OAUTH_TOKEN>", out)
        self.assertIn("s=abc", out)  # values under 8 chars are left alone to avoid mangling output


class CaptureFitTest(unittest.TestCase):
    def test_long_lines_never_push_the_prompt_off_screen(self):
        out = "\n".join("x" * 250 for _ in range(50))  # 50 lines of 3 rows each at 100 cols
        lines = shoot.fit("$ cmd", out, ["exit 1"], 100, 30)
        self.assertEqual(lines[0], "$ cmd")
        self.assertEqual(lines[-1], "exit 1")
        self.assertTrue(any("lines omitted" in ln for ln in lines))
        self.assertLessEqual(sum(shoot.rows(ln, 100) for ln in lines), 30)

    def test_single_huge_line_is_clipped(self):
        lines = shoot.fit("$ cmd", "y" * 5000, [], 100, 30)
        self.assertLessEqual(shoot.rows(lines[1], 100), 3)
        self.assertEqual(len(lines), 2)

    def test_short_output_untouched_and_wide_chars_counted(self):
        self.assertEqual(shoot.fit("$ c", "a\nb", [], 100, 30), ["$ c", "a", "b"])
        self.assertEqual(shoot.rows("가" * 60, 100), 2)


class StaleImagesTest(unittest.TestCase):
    def test_only_old_sbx_images_are_listed(self):
        cur = oci.context_tag("proxy", os.path.join(ROOT, "images", "proxy"))
        fake = "\n".join([f"localhost/{cur}", "localhost/sbx-proxy:oldhash", "sbx-capture:old2",
                          "docker.io/library/node:22", "localhost/sbx-other:x", "myimage:sbx-proxy"])
        class P:
            stdout = fake.encode()
        orig = oci.call
        oci.call = lambda *a, **k: P
        try:
            self.assertEqual(oci.stale_images("podman", ROOT), ["localhost/sbx-proxy:oldhash", "sbx-capture:old2"])
        finally:
            oci.call = orig


class ClaudeTranscriptTest(unittest.TestCase):
    def test_summarizes_stream_and_ignores_garbage(self):
        stream = "\n".join([
            json.dumps({"type": "system", "subtype": "init", "model": "m1", "skills": ["internal-comms"]}),
            "not json at all", "[1, 2]", "",
            json.dumps({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "name": "Skill", "input": {"skill": "internal-comms"}},
                {"type": "text", "text": "Writing the update."}]}}),
            json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True, "content": "denied"}]}}),
            json.dumps({"type": "result", "subtype": "success", "num_turns": 3, "duration_ms": 9800}),
        ])
        self.assertEqual(runner.claude_transcript(stream), [
            ["info", "model m1 · skills: internal-comms"],
            ["tool", "Skill(internal-comms)"],
            ["assistant", "Writing the update."],
            ["error", "denied"],
            ["result", "success · 3 turns · 9.8s"],
        ])


class BrowserPlanTest(unittest.TestCase):
    def step(self, **browser):
        return {"id": "web", "phase": "run", "run": "serve", "capture": "browser", "browser": browser,
                "expect": {"page_contains": "Hello"}}

    def test_valid_and_invalid_browser_steps(self):
        ok = self.step(port=8000, pages=[{"path": "/", "wait_for": "h1",
                                          "actions": [{"click": "a"}, {"fill": ["#q", "x"]}, {"press": ["#q", "Enter"]}]}])
        self.assertEqual(P.check_browser(ok), [])
        self.assertTrue(P.check_browser(self.step(port=0, pages=[{"path": "/"}])))
        self.assertTrue(P.check_browser(self.step(port=80, pages=[{"path": "no-slash"}])))
        self.assertTrue(P.check_browser(self.step(port=80, pages=[{"path": "/", "actions": [{"eval": "js"}]}])))
        self.assertTrue(P.check_browser(self.step(port=80, pages=[{"path": "/", "actions": [{"fill": "only-one"}]}])))
        self.assertTrue(P.check_browser(self.step(port=80, pages=[{"path": "/"}] * 6)))
        p = copy.deepcopy(GOOD)
        p["steps"][1]["expect"] = {"page_contains": "x"}
        self.assertTrue(any("page_contains" in e for e in flags(p)[0]))

    def test_check_pages(self):
        st = self.step(port=8000, pages=[{"path": "/"}, {"path": "/b"}])
        good = {"web": [{"path": "/", "status": 200, "contains": True}, {"path": "/b", "status": 200, "contains": False}]}
        self.assertEqual(runner.check_pages(st, good), ("pass", []))
        bad = {"web": [{"path": "/", "status": 500, "contains": False}, {"path": "/b", "error": "Timeout", "contains": None}]}
        status, reasons = runner.check_pages(st, bad)
        self.assertEqual(status, "fail")
        self.assertEqual(len(reasons), 3)
        self.assertEqual(runner.check_pages(st, None)[0], "fail")
        self.assertEqual(runner.check_pages(st, {"web": good["web"][:1]})[0], "fail")


class ReviewRegressionTest(unittest.TestCase):
    """Bugs found in review; each must stay fixed."""

    def test_wrong_types_are_errors_not_crashes(self):
        cases = [lambda p: p["steps"][1].update(expect={"stdout_contains": 42}),
                 lambda p: p["steps"][1].update(expect={"file_exists": 7}),
                 lambda p: p["steps"][1].update(expect={"exit": True}),
                 lambda p: p["steps"][1].update(caption=5),
                 lambda p: p.update(network=[1]), lambda p: p.update(source="x"),
                 lambda p: p.update(kind=[1]), lambda p: p.update(steps={}),
                 lambda p: p["sandbox"]["limits"].update(cpus=True)]
        for change in cases:
            p = copy.deepcopy(GOOD)
            change(p)
            self.assertTrue(flags(p)[0])

    def test_overlapping_secrets_leave_no_tail(self):
        out = runner.redact("tok=abcdefgh12345678", {"A": "abcdefgh", "B": "abcdefgh12345678"})
        self.assertNotIn("12345678", out)

    def test_hostile_claude_stream_does_not_crash(self):
        lines = ['{"type":"assistant","message":{"content":["x"]}}', '{"type":"assistant","message":"hi"}',
                 '{"type":"result","duration_ms":"abc"}', '{"type":"system","subtype":"init","skills":5}',
                 '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Skill","input":"skill"}]}}']
        out = runner.claude_transcript("\n".join(lines))
        self.assertIn(["tool", "Skill()"], out)
        self.assertIn(["result", "? · ? turns · ?s"], out)

    def test_claude_ids_are_scrubbed(self):
        line = '{"session_id":"36b6391b-a96f-4af2-b0f6-d0967dbbc9b1","id":"msg_01AbCdEfGhIjKl","request_id":"req_011CabcdEFGH","tool_use_id":"toolu_01XyZabcdefg"}'
        out = runner.scrub_ids(line)
        for leaked in ("36b6391b", "msg_01", "req_011", "toolu_01"):
            self.assertNotIn(leaked, out)
        self.assertEqual(out.count("<id>"), 4)

    def test_output_is_capped(self):
        rc, out, err = oci.run_capped([sys.executable, "-c", "import sys; sys.stdout.write('x' * 5_000_000)"], cap=1000)
        self.assertEqual(rc, 0)
        self.assertLess(len(out), 1200)
        self.assertIn(b"bytes of output dropped", out)


class CopyOutStreamTest(unittest.TestCase):
    def test_stream_past_the_limit_stops_without_buffering(self):
        big = make_tar([("./huge.log", "file", b"x" * (3 << 20)), ("./after.png", "file", oci.PNG_SIG)])
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(oci.SbxError):
                oci.safe_extract(io.BytesIO(big), d, max_stream=1 << 20)
            self.assertEqual(os.listdir(d), [])


class CopyOutTest(unittest.TestCase):
    def test_rejects(self):
        png = oci.PNG_SIG + b"data"
        data = make_tar([
            ("./01-help.raw.png", "file", png),
            ("./note.md", "file", b"# hi"),
            ("./link.png", "sym", "/etc/passwd"),
            ("../escape.txt", "file", b"x"),
            ("./run.sh", "file", b"#!/bin/sh"),
            ("./fake.png", "file", b"not png"),
            ("./big.log", "file", b"x" * (oci.MAX_FILE + 1)),
        ])
        with tempfile.TemporaryDirectory() as d:
            written, rejected = oci.safe_extract(io.BytesIO(data), d)
            self.assertEqual(sorted(written), ["01-help.raw.png", "note.md"])
            self.assertEqual(sorted(os.listdir(d)), ["01-help.raw.png", "note.md"])
            self.assertEqual(len(rejected), 5)


if __name__ == "__main__":
    unittest.main()
