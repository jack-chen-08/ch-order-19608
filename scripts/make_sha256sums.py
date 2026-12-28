#!/usr/bin/env python3
"""逐文件 SHA256 清单：写入包根 SHA256SUMS.txt。

用法（包根）：python3 scripts/make_sha256sums.py
排除：SHA256SUMS.txt 自身、node_modules、.svelte-kit、build、__pycache__、
      .pytest_cache、.git、*.pyc、package-lock.json（依赖锁不进清单）。
必须在 sync_mirrors.py 与 run_evidence.py 之后最后一步执行；改任何文件都要重跑。
"""
import hashlib
import pathlib

PACK = pathlib.Path(__file__).resolve().parent.parent
SKIP_DIRS = {"node_modules", ".svelte-kit", "build", "__pycache__", ".pytest_cache", ".git"}
SKIP_NAMES = {"SHA256SUMS.txt", "package-lock.json"}


def main():
    rows = []
    for path in sorted(PACK.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(PACK)
        parts = set(rel.parts)
        if parts & SKIP_DIRS:
            continue
        if path.name in SKIP_NAMES or path.suffix == ".pyc":
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        rows.append("%s  %s" % (digest, rel.as_posix()))
    (PACK / "SHA256SUMS.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("SHA256SUMS.txt: %d files" % len(rows))


if __name__ == "__main__":
    main()
