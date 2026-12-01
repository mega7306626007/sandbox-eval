"""plan.json 읽기·검사. 오류는 실행을 막고, 위험 항목은 승인 플래그가 있어야 통과한다."""
import json
import os
import re
from urllib.parse import urlparse

SCHEMA = "sandbox-eval/plan/v1"
KINDS = {"cli", "web", "library", "skill", "mcp-server"}
BACKENDS = {"auto", "docker", "podman", "nerdctl"}
RUNTIMES = {"default", "runsc", "kata"}
BLOCKING = {"docker", "systemd", "kernel-module", "gpu"}
EXPECT_KEYS = {"exit", "stdout_contains", "file_exists"}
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
        raise ValueError(f"시간 형식 오류: {v}")
    return int(m[1]) * {"": 1, "s": 1, "m": 60, "h": 3600}[m[2]]


def size_mb(v):
    m = SIZE_RE.fullmatch(str(v))
    if not m:
        raise ValueError(f"크기 형식 오류: {v}")
    return int(m[1]) * (1024 if m[2].lower() == "g" else 1)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def images(root):
    return {d for d in os.listdir(os.path.join(root, "images")) if d.startswith("base-")}


def profiles(root):
    return {f[:-4] for f in os.listdir(os.path.join(root, "profiles")) if f.endswith(".txt")}


def hosts(plan, root, phase="install"):
    """단계별 허용 도메인: 프로필 + extra_hosts (+ 설치 단계는 저장소 호스트)."""
    inst = (plan.get("network") or {}).get(phase) or {}
    out = {urlparse(plan["source"]["repo"]).hostname} if phase == "install" else set()
    for p in inst.get("profiles") or []:
        with open(os.path.join(root, "profiles", f"{p}.txt"), encoding="utf-8") as f:
            out |= {ln.strip() for ln in f if ln.strip() and not ln.startswith("#")}
    out |= set(inst.get("extra_hosts") or [])
    bad = [h for h in out if not HOST_RE.match(h)]
    if bad:
        raise ValueError(f"허용 목록에 잘못된 도메인: {bad}")
    return out


def unverified_reasons(plan, env_keys):
    out = []
    for q in plan.get("requires") or []:
        if q in BLOCKING:
            out.append(f"{q} 필요 (v0.1 컨테이너 범위 밖)")
        elif q.startswith("api-key:") and q[8:] not in env_keys:
            out.append(f"API 키 {q[8:]} 없음")
    return out


