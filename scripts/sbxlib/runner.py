"""create -> fetch repo -> install -> cut network -> demo -> capture -> report -> destroy."""
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

from . import oci, plan as P, report

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORK_LIMIT_MB = 4096  # shortcut: checked with du after each step; switch to a hard limit once runtime volume quotas are verified
ENV_KEY_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _interrupt(*_):
    raise KeyboardInterrupt


def env_values(path):
    """KEY=VALUE lines of an --env-file. Values are only used to redact them from what we write to disk."""
    if not path:
        return {}
    out = {}
    with open(path, encoding="utf-8") as f:
        for ln in f:
            k, sep, v = ln.rstrip("\n").partition("=")
            k = k.strip()
            if sep and not ln.lstrip().startswith("#") and ENV_KEY_RE.fullmatch(k):
                out[k] = v.strip().strip("'\"")
    return out


def env_keys(path):
    return set(env_values(path))


def redact(text, secrets):
    """Replace secret values (8+ chars) with <redacted:NAME> before anything reaches logs, reports or screenshots."""
    for k, v in secrets.items():
        if len(v) >= 8:
            text = text.replace(v, f"<redacted:{k}>")
    return text


def check_expect(sbx, step, res):
    if res["timeout"]:
        return "timeout", ["timed out"]
    exp, reasons = step.get("expect") or {}, []
    want = exp.get("exit", 0)
    if res["exit"] != want:
        reasons.append(f"exit code {res['exit']} (expected {want})")
    if "stdout_contains" in exp and exp["stdout_contains"] not in report.strip_ansi(res["stdout"]):
        reasons.append(f"output does not contain '{exp['stdout_contains']}'")
    if "file_exists" in exp:
        r = sbx.exec(f"test -e {shlex.quote(exp['file_exists'])}", 30, workdir="/work/src")
        if r["exit"] != 0:
            reasons.append(f"file {exp['file_exists']} not found")
    return ("fail" if reasons else "pass"), reasons


def image(sbx, name):
    ctx = os.path.join(ROOT, "images", name)
    tag = oci.context_tag(name, ctx)
    return tag, sbx.ensure_image(tag, ctx)


def capture(sbx, items, theme, out):
    tag, _ = image(sbx, "capture")
    sbx.start_capture(tag)
    data = json.dumps({"preset": "raw", "theme": theme, "items": items}, ensure_ascii=False).encode()
    r = sbx.exec("cat > /tmp/in.json", 60, container=sbx.cap, input=data)
    if r["exit"] == 0:
        r = sbx.exec("mkdir -p /tmp/out && python3 /opt/capture/shoot.py /tmp/in.json /tmp/out", 600,
                     container=sbx.cap)
    if r["exit"] != 0:
        raise oci.SbxError("capture failed: " + (r["stderr"] or r["stdout"])[-800:])
    shots = os.path.join(out, "shots")
    shutil.rmtree(shots, ignore_errors=True)
    _, rejected = sbx.copy_out(sbx.cap, "/tmp/out", shots)
    return rejected


