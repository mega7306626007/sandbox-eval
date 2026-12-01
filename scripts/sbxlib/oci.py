"""docker · podman · nerdctl 공용 드라이버. 실행 파일 이름만 바꿔 같은 인자로 호출한다."""
import hashlib
import io
import json
import os
import platform
import shutil
import subprocess
import tarfile
import time

ORDER = ("podman", "nerdctl", "docker")
ARCH = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}
# 런타임 CLI가 VM·소켓을 찾는 데 필요한 변수만 넘긴다. 컨테이너에는 아무것도 넘어가지 않는다.
ENV_KEEP = ("PATH", "HOME", "USER", "LOGNAME", "TMPDIR", "LANG")
ENV_PREFIX = ("XDG_", "DOCKER_", "CONTAINER_", "CONTAINERD_")

ALLOWED_EXT = {".png", ".gif", ".json", ".md", ".txt", ".log"}
MAX_FILE, MAX_TOTAL = 20 << 20, 200 << 20
PNG_SIG = b"\x89PNG\r\n\x1a\n"
SANDBOX_PATH = "/work/.global/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


class SbxError(Exception):
    pass


def _env():
    return {k: v for k, v in os.environ.items() if k in ENV_KEEP or k.startswith(ENV_PREFIX)}


def call(bin, args, input=None, timeout=None, check=True):
    p = subprocess.run([bin, *args], input=input, capture_output=True, timeout=timeout, env=_env())
    if check and p.returncode != 0:
        msg = p.stderr.decode("utf-8", "replace").strip()[-800:]
        raise SbxError(f"{bin} {' '.join(args[:2])} 실패: {msg}")
    return p


def _info(bin):
    p = call(bin, ["info", "--format", "json"], timeout=60, check=False)
    try:
        d = json.loads(p.stdout) if p.returncode == 0 else None
    except ValueError:
        d = None
    if not d:
        return None
    if "host" in d:  # podman
        h = d["host"]
        rootless, mem, arch = h.get("security", {}).get("rootless"), h.get("memTotal", 0), h.get("arch", "")
        version = d.get("version", {}).get("Version", "")
    else:  # docker, nerdctl
        rootless = "rootless" in " ".join(d.get("SecurityOptions") or [])
        mem, arch, version = d.get("MemTotal", 0), d.get("Architecture", ""), d.get("ServerVersion", "")
    arch = ARCH.get(arch) or ARCH.get(platform.machine(), "amd64")
    return {"backend": bin, "version": version, "rootless": bool(rootless), "mem": int(mem or 0), "arch": arch}


def detect():
    return [i for b in ORDER if shutil.which(b) and (i := _info(b))]


def select(name="auto"):
    found = detect()
    if name != "auto":
        found = [f for f in found if f["backend"] == name]
    if not found:
        raise SbxError(f"쓸 수 있는 컨테이너 런타임이 없음 (요청: {name})")
    return sorted(found, key=lambda f: not f["rootless"])[0]  # 정렬은 안정적이라 ORDER 순서 유지


def safe_extract(data, dest):
    """tar 바이트에서 허용된 일반 파일만 dest에 평평하게 쓴다. (기록한 이름, 거부 목록) 반환."""
    os.makedirs(dest, exist_ok=True)
    written, rejected, total = [], [], 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tf:
        for m in tf:
            if m.isdir():
                continue
            base, body, why = os.path.basename(m.name), b"", None
            if not m.isreg():
                why = "일반 파일 아님"
            elif m.name.startswith("/") or ".." in m.name.split("/"):
                why = "경로 이탈"
            elif os.path.splitext(base)[1].lower() not in ALLOWED_EXT:
                why = "허용되지 않은 확장자"
            elif m.size > MAX_FILE or total + m.size > MAX_TOTAL:
                why = "크기 초과"
            else:
                body = tf.extractfile(m).read()
                if base.lower().endswith(".png") and not body.startswith(PNG_SIG):
                    why = "PNG 형식 아님"
            if why:
                rejected.append({"name": m.name, "reason": why})
                continue
            path = os.path.join(dest, base)
            if os.path.islink(path):
                os.unlink(path)
            with open(path, "wb") as f:
                f.write(body)
            total += len(body)
            written.append(base)
    return written, rejected


