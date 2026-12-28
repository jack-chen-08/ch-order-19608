# RUN_LOG：本轮实测记录（2026-12-28）

环境：Node v22.24.0 / Python 3.12.13 / WSL2；包根 `/home/ubuntuuser/桌面/clawhunt/中标交付_20261228/19608`。

## 1. 判分器首跑（参考解）

```text
$ python3 04_verifier/verify.py --app 03_reference --label reference
PASS R1 status=200 body={'ok': True}
... (37 行全部 PASS，逐行内容在 evidence/raw_reference.txt)
VERIFY: PASS n=37 fail=0 elapsed=9.1s
RESULT reference 0 failed, 37 passed
```

## 2. 判分器首跑（初始态）

```text
$ python3 04_verifier/verify.py --app 02_starter --label initial
PASS R1 status=200 body={'ok': True}
PASS R4 status=200 bytes=18127 venueNames=True rows=40
FAIL R5 status=201 body={'id': 'b041', ...} list_total=1
FAIL R6 status=409 body={'error': {'code': 'E_CANCEL_WINDOW', ...}}
FAIL R7 status=404 code=E_NOT_FOUND ... | first=409 ...
PASS R8 / PASS R9 / PASS R10
（F1-1 至 F6-3 共 21 条全红，N1 至 N4 全红，逐行内容在 evidence/raw_initial.txt）
VERIFY: FAIL n=37 fail=25 elapsed=8.9s
RESULT initial 25 failed, 12 passed
```

## 3. 一键复跑（11 目标 + 复跑）

```text
$ python3 scripts/run_evidence.py
initial              exit=1 expect=1 passed=12 failed=25 OK
reference            exit=0 expect=0 passed=37 failed=0 OK
empty                exit=1 expect=1 passed=0 failed=37 OK
m1_closed_interval   exit=1 expect=1 passed=35 failed=2 OK
m2_cancel_window     exit=1 expect=1 passed=31 failed=6 OK
m3_no_validation     exit=1 expect=1 passed=31 failed=6 OK
m4_paging            exit=1 expect=1 passed=28 failed=9 OK
m5_no_dedup          exit=1 expect=1 passed=36 failed=1 OK
m6_error_500         exit=1 expect=1 passed=33 failed=4 OK
alt_1                exit=0 expect=0 passed=37 failed=0 OK
alt_2                exit=0 expect=0 passed=37 failed=0 OK
reference_repeat     exit=0 identical_verdicts=True
变异体捕获 6/6；等价实现满分 2/2；参考解复跑逐条一致 True。
MISMATCH: 0
real 2m1.500s
```

## 4. 判分包自检（pytest）

```text
$ python3 -m pytest -q 04_verifier/test_package.py
.....                                                                    [100%]
5 passed in 66.40s (0:01:06)
```

## 5. 门禁与完整性（收尾步骤，见 `docs/orders/19608.md` 第 9 节）

- `python3 scripts/sync_mirrors.py` → 三对镜像同步（输出 3 行文件数）；
- `python3 scripts/make_sha256sums.py` → 写 `SHA256SUMS.txt`；
- `sha256sum -c SHA256SUMS.txt | grep -v ': OK$'` → 无输出；
- `package_gate.py .` → 14 项全绿（14/14）；
- 五个禁用提示词（省略语、对勾符号、全角货币符号等）全文扫描：0 命中。

## 6. 本轮返工记录

| 日期 | 事项 | 处置 |
| --- | --- | --- |
| 2026-12-28 | N1 用例首版选的时段撞上种子数据（参考解也 409） | 改为 11:30–12:30 + 差分断言（默认 120 允许 / 240 拒绝），重跑全绿 |
| 2026-12-28 | 包内残留旧设计目录（`solution/`、`starter/`、`verifier/` 的早期草稿） | 移出包根到 `/tmp/19608_junk/`；以 `02_starter`、`03_reference`、`04_verifier` 为准，镜像由脚本生成 |
| 2026-12-28 | 初版 `test_package.py` 里残留一行无用 `MonkeyPatch` | 删除后重跑 5 passed |
| 2026-12-28 | 初始态 R5/R6/R7 连带红 | 如实保留并在 `docs/VERIFIER_REVIEW.md` 第 5 节登记（缺陷确实影响既有功能） |
