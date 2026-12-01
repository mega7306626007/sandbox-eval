"""steps.jsonl + run.json -> report.json, usage.md, report.html. The verdict comes only from expect results."""
import html
import json
import os
import re

EXIT = {"verified": 0, "partial": 1, "failed": 1, "unverified": 3}
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b[@-Z\\-_]")


def strip_ansi(s):
    return ANSI.sub("", s).replace("\r\n", "\n").replace("\r", "\n")


def read_steps(out):
    path = os.path.join(out, "logs", "steps.jsonl")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def last_attempt(out):
    return max((r.get("attempt", 1) for r in read_steps(out)), default=0)


def verdict(steps, unverified):
    """steps: [{phase, status}] for every planned step (skipped when there is no record)."""
    if unverified:
        return "unverified"
    inst = [s for s in steps if s["phase"] == "install"]
    run = [s for s in steps if s["phase"] == "run"]
    if any(s["status"] != "pass" for s in inst):
        return "failed"
    passed = sum(s["status"] == "pass" for s in run)
    if passed == len(run):
        return "verified"
    return "failed" if passed == 0 else "partial"


def _fence(text):
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    return "`" * max(3, longest + 1)


def _block(lang, text):
    f = _fence(text)
    return f"{f}{lang}\n{text}\n{f}"


def _output(rec):
    return strip_ansi((rec.get("stdout") or "") + (rec.get("stderr") or "")).strip("\n")


def _net(phase, default):
    mode = phase.get("mode", default)
    if mode != "allowlist":
        return mode
    return "allowlist:" + ",".join((phase.get("profiles") or []) + (phase.get("extra_hosts") or []))


