"""create -> fetch repo -> install -> cut network -> demo -> capture -> report -> destroy."""
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import threading
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

from . import oci, plan as P, report

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORK_LIMIT_MB = 4096  # per-file hard limit (ulimit fsize); total checked every 0.5 s while a step runs, so it can overshoot by about write speed x 0.5 s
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
    for k, v in sorted(secrets.items(), key=lambda kv: -len(kv[1])):  # longest first: no partial leaks
        if len(v) >= 8:
            text = text.replace(v, f"<redacted:{k}>")
    return text


ID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
                   r"|\b(?:msg|req|toolu|srvtoolu)_[A-Za-z0-9]{8,}")


def scrub_ids(text):
    """Session, message, request and tool-call ids from a model run are not evidence; keep them out of results."""
    return ID_RE.sub("<id>", text)


def _cut(text, n):
    return text if len(text) <= n else text[:n].rstrip() + " …"


def claude_transcript(stream):
    """Summarize `claude -p --output-format stream-json --verbose` output as [role, text] pairs for screens and docs."""
    out = []
    keys = ("skill", "file_path", "command", "pattern", "path", "url", "description")
    for ln in stream.splitlines():
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        t = e.get("type")
        # the stream comes from the sandbox: never trust field types
        if t == "system" and e.get("subtype") == "init":
            sk = e.get("skills")
            skills = ", ".join(str(x) for x in sk[:8]) if isinstance(sk, list) else ""
            out.append(["info", f"model {e.get('model', '?')}" + (f" · skills: {skills}" if skills else "")])
        elif t in ("assistant", "user"):
            msg = e.get("message")
            content = msg.get("content") if isinstance(msg, dict) else None
            for c in content if isinstance(content, list) else []:
                if not isinstance(c, dict):
                    continue
                if t == "assistant" and c.get("type") == "text" and str(c.get("text", "")).strip():
                    out.append(["assistant", _cut(str(c["text"]).strip(), 600)])
                elif t == "assistant" and c.get("type") == "tool_use":
                    inp = c.get("input") if isinstance(c.get("input"), dict) else {}
                    arg = next((str(inp[k]) for k in keys if k in inp), "")
                    out.append(["tool", f"{c.get('name', '?')}({_cut(arg, 120)})"])
                elif t == "user" and c.get("type") == "tool_result" and c.get("is_error"):
                    out.append(["error", _cut(str(c.get("content")), 300)])
        elif t == "result":
            try:
                secs = round(float(e.get("duration_ms") or 0) / 1000, 1)
            except (TypeError, ValueError):
                secs = "?"
            out.append(["result", f"{e.get('subtype', '?')} · {e.get('num_turns', '?')} turns · {secs}s"
                                  + (" · error" if e.get("is_error") else "")])
    return out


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
    # browser items need to reach the sandbox; otherwise the capture container has no network at all
    sbx.start_capture(tag, sbx.net_int if any(i["kind"] == "browser" for i in items) else "none")
    data = json.dumps({"preset": "raw", "theme": theme, "items": items}, ensure_ascii=False).encode()
    r = sbx.exec("cat > /tmp/in.json", 60, container=sbx.cap, input=data)
    if r["exit"] == 0:
        limit = 120 + sum(60 * len(i["pages"]) if i["kind"] == "browser" else 15 for i in items)
        r = sbx.exec("mkdir -p /tmp/out && python3 /opt/capture/shoot.py /tmp/in.json /tmp/out", limit,
                     container=sbx.cap)
    if r["exit"] != 0:
        raise oci.SbxError("capture failed: " + (r["stderr"] or r["stdout"])[-800:])
    shots = os.path.join(out, "shots")
    shutil.rmtree(shots, ignore_errors=True)
    _, rejected = sbx.copy_out(sbx.cap, "/tmp/out", shots)
    results = os.path.join(shots, "browser.json")
    if os.path.exists(results):
        shutil.move(results, os.path.join(out, "logs", "browser.json"))
    return rejected


def browser_start(step, limit):
    """Start the step's server in the background, then wait until its port accepts connections."""
    port, log = step["browser"]["port"], f"/tmp/sbx-{step['id']}.log"
    wait = max(5, min(int(limit) - 5, 120))
    script = (f"nohup sh -c {shlex.quote(step['run'])} > {log} 2>&1 &\n"
              f"for i in $(seq 1 {wait}); do (exec 3<>/dev/tcp/127.0.0.1/{port}) 2>/dev/null "
              f"&& echo 'listening on {port}' && exit 0; sleep 1; done\n"
              f"echo 'port {port} did not open'; tail -20 {log}; exit 1")
    return "bash -c " + shlex.quote(script)


