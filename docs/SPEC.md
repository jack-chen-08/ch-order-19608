# SPEC：Courtside 场地预约台 详细规格

## 1. 数据模型

| 文件 | 字段 | 说明 |
| --- | --- | --- |
| `data/venues.json` | `id` / `name` / `zone` / `capacity` | 6 个场地：`v1` 滨河体育馆一号场 … `v6` 江畔运动中心 B 场 |
| `data/bookings.json` | `id` / `venueId` / `date` / `start` / `end` / `user` / `status` / `note?` | `id` 形如 `b001`；`status` ∈ `{active, cancelled}`；40 条（35 active / 5 cancelled），seed=20261228 |
| `data/rules.json` | `timezone_offset` / `open_hour` / `close_hour` / `slot_minutes` / `max_duration_minutes` / `cancel_window_minutes` / `page_size_default` / `page_size_max` | 当前值：`+08:00` / `08:00` / `22:00` / `30` / `180` / `120` / `10` / `50` |

新预约编号规则：现有 `b<数字>` 的最大数字 + 1，三位补零。

## 2. 时间语义

- 一切时刻比较都以 `date + 'T' + HH:MM + ':00' + timezone_offset` 解析为绝对时刻；**不得**用不带
  偏移量的字符串解析（宿主机时区会污染结果，判分器 `TZ=UTC`）。
- `NOW` 环境变量为空时用系统当前时间；判分器固定为 `2027-01-05T09:00:00+08:00`。
- 时段是半开区间 `[start, end)`：`09:00-10:00` 与 `10:00-11:00` 不重叠；`09:00-12:00` 与
  `10:00-11:00` 重叠。
- 取消窗口：`NOW <= 开始时刻 - cancel_window_minutes` 允许取消（**等号允许**）；
  `NOW > 该时刻` 返回 `409 E_CANCEL_WINDOW`，预约状态不变。

## 3. 建单判定顺序（命中即返回）

1. body 非对象 → `400 E_VALIDATION`
2. 必填 `venueId/date/start/end/user` 非空字符串、`note` 若存在须为字符串 → `400 E_VALIDATION`
3. `date` 非真实日历日 → `400 E_INVALID_DATE`
4. 场地不存在 → `404 E_VENUE_NOT_FOUND`
5. `start`/`end` 不符合 `HH:MM` → `400 E_INVALID_SLOT`
6. 未对齐 `slot_minutes` → `400 E_INVALID_SLOT`
7. `end <= start` → `400 E_INVALID_SLOT`
8. 越出 `open_hour`–`close_hour` → `400 E_OUT_OF_HOURS`
9. 时长 > `max_duration_minutes` → `400 E_DURATION_TOO_LONG`
10. 开始时刻不晚于 `NOW` → `400 E_PAST_SLOT`
11. 同 `(venueId,date,start,user)` 存在 `active` 预约 → `409 E_DUPLICATE`
12. 与同场地同日 `active` 预约半开区间重叠 → `409 E_SLOT_CONFLICT`（`message` 带冲突单号）
13. 落库并 `201` 返回预约对象

任何 4xx 分支都不得改动 `state.bookings`。

## 4. 列表与分页

- `GET /api/bookings`：过滤顺序 venue → date → status；排序 `date` 升序 → `start` 分钟数升序 →
  `id` 字符串升序（三级键，保证同刻并列可复现）。
- `page` 从 1 起（默认 1）；`pageSize` 默认 `page_size_default`，超 `page_size_max` **夹取**为上限，
  不报错；非正整数（`0` / 负数 / 非数字）→ `400 E_INVALID_QUERY`。
- 响应：`{items, page, pageSize, total}`，`total` 是过滤后的总数。

## 5. 取消

- `POST /api/bookings/:id/cancel`：不存在 `404 E_NOT_FOUND`；已取消 `409 E_ALREADY_CANCELLED`；
  进入窗口 `409 E_CANCEL_WINDOW`；成功 `200 {"id","status":"cancelled"}`，只有 `status` 变。

## 6. SSR 列表页（GET `/`）

- 支持 `?venue=` 与 `?date=` 过滤；`?date=` 非法时页面 **200** 渲染并显示错误码文本
  `E_INVALID_DATE`，行数置 0；页面同时渲染场地下拉、行数统计与预约行表格。
- 首页渲染不依赖 API 调用（直接读 `store`）。

## 7. 环境变量

`DATA_DIR`、`RULES_FILE`、`NOW`、`PORT`、`HOST` 的语义见 `task/TASK.md` 第 2 节。

## 8. 既有测试

`npm test` 运行 `node --test tests/*.test.js`（11 条），覆盖解析、日历日、重叠、建单、取消、排序的
常规路径，必须在修复后继续全绿。
