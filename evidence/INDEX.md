# evidence/INDEX：证据文件索引

| 文件 | 目标 | 结果 | 说明 |
| --- | --- | --- | --- |
| `raw_initial.txt` / `json_initial.json` | 初始态 `02_starter/` | 12 通过 / 25 失败（exit 1） | F1–F6 与 N 组全红；R5/R6/R7 被 F2/F4 缺陷连带红 |
| `raw_empty.txt` / `json_empty.json` | 空提交（空目录） | 0 通过 / 37 失败（exit 1） | 缺 `package.json`，全部判红 |
| `raw_reference.txt` / `json_reference.json` | 参考解 `03_reference/` | 37 通过 / 0 失败（exit 0） | 四态之「参考解全绿」 |
| `raw_reference_repeat.txt` / `json_reference_repeat.json` | 参考解复跑第二遍 | 37 通过 / 0 失败（exit 0） | 逐条结论与第一遍一致（`matrix.json.repeat.identical_verdicts=true`） |
| `raw_m1_closed_interval.txt` | 变异体 1（闭区间） | 35/37（F1 组 2 红） | 捕获 |
| `raw_m2_cancel_window.txt` | 变异体 2（窗口方向/时区） | 31/37（F2 组 6 红） | 捕获 |
| `raw_m3_no_validation.txt` | 变异体 3（缺服务端校验） | 31/37（F3 组 6 红） | 捕获 |
| `raw_m4_paging.txt` | 变异体 4（分页/排序） | 28/37（F4 组 9 红） | 捕获 |
| `raw_m5_no_dedup.txt` | 变异体 5（缺去重） | 36/37（F5 组 1 红） | 捕获 |
| `raw_m6_error_500.txt` | 变异体 6（异常未接） | 33/37（F6 组 4 红） | 捕获 |
| `raw_alt_1.txt` / `json_alt_1.json` | 等价实现 1 | 37/37（exit 0） | 判分器不误杀不同写法 |
| `raw_alt_2.txt` / `json_alt_2.json` | 等价实现 2 | 37/37（exit 0） | 同上 |
| `four_state_summary.txt` | 四态总表 | 变异体 6/6、等价实现 2/2、MISMATCH 0 | 人读入口 |
| `matrix.json` | 11 目标 + 复跑 | 结构化矩阵（含分组失败数） | 机读入口 |
| `mutants_summary.json` | 6 变异体 | `mutants_caught: 6` | 每个变异体的失败分组分布 |

复跑：`python3 scripts/run_evidence.py`（约 2 分钟，末行应为 `MISMATCH: 0`）。
