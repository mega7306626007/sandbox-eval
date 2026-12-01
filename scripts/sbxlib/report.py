"""steps.jsonl + run.json → report.json, usage.md. 판정은 expect 결과로만 계산한다."""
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
    """steps: [{phase, status}] — 계획의 모든 단계(기록 없으면 skipped)."""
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

    order = [{"id": "_fetch", "phase": "install", "run": "(저장소 받기)"}] + plan["steps"]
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
        sh = [f"shots/{f}" for f in shots if re.fullmatch(rf"\d+-{re.escape(s['id'])}\.\w+\.png", f)]
        if sh:
            e["shots"] = sh
        steps.append(e)

    unverified = meta.get("unverified") or []
    v = verdict(steps, unverified)
    run = [s for s in steps if s["phase"] == "run"]
    n_pass = sum(s["status"] == "pass" for s in run)
    if v == "unverified":
        summary = "실행하지 않음: " + ", ".join(unverified)
    elif any(s["status"] != "pass" for s in steps if s["phase"] == "install"):
        summary = "설치 단계 실패로 시연하지 못함"
    else:
        summary = f"설치 통과, 시연 {len(run)}단계 중 {n_pass}단계 통과"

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
    return v


def usage(plan, report, recs):
    """실제로 통과한 명령만 싣는다."""
    src = report["source"]
    name = src["repo"].rstrip("/").rsplit("/", 1)[-1]
    env = report["environment"] or {}
    lines = [f"# {name} 사용법", "",
             f"- 저장소: {src['repo']} @ `{src['commit']}`",
             f"- 판정: **{report['verdict']}** — {report['summary']}",
             f"- 실행 환경: {env.get('backend', '-')} {env.get('version', '')}, 런타임 {env.get('runtime', '-')}, "
             f"네트워크 설치 `{report['network']['install']}` / 실행 `{report['network']['run']}`", ""]
    by_id = {s["id"]: s for s in report["steps"]}
    for s in plan["steps"]:
        st, r = by_id[s["id"]], recs.get(s["id"])
        if st["status"] != "pass" or not r:
            continue
        lines.append(f"## {s.get('caption') or s['id']}")
        lines.append("")
        body = f"$ {r['cmd']}"
        if s["phase"] == "run":
            out = _output(r).split("\n")
            body += "\n" + "\n".join(out[:20]) + ("\n…" if len(out) > 20 else "")
        lines += [_block("sh", body), ""]
        lines += [f"![{s['id']}]({p})" for p in st.get("shots", [])[:1]]
        lines.append("")
    bad = [s for s in report["steps"] if s["status"] != "pass"]
    if bad or report["unverified"]:
        lines += ["## 확인하지 못한 것", ""]
        lines += [f"- {u}" for u in report["unverified"]]
        for s in bad:
            r = recs.get(s["id"])
            why = "; ".join(s.get("reasons", [])) or s["status"]
            lines.append(f"- `{s['id']}` ({s['status']}): {why}")
            if r:
                tail = "\n".join(_output(r).split("\n")[-5:])
                lines += ["", _block("", f"$ {r['cmd']}\n{tail}"), ""]
    return "\n".join(lines).rstrip() + "\n"
