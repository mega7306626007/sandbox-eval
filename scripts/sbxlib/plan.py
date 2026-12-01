"""Load and check plan.json. Errors block the run; risky items need an approval flag."""
import json
import os
import re
from urllib.parse import urlparse

SCHEMA = "sandbox-eval/plan/v1"
KINDS = {"cli", "web", "library", "skill", "mcp-server"}
BACKENDS = {"auto", "docker", "podman", "nerdctl"}
RUNTIMES = {"default", "runsc", "kata"}
BLOCKING = {"docker", "systemd", "kernel-module", "gpu"}
EXPECT_KEYS = {"exit", "stdout_contains", "file_exists", "page_contains"}
CAPTURES = {"none", "terminal", "claude", "browser"}
ACTIONS = {"click": 1, "fill": 2, "press": 2}  # action -> number of string arguments
HOST_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")
COMMIT_RE = re.compile(r"[0-9a-f]{7,40}")
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
API_RE = re.compile(r"api-key:[A-Z][A-Z0-9_]*")
PIPE_RE = re.compile(r"\b(curl|wget)\b[^|;&]*\|\s*(sudo\s+)?(ba|z|da)?sh\b|<\(\s*(curl|wget)\b")
DUR_RE = re.compile(r"(\d+)([smh]?)")
SIZE_RE = re.compile(r"(\d+)([mg])", re.I)


def duration(v, default):
    if v is None:
        return default
    m = DUR_RE.fullmatch(str(v))
    if not m:
        raise ValueError(f"bad duration: {v}")
    return int(m[1]) * {"": 1, "s": 1, "m": 60, "h": 3600}[m[2]]


def size_mb(v):
    m = SIZE_RE.fullmatch(str(v))
    if not m:
        raise ValueError(f"bad size: {v}")
    return int(m[1]) * (1024 if m[2].lower() == "g" else 1)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def images(root):
    return {d for d in os.listdir(os.path.join(root, "images")) if d.startswith("base-")}


def profiles(root):
    return {f[:-4] for f in os.listdir(os.path.join(root, "profiles")) if f.endswith(".txt")}


def hosts(plan, root, phase="install"):
    """Allowed hosts per phase: profiles + extra_hosts (+ the repository host for install)."""
    inst = (plan.get("network") or {}).get(phase) or {}
    out = {urlparse(plan["source"]["repo"]).hostname} if phase == "install" else set()
    for p in inst.get("profiles") or []:
        with open(os.path.join(root, "profiles", f"{p}.txt"), encoding="utf-8") as f:
            out |= {ln.strip() for ln in f if ln.strip() and not ln.startswith("#")}
    out |= set(inst.get("extra_hosts") or [])
    bad = [h for h in out if not HOST_RE.match(h)]
    if bad:
        raise ValueError(f"invalid host in allowlist: {bad}")
    return out


def unverified_reasons(plan, env_keys):
    out = []
    for q in plan.get("requires") or []:
        if q in BLOCKING:
            out.append(f"needs {q} (outside the v0.1 container scope)")
        elif q.startswith("api-key:") and q[8:] not in env_keys:
            out.append(f"no API key {q[8:]}")
    return out


def check_browser(step):
    """Errors for a capture: browser step."""
    out = []
    if step.get("phase") != "run":
        out.append("browser capture needs phase run")
    b = step.get("browser")
    if not isinstance(b, dict):
        return out + ["browser capture needs a browser object (port, pages)"]
    port = b.get("port")
    if not isinstance(port, int) or not 1 <= port <= 65535:
        out.append("browser.port must be an integer 1-65535")
    pages = b.get("pages")
    if not isinstance(pages, list) or not 1 <= len(pages) <= 5:
        return out + ["browser.pages must list 1-5 pages"]
    for pg in pages:
        if not isinstance(pg, dict) or not str(pg.get("path", "")).startswith("/"):
            out.append("each browser page needs a path starting with /")
            continue
        if "wait_for" in pg and not isinstance(pg["wait_for"], str):
            out.append("browser page wait_for must be a CSS selector string")
        for a in pg.get("actions") or []:
            ok = isinstance(a, dict) and len(a) == 1
            if ok:
                (name, arg), = a.items()
                args = [arg] if isinstance(arg, str) else arg
                ok = name in ACTIONS and isinstance(args, list) and len(args) == ACTIONS[name] \
                    and all(isinstance(x, str) for x in args)
            if not ok:
                out.append('browser actions must be {"click": sel}, {"fill": [sel, text]} or {"press": [sel, key]}')
    return out


