"""Unit tests that need no container runtime: python3 -m unittest discover tests"""
import copy
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from sbxlib import oci, plan as P, report, runner  # noqa: E402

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
            written, rejected = oci.safe_extract(data, d)
            self.assertEqual(sorted(written), ["01-help.raw.png", "note.md"])
            self.assertEqual(sorted(os.listdir(d)), ["01-help.raw.png", "note.md"])
            self.assertEqual(len(rejected), 5)


if __name__ == "__main__":
    unittest.main()
