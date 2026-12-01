"""Shared driver for docker, podman and nerdctl: same arguments, only the executable name changes."""
import hashlib
import io
import json
import os
import platform
import shutil
import subprocess
import tarfile
import threading
import time

ORDER = ("podman", "nerdctl", "docker")
ARCH = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}
# Only the variables the runtime CLI needs to find its VM or socket. Nothing reaches the container.
ENV_KEEP = ("PATH", "HOME", "USER", "LOGNAME", "TMPDIR", "LANG")
ENV_PREFIX = ("XDG_", "DOCKER_", "CONTAINER_", "CONTAINERD_")

ALLOWED_EXT = {".png", ".gif", ".json", ".md", ".txt", ".log"}
MAX_FILE, MAX_TOTAL = 20 << 20, 200 << 20
MAX_STREAM = MAX_TOTAL + (64 << 20)  # tar bytes read from a container, including rejected members
MAX_OUTPUT = 2 << 20  # bytes kept per stream of one step; the rest is drained and dropped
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
        raise SbxError(f"{bin} {' '.join(args[:2])} failed: {msg}")
    return p


def run_capped(argv, input=None, timeout=None, env=None, cap=MAX_OUTPUT):
    """Like subprocess.run, but keeps at most `cap` bytes of stdout and of stderr so a noisy tool
    cannot exhaust host memory. Returns (exit code, stdout bytes, stderr bytes)."""
    p = subprocess.Popen(argv, stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    kept, dropped = [bytearray(), bytearray()], [0, 0]

    def pump(stream, i):
        for chunk in iter(lambda: stream.read(65536), b""):
            room = max(0, cap - len(kept[i]))
            kept[i] += chunk[:room]
            dropped[i] += len(chunk) - min(room, len(chunk))
        stream.close()

    threads = [threading.Thread(target=pump, args=(s, i), daemon=True) for i, s in enumerate((p.stdout, p.stderr))]
    for t in threads:
        t.start()
    if input is not None:
        try:
            p.stdin.write(input)
        except BrokenPipeError:
            pass
        p.stdin.close()
    try:
        rc = p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()
        raise
    for t in threads:
        t.join(timeout=10)
    out = [bytes(k) + (f"\n… {d} bytes of output dropped (limit {cap}) …\n".encode() if d else b"")
           for k, d in zip(kept, dropped)]
    return rc, out[0], out[1]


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
        raise SbxError(f"no usable container runtime (requested: {name})")
    return sorted(found, key=lambda f: not f["rootless"])[0]  # sort is stable, so ORDER is kept


class _Bounded:
    """File-like wrapper that refuses to read more than `limit` bytes in total."""

    def __init__(self, f, limit):
        self.f, self.left = f, limit

    def read(self, n=-1):
        b = self.f.read(n if n is not None and n >= 0 else 1 << 20)
        self.left -= len(b)
        if self.left < 0:
            raise SbxError("copy_out: stream exceeded the size limit, stopped")
        return b


def safe_extract(fileobj, dest, max_stream=MAX_STREAM):
    """Stream a tar and write only allowed regular files into dest (flattened).
    Returns (written names, rejected list). Never holds the whole archive in memory."""
    os.makedirs(dest, exist_ok=True)
    written, rejected, total = [], [], 0
    with tarfile.open(fileobj=_Bounded(fileobj, max_stream), mode="r|") as tf:
        for m in tf:
            if m.isdir():
                continue
            base, body, why = os.path.basename(m.name), b"", None
            if not m.isreg():
                why = "not a regular file"
            elif m.name.startswith("/") or ".." in m.name.split("/"):
                why = "path escapes the folder"
            elif os.path.splitext(base)[1].lower() not in ALLOWED_EXT:
                why = "extension not allowed"
            elif m.size > MAX_FILE or total + m.size > MAX_TOTAL:
                why = "too large"
            else:
                body = tf.extractfile(m).read()
                if base.lower().endswith(".png") and not body.startswith(PNG_SIG):
                    why = "not a PNG"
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


def stale_images(bin, root):
    """sbx-<name>:<hash> images whose hash no longer matches images/<name>/. Other images are never listed."""
    names = sorted(os.listdir(os.path.join(root, "images")))
    keep = {context_tag(n, os.path.join(root, "images", n)) for n in names}
    p = call(bin, ["images", "--format", "{{.Repository}}:{{.Tag}}"], check=False)
    out = []
    for ref in p.stdout.decode().split():
        repo, _, tag = ref.rpartition(":")
        short = f"{repo.rsplit('/', 1)[-1]}:{tag}"  # podman prefixes localhost/
        if repo.rsplit("/", 1)[-1] in {f"sbx-{n}" for n in names} and short not in keep:
            out.append(ref)
    return out


def context_tag(name, ctx):
    """Tag images with a hash of their folder, so editing a file triggers a rebuild."""
    h = hashlib.sha256()
    for f in sorted(os.listdir(ctx)):
        if f.startswith((".", "__pycache__")) or not os.path.isfile(os.path.join(ctx, f)):
            continue  # only real build inputs count; caches must not trigger rebuilds or crashes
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
            print(f"building image: {tag}", flush=True)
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

    def create(self, image, memory, cpus, max_file_bytes):
        self._c("network", "create", "--internal", *self.labels, self.net_int)
        self._c("network", "create", *self.labels, self.net_ext)
        self._c("volume", "create", *self.labels, self.vol)
        proxy = f"http://{self.proxy}:3128"
        env = {"HOME": "/home/sbx", "USER": "sbx", "PATH": SANDBOX_PATH, "PS1": r"sbx@sandbox:\w$ ",
               "HTTP_PROXY": proxy, "HTTPS_PROXY": proxy, "http_proxy": proxy, "https_proxy": proxy,
               "npm_config_prefix": "/work/.global", "PIP_USER": "1", "PYTHONUSERBASE": "/work/.global",
               "NODE_USE_ENV_PROXY": "1",  # make built-in Node fetch/http honor HTTPS_PROXY
               "NODE_OPTIONS": "--disable-warning=UNDICI-EHPA"}  # keep the experimental-feature warning out of every output
        envargs = [x for k, v in env.items() for x in ("-e", f"{k}={v}")]
        self._c("run", "-d", "--name", self.box, *self._harden(memory, cpus), "--network", self.net_int,
                "--ulimit", f"fsize={max_file_bytes}:{max_file_bytes}",  # kernel-enforced: no single file past the /work limit
                "-v", f"{self.vol}:/work", "-w", "/work", *envargs, image, "sleep", "infinity")

    def exec(self, cmd, timeout, tty=False, workdir=None, container=None, input=None, size=(100, 30), secrets=None):
        """secrets: {NAME: value} passed to this command only, as `-e NAME` with the value in our own
        environment, so values never appear in any process list and never reach install steps."""
        timeout = max(1, int(timeout))
        a = ["exec"]
        for k in secrets or {}:
            a += ["-e", k]
        if tty:
            a += ["-t", "-e", "TERM=xterm-256color", "-e", "FORCE_COLOR=1"]
            cmd = f"stty cols {size[0]} rows {size[1]} 2>/dev/null; {cmd}"  # exec -t reports width 0 otherwise
        if input is not None:
            a.append("-i")
        if workdir:
            a += ["-w", workdir]
        a += [container or self.box, "timeout", "-s", "KILL", str(timeout), "sh", "-c", cmd]
        t0 = time.monotonic()
        try:
            rc, out, err = run_capped([self.bin, *a], input=input, timeout=timeout + 30,
                                      env={**_env(), **(secrets or {})})
        except subprocess.TimeoutExpired:
            return {"exit": 137, "stdout": "", "stderr": "host-side timeout",
                    "seconds": round(time.monotonic() - t0, 1), "timeout": True}
        sec = round(time.monotonic() - t0, 1)
        return {"exit": rc, "stdout": out.decode("utf-8", "replace"),
                "stderr": err.decode("utf-8", "replace"), "seconds": sec,
                "timeout": rc == 137 and sec >= timeout - 1}

    def start_proxy(self, hosts):
        """hosts == '*' starts an unfiltered proxy (open mode). The sandbox never joins an external network directly."""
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
        raise SbxError("proxy did not start: " + self.stop_proxy()[-500:])

    def stop_proxy(self):
        p = self._c("logs", self.proxy, check=False)
        self._c("rm", "-f", self.proxy, check=False)
        return (p.stdout + p.stderr).decode("utf-8", "replace") if p.returncode == 0 else ""

    def start_capture(self, image, network="none"):
        self._c("run", "-d", "--name", self.cap, *self._harden("2g", 2), "--network", network,
                "-e", "HOME=/home/sbx", image, "sleep", "infinity")

    def copy_out(self, container, path, dest):
        p = subprocess.Popen([self.bin, "exec", container, "tar", "-cf", "-", "-C", path, "."],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=_env())
        timer = threading.Timer(120, p.kill)
        timer.start()
        try:
            return safe_extract(p.stdout, dest)
        except tarfile.TarError as e:
            raise SbxError(f"copy_out: unreadable tar stream ({e})")
        finally:
            timer.cancel()
            if p.poll() is None:
                p.kill()
            p.wait()

    def destroy(self):
        for c in (self.cap, self.proxy, self.box):
            self._c("rm", "-f", c, check=False)
        self._c("volume", "rm", "-f", self.vol, check=False)
        for n in (self.net_int, self.net_ext):
            self._c("network", "rm", n, check=False)
        return leftovers(self.bin, self.label)