def shape_errors(plan):
    """Type checks for every field, so later checks and the runner never meet a wrong type."""
    errs = []

    def is_num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    def need(v, name, kinds, what):
        if v is not None and (not isinstance(v, kinds) or isinstance(v, bool)):
            errs.append(f"{name} must be {what}")
            return False
        return True

    def strs(v, name):
        if v is not None and (not isinstance(v, list) or not all(isinstance(x, str) for x in v)):
            errs.append(f"{name} must be a list of strings")

    def obj(parent, key, name):
        v = parent.get(key) if isinstance(parent, dict) else None
        return v if need(v, name, dict, "an object") and isinstance(v, dict) else {}

    src = obj(plan, "source", "source")
    for k in ("repo", "commit", "license"):
        need(src.get(k), f"source.{k}", str, "a string")
    need(plan.get("kind"), "kind", str, "a string")
    strs(plan.get("requires"), "requires")
    sb = obj(plan, "sandbox", "sandbox")
    for k in ("backend", "runtime", "image"):
        need(sb.get(k), f"sandbox.{k}", str, "a string")
    lim = obj(sb, "limits", "sandbox.limits")
    if lim.get("cpus") is not None and not is_num(lim["cpus"]):
        errs.append("sandbox.limits.cpus must be a number")
    need(lim.get("memory"), "sandbox.limits.memory", str, 'a string like "4g"')
    need(lim.get("timeout_total"), "sandbox.limits.timeout_total", (str, int), 'a duration like "20m"')
    net = obj(plan, "network", "network")
    for ph in ("install", "run"):
        p = obj(net, ph, f"network.{ph}")
        need(p.get("mode"), f"network.{ph}.mode", str, "a string")
        strs(p.get("profiles"), f"network.{ph}.profiles")
        strs(p.get("extra_hosts"), f"network.{ph}.extra_hosts")
    cap = obj(plan, "capture", "capture")
    strs(cap.get("presets"), "capture.presets")
    need(cap.get("theme"), "capture.theme", str, "a string")
    steps = plan.get("steps")
    if steps is not None and not isinstance(steps, list):
        errs.append("steps must be a list")
        steps = []
    for i, s in enumerate(steps or []):
        if not isinstance(s, dict):
            errs.append(f"steps[{i}] must be an object")
            continue
        for k in ("id", "phase", "run", "capture", "caption"):
            need(s.get(k), f"steps[{i}].{k}", str, "a string")
        need(s.get("timeout"), f"steps[{i}].timeout", (str, int), 'a duration like "5m"')
        need(s.get("browser"), f"steps[{i}].browser", dict, "an object")
        exp = obj(s, "expect", f"steps[{i}].expect")
        need(exp.get("exit"), f"steps[{i}].expect.exit", int, "an integer")
        for k in ("stdout_contains", "file_exists", "page_contains"):
            need(exp.get(k), f"steps[{i}].expect.{k}", str, "a string")
    return errs


