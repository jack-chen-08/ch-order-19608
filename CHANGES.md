# CHANGES：参考解的 6 处修复（根因 + 修复点 + 判分对应）

参考解 = `03_reference/`（= `solution/`）。相对初始态 `02_starter/` 只改了两个文件
（`src/lib/domain.js`、`src/lib/bookings.js`），行数 +62/−12，无新增依赖、无新增文件、不改接口路径。

| # | 缺陷（现象） | 根因（初始态代码） | 修复（参考解） | 判分组 |
| --- | --- | --- | --- | --- |
| F1 | 相邻时段被误判冲突 | `domain.js#overlaps` 用闭区间 `aStart <= bEnd && bStart <= aEnd`，把首尾相接（`aEnd === bStart`）也算重叠 | 改成半开区间 `aStart < bEnd && bStart < aEnd`，`[start, end)` 语义 | F1-1..F1-4 |
| F2 | 取消窗口乱：临近开场能取消、远单反被拒 | `domain.js#canCancel` 用 `(开始 - 现在) 分钟 <= window` 比较：方向反了（窗口内反而放行），且 `Date.parse('2027-01-05T09:00:00')` 无偏移量，按宿主机时区解析，`timezone_offset` 被无视 | 引入 `cancelDeadline() = slotInstant(date,start,timezone_offset) - window*60000`，判 `Date.parse(nowIso) <= deadline`（恰好等于边界允许） | F2-1..F2-4 |
| F3 | 服务端校验缺失：不对齐、越界、超时长都能建单 | `bookings.js#createBooking` 只校验了「字段非空 / 场地存在 / `HH:MM` 可解析 / `end > start`」，`slot_minutes`、`open/close_hour`、`max_duration_minutes` 三个规则值根本没被读 | 补齐三段校验，全部从 `rules` 取值：对齐 `slot_minutes` → `E_INVALID_SLOT`；越出开闭馆 → `E_OUT_OF_HOURS`；超 `max_duration_minutes` → `E_DURATION_TOO_LONG` | F3-1..F3-5 |
| F4 | 翻页丢首条、跨页重复、页长不夹取 | `domain.js#sortBookings` 并列时 `return 0`（同刻多条排序不稳定）；`paginate` 用 `offset = page * size`（0 基，丢了第 1 页首屏）且不夹 `page_size_max` | 排序补三级键 `id` 升序；`size = min(pageSize, page_size_max)`、`offset = (page - 1) * size` | F4-1..F4-4 |
| F5 | 连点两次提交出两条单 | `createBooking` 没有「同 `(venueId,date,start,user)` 且未取消」的去重检查 | 在冲突检查前加去重：命中 → `409 E_DUPLICATE`；仅比 `status === 'active'` 的同日同场地行 | F5-1..F5-3 |
| F6 | 非法日期 500、SSR 页空白无提示 | `dayBounds()` 对非法日期抛 `RangeError`，`createBooking` / `listBookings` / `pageView` 三处都没接，异常冒到框架层变 500；`pageView` 也没有 `error` 字段 | 三处各自 `try/catch`：API 返回 `400 E_INVALID_DATE`，`pageView` 把 `error='E_INVALID_DATE'` 交给页面并把行置空（页面已有 `{#if data.error}` 渲染分支） | F6-1..F6-3 |

## 实现要点（判分器真正检查的东西）

- 规则值**只从 `rules.json` 读**：判分器会改 `cancel_window_minutes`、`max_duration_minutes`、
  `page_size_max`、`slot_minutes` 四个值再验行为（N 组），写死数字的解法会红。
- 时间比较统一走 `slotInstant(date, hhmm, timezone_offset)`，不在任何地方依赖宿主机时区
  （判分器把 `TZ` 恒设为 `UTC`）。
- 校验顺序保持：类型 → 日历日 → 场地 → 解析 → 对齐 → `end > start` → 营业时段 → 时长 → 过去 →
  重复键 → 区间重叠。顺序变了会先返回别的错误码（F3-5 与 F5 会红）。
- 失败必须「不落库」：任何 4xx 分支都在 `state.bookings.push()` 之前返回。
