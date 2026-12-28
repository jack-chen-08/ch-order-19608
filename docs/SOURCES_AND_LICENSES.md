# SOURCES_AND_LICENSES：来源与授权

## 1. 素材来源（全部原创 / 合成）

| 素材 | 来源 | 说明 |
| --- | --- | --- |
| 工程代码（`02_starter/`、`03_reference/`） | 本包作者原创 | 无第三方模板、无复制开源仓库代码 |
| 点位数据 `data/venues.json`（6 个场地） | 作者虚构 | 场地名为「滨河体育馆一号场」等虚构名称，与任何真实场馆无关 |
| 预约数据 `data/bookings.json`（40 条） | `scripts/gen_seed.py` 合成，seed=20261228 | 用户名全部为 `u_*` 代号（`u_qiao`、`u_lin` 等），无真实姓名、手机号、证件号 |
| 隐藏夹具 `04_verifier/hidden/expected_conflicts.json` | `scripts/gen_hidden.py` 由种子数据推导 | 不含外部数据 |
| 规则文件 `data/rules.json` | 作者设定 | 常规营业规则（开闭馆、粒度、时长、取消窗口、页长），无版权内容 |
| 文档（全部 `.md`） | 作者原创 | — |

## 2. 依赖许可

| 依赖 | 版本 | 许可 |
| --- | --- | --- |
| svelte 5.63.0 / @sveltejs/kit 2.70.4 / @sveltejs/adapter-node 5.5.8 / @sveltejs/vite-plugin-svelte 6.2.4 / vite 6.4.6 | 见 `02_starter/package.json` | MIT |
| 判分器 Python 依赖：`requests`、`pytest` | 环境自带 | Apache-2.0 / MIT |

依赖本身不进包（`node_modules` 由客户 `npm install` 安装）；本包只分发源码与文档。

## 3. 本包授权

- 文档、题面、判分器、数据（`docs/`、`task/`、`04_verifier/`、`02_input/`、`evidence/`）：
  **CC0 1.0 Universal**（见 `05_license/LICENSE_CC0.txt`）——客户可自由使用、改写、再分发。
- 代码（`02_starter/`、`03_reference/`、`mutants/`、`variants/`）：随交付包授予客户**永久、
  非独占、可转授的使用许可（含商用与改写权），见 `05_license/授权说明.md`。
- 不含任何个人数据、不含任何第三方商标或版权素材。

## 4. 无人格化说明

`data/bookings.json` 的 40 条记录全部由脚本生成，字段 `user` 仅为 `u_` 前缀代号；无邮箱、电话、
地址、IP。判分器的 `hidden/` 与 `evidence/` 同样只含代号与时刻，可直接公开。
