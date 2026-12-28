#!/usr/bin/env python3
"""19608 一键复跑：11 个目标（初始/参考/空提交/6 变异体/2 等价实现）。

用法（包根）：python3 scripts/run_evidence.py [--skip-repeat]
输出：evidence/raw_<label>.txt、evidence/json_<label>.json、
      evidence/mutants_summary.json、evidence/matrix.json、
      evidence/four_state_summary.txt，末行 MISMATCH: <n>。
退出码 0 = 全部与预期一致，1 = 有偏差。
"""
import argparse
import json
import pathlib
import subprocess
import sys

PACK = pathlib.Path(__file__).resolve().parent.parent
VERIFY = PACK / "04_verifier" / "verify.py"
EVID = PACK / "evidence"

# (label, app 相对路径, 期望退出码)
TARGETS = [
    ("initial", "02_starter", 1),
    ("reference", "03_reference", 0),
    ("empty", "@empty", 1),
    ("m1_closed_interval", "mutants/m1_closed_interval", 1),
    ("m2_cancel_window", "mutants/m2_cancel_window", 1),
    ("m3_no_validation", "mutants/m3_no_validation", 1),
    ("m4_paging", "mutants/m4_paging", 1),
    ("m5_no_dedup", "mutants/m5_no_dedup", 1),
    ("m6_error_500", "mutants/m6_error_500", 1),
    ("alt_1", "variants/alt_1", 0),
    ("alt_2", "variants/alt_2", 0),
]


def groups_of(cases):
    out = {}
    for c in cases:
        g = c["id"].split("-")[0]
        slot = out.setdefault(g, {"total": 0, "failed": 0})
        slot["total"] += 1
        if not c["ok"]:
            slot["failed"] += 1
    return out


def run_one(label, app_rel):
    EVID.mkdir(exist_ok=True)
    if app_rel == "@empty":
        empty_dir = pathlib.Path("/tmp/19608_empty_app")
        if empty_dir.exists():
            for child in empty_dir.iterdir():
                child.unlink()
        empty_dir.mkdir(parents=True, exist_ok=True)
        app = empty_dir
    else:
        app = PACK / app_rel
    raw = EVID / ("raw_%s.txt" % label)
    js = EVID / ("json_%s.json" % label)
    proc = subprocess.run(
        [sys.executable, str(VERIFY), "--app", str(app), "--label", label, "--json", str(js)],
        capture_output=True, text=True, timeout=1800,
    )
    raw.write_text(proc.stdout + (("\n[stderr]\n" + proc.stderr) if proc.stderr.strip() else ""), encoding="utf-8")
    data = json.loads(js.read_text(encoding="utf-8")) if js.is_file() else {}
    return proc.returncode, data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-repeat", action="store_true")
    args = ap.parse_args()

    rows = []
    mismatch = 0
    for label, app_rel, want in TARGETS:
        rc, data = run_one(label, app_rel)
        got_failed = data.get("failed")
        got_passed = data.get("passed")
        ok = (rc == want)
        mismatch += 0 if ok else 1
        rows.append({
            "label": label, "app": app_rel, "expect_exit": want, "exit": rc,
            "total": data.get("total", 0), "passed": got_passed, "failed": got_failed,
            "groups": groups_of(data.get("cases", [])), "as_expected": ok,
            "elapsed_build": data.get("build", ""),
        })
        print("%-20s exit=%d expect=%d passed=%s failed=%s %s" % (
            label, rc, want, got_passed, got_failed, "OK" if ok else "MISMATCH"))

    # 复跑一致性：再跑一遍 reference，比较逐用例结论
    repeat = {}
    if not args.skip_repeat:
        ref_first = None
        for label, app_rel, _want in TARGETS:
            if label == "reference":
                ref_first = json.loads((EVID / "json_reference.json").read_text(encoding="utf-8"))
        rc2, data2 = run_one("reference_repeat", "03_reference")
        verdict1 = [(c["id"], c["ok"]) for c in ref_first["cases"]]
        verdict2 = [(c["id"], c["ok"]) for c in data2["cases"]]
        same = verdict1 == verdict2
        repeat = {"exit": rc2, "passed": data2.get("passed"), "failed": data2.get("failed"),
                  "identical_verdicts": same}
        if not (rc2 == 0 and same):
            mismatch += 1
        print("reference_repeat     exit=%d identical_verdicts=%s" % (rc2, same))

    mutants = [r for r in rows if r["label"].startswith("m")]
    variants = [r for r in rows if r["label"].startswith("alt_")]
    summary = {
        "mutants_total": len(mutants),
        "mutants_caught": sum(1 for r in mutants if r["as_expected"]),
        "mutants": {r["label"]: {"failed": r["failed"], "passed": r["passed"],
                                 "groups_failed": {g: v["failed"] for g, v in r["groups"].items() if v["failed"]},
                                 "caught": r["as_expected"]} for r in mutants},
        "variants_total": len(variants),
        "variants_full_score": sum(1 for r in variants if r["exit"] == 0 and r["failed"] == 0),
        "variants": {r["label"]: {"passed": r["passed"], "failed": r["failed"]} for r in variants},
    }
    (EVID / "mutants_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    matrix = {"targets": rows, "repeat": repeat,
              "four_state": {r["label"]: {"passed": r["passed"], "failed": r["failed"], "exit": r["exit"]}
                             for r in rows}}
    (EVID / "matrix.json").write_text(json.dumps(matrix, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = []
    lines.append("19608 Courtside 场地预约台 四态与变异体矩阵（n=37 条用例）")
    lines.append("")
    lines.append("| 目标 | 预期 | 退出码 | 通过 | 失败 | 分组失败 | 判定 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        gf = ",".join("%s:%d" % (g, v["failed"]) for g, v in sorted(r["groups"].items()) if v["failed"]) or "-"
        lines.append("| %s | %s | %d | %s | %s | %s | %s |" % (
            r["label"], "红" if r["expect_exit"] == 1 else "绿", r["exit"],
            r["passed"], r["failed"], gf, "符合" if r["as_expected"] else "偏差"))
    lines.append("")
    lines.append("变异体捕获 %d/%d；等价实现满分 %d/%d；参考解复跑逐条一致 %s。" % (
        summary["mutants_caught"], summary["mutants_total"],
        summary["variants_full_score"], summary["variants_total"],
        repeat.get("identical_verdicts", "未跑")))
    lines.append("MISMATCH: %d" % mismatch)
    (EVID / "four_state_summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-3:]))
    return 0 if mismatch == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