def run(args):
    plan = P.load(args.plan)
    errors, warnings = P.validate(plan, ROOT)
    secret_values = env_values(args.env_file)
    keys = set(secret_values)
    if args.env_file:
        warnings.append(("allow-secrets", f"inject real keys: {', '.join(sorted(keys)) or '(none)'}"))
    for e in errors:
        print("error:", e)
    if errors:
        return 2
    missing = [(f, m) for f, m in warnings if not getattr(args, f.replace("-", "_"), False)]
    for f, m in missing:
        print(f"approval required: {m}  -> --{f}")
    if missing:
        return 2

    src = plan["source"]
    name = os.path.basename(urlparse(src["repo"]).path.rstrip("/")).removesuffix(".git")
    out = os.path.join(args.out, f"{name}@{src['commit'][:7]}")
    os.makedirs(os.path.join(out, "logs"), exist_ok=True)
    meta_path = os.path.join(out, "logs", "run.json")
    prev = {}
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            prev = json.load(f)
    with open(os.path.join(out, "plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)
    attempt = report.last_attempt(out) + 1
    meta = {"attempt": attempt, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "plan_changes": prev.get("plan_changes", []) + ([{"attempt": attempt, "note": args.note}] if args.note else [])}

    def finish(code=None):
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        v = report.build(out)
        print(f"\nverdict: {v}\nresults: {os.path.abspath(out)}\nsummary: {os.path.abspath(os.path.join(out, 'report.html'))}")
        if args.open:
            report.open_page(out)
        return code if code is not None else report.EXIT[v]

    meta["unverified"] = P.unverified_reasons(plan, keys)
    if meta["unverified"]:
        return finish()

    sb = plan.get("sandbox") or {}
    lim = sb.get("limits") or {}
    backend = args.backend or sb.get("backend", "auto")
    runtime = args.runtime or sb.get("runtime", "default")
    info = oci.select(backend)
    mem_mb = P.size_mb(lim.get("memory", "4g"))
    if info["mem"]:
        mem_mb = min(mem_mb, info["mem"] // (2 << 20))  # at most half of the host (or runtime VM) memory
    total = P.duration(lim.get("timeout_total"), 1200)
    sbx = oci.Sandbox(info, secrets.token_hex(4), runtime)
    meta["environment"] = {"backend": info["backend"], "version": info["version"], "runtime": runtime,
                           "rootless": info["rootless"], "arch": info["arch"], "memory_mb": mem_mb}

    log = open(os.path.join(out, "logs", "steps.jsonl"), "a", encoding="utf-8")
    proxy_log = open(os.path.join(out, "logs", "proxy.log"), "a", encoding="utf-8")

    def record(step, res, status, reasons=()):
        res = res or {"exit": None, "stdout": "", "stderr": "", "seconds": 0}
        res = dict(res, stdout=redact(res["stdout"], secret_values), stderr=redact(res["stderr"], secret_values))
        log.write(json.dumps({"id": step["id"], "phase": step["phase"], "cmd": step["run"], "exit": res["exit"],
                              "seconds": res["seconds"], "stdout": res["stdout"], "stderr": res["stderr"],
                              "expect": step.get("expect"), "status": status, "reasons": list(reasons),
                              "attempt": attempt}, ensure_ascii=False) + "\n")
        log.flush()
        print(f"[{status:7}] {step['id']} ({res['seconds']}s)" + (f" — {'; '.join(reasons)}" if reasons else ""),
              flush=True)

    def over_disk():
        r = sbx.exec("du -sm /work | cut -f1", 120)
        return r["exit"] == 0 and r["stdout"].strip().isdigit() and int(r["stdout"]) > WORK_LIMIT_MB

    signal.signal(signal.SIGTERM, _interrupt)
    deadline = time.monotonic() + total
    ok = True
    try:
        base_tag, meta["environment"]["image_digest"] = image(sbx, sb["image"])
        sbx.proxy_image, _ = image(sbx, "proxy")
        sbx.create(base_tag, f"{mem_mb}m", lim.get("cpus", 2), args.env_file)
        inst_mode = ((plan.get("network") or {}).get("install") or {}).get("mode", "allowlist")
        sbx.start_proxy("*" if inst_mode == "open" else P.hosts(plan, ROOT))

        repo, commit = shlex.quote(src["repo"]), src["commit"]
        fetch = {"id": "_fetch", "phase": "install",
                 "run": f"git clone -q {repo} /work/src && git -C /work/src checkout -q {commit} "
                        f"&& git -C /work/src rev-parse HEAD"}
        res = sbx.exec(fetch["run"], 600)
        ok = res["exit"] == 0 and res["stdout"].strip().startswith(commit)
        record(fetch, res, "pass" if ok else "fail", [] if ok else ["could not fetch the repository, or the commit differs"])

        for step in [s for s in plan["steps"] if s["phase"] == "install"]:
            left = deadline - time.monotonic()
            if not ok or left <= 0:
                record(step, None, "skipped", ["an earlier step failed" if not ok else "total timeout reached"])
                continue
            res = sbx.exec(step["run"], min(P.duration(step.get("timeout"), 300), left), workdir="/work/src")
            status, reasons = check_expect(sbx, step, res)
            if status == "pass" and over_disk():
                status, reasons = "fail", [f"/work usage exceeded {WORK_LIMIT_MB}MB"]
            record(step, res, status, reasons)
            ok = status == "pass"

        proxy_log.write(sbx.stop_proxy())
        run_mode = ((plan.get("network") or {}).get("run") or {}).get("mode", "none")
        if ok and run_mode == "open":
            sbx.start_proxy("*")
        elif ok and run_mode == "allowlist":
            sbx.start_proxy(P.hosts(plan, ROOT, "run"))

        items = []
        for step in [s for s in plan["steps"] if s["phase"] == "run"]:
            left = deadline - time.monotonic()
            if not ok or left <= 0:
                record(step, None, "skipped", ["install failed" if not ok else "total timeout reached"])
                continue
            res = sbx.exec(step["run"], min(P.duration(step.get("timeout"), 300), left), tty=True,
                           workdir="/work/src")
            status, reasons = check_expect(sbx, step, res)
            record(step, res, status, reasons)
            if step.get("capture") == "terminal":
                items.append({"n": len(items) + 1, "id": step["id"], "cmd": step["run"], "exit": res["exit"],
                              "output": redact(res["stdout"] + res["stderr"], secret_values)})

        if items:
            try:
                meta["rejected_files"] = capture(sbx, items, (plan.get("capture") or {}).get("theme", "dark"), out)
            except (oci.SbxError, OSError) as e:
                meta["capture_error"] = str(e)
                print("capture failed (verdict unaffected):", str(e)[-300:])
    except KeyboardInterrupt:
        meta["interrupted"] = True
        print("\ninterrupted, cleaning up.")
    except (oci.SbxError, ValueError, OSError) as e:
        meta["error"] = str(e)
        print("runner error:", e)
    finally:
        proxy_log.write(sbx.stop_proxy())
        proxy_log.close()
        log.close()
        meta["cleanup"] = {"leftovers": sbx.destroy()}
        if meta["cleanup"]["leftovers"]:
            print("leftover resources:", meta["cleanup"]["leftovers"], "-> sbx gc")
    return finish(2 if meta.get("error") or meta.get("interrupted") else None)
