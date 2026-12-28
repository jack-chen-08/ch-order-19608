#!/usr/bin/env python3
"""19608 Courtside 场地预约台（SvelteKit 全栈·缺陷修复）verifier。

用法：
  python3 04_verifier/verify.py --app 03_reference [--label reference] [--json out.json] [--only F1,F2]

输出：每条用例一行 PASS/FAIL + 末尾两行汇总
  VERIFY: PASS n=37 fail=0
  RESULT reference 0 failed, 37 passed
退出码 0=全过，1=有失败，2=参数/环境错误（含候选构建失败）。

判分器不 import 候选代码：候选被复制到 /tmp/19608_run/<label>/，
`npm run build` 后以 `node build` 起进程，全程 HTTP 黑盒断言；
期望值由 oracle.py 独立重算并与 hidden/expected_conflicts.json 比对。
"""
import argparse
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
PACK_ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import cases  # noqa: E402
import harness  # noqa: E402
import oracle as oracle_mod  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True, help="候选实现目录（SvelteKit 项目根）")
    ap.add_argument("--label", default=None)
    ap.add_argument("--only", default="", help="只跑指定组，如 R,F1,N")
    ap.add_argument("--json", dest="json_out", default="")
    ap.add_argument("--no-build", action="store_true", help="复用已有构建产物（调试用）")
    args = ap.parse_args()

    app_dir = pathlib.Path(args.app)
    if not app_dir.is_absolute():
        app_dir = (pathlib.Path.cwd() / app_dir).resolve()
    label = args.label or app_dir.name

    try:
        o = oracle_mod.Oracle(PACK_ROOT)
    except RuntimeError as exc:
        print("ORACLE: ERROR %s" % exc)
        return 2

    h = harness.Harness(PACK_ROOT, app_dir, label=label)
    all_cases = list(cases.CASES)
    only = {g.strip().upper() for g in args.only.split(",") if g.strip()}
    if only:
        all_cases = [c for c in all_cases if c[0].split("-")[0].upper() in only]

    missing = [rel for rel in harness.ENTRY_FILES if not (app_dir / rel).is_file()]
    build_error = ""
    if not missing:
        try:
            h.prepare()
        except Exception as exc:  # noqa: BLE001
            build_error = "%s: %s" % (type(exc).__name__, str(exc)[:300])

    results = []
    t0 = time.time()
    for cid, desc, fn in all_cases:
        if missing:
            ok, detail = False, "candidate missing files: %s" % ", ".join(missing[:2])
        elif build_error:
            ok, detail = False, "build failed: %s" % build_error
        else:
            try:
                ok, detail = fn(h, o)
            except Exception as exc:  # noqa: BLE001
                ok, detail = False, "%s: %s" % (type(exc).__name__, str(exc)[:200])
        results.append({"id": cid, "desc": desc, "ok": bool(ok), "detail": str(detail)})
        print("%s %s %s" % ("PASS" if ok else "FAIL", cid, detail))

    h.close()
    fail = sum(1 for r in results if not r["ok"])
    n = len(results)
    print("VERIFY: %s n=%d fail=%d elapsed=%.1fs" % ("PASS" if fail == 0 else "FAIL", n, fail, time.time() - t0))
    print("RESULT %s %d failed, %d passed" % (label, fail, n - fail))

    if args.json_out:
        path = pathlib.Path(args.json_out)
        path.write_text(json.dumps({
            "label": label, "app": str(app_dir), "total": n, "failed": fail, "passed": n - fail,
            "build": h.build_note, "cases": results,
        }, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print("VERIFY: ERROR %s: %s" % (type(exc).__name__, exc))
        sys.exit(2)