def build(out):
    with open(os.path.join(out, "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    with open(os.path.join(out, "logs", "run.json"), encoding="utf-8") as f:
        meta = json.load(f)
    att = meta["attempt"]
    recs = {r["id"]: r for r in read_steps(out) if r.get("attempt") == att}
    shots_dir = os.path.join(out, "shots")
    shots = sorted(os.listdir(shots_dir)) if os.path.isdir(shots_dir) else []

    order = [{"id": "_fetch", "phase": "install", "run": "(fetch repository)"}] + plan["steps"]
    steps = []
    for s in order:
        r = recs.get(s["id"], {})
        e = {"id": s["id"], "phase": s["phase"], "status": r.get("status", "skipped")}
        if r:
            e.update(exit=r["exit"], seconds=r["seconds"])
        if r.get("reasons"):
            e["reasons"] = r["reasons"]
        if s.get("caption"):
            e["caption"] = s["caption"]
        sh = [f"shots/{f}" for f in shots if re.fullmatch(rf"\d+-{re.escape(s['id'])}(\.p\d+)?\.\w+\.png", f)]
        if sh:
            e["shots"] = sh
        steps.append(e)

    unverified = meta.get("unverified") or []
    v = verdict(steps, unverified)
    run = [s for s in steps if s["phase"] == "run"]
    n_pass = sum(s["status"] == "pass" for s in run)
    if v == "unverified":
        summary = "not run: " + ", ".join(unverified)
    elif any(s["status"] != "pass" for s in steps if s["phase"] == "install"):
        summary = "install phase failed, demo steps not run"
    else:
        summary = f"install passed, {n_pass} of {len(run)} demo steps passed"

    src = plan["source"]
    net = plan.get("network") or {}
    report = {
        "schema": "sandbox-eval/report/v1",
        "source": {k: src.get(k) for k in ("repo", "commit", "license")},
        "environment": meta.get("environment"),
        "verdict": v,
        "summary": summary,
        "steps": steps,
        "unverified": unverified,
        "network": {
            "install": _net(net.get("install") or {}, "allowlist"),
            "run": _net(net.get("run") or {}, "none"),
        },
        "attempts": att,
        "plan_changes": meta.get("plan_changes", []),
        "rejected_files": meta.get("rejected_files", []),
        "capture_error": meta.get("capture_error"),
        "error": meta.get("error"),
        "interrupted": meta.get("interrupted", False),
        "cleanup": meta.get("cleanup"),
    }
    with open(os.path.join(out, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out, "usage.md"), "w", encoding="utf-8") as f:
        f.write(usage(plan, report, recs))
    with open(os.path.join(out, "report.html"), "w", encoding="utf-8") as f:
        f.write(page(plan, report, recs))
    return v


def usage(plan, report, recs):
    """Only commands that actually passed go in."""
    src = report["source"]
    name = src["repo"].rstrip("/").rsplit("/", 1)[-1]
    env = report["environment"] or {}
    lines = [f"# {name} usage", "",
             f"- Repository: {src['repo']} @ `{src['commit']}`",
             f"- Verdict: **{report['verdict']}** — {report['summary']}",
             f"- Environment: {env.get('backend', '-')} {env.get('version', '')}, runtime {env.get('runtime', '-')}, "
             f"network install `{report['network']['install']}` / run `{report['network']['run']}`", ""]
    by_id = {s["id"]: s for s in report["steps"]}
    for s in plan["steps"]:
        st, r = by_id[s["id"]], recs.get(s["id"])
        if st["status"] != "pass" or not r:
            continue
        lines.append(f"## {s.get('caption') or s['id']}")
        lines.append("")
        body = f"$ {r['cmd']}"
        if r.get("transcript"):
            body += "\n" + "\n".join(f"[{role}] {text}" for role, text in r["transcript"][:30])
        elif r.get("pages"):
            body += "\n" + "\n".join(f"{p.get('path')}  HTTP {p.get('status')}" + (f"  {p['error']}" if p.get("error") else "")
                                      for p in r["pages"])
        elif s["phase"] == "run":
            out = _output(r).split("\n")
            body += "\n" + "\n".join(out[:20]) + ("\n…" if len(out) > 20 else "")
        lines += [_block("sh", body), ""]
        lines += [f"![{s['id']}]({p})" for p in st.get("shots", [])[:1]]
        lines.append("")
    bad = [s for s in report["steps"] if s["status"] != "pass"]
    if bad or report["unverified"]:
        lines += ["## Not verified", ""]
        lines += [f"- {u}" for u in report["unverified"]]
        for s in bad:
            r = recs.get(s["id"])
            why = "; ".join(s.get("reasons", [])) or s["status"]
            lines.append(f"- `{s['id']}` ({s['status']}): {why}")
            if r:
                tail = "\n".join(_output(r).split("\n")[-5:])
                lines += ["", _block("", f"$ {r['cmd']}\n{tail}"), ""]
    return "\n".join(lines).rstrip() + "\n"


def open_page(out):
    """macOS open, Linux xdg-open. Failing to open does not affect the result."""
    import shutil
    import subprocess
    opener = shutil.which("open") or shutil.which("xdg-open")
    path = os.path.abspath(os.path.join(out, "report.html"))
    if opener:
        subprocess.run([opener, path], check=False)
    else:
        print("no open command found:", path)


VERDICT_LABEL = {"verified": "Verified by running it", "partial": "Partly verified", "failed": "Failed",
                 "unverified": "Not run"}
STATUS_LABEL = {"pass": "pass", "fail": "fail", "timeout": "timeout", "skipped": "skipped"}

CSS = """
:root{--bg:#f6f7f9;--card:#fff;--fg:#1f2328;--muted:#59636e;--line:#d8dee4;--code:#f0f2f4;
--verified:#1a7f37;--partial:#9a6700;--failed:#cf222e;--unverified:#59636e;--link:#0969da}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--card:#161b22;--fg:#e6edf3;--muted:#9198a1;
--line:#30363d;--code:#0d1117;--verified:#3fb950;--partial:#d29922;--failed:#f85149;--unverified:#9198a1;--link:#4493f8}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.6 -apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR",sans-serif}
main{max-width:1040px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 12px}
.muted{color:var(--muted)}.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 20px}
.verdict{display:flex;gap:16px;align-items:center;margin:20px 0}
.badge{font-weight:700;padding:6px 14px;border-radius:999px;color:#fff;white-space:nowrap}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:13px}code,pre{font:13px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace}
code{background:var(--code);padding:1px 5px;border-radius:4px}
pre{background:var(--code);padding:12px;border-radius:8px;overflow-x:auto;white-space:pre-wrap;word-break:break-all;margin:8px 0 0}
a{color:var(--link)}td:first-child{width:28%}.st{font-weight:600;white-space:nowrap;width:9em}
.why{font-weight:400;white-space:normal}.st-pass{color:var(--verified)}.st-fail,.st-timeout{color:var(--failed)}.st-skipped{color:var(--muted)}
figure{margin:0 0 24px}figure img{width:100%;border-radius:10px;border:1px solid var(--line)}
figcaption{margin:6px 0 0;color:var(--muted)}dl{display:grid;grid-template-columns:max-content 1fr;gap:4px 16px;margin:0}
dt{color:var(--muted)}dd{margin:0;word-break:break-all}
"""


def page(plan, report, recs):
    """Summary page. Tool output is untrusted, so everything is escaped and the page has no scripts."""
    e = html.escape
    src, env, v = report["source"], report["environment"] or {}, report["verdict"]
    name = src["repo"].rstrip("/").rsplit("/", 1)[-1]
    by_plan = {s["id"]: s for s in plan["steps"]}
    rows = []
    for s in report["steps"]:
        cmd = by_plan.get(s["id"], {}).get("run") or (recs.get(s["id"]) or {}).get("cmd") or "fetch repository"
        why = "; ".join(s.get("reasons", []))
        rows.append(f"<tr><td><code>{e(s['id'])}</code> <span class=muted>{e(s['phase'])}</span>"
                    f"<div class=muted>{e(s.get('caption', ''))}</div></td><td><code>{e(cmd)}</code></td>"
                    f"<td class='st st-{e(s['status'])}'>{e(STATUS_LABEL.get(s['status'], s['status']))}"
                    f"<div class='muted why'>{e(why)}</div></td><td>{e(str(s.get('seconds', '')))}</td></tr>")
    shots = [f"<figure><img src='{e(p)}' alt='{e(s['id'])} screenshot' loading=lazy>"
             f"<figcaption><code>{e(s['id'])}</code> {e(s.get('caption', ''))} · "
             f"{e(STATUS_LABEL.get(s['status'], s['status']))}</figcaption></figure>"
             for s in report["steps"] for p in s.get("shots", [])]
    bad = []
    for s in report["steps"]:
        r = recs.get(s["id"])
        if s["status"] in ("fail", "timeout") and r:
            tail = "\n".join(_output(r).split("\n")[-15:])
            bad.append(f"<h3><code>{e(s['id'])}</code> {e('; '.join(s.get('reasons', [])))}</h3>"
                       f"<pre>$ {e(r['cmd'])}\n{e(tail)}</pre>")
    notes = [e(u) for u in report["unverified"]]
    for key, label in (("error", "Runner error"), ("capture_error", "Capture error")):
        if report.get(key):
            notes.append(f"{label}: {e(report[key])}")
    if report.get("interrupted"):
        notes.append("Interrupted")
    if report["cleanup"] and report["cleanup"].get("leftovers"):
        notes.append("Leftover resources: " + e(", ".join(report["cleanup"]["leftovers"])))
    changes = "".join(f"<li>attempt {e(str(c.get('attempt')))}: {e(c.get('note', ''))}</li>" for c in report["plan_changes"])
    return f"""<!doctype html>
<html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'unsafe-inline'">
<title>{e(name)} evaluation</title><style>{CSS}</style></head><body><main>
<h1>{e(name)}</h1><div class=muted>{e(src['repo'])} @ <code>{e(src['commit'][:12])}</code></div>
<div class="card verdict"><span class=badge style="background:var(--{e(v)})">{e(v)}</span>
<div><strong>{e(VERDICT_LABEL.get(v, v))}</strong><div>{e(report['summary'])}</div></div></div>
{"<div class=card><ul>" + "".join(f"<li>{n}</li>" for n in notes) + "</ul></div>" if notes else ""}
<h2>Steps</h2><div class=card><table><tr><th>Step</th><th>Command</th><th>Result</th><th>Seconds</th></tr>
{"".join(rows)}</table></div>
{"<h2>Screenshots</h2>" + "".join(shots) if shots else ""}
{"<h2>Output of failed steps</h2><div class=card>" + "".join(bad) + "</div>" if bad else ""}
<h2>Environment</h2><div class=card><dl>
<dt>Runtime</dt><dd>{e(str(env.get('backend', '-')))} {e(str(env.get('version', '')))} · {e(str(env.get('runtime', '-')))} · rootless {e(str(env.get('rootless', '-')))}</dd>
<dt>Network</dt><dd>install <code>{e(report['network']['install'])}</code> · run <code>{e(report['network']['run'])}</code></dd>
<dt>Attempts</dt><dd>{e(str(report['attempts']))}{"<ul>" + changes + "</ul>" if changes else ""}</dd>
<dt>License</dt><dd>{e(str(src.get('license') or '-'))}</dd>
<dt>Files</dt><dd><a href=usage.md>usage.md</a> · <a href=report.json>report.json</a> · <a href=logs/steps.jsonl>logs/steps.jsonl</a></dd>
</dl></div></main></body></html>
"""
