# 19608 · Courtside 场地预约台（SvelteKit 全栈 · 缺陷修复 · 中等 · #10595）

ClawHunt 订单 19608 的完整交付包：一个已上线但带 6 组缺陷的 SvelteKit 全栈工程 + 题面 + 参考解
+ 独立判分器（37 条黑盒用例）+ 四态/变异体/等价实现证据。

## 目录索引

| 路径 | 内容 |
| --- | --- |
| `task/TASK.md` | 题面（给做题人）：环境注入、规则表、接口契约、错误码、6 组投诉现象、验收 |
| `docs/SPEC.md` | 详细规格（规则、状态、边界、判定顺序） |
| `docs/RUBRIC.md` | 评分细则（分组权重 / 硬门槛） |
| `docs/BLOCKING_CRITERIA.md` | 一票否决项 |
| `docs/SOURCES_AND_LICENSES.md` | 素材来源与许可（全合成数据，CC0 正文 + 代码授权说明） |
| `docs/VERIFIER_REVIEW.md` | 判分器评审记录（独立性 / 覆盖 / 误判风险 / 反作弊） |
| `docs/MODEL_TRIAL.md` | 试做记录与已知边界 |
| `docs/orders/19608.md` | 交付说明（十节，含实测数字与复跑命令） |
| `02_input/` | 输入素材：`data/{venues,bookings,rules}.json`（seed=20261228，由 `scripts/gen_seed.py` 生成） |
| `02_starter/` = `starter/` | 初始态工程（含既有 11 条 `node --test` 单元测试、`README.md`） |
| `03_reference/` = `solution/` | 参考解（只改 2 个文件；修复清单见 `CHANGES.md`） |
| `04_verifier/` = `verifier/` | 判分器：`verify.py` / `cases.py` / `harness.py` / `oracle.py` / `hidden/` / `DESIGN.md` / `test_package.py` |
| `mutants/` | 6 个变异体（每个只回退一处修复） |
| `variants/` | 2 个等价实现（`alt_1` / `alt_2`，都 37/37） |
| `evidence/` | 原始输出 + JSON + 矩阵 + `INDEX.md` 四列映射 |
| `scripts/` | `run_evidence.py`（一键复跑）/ `build_mutants.py` / `sync_mirrors.py` / `make_sha256sums.py` / `gen_seed.py` / `gen_hidden.py` |
| `CHANGES.md` | 根因与修复点清单（6 处） |
| `ENVIRONMENT.md` | 环境要求与复跑步骤 |
| `RUN_LOG.md` | 本轮实测日志（命令 + 原始输出） |
| `SHA256SUMS.txt` | 逐文件 SHA256（304 个文件，排除依赖与缓存） |

## 四态实测（n=37）

| 目标 | 结果 | 说明 |
| --- | --- | --- |
| 初始态 `02_starter` | 12 通过 / 25 失败（exit 1） | F1–F6 与 N 组全红，R 组 7/10 绿（F2/F4 的缺陷也击中 3 条回归） |
| 空提交 | 0 通过 / 37 失败 | 缺 `package.json` 等，全部判红 |
| 参考解 `03_reference` | 37 通过 / 0 失败（exit 0） | 复跑第二遍逐条结论一致 |
| 等价实现 | `alt_1` 37/37、`alt_2` 37/37 | 判分器未绑定参考解写法 |
| 变异体 | 6/6 全被捕获 | m1:2 红 / m2:6 / m3:6 / m4:9 / m5:1 / m6:4 |

## 复跑

```bash
python3 scripts/run_evidence.py          # 11 目标全跑（约 2 分钟），末行 MISMATCH: 0
python3 -m pytest -q 04_verifier/test_package.py   # 判分包自检 5 条
python3 ~/.hermes/skills/productivity/clawhunt-delivery-selfcheck/package_gate.py .   # 14/14
sha256sum -c SHA256SUMS.txt | grep -v ': OK$'        # 应无输出
```

## 一句话难点

单点都不难（区间、时区、分页、去重、错误码），难点在**同时**满足：规则值必须从 `rules.json` 读
（判分改值验行为）、校验顺序不许乱（否则先返回别的错误码）、时间比较不许依赖宿主机时区
（判分器 `TZ=UTC`）——最容易翻车的是把 `120/180/30/50` 写进 if 里、以及用 `new Date(...)`
解析不带偏移量的本地时间串。
