# ENVIRONMENT：环境要求与复跑

## 1. 环境（实测）

| 组件 | 版本 / 说明 |
| --- | --- |
| 操作系统 | Linux（WSL2 / Ubuntu），无 GPU，无外网调用（除首次 `npm install`） |
| Node.js | v22.24.0（需 ≥ 20，因 `node --test tests/*.test.js` 依赖 glob 支持） |
| npm | 10.x（随 Node 22） |
| Python | 3.12.13（≥3.10 均可），需 `requests`、`pytest` |
| 网络 | **仅首次装依赖需要**：`npm install` 拉 svelte 工具链（约 33 MB）；之后全程离线 |
| 时钟 | 判分器固定 `NOW=2027-01-05T09:00:00+08:00`，强制 `TZ=UTC` |

## 2. 安装（一次）

```bash
cd 02_starter && npm install && cd ..
# 判分器自己的依赖缓存：harness 首次运行会自动装到 /tmp/19608_deps/node_modules
```

## 3. 复跑命令（在包根）

```bash
python3 04_verifier/verify.py --app 03_reference --label reference   # 期望 37/37，exit 0
python3 04_verifier/verify.py --app 02_starter   --label initial     # 期望 12/37，exit 1
python3 scripts/run_evidence.py                                      # 11 目标全跑（约 2 分钟），末行 MISMATCH: 0
python3 -m pytest -q 04_verifier/test_package.py                     # 判分包自检 5 条
python3 scripts/sync_mirrors.py                                      # 双路径镜像同步
python3 scripts/make_sha256sums.py                                   # 重生成 SHA256SUMS.txt
sha256sum -c SHA256SUMS.txt | grep -v ': OK$'                        # 应无输出
python3 ~/.hermes/skills/productivity/clawhunt-delivery-selfcheck/package_gate.py .   # 14/14
```

## 4. 判分器运行机制

1. `harness.py` 把候选目录复制到 `/tmp/19608_run/<label>/`（排除 `node_modules`、`build`、`.svelte-kit`）；
2. 把 `/tmp/19608_deps/node_modules` 软链进副本（依赖按 `package.json` 摘要缓存，变更才重装）；
3. `npm run build` 后用 `node build` 起进程（`PORT` 空闲端口、`HOST=127.0.0.1`、
   `DATA_DIR` 每条用例一份临时副本、`RULES_FILE` 指向副本内 `rules.json`、`NOW` 固定、`TZ=UTC`）；
4. 等待 `/health` 200 后逐条发 HTTP 断言，用例结束即杀进程。

## 5. 常见问题

| 现象 | 原因 | 处置 |
| --- | --- | --- |
| `npm install failed` | 无网络 | 先联网跑一次安装（或把 `/tmp/19608_deps` 预置好） |
| `ORACLE: ERROR` | `hidden/expected_conflicts.json` 与 `data/*.json` 不同源 | 重跑 `python3 scripts/gen_seed.py` 与 `python3 scripts/gen_hidden.py` |
| `build failed` | 候选改坏构建 | 看 `evidence/raw_<label>.txt` 里末 400 字符 |
| 端口占用 | 并发跑多个 verify | 串行跑，或重跑（端口每次重新取空闲） |
