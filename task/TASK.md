# 任务说明书 · 19608 Courtside 场地预约台（缺陷修复）

## 1. 背景

`02_starter/` 是一个已经上线两周的社区场地预约台：SvelteKit 2 + Svelte 5，数据落在
`data/venues.json`（6 个场地）、`data/bookings.json`（40 条合成预约）、`data/rules.json`（业务规则）。
它每天都被真实使用，服务端渲染的预约列表页（`GET /`）和 JSON API 都工作正常。

上线后客服累积了 6 组投诉。你的任务是**修掉这些缺陷**，不改产品形态、不加新功能、不改对外接口路径。

## 2. 启动与自测

```bash
cd 02_starter
npm install                 # 首次需要联网装依赖（node_modules 不进包）
npm test                    # 既有单元测试必须继续全绿
npm run build && PORT=3000 node build      # 启动服务：http://127.0.0.1:3000
```

运行时可用的环境变量（判分器会用同样的注入方式驱动你的实现）：

| 变量 | 含义 | 默认 |
| --- | --- | --- |
| `DATA_DIR` | 数据目录（`venues.json` / `bookings.json` / `rules.json`） | `./data` |
| `RULES_FILE` | 规则文件路径（覆盖 `DATA_DIR/rules.json`） | 空 |
| `NOW` | 服务端“现在”（ISO 8601 带偏移量） | 真实当前时间 |
| `PORT` / `HOST` | 监听端口 / 主机 | `3000` / `0.0.0.0` |

## 3. 业务规则（`data/rules.json` 就是唯一事实来源）

| 键 | 当前值 | 含义 |
| --- | --- | --- |
| `timezone_offset` | `+08:00` | 场地所在时区；所有「现在 / 开始时刻」比较都按它解析 |
| `open_hour` / `close_hour` | `08:00` / `22:00` | 可预约时段 |
| `slot_minutes` | `30` | 开始与结束必须对齐到 30 分钟 |
| `max_duration_minutes` | `180` | 单次预约时长上限 |
| `cancel_window_minutes` | `120` | 距开始不足 120 分钟不可自助取消（恰好 120 分钟允许） |
| `page_size_default` / `page_size_max` | `10` / `50` | 默认页长 / 页长上限（超限夹取，不是报错） |

**规则值只能从 `rules.json` 读**：把 120、180、30、50 写死在源码里算不合格（判分时会改这些值再验行为）。

## 4. 对外接口契约

| 方法 | 路径 | 成功响应 |
| --- | --- | --- |
| GET | `/health` | `200 {"ok": true}` |
| GET | `/api/venues` | `200 {"items": [...], "total": 6}` |
| GET | `/api/bookings?venue=&date=&status=&page=&pageSize=` | `200 {"items":[{"id","venueId","date","start","end","user","status"}], "page", "pageSize", "total"}` |
| POST | `/api/bookings` | `201` 新预约对象；body `{venueId, date, start, end, user, note?}` |
| POST | `/api/bookings/:id/cancel` | `200 {"id","status":"cancelled"}` |
| GET | `/` | SSR 列表页：渲染场地筛选、日期筛选、预约行；`?date=` 非法时页面要能看到错误码文本 |

错误响应统一形状：`{"error": {"code": "E_XXX", "message": "..."}}`。

| 状态 | 错误码 | 触发条件 |
| --- | --- | --- |
| 400 | `E_VALIDATION` | body 不是对象 / 必填字段缺失或类型错 / note 类型错 |
| 400 | `E_INVALID_DATE` | `date` 不是真实日历日（如 `2027-02-30`） |
| 400 | `E_INVALID_SLOT` | `start`/`end` 不是 `HH:MM`、未对齐 `slot_minutes`、或 `end <= start` |
| 400 | `E_OUT_OF_HOURS` | 时段越出 `open_hour`–`close_hour` |
| 400 | `E_DURATION_TOO_LONG` | 时长超过 `max_duration_minutes` |
| 400 | `E_PAST_SLOT` | 开始时刻不晚于 `NOW` |
| 400 | `E_INVALID_QUERY` | `page`/`pageSize` 非正整数、`status` 不是 `active`/`cancelled` |
| 404 | `E_VENUE_NOT_FOUND` / `E_NOT_FOUND` | 场地不存在 / 预约编号不存在 |
| 409 | `E_SLOT_CONFLICT` | 与同场地同日（未取消）预约时段重叠 |
| 409 | `E_DUPLICATE` | 同 `(venueId,date,start,user)` 已有未取消预约 |
| 409 | `E_CANCEL_WINDOW` | 已进入取消窗口（`NOW > 开始时刻 - cancel_window_minutes`） |
| 409 | `E_ALREADY_CANCELLED` | 重复取消 |

校验顺序（判分按这个顺序取第一条命中）：必填与类型 → 日历日 → 场地存在 → `HH:MM` 解析 →
对齐 → `end > start` → 营业时段 → 时长上限 → 过去时段 → 重复键 → 区间重叠。

## 5. 客服转来的 6 组投诉（现象，不含根因）

| 编号 | 客服原话（症状） |
| --- | --- |
| 1 | 「9 点到 10 点的场地订出去以后，10 点整开始的下一场就订不上了，说要冲突；但中间只是首尾相接，根本没重叠。」 |
| 2 | 「取消的规矩全乱：开场前 20 分钟还能取消，反而是提前两天订的单，想取消时说窗口已关。」 |
| 3 | 「前端校验被绕过就出事：有人直接 POST 了一个 09:15 到 10:15、或者 07:00 到 08:00、或者一次 4 小时的预约，居然都建成了。」 |
| 4 | 「翻页有问题：第 1 页看不到第一条；同一开的时段有两三条单时，翻到第 2 页会重复出现第 1 页的行，甚至有的单两页都找不到；`pageSize` 给 200 也没人管。」 |
| 5 | 「有人手抖点了两次提交，同一场地同一开始时刻同一个人出现两条单，占了两条位置。」 |
| 6 | 「日期写错（比如 2 月 30 日）时接口直接 500，前端列表页也 500 白屏，看不到任何提示。」 |

## 6. 验收

- 判分器：`04_verifier/verify.py --app <你的目录>`，37 条用例；1 分/条，`score = passed / 37`。
- R 组 10 条是回归硬门槛，任一红即整体 FAIL。
- 自检命令（在包根跑）：

```bash
python3 04_verifier/verify.py --app 02_starter --label mine
```

## 7. 约束

- 只改 `02_starter/` 下的源码与（必要时）自带测试；不要改 `data/*.json` 的初始数据与 `rules.json` 的键名。
- 不要引入除 `package.json` 已有依赖之外的包；`node_modules` 不进交付。
- 不要为了过用例写死期望值（列表 id、条数、时刻），实现要按规则算。
- 保持 `GET /` 的 SSR 渲染（判分会在 HTML 文本里找错误码与预约行）。
