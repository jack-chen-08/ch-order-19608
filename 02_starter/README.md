# Courtside 场地预约台（初始态）

SvelteKit 2 + Svelte 5（adapter-node），数据放在 `data/*.json`，无数据库、无外网调用。

## 启动

```bash
npm install
npm test                                   # 既有单元测试（node --test），应全绿
npm run build && PORT=3000 node build      # http://127.0.0.1:3000
```

## 目录

| 路径 | 说明 |
| --- | --- |
| `src/lib/domain.js` | 纯领域函数：`parseHM` / `toHM` / `dayBounds` / `slotInstant` / `overlaps` / `cancelDeadline` / `canCancel` / `sortBookings` / `paginate` |
| `src/lib/bookings.js` | 业务规则：`createBooking` / `listBookings` / `cancelBooking` / `pageView`（全部同步纯函数，返回 `{ok,status,payload}` 或 `{ok:false,status,code,message}`） |
| `src/lib/store.js` | 读写 `DATA_DIR` 下的 JSON，提供 `NOW` / `RULES_FILE` 解析 |
| `src/routes/api/**` | JSON API 路由（`+server.js`），只做参数搬运，规则全在 `lib` 层 |
| `src/routes/+page.server.js` / `+page.svelte` | SSR 列表页（GET `/`），带场地/日期筛选与错误码横幅 |
| `tests/domain.test.js` | 既有 11 条单元测试（happy path） |
| `data/` | `venues.json`（6 个场地）、`bookings.json`（40 条预约）、`rules.json`（业务规则） |

## 环境变量

`DATA_DIR`（默认 `./data`）、`RULES_FILE`（默认空）、`NOW`（ISO 8601 带偏移量，默认真实时间）、
`PORT` / `HOST`。

## 注意

- 规则值只能从 `rules.json` 读，不要写死。
- 所有时间比较走 `slotInstant()`，不要依赖宿主机时区。
- 既有 11 条单元测试必须继续全绿（`npm test`）。
