# 云端部署（WorkBuddy / 单端口）

本地开发是 8000 + 3000 两个端口；云端只给一个公网端口，所以用 `scripts/gateway.py` 做反向代理：

```
:$PORT ─┬─ /api/copilotkit      → Next        (127.0.0.1:13000)
        ├─ /api/* /data/* /results/* → serve.py (127.0.0.1:18000)
        └─ 其余页面            → Next
```

## 启动命令

```bash
python scripts/gateway.py
```

- 端口取 `$PORT`，缺省 8080；上游端口可用 `VERISPEC_API_PORT` / `VERISPEC_UI_PORT` 覆盖。
- 网关**先监听**再在后台拉起 API 与前端，因此平台健康检查立即通过。
- 首次启动会安装依赖并构建前端（通常 2–5 分钟），期间访问页面会看到自动刷新的「正在准备界面」。
- 只跑 API：`python scripts/gateway.py --no-ui` 或 `VERISPEC_NO_UI=1`。

## 运行时要求

- Python 3.9+（推荐 3.12）
- Node 20+ 与 npm（前端构建与运行）

## 上传排除

云端沙箱应排除以下目录，否则上传会非常慢甚至卡死：

| 目录 | 原因 |
|---|---|
| `alt/` | 实验原型，约 829MB |
| `webapp/node_modules/` | 依赖，云端由网关自行安装 |
| `webapp/.next/` | 构建产物，云端由网关自行构建 |
| `_scratch/` | 规范 PDF 与临时文件（ADR-0003 不入库） |
| `data/` | 本地数据与结果（ADR-0003 不入库） |

## 本地验证

```bash
python scripts/gateway.py --port 8080
curl -s http://127.0.0.1:8080/api/health
curl -s "http://127.0.0.1:8080/api/cases?domain=ml"
```