def leftovers(bin, label):
    out = []
    for kind, args in (("container", ["ps", "-a"]), ("volume", ["volume", "ls"]), ("network", ["network", "ls"])):
        fmt = "{{.Names}}" if kind == "container" else "{{.Name}}"
        p = call(bin, [*args, "--filter", f"label={label}", "--format", fmt], check=False)
        out += [f"{kind}:{n}" for n in p.stdout.decode().split()]
    return out


def gc(bin):
    found = leftovers(bin, "sbx=1")
    for item in found:
        kind, name = item.split(":", 1)
        args = {"container": ["rm", "-f"], "volume": ["volume", "rm", "-f"], "network": ["network", "rm"]}[kind]
        call(bin, [*args, name], check=False)
    return found


def context_tag(name, ctx):
    """이미지 폴더 내용의 해시를 태그로 쓴다. 파일을 고치면 자동으로 다시 빌드된다."""
    h = hashlib.sha256()
    for f in sorted(os.listdir(ctx)):
        h.update(f.encode())
        with open(os.path.join(ctx, f), "rb") as fh:
            h.update(fh.read())
    return f"sbx-{name}:{h.hexdigest()[:12]}"


class Sandbox:
    def __init__(self, info, run_id, runtime="default"):
        self.bin, self.arch, self.id, self.runtime = info["backend"], info["arch"], run_id, runtime
        p = f"sbx-{run_id}"
        self.box, self.proxy, self.cap = f"{p}-box", f"{p}-proxy", f"{p}-cap"
        self.net_int, self.net_ext, self.vol = f"{p}-int", f"{p}-ext", f"{p}-work"
        self.label = f"sbx.run={run_id}"
        self.labels = ["--label", "sbx=1", "--label", self.label]
        self.proxy_image = None

    def _c(self, *args, **kw):
        return call(self.bin, list(args), **kw)

    def ensure_image(self, tag, ctx):
        if self._c("image", "inspect", tag, check=False).returncode != 0:
            print(f"이미지 빌드: {tag}", flush=True)
            self._c("build", "--platform", f"linux/{self.arch}", "-t", tag, ctx, timeout=3600)
        return self._c("image", "inspect", "--format", "{{.Id}}", tag).stdout.decode().strip()

    def _harden(self, memory, cpus):
        a = ["--platform", f"linux/{self.arch}", "--hostname", "sandbox",
             "--user", "10001:10001", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
             "--read-only",
             "--tmpfs", "/tmp:rw,exec,nosuid,size=512m,mode=1777",
             "--tmpfs", "/home/sbx:rw,exec,nosuid,size=1g,mode=1777",
             "--pids-limit", "512", "--memory", memory, "--cpus", str(cpus)]
        if self.runtime != "default":
            a += ["--runtime", self.runtime]
        return a + self.labels

    def create(self, image, memory, cpus, env_file=None):
        self._c("network", "create", "--internal", *self.labels, self.net_int)
        self._c("network", "create", *self.labels, self.net_ext)
        self._c("volume", "create", *self.labels, self.vol)
        proxy = f"http://{self.proxy}:3128"
        env = {"HOME": "/home/sbx", "USER": "sbx", "PATH": SANDBOX_PATH, "PS1": r"sbx@sandbox:\w$ ",
               "HTTP_PROXY": proxy, "HTTPS_PROXY": proxy, "http_proxy": proxy, "https_proxy": proxy,
               "npm_config_prefix": "/work/.global", "PIP_USER": "1", "PYTHONUSERBASE": "/work/.global",
               "NODE_USE_ENV_PROXY": "1",  # Node 내장 fetch·http가 HTTPS_PROXY를 따르게 함
               "NODE_OPTIONS": "--disable-warning=UNDICI-EHPA"}  # 위 설정의 실험 기능 경고가 모든 출력에 섞이지 않게
        envargs = [x for k, v in env.items() for x in ("-e", f"{k}={v}")]
        if env_file:  # 파일 경로로 넘겨 키 값이 호스트 프로세스 목록에 보이지 않게 한다
            envargs += ["--env-file", env_file]
        self._c("run", "-d", "--name", self.box, *self._harden(memory, cpus), "--network", self.net_int,
                "-v", f"{self.vol}:/work", "-w", "/work", *envargs, image, "sleep", "infinity")

    def exec(self, cmd, timeout, tty=False, workdir=None, container=None, input=None, size=(100, 30)):
        timeout = max(1, int(timeout))
        a = ["exec"]
        if tty:
            a += ["-t", "-e", "TERM=xterm-256color", "-e", "FORCE_COLOR=1"]
            cmd = f"stty cols {size[0]} rows {size[1]} 2>/dev/null; {cmd}"  # exec -t는 폭을 0으로 잡는다
        if input is not None:
            a.append("-i")
        if workdir:
            a += ["-w", workdir]
        a += [container or self.box, "timeout", "-s", "KILL", str(timeout), "sh", "-c", cmd]
        t0 = time.monotonic()
        try:
            p = self._c(*a, input=input, timeout=timeout + 30, check=False)
        except subprocess.TimeoutExpired:
            return {"exit": 137, "stdout": "", "stderr": "호스트 측 제한 시간 초과",
                    "seconds": round(time.monotonic() - t0, 1), "timeout": True}
        sec = round(time.monotonic() - t0, 1)
        return {"exit": p.returncode, "stdout": p.stdout.decode("utf-8", "replace"),
                "stderr": p.stderr.decode("utf-8", "replace"), "seconds": sec,
                "timeout": p.returncode == 137 and sec >= timeout - 1}

    def start_proxy(self, hosts):
        """hosts가 '*'이면 필터 없는 프록시(open 모드). 샌드박스는 어떤 모드에서도 외부망에 직접 붙지 않는다."""
        allow = "*" if hosts == "*" else " ".join(sorted(set(hosts)))
        self._c("run", "-d", "--name", self.proxy, "--platform", f"linux/{self.arch}",
                "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--read-only",
                "--tmpfs", "/tmp", "--user", "65534:65534", "--memory", "256m", *self.labels,
                "--network", self.net_ext, "--network", self.net_int,
                "-e", f"SBX_ALLOW={allow}", self.proxy_image)
        for _ in range(20):
            if self._c("exec", self.proxy, "nc", "-z", "127.0.0.1", "3128", check=False).returncode == 0:
                return
            time.sleep(0.5)
        raise SbxError("프록시가 뜨지 않음: " + self.stop_proxy()[-500:])

    def stop_proxy(self):
        p = self._c("logs", self.proxy, check=False)
        self._c("rm", "-f", self.proxy, check=False)
        return (p.stdout + p.stderr).decode("utf-8", "replace") if p.returncode == 0 else ""

    def start_capture(self, image):
        self._c("run", "-d", "--name", self.cap, *self._harden("2g", 2), "--network", "none",
                "-e", "HOME=/home/sbx", image, "sleep", "infinity")

    def copy_out(self, container, path, dest):
        p = self._c("exec", container, "tar", "-cf", "-", "-C", path, ".", timeout=120)
        return safe_extract(p.stdout, dest)

    def destroy(self):
        for c in (self.cap, self.proxy, self.box):
            self._c("rm", "-f", c, check=False)
        self._c("volume", "rm", "-f", self.vol, check=False)
        for n in (self.net_int, self.net_ext):
            self._c("network", "rm", n, check=False)
        return leftovers(self.bin, self.label)