def validate(plan, root):
    """(오류 목록, [(승인 플래그, 경고)]) 반환."""
    errors, warnings = [], []
    err = errors.append

    def warn(flag, msg):
        warnings.append((flag, msg))

    if not isinstance(plan, dict):
        return ["계획이 JSON 객체가 아님"], []
    if plan.get("schema") != SCHEMA:
        err(f"schema는 {SCHEMA}여야 함")
    src = plan.get("source") or {}
    u = urlparse(str(src.get("repo", "")))
    if u.scheme != "https" or not u.hostname or not HOST_RE.match(u.hostname) or u.username or u.port:
        err("source.repo는 https 저장소 주소여야 함")
    if not COMMIT_RE.fullmatch(str(src.get("commit", ""))):
        err("source.commit은 7~40자리 소문자 16진수")
    if plan.get("kind", "cli") not in KINDS:
        err(f"kind는 {sorted(KINDS)} 중 하나")
    for q in plan.get("requires") or []:
        if not (q in BLOCKING or API_RE.fullmatch(str(q))):
            err(f"requires 값 오류: {q}")

    sb = plan.get("sandbox") or {}
    if sb.get("backend", "auto") not in BACKENDS:
        err(f"sandbox.backend는 {sorted(BACKENDS)} 중 하나 (kvm은 미구현)")
    if sb.get("runtime", "default") not in RUNTIMES:
        err(f"sandbox.runtime은 {sorted(RUNTIMES)} 중 하나")
    if sb.get("image") not in images(root):
        err(f"sandbox.image는 {sorted(images(root))} 중 하나")
    lim = sb.get("limits") or {}
    try:
        duration(lim.get("timeout_total"), 0)
        size_mb(lim.get("memory", "4g"))
        if float(lim.get("cpus", 2)) <= 0:
            raise ValueError
    except (ValueError, TypeError):
        err("sandbox.limits 값 오류 (예: cpus 2, memory 4g, timeout_total 20m)")

    net = plan.get("network") or {}
    inst = net.get("install") or {}
    inst_mode = inst.get("mode", "allowlist")
    if inst_mode not in ("allowlist", "open"):
        err("network.install.mode는 allowlist 또는 open")
    elif inst_mode == "open":
        warn("allow-open", "설치 단계에서 모든 외부 HTTP(S) 접속 허용")
    for p in inst.get("profiles") or []:
        if p not in profiles(root):
            err(f"없는 네트워크 프로필: {p} (있는 것: {sorted(profiles(root))})")
    extra = inst.get("extra_hosts") or []
    if any(not HOST_RE.match(str(h)) for h in extra):
        err("extra_hosts는 정확한 호스트 이름만 (와일드카드 불가)")
    elif extra:
        warn("allow-extra-hosts", f"프로필 밖 도메인 허용: {', '.join(extra)}")
    run = net.get("run") or {}
    run_mode = run.get("mode", "none")
    if run_mode not in ("none", "allowlist", "open"):
        err("network.run.mode는 none, allowlist, open 중 하나")
    elif run_mode == "open":
        warn("allow-open", "실행 단계에서 모든 외부 HTTP(S) 접속 허용")
    elif run_mode == "allowlist":
        for p in run.get("profiles") or []:
            if p not in profiles(root):
                err(f"network.run: 없는 네트워크 프로필 {p}")
        run_hosts = run.get("extra_hosts") or []
        if any(not HOST_RE.match(str(h)) for h in run_hosts):
            err("network.run.extra_hosts는 정확한 호스트 이름만 (와일드카드 불가)")
        elif not run_hosts and not run.get("profiles"):
            err("network.run.mode가 allowlist면 profiles나 extra_hosts가 필요함")
        else:
            names = ", ".join((run.get("profiles") or []) + run_hosts)
            warn("allow-run-hosts", f"실행 단계에서 외부 접속 허용: {names}")
    elif run.get("profiles") or run.get("extra_hosts"):
        err("network.run의 profiles·extra_hosts는 mode가 allowlist일 때만")

    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        err("steps가 비어 있음")
        steps = []
    seen = set()
    for s in steps:
        if not isinstance(s, dict):
            err("steps 항목은 객체여야 함")
            continue
        sid = str(s.get("id", ""))
        label = f"steps[{sid or '?'}]"
        if not ID_RE.fullmatch(sid) or sid in seen:
            err(f"{label}: id는 소문자·숫자·하이픈 40자 이내, 중복 불가")
        seen.add(sid)
        if s.get("phase") not in ("install", "run"):
            err(f"{label}: phase는 install 또는 run")
        if not isinstance(s.get("run"), str) or not s["run"].strip():
            err(f"{label}: run 명령이 없음")
        elif PIPE_RE.search(s["run"]):
            warn("allow-pipe-install", f"{label}: 원격 스크립트를 셸로 바로 실행 ({s['run'][:80]})")
        try:
            duration(s.get("timeout"), 0)
        except ValueError as e:
            err(f"{label}: {e}")
        cap = s.get("capture", "none")
        if cap == "browser":
            err(f"{label}: browser 캡처는 v0.2부터")
        elif cap not in ("terminal", "none"):
            err(f"{label}: capture는 terminal 또는 none")
        exp = s.get("expect") or {}
        if not isinstance(exp, dict) or set(exp) - EXPECT_KEYS:
            err(f"{label}: expect 키는 {sorted(EXPECT_KEYS)}만")
    n_run = sum(1 for s in steps if isinstance(s, dict) and s.get("phase") == "run")
    if not 1 <= n_run <= 5:
        err("run 단계는 1~5개")

    cap = plan.get("capture") or {}
    if set(cap.get("presets", ["raw"])) - {"raw"}:
        err("v0.1 캡처 프리셋은 raw만")
    if cap.get("theme", "dark") not in ("dark", "light"):
        err("capture.theme은 dark 또는 light")
    return errors, warnings
