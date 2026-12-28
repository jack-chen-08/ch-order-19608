# AC_MAP：需求原文验收口径 → 本包用例/证据映射

| AC | 原文口径 | 落点（包内文件） | 对应用例 | 证据 |
| --- | --- | --- | --- | --- |
| AC1 完整题 | 任务说明 + 初始 workspace + 参考解 + verifier 齐全 | `task/TASK.md`、`docs/SPEC.md`、`02_starter/`、`03_reference/`、`04_verifier/`、`mutants/`、`variants/` | R1–R10、F1–F6、N1–N4 | `evidence/matrix.json`、`evidence/four_state_summary.txt` |
| AC2 独立启动与稳定复现 | 环境变量注入（`DATA_DIR/RULES_FILE/NOW/PORT`）、固定时钟、固定 seed | `ENVIRONMENT.md`、`04_verifier/harness.py`、`scripts/run_evidence.py` | R1–R10 | `evidence/raw_reference.txt`、`evidence/raw_initial.txt`、`evidence/raw_empty.txt`；`matrix.json.repeat.identical_verdicts=true` |
| AC3 独立判分器覆盖功能与回归 | 黑盒 HTTP、不 import 候选、oracle 独立重算、隐藏夹具 | `04_verifier/DESIGN.md`、`oracle.py`、`hidden/expected_conflicts.json`、`docs/VERIFIER_REVIEW.md` | R 组 10 条（回归）+ F1–F6 共 23 条（功能）+ N 组 4 条 | `evidence/json_reference.json`（37/37）、`evidence/raw_initial.txt`（25 红） |
| AC4 不完整/规避不通过，正确实现都通过 | 6 个变异体各回退一处；2 个等价实现满分；N 组挡硬编码 | `mutants/m1..m6`、`variants/alt_1|alt_2`、`scripts/build_mutants.py` | m1→F1、m2→F2、m3→F3、m4→F4、m5→F5、m6→F6 | `evidence/mutants_summary.json`（6/6 捕获）、`evidence/json_alt_1.json`、`evidence/json_alt_2.json`（各 37/37） |
| AC5 来源与授权 | 全合成数据、无第三方版权素材、代码与文档许可 | `docs/SOURCES_AND_LICENSES.md`、`05_license/授权说明.md`、`05_license/LICENSE_CC0.txt` | — | `scripts/gen_seed.py`（seed=20261228 生成种子数据） |

## 评分与门槛

| 项 | 定义 | 位置 |
| --- | --- | --- |
| 单条分值 | 1 分 / 37 条 | `docs/RUBRIC.md`、`04_rubric/rubric.json` |
| 硬门槛 | R 组任一红 → FAIL | `docs/BLOCKING_CRITERIA.md` |
| 退出码 | 0 全绿 / 1 有红 / 2 环境或构建错误 | `04_verifier/verify.py` |