def validate(plan, root):
    """Returns (errors, [(approval flag, warning)])."""
    errors, warnings = [], []
    err = errors.append

    def warn(flag, msg):
        warnings.append((flag, msg))

    if not isinstance(plan, dict):
        return ["plan is not a JSON object"], []
    shape = shape_errors(plan)
    if shape:
        return shape, []
    if plan.get("schema") != SCHEMA:
        err(f"schema must be {SCHEMA}")
    src = plan.get("source") or {}
    u = urlparse(str(src.get("repo", "")))
    if u.scheme != "https" or not u.hostname or not HOST_RE.match(u.hostname) or u.username or u.port:
        err("source.repo must be an https repository URL")
    if not COMMIT_RE.fullmatch(str(src.get("commit", ""))):
        err("source.commit must be 7-40 lowercase hex characters")
    if plan.get("kind", "cli") not in KINDS:
        err(f"kind must be one of {sorted(KINDS)}")
    for q in plan.get("requires") or []:
        if not (q in BLOCKING or API_RE.fullmatch(str(q))):
            err(f"invalid requires value: {q}")

    sb = plan.get("sandbox") or {}
    if sb.get("backend", "auto") not in BACKENDS:
        err(f"sandbox.backend must be one of {sorted(BACKENDS)} (kvm is not implemented)")
    if sb.get("runtime", "default") not in RUNTIMES:
        err(f"sandbox.runtime must be one of {sorted(RUNTIMES)}")
    if sb.get("image") not in images(root):
        err(f"sandbox.image must be one of {sorted(images(root))}")
    lim = sb.get("limits") or {}
    try:
        duration(lim.get("timeout_total"), 0)
        size_mb(lim.get("memory", "4g"))
        if float(lim.get("cpus", 2)) <= 0:
            raise ValueError
    except (ValueError, TypeError):
        err("invalid sandbox.limits (e.g. cpus 2, memory 4g, timeout_total 20m)")

    net = plan.get("network") or {}
    inst = net.get("install") or {}
    inst_mode = inst.get("mode", "allowlist")
    if inst_mode not in ("allowlist", "open"):
        err("network.install.mode must be allowlist or open")
    elif inst_mode == "open":
        warn("allow-open", "allow all outbound HTTP(S) in the install phase")
    for p in inst.get("profiles") or []:
        if p not in profiles(root):
            err(f"unknown network profile: {p} (available: {sorted(profiles(root))})")
    extra = inst.get("extra_hosts") or []
    if any(not HOST_RE.match(str(h)) for h in extra):
        err("extra_hosts must be exact host names (no wildcards)")
    elif extra:
        warn("allow-extra-hosts", f"allow hosts outside profiles: {', '.join(extra)}")
    run = net.get("run") or {}
    run_mode = run.get("mode", "none")
    if run_mode not in ("none", "allowlist", "open"):
        err("network.run.mode must be none, allowlist or open")
    elif run_mode == "open":
        warn("allow-open", "allow all outbound HTTP(S) in the run phase")
    elif run_mode == "allowlist":
        for p in run.get("profiles") or []:
            if p not in profiles(root):
                err(f"network.run: unknown network profile {p}")
        run_hosts = run.get("extra_hosts") or []
        if any(not HOST_RE.match(str(h)) for h in run_hosts):
            err("network.run.extra_hosts must be exact host names (no wildcards)")
        elif not run_hosts and not run.get("profiles"):
            err("network.run.mode allowlist needs profiles or extra_hosts")
        else:
            names = ", ".join((run.get("profiles") or []) + run_hosts)
            warn("allow-run-hosts", f"allow outbound access in the run phase: {names}")
    elif run.get("profiles") or run.get("extra_hosts"):
        err("network.run profiles/extra_hosts are only valid with mode allowlist")

    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        err("steps is empty")
        steps = []
    seen = set()
    for s in steps:
        if not isinstance(s, dict):
            err("each step must be an object")
            continue
        sid = str(s.get("id", ""))
        label = f"steps[{sid or '?'}]"
        if not ID_RE.fullmatch(sid) or sid in seen:
            err(f"{label}: id must be lowercase letters, digits and hyphens, at most 40 chars, unique")
        seen.add(sid)
        if s.get("phase") not in ("install", "run"):
            err(f"{label}: phase must be install or run")
        if not isinstance(s.get("run"), str) or not s["run"].strip():
            err(f"{label}: missing run command")
        elif PIPE_RE.search(s["run"]):
            warn("allow-pipe-install", f"{label}: pipes a remote script into a shell ({s['run'][:80]})")
        try:
            duration(s.get("timeout"), 0)
        except ValueError as e:
            err(f"{label}: {e}")
        cap = s.get("capture", "none")
        if cap not in CAPTURES:
            err(f"{label}: capture must be one of {sorted(CAPTURES)}")
        elif cap == "browser":
            errors.extend(f"{label}: {m}" for m in check_browser(s))
        exp = s.get("expect") or {}
        if "page_contains" in exp and cap != "browser":
            err(f"{label}: expect.page_contains needs capture browser")
        if not isinstance(exp, dict) or set(exp) - EXPECT_KEYS:
            err(f"{label}: expect keys must be in {sorted(EXPECT_KEYS)}")
    n_run = sum(1 for s in steps if isinstance(s, dict) and s.get("phase") == "run")
    if not 1 <= n_run <= 5:
        err("there must be 1-5 run steps")

    cap = plan.get("capture") or {}
    if set(cap.get("presets", ["raw"])) - {"raw"}:
        err("v0.1 supports only the raw capture preset")
    if cap.get("theme", "dark") not in ("dark", "light"):
        err("capture.theme must be dark or light")
    return errors, warnings
