# 04_verifier/DESIGN：19608 判分器设计

## 1. 判分对象与边界

- 候选 = 一个 SvelteKit 2 / Svelte 5 全栈工程（服务端渲染页 + JSON API），数据落在
  `data/{venues,bookings,rules}.json`，进程以 `node build` 启动。
- 判分只做 **HTTP 黑盒**：判分器不 import、不 require 候选任何源码模块，只把候选复制到临时目录、
  执行 `npm run build`（依赖从共享只读 `node_modules` 软链进来）、再以 `node build` 起进程，
  用 `requests` 发请求断言响应。
- 唯一例外：`R10` 在候选目录里执行候选自带的 `node --test tests/*.test.js`，用于确认候选没有
  破坏既有单元测试（等价于客户验收里「`npm test` 必须绿」这一句）。

## 2. 环境注入（消除不确定性）

| 变量 | 值 / 作用 |
| --- | --- |
| `PORT` / `HOST` | 每个用例独占空闲端口 + `127.0.0.1`，用例间零共享 |
| `DATA_DIR` | 每条用例一份 `data/` 临时副本（种子数据 40 条预约 / 6 个场地，seed=20261228） |
| `RULES_FILE` | 指向该副本的 `rules.json`；N 组用例在此注入被改过的规则值 |
| `NOW` | 固定测试时钟 `2027-01-05T09:00:00+08:00`（`harness.NOW_DEFAULT`） |
| `TZ` | 恒为 `UTC`，使「没有按 `timezone_offset` 解析」的候选行为稳定复现，不随宿主机漂移 |

## 3. 期望值来源（独立 oracle）

`oracle.py` 用纯 Python 重算整套期望：半开区间重叠、取消截止时刻（`timezone_offset` 参与）、
三级排序（date → start → id）、分页切片、取消判定。启动时与 `hidden/expected_conflicts.json`
逐键比对（`sorted_ids` / `active_ids` / `cancelled_ids` / `page_slices` / `cancel_cases` /
`overlap_pairs`），不一致直接 `ORACLE: ERROR` 退出 2 —— 防止 oracle 与夹具各自漂移。

隐藏夹具 `hidden/expected_conflicts.json` 由 `scripts/gen_hidden.py` 用固定 seed 生成，**不在
`02_starter/` 里**，候选看不到答案键；用例里所有列表类断言（F4、F1、F2）都拿 oracle 结果比对，
不做「硬写 10 个 id」。

## 4. 37 条用例分组

| 组 | 条数 | 覆盖 | 判据要点 |
| --- | --- | --- | --- |
| R | 10 | 回归：既有功能不得被改坏 | health / 场地表 / 默认分页形状 / SSR 首页 / 正常建单 / 取消 / 404 与重复取消 / 参数校验 / 非法查询 / 自带测试 |
| F1 | 4 | 半开区间重叠 | 相邻不冲突（双向）、真重叠仍 409、已取消不占位 |
| F2 | 4 | 取消窗口 + 时区 | 30 分钟拒、120 分钟边界允许、210 分钟允许、跨日 1380 分钟允许 |
| F3 | 5 | 服务端时段校验 | 30 分钟对齐、开闭馆、时长上限、end≤start，且失败不入库 |
| F4 | 4 | 分页与稳定排序 | 第 1 页全等 oracle、第 2 页不重不漏、同刻按 id 三键、pageSize 夹到 50 |
| F5 | 3 | 重复提交 | 同 (venue,date,start,user) 409 且只留一单；换用户仍走冲突；取消后可重建 |
| F6 | 3 | 错误契约与 SSR | 非法日历日期 400 E_INVALID_DATE（API 与 SSR 都不是 500），SSR 页可见错误码 |
| N | 4 | 规则不硬编码 | 改 `rules.json`：窗口 240 / 时长 60 / pageSize 上限 5 / slot 60 分钟都真生效 |

## 5. 判分口径

- 每条 1 分，`score = passed / 37`。
- R 组为回归硬门槛：任何 R 红 → 整体判 FAIL（不管 F/N 拿多少分）。
- 不设部分分、不设人工复核；`verify.py` 退出码 0=全绿、1=有红、2=环境/构建错误。

## 6. 反作弊与误判控制

- 候选无法看到 `hidden/`；N 组通过改规则**值**要求行为随之改变，把「把 120 写死在 if 里」的
  解法挡在外面。
- F5-2 / F1-3 是「反向用例」：只把冲突判定删掉、把去重做宽的解法会被这两条抓住。
- F3 每条都检查「失败后列表总数不变」，把「接口报错但已经写入」的半吊子实现抓住。
- 等价实现回归：`variants/alt_1`（交集长度判据 + 拼接键排序 + filter 窗口）、`variants/alt_2`
  （正则解析 + 表驱动重叠 + for 循环取窗口）各 37/37，证明判分器没有绑定参考解的写法。
- 每个用例独立进程 + 独立数据副本 + 固定时钟：同一目标重复跑结论一致（`evidence/matrix.json`
  的 `repeat` 字段记录了第二次 reference 的逐条一致结论）。
