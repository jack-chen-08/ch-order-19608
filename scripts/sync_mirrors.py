#!/usr/bin/env python3
"""双路径镜像同步：02_starter → starter/、03_reference → solution/、04_verifier → verifier/。

用法（包根）：python3 scripts/sync_mirrors.py
任一文件改动后都要重跑本脚本，再跑 scripts/make_sha256sums.py。
"""
import pathlib
import shutil

PACK = pathlib.Path(__file__).resolve().parent.parent
PAIRS = [("02_starter", "starter"), ("03_reference", "solution"), ("04_verifier", "verifier")]
SKIP = shutil.ignore_patterns(
    "node_modules", ".svelte-kit", "build", "__pycache__", ".pytest_cache", ".git", "*.pyc"
)


def main():
    for src_name, dst_name in PAIRS:
        src = PACK / src_name
        dst = PACK / dst_name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst, ignore=SKIP)
        n = sum(1 for p in dst.rglob("*") if p.is_file())
        print("sync %s -> %s (%d files)" % (src_name, dst_name, n))


if __name__ == "__main__":
    main()
