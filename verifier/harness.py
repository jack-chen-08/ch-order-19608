"""Node / SvelteKit 候选的装载、构建与 HTTP 探测。

判分器不 import 候选代码：候选源码被复制到 /tmp/19608_run/<label>/，
用一次性装好的依赖（/tmp/19608_deps/node_modules，软链进副本）跑 `npm run build`，
再以 `node build` 起一个进程（PORT 取空闲端口、HOST=127.0.0.1、DATA_DIR 指向临时数据副本、
RULES_FILE 指向该副本里的 rules.json、NOW 固定测试时钟），逐条用例走 HTTP 断言。
"""
import hashlib
import json
import os
import pathlib
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request

DEPS_DIR = pathlib.Path("/tmp/19608_deps")
RUN_ROOT = pathlib.Path("/tmp/19608_run")
EXCLUDE = {"node_modules", "build", ".svelte-kit", "__pycache__", ".venv", ".git", ".pytest_cache"}
NOW_DEFAULT = "2027-01-05T09:00:00+08:00"

ENTRY_FILES = ("package.json", "src/routes/health/+server.js", "src/lib/domain.js", "src/lib/bookings.js")


def free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def src_hash(src):
    digest = hashlib.sha256()
    for path in sorted(src.rglob("*")):
        if any(part in EXCLUDE for part in path.parts):
            continue
        if path.is_file():
            digest.update(path.relative_to(src).as_posix().encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
    return digest.hexdigest()


class CaseServer:
    """一次用例的独立服务进程：独立数据副本 + 独立端口。"""

    def __init__(self, harness, now, rules, seq):
        self.h = harness
        self.now = now
        self.rules = dict(rules or {})
        self.seq = seq
        self.proc = None
        self._fh = None

    def __enter__(self):
        base = self.h.run_dir / "cases" / ("case%02d" % self.seq)
        if base.exists():
            shutil.rmtree(base)
        base.mkdir(parents=True)
        self.data_dir = base / "data"
        shutil.copytree(self.h.run_dir / "data", self.data_dir)
        if self.rules:
            rules_file = self.data_dir / "rules.json"
            payload = json.loads(rules_file.read_text(encoding="utf-8"))
            payload.update(self.rules)
            rules_file.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        self.port = free_port()
        env = dict(os.environ)
        env.update({
            "PORT": str(self.port),
            "HOST": "127.0.0.1",
            "DATA_DIR": str(self.data_dir),
            "RULES_FILE": str(self.data_dir / "rules.json"),
            "NOW": self.now,
            "NODE_ENV": "production",
            "TZ": "UTC",  # 消除宿主机时区差异，使未按 timezone_offset 解析的候选行为可复现
        })
        self.logfile = base / "server.log"
        self._fh = open(str(self.logfile), "w", encoding="utf-8")
        self.proc = subprocess.Popen(["node", "build"], cwd=str(self.h.run_dir), env=env,
                                     stdout=self._fh, stderr=self._fh)
        deadline = time.time() + self.h.timeout
        last = ""
        while time.time() < deadline:
            if self.proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen(self.url("/health"), timeout=2) as resp:
                    if resp.status == 200:
                        return self
            except Exception as exc:  # noqa: BLE001
                last = str(exc)
            time.sleep(0.2)
        raise RuntimeError("server not ready (%s) %s" % (last, self.tail()))

    def tail(self):
        try:
            return self.logfile.read_text(encoding="utf-8")[-400:]
        except Exception:  # noqa: BLE001
            return ""

    def url(self, path):
        return "http://127.0.0.1:%d%s" % (self.port, path)

    def request(self, path, method="GET", body=None, raw=None):
        data = None
        headers = {}
        if raw is not None:
            data = raw.encode("utf-8")
            headers["content-type"] = "application/json"
        elif body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["content-type"] = "application/json"
        req = urllib.request.Request(self.url(path), data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8", "replace")

    def get(self, path):
        return self.request(path, "GET")

    def post(self, path, body=None, raw=None):
        return self.request(path, "POST", body=body, raw=raw)

    def get_json(self, path):
        status, text = self.get(path)
        try:
            return status, json.loads(text)
        except Exception:  # noqa: BLE001
            return status, None

    def post_json(self, path, body=None, raw=None):
        status, text = self.post(path, body=body, raw=raw)
        try:
            return status, json.loads(text)
        except Exception:  # noqa: BLE001
            return status, None

    def __exit__(self, *exc):
        if self.proc is not None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=10)
            except Exception:  # noqa: BLE001
                try:
                    self.proc.kill()
                except Exception:  # noqa: BLE001
                    pass
            self.proc = None
        if self._fh is not None:
            try:
                self._fh.close()
            except Exception:  # noqa: BLE001
                pass
            self._fh = None
        return False


class Harness:
    def __init__(self, pack_root, app_dir, label=None, timeout=60):
        self.root = pathlib.Path(pack_root)
        self.app_dir = pathlib.Path(app_dir).resolve()
        self.label = (label or self.app_dir.name or "candidate")
        safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in self.label)
        self.run_dir = RUN_ROOT / safe
        self.timeout = timeout
        self._seq = 0
        self.build_note = ""

    # ---------------- 依赖与构建 ----------------
    def ensure_deps(self):
        DEPS_DIR.mkdir(parents=True, exist_ok=True)
        pkg = self.app_dir / "package.json"
        digest = hashlib.sha256(pkg.read_bytes()).hexdigest()
        marker = DEPS_DIR / ".pkg_hash"
        ok = (DEPS_DIR / "node_modules").is_dir() and marker.is_file() and marker.read_text().strip() == digest
        if ok:
            return
        shutil.copy2(pkg, DEPS_DIR / "package.json")
        proc = subprocess.run(["npm", "install", "--no-audit", "--no-fund"], cwd=str(DEPS_DIR),
                              capture_output=True, text=True, timeout=900)
        if proc.returncode != 0:
            raise RuntimeError("npm install failed: %s" % (proc.stderr or proc.stdout)[-400:])
        marker.write_text(digest)

    def prepare(self):
        missing = [rel for rel in ENTRY_FILES if not (self.app_dir / rel).is_file()]
        if missing:
            raise RuntimeError("candidate missing files: %s" % ", ".join(missing))
        self.ensure_deps()
        digest = src_hash(self.app_dir)
        marker = self.run_dir / ".buildhash"
        if marker.is_file() and marker.read_text().strip() == digest and (self.run_dir / "build" / "index.js").is_file():
            self.build_note = "reused"
            return
        if self.run_dir.exists():
            shutil.rmtree(self.run_dir)
        self.run_dir.mkdir(parents=True)
        for item in sorted(self.app_dir.iterdir()):
            if item.name in EXCLUDE:
                continue
            if item.is_dir():
                shutil.copytree(item, self.run_dir / item.name,
                                ignore=shutil.ignore_patterns(*EXCLUDE))
            else:
                shutil.copy2(item, self.run_dir / item.name)
        os.symlink(str(DEPS_DIR / "node_modules"), str(self.run_dir / "node_modules"))
        proc = subprocess.run(["npm", "run", "build"], cwd=str(self.run_dir),
                              capture_output=True, text=True, timeout=900)
        log = proc.stdout + "\n" + proc.stderr
        (self.run_dir / "_build.log").write_text(log, encoding="utf-8")
        entry = self.run_dir / "build" / "index.js"
        if proc.returncode != 0 or not entry.is_file():
            self.build_note = "failed"
            raise RuntimeError("npm run build failed: %s" % log[-400:])
        marker.write_text(digest)
        self.build_note = "built"

    # ---------------- 用例服务 ----------------
    def case_server(self, now=NOW_DEFAULT, rules=None):
        self._seq += 1
        return CaseServer(self, now=now, rules=rules, seq=self._seq)

    def run_unit_tests(self):
        """候选自带的 node --test 既有测试。"""
        tests_dir = self.run_dir / "tests"
        files = sorted(str(p.relative_to(self.run_dir)) for p in tests_dir.glob("*.test.js")) if tests_dir.is_dir() else []
        if not files:
            return 1, 0, 0, "no tests/*.test.js"
        proc = subprocess.run(["node", "--test"] + files, cwd=str(self.run_dir),
                              capture_output=True, text=True, timeout=300)
        out = proc.stdout + proc.stderr
        passed = failed = 0
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("# pass"):
                passed = int(line.split()[-1])
            elif line.startswith("# fail"):
                failed = int(line.split()[-1])
        return proc.returncode, passed, failed, out[-300:]

    def close(self):
        pass