def load_page_results(out):
    path = os.path.join(out, "logs", "browser.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    by_id = {}
    for r in data if isinstance(data, list) else []:
        if isinstance(r, dict):
            by_id.setdefault(str(r.get("id")), []).append(r)
    return by_id


def check_pages(step, results):
    """Verdict for a browser step from what the capture container saw."""
    if results is None:
        return "fail", ["pages could not be checked: capture failed"]
    pages = results.get(step["id"], [])
    if len(pages) < len(step["browser"]["pages"]):
        return "fail", ["not every page was captured"]
    reasons = [f"{p.get('path')}: {p.get('error') or 'HTTP ' + str(p.get('status'))}" for p in pages
               if p.get("error") or not isinstance(p.get("status"), int) or p["status"] >= 400]
    want = (step.get("expect") or {}).get("page_contains")
    if want and not any(p.get("contains") for p in pages):
        reasons.append(f"no page contains '{want}'")
    return ("fail" if reasons else "pass"), reasons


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
    attempt = max(prev.get("attempt", 0), report.last_attempt(out)) + 1
    # screenshots and page results belong to one attempt; never show the previous attempt's
    shutil.rmtree(os.path.join(out, "shots"), ignore_errors=True)
    stale = os.path.join(out, "logs", "browser.json")
    if os.path.exists(stale):
        os.remove(stale)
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
    try:
        info = oci.select(backend)
    except oci.SbxError as e:
        meta["error"] = str(e)
        print("runner error:", e)
        return finish(2)
    mem_mb = P.size_mb(lim.get("memory", "4g"))
    if info["mem"]:
        mem_mb = min(mem_mb, info["mem"] // (2 << 20))  # at most half of the host (or runtime VM) memory
    total = P.duration(lim.get("timeout_total"), 1200)
    sbx = oci.Sandbox(info, secrets.token_hex(4), runtime)
    meta["environment"] = {"backend": info["backend"], "version": info["version"], "runtime": runtime,
                           "rootless": info["rootless"], "arch": info["arch"], "memory_mb": mem_mb}

    log = open(os.path.join(out, "logs", "steps.jsonl"), "a", encoding="utf-8")
    proxy_log = open(os.path.join(out, "logs", "proxy.log"), "a", encoding="utf-8")

    def record(step, res, status, reasons=(), **extra):
        res = res or {"exit": None, "stdout": "", "stderr": "", "seconds": 0}
        res = dict(res, stdout=redact(res["stdout"], secret_values), stderr=redact(res["stderr"], secret_values))
        log.write(json.dumps({"id": step["id"], "phase": step["phase"], "cmd": step["run"], "exit": res["exit"],
                              "seconds": res["seconds"], "stdout": res["stdout"], "stderr": res["stderr"],
                              "expect": step.get("expect"), "status": status, "reasons": list(reasons),
                              "attempt": attempt, **extra}, ensure_ascii=False) + "\n")
        log.flush()
        print(f"[{status:7}] {step['id']} ({res['seconds']}s)" + (f" — {'; '.join(reasons)}" if reasons else ""),
              flush=True)

    def work_mb():
        r = sbx.exec("du -sxm /work | cut -f1", 120)
        mb = r["stdout"].strip()
        return int(mb) if r["exit"] == 0 and mb.isdigit() else 0

    def watched(cmd, limit, **kw):
        """Run a step while checking /work every 0.5 s; past the limit, stop every sandbox process.
        Returns (result, reason or None)."""
        stop, used = threading.Event(), []

        def watch():
            while not stop.wait(0.5):
                mb = work_mb()
                if mb > WORK_LIMIT_MB:
                    used.append(mb)
                    sbx.exec("kill -9 -1", 10)  # every sandbox process except PID 1 (the container's sleep)
                    return

        t = threading.Thread(target=watch, daemon=True)
        t.start()
        try:
            res = sbx.exec(cmd, limit, **kw)
        finally:
            stop.set()
            t.join(130)
        if not used and work_mb() > WORK_LIMIT_MB:  # a fast writer can finish between two checks
            used.append(work_mb())
        return res, (f"/work usage exceeded {WORK_LIMIT_MB}MB ({used[0]}MB), step stopped" if used else None)

    signal.signal(signal.SIGTERM, _interrupt)
    deadline = time.monotonic() + total
    ok = True
    try:
        base_tag, meta["environment"]["image_digest"] = image(sbx, sb["image"])
        sbx.proxy_image, _ = image(sbx, "proxy")
        sbx.create(base_tag, f"{mem_mb}m", lim.get("cpus", 2), WORK_LIMIT_MB << 20)  # no secrets in the container
        inst_mode = ((plan.get("network") or {}).get("install") or {}).get("mode", "allowlist")
        sbx.start_proxy("*" if inst_mode == "open" else P.hosts(plan, ROOT))

        repo, commit = shlex.quote(src["repo"]), src["commit"]
        fetch = {"id": "_fetch", "phase": "install",
                 "run": f"git clone -q {repo} /work/src && git -C /work/src checkout -q {commit} "
                        f"&& git -C /work/src rev-parse HEAD"}
        res, disk = watched(fetch["run"], 600)
        ok = res["exit"] == 0 and res["stdout"].strip().startswith(commit) and not disk
        record(fetch, res, "pass" if ok else "fail",
               [] if ok else [disk or "could not fetch the repository, or the commit differs"])

        for step in [s for s in plan["steps"] if s["phase"] == "install"]:
            left = deadline - time.monotonic()
            if not ok or left <= 0:
                record(step, None, "skipped", ["an earlier step failed" if not ok else "total timeout reached"])
                continue
            res, disk = watched(step["run"], min(P.duration(step.get("timeout"), 300), left), workdir="/work/src")
            status, reasons = ("fail", [disk]) if disk else check_expect(sbx, step, res)
            record(step, res, status, reasons)
            ok = status == "pass"

        proxy_log.write(redact(sbx.stop_proxy(), secret_values))
        run_mode = ((plan.get("network") or {}).get("run") or {}).get("mode", "none")
        if ok and run_mode == "open":
            sbx.start_proxy("*")
        elif ok and run_mode == "allowlist":
            sbx.start_proxy(P.hosts(plan, ROOT, "run"))

        items, pending = [], {}
        for step in [s for s in plan["steps"] if s["phase"] == "run"]:
            left = deadline - time.monotonic()
            if not ok or left <= 0:
                record(step, None, "skipped", ["install failed" if not ok else "total timeout reached"])
                continue
            limit = min(P.duration(step.get("timeout"), 300), left)
            cap = step.get("capture", "none")
            if cap == "browser":
                res, disk = watched(browser_start(step, limit), limit, workdir="/work/src", secrets=secret_values)
                status, reasons = ("fail", [disk]) if disk else check_expect(sbx, step, res)
                if status != "pass":
                    record(step, res, status, reasons)
                    continue
                pending[step["id"]] = (step, res)  # recorded after the pages are checked
                items.append({"kind": "browser", "n": len(items) + 1, "id": step["id"], "host": sbx.box,
                              "port": step["browser"]["port"], "pages": step["browser"]["pages"],
                              "contains": (step.get("expect") or {}).get("page_contains")})
                continue
            res, disk = watched(step["run"], limit, tty=cap != "claude", workdir="/work/src", secrets=secret_values)
            status, reasons = ("fail", [disk]) if disk else check_expect(sbx, step, res)
            shown = redact(res["stdout"] + res["stderr"], secret_values)
            if cap == "claude":
                try:
                    transcript = claude_transcript(shown)
                except Exception as e:  # untrusted output must never take the run down
                    transcript = [["error", f"could not read the Claude stream: {type(e).__name__}"]]
                record(step, dict(res, stdout=scrub_ids(res["stdout"]), stderr=scrub_ids(res["stderr"])),
                       status, reasons, transcript=transcript)
                items.append({"kind": "claude", "n": len(items) + 1, "id": step["id"], "cmd": step["run"],
                              "exit": res["exit"], "messages": transcript})
                continue
            record(step, res, status, reasons)
            if cap == "terminal":
                items.append({"kind": "terminal", "n": len(items) + 1, "id": step["id"], "cmd": step["run"],
                              "exit": res["exit"], "output": shown})

        page_results = None
        if items:
            try:
                meta["rejected_files"] = capture(sbx, items, (plan.get("capture") or {}).get("theme", "dark"), out)
                page_results = load_page_results(out)
            except (oci.SbxError, OSError, ValueError) as e:
                meta["capture_error"] = str(e)
                print("capture failed:", str(e)[-300:])
        for step, res in pending.values():
            status, reasons = check_pages(step, page_results)
            record(step, res, status, reasons, pages=(page_results or {}).get(step["id"], []))
    except KeyboardInterrupt:
        meta["interrupted"] = True
        print("\ninterrupted, cleaning up.")
    except (oci.SbxError, ValueError, OSError) as e:
        meta["error"] = str(e)
        print("runner error:", e)
    finally:
        proxy_log.write(redact(sbx.stop_proxy(), secret_values))
        proxy_log.close()
        log.close()
        meta["cleanup"] = {"leftovers": sbx.destroy()}
        if meta["cleanup"]["leftovers"]:
            print("leftover resources:", meta["cleanup"]["leftovers"], "-> sbx gc")
    return finish(2 if meta.get("error") or meta.get("interrupted") else None)
