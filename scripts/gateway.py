"""单端口网关：把 API(serve.py) 与前端(webapp) 合成一个对外入口。

本地开发仍然是 start.bat 的 8000/3000 双进程；云端发布只给一个公网端口，
所以这里用一个反向代理把两者拼起来：

    :$PORT  ──┬─ /api/copilotkit  → Next  (:UI_PORT)
              ├─ /api/* /data/* /results/* → serve.py (:API_PORT)
              └─ 其余页面        → Next  (:UI_PORT)

用法：
    python scripts/gateway.py                    # 端口取 $PORT，缺省 8080
    python scripts/gateway.py --port 8080 --no-ui

说明：
- 上游一律绑定 127.0.0.1，只有网关监听 0.0.0.0。
- serve.py 的 _origin_ok 只认 127.0.0.1/localhost，转发时会把 Origin/Referer
  改写成内部地址，否则线上 POST 全部 403 bad_origin。
- 前端不可用（没 node / 没构建产物）时自动降级为「仅 API + 静态文件」。
"""
import argparse
import http.client
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WEBAPP = os.path.join(ROOT, "webapp")

API_PORT = int(os.environ.get("VERISPEC_API_PORT", "18000"))
UI_PORT = int(os.environ.get("VERISPEC_UI_PORT", "13000"))
UPSTREAM_TIMEOUT = 600

# 归属 Python API 的路径前缀
API_PREFIXES = ("/api", "/data", "/results")
# 同名的 Next 页面（优先级高于上面的前缀）
UI_PAGES = ("/api", "/data")
# 归属 Next 的路由（copilotkit runtime 是 Next 侧的 route handler）
UI_EXACT = ("/api/copilotkit", "/api/copilotkit/")
HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host",
}


def _port_open(port, host="127.0.0.1"):
    with socket.socket() as s:
        s.settimeout(0.6)
        return s.connect_ex((host, port)) == 0


def _wait(port, proc, seconds, label):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if proc is not None and proc.poll() is not None:
            return False
        if _port_open(port):
            return True
        time.sleep(0.4)
    return False


def _npm():
    return "npm.cmd" if os.name == "nt" else (shutil.which("npm") or "npm")


def _run(cmd, cwd, label, timeout=900):
    print("[gateway] %s: %s" % (label, " ".join(cmd)), flush=True)
    try:
        p = subprocess.run(cmd, cwd=cwd, timeout=timeout)
        ok = p.returncode == 0
    except Exception as e:
        print("[gateway] %s 失败：%s" % (label, e), flush=True)
        return False
    print("[gateway] %s %s" % (label, "完成" if ok else "未成功"), flush=True)
    return ok


def start_api():
    cmd = [sys.executable, "-u", os.path.join("scripts", "serve.py"),
           "--port", str(API_PORT), "--host", "127.0.0.1", "--no-browser"]
    print("[gateway] 启动 API: %s" % " ".join(cmd), flush=True)
    p = subprocess.Popen(cmd, cwd=ROOT)
    if _wait(API_PORT, p, 120, "api"):
        Gateway.api_ready = True
        print("[gateway] API 就绪", flush=True)
    else:
        print("[gateway] API 未就绪", flush=True)
    return p


def ensure_ui():
    """按需安装依赖 / 构建，然后拉起 Next。返回进程或 None。

    云端沙箱上传时会排除 node_modules 与 .next，所以这里得自己补齐；
    本地开发时两者都在，直接跳过。
    """
    if os.environ.get("VERISPEC_NO_UI"):
        print("[gateway] VERISPEC_NO_UI=1，跳过前端", flush=True)
        return None
    if not os.path.isdir(WEBAPP):
        print("[gateway] 未找到 webapp/，跳过前端", flush=True)
        return None

    if not os.path.isdir(os.path.join(WEBAPP, "node_modules", "next")):
        # --include=dev：构建要 tailwind/postcss/typescript，不能因为 NODE_ENV=production 被跳过
        if not _run([_npm(), "install", "--include=dev", "--no-audit", "--no-fund"], WEBAPP, "安装前端依赖"):
            print("[gateway] 依赖安装失败，降级为仅 API", flush=True)
            return None
    if not os.path.exists(os.path.join(WEBAPP, ".next", "BUILD_ID")):
        if not _run([_npm(), "run", "build"], WEBAPP, "构建前端"):
            print("[gateway] 前端构建失败，降级为仅 API", flush=True)
            return None
    return start_ui()


def start_ui():
    npx = "npx.cmd" if os.name == "nt" else "npx"
    local_next = os.path.join(WEBAPP, "node_modules", ".bin",
                              "next.cmd" if os.name == "nt" else "next")
    if os.path.exists(local_next):
        cmd = [local_next, "start", "-p", str(UI_PORT), "-H", "127.0.0.1"]
    else:
        cmd = [npx, "next", "start", "-p", str(UI_PORT), "-H", "127.0.0.1"]
    env = dict(os.environ)
    env["PY_API_URL"] = "http://127.0.0.1:%d" % API_PORT
    env["NODE_ENV"] = "production"
    print("[gateway] 启动前端: %s" % " ".join(cmd), flush=True)
    try:
        p = subprocess.Popen(cmd, cwd=WEBAPP, env=env)
    except Exception as e:
        print("[gateway] 前端启动失败：%s" % e, flush=True)
        return None
    if not _wait(UI_PORT, p, 180, "ui"):
        print("[gateway] 前端未就绪，降级为仅 API", flush=True)
        try:
            p.terminate()
        except Exception:
            pass
        return None
    Gateway.ui_ready = True
    print("[gateway] 前端就绪", flush=True)
    return p


class Gateway(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    ui_ready = False
    api_ready = False

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)

    # ---- 路由 ----
    def _target(self):
        path = urllib.parse.urlparse(self.path).path
        bare = path.rstrip("/")
        # 这两个路径本身是 Next 页面（app/api/page.tsx、app/data/page.tsx），
        # 只有它们的子路径才是 Python 资源。
        if bare in UI_PAGES:
            return UI_PORT if self.ui_ready else API_PORT
        if path in UI_EXACT or path.startswith("/api/copilotkit/"):
            return UI_PORT if self.ui_ready else API_PORT
        if path.startswith(API_PREFIXES):
            return API_PORT
        if self.ui_ready:
            return UI_PORT
        return API_PORT

    # ---- 启动中的占位响应 ----
    def _booting(self, as_json=False):
        """上游还在准备：API 给 JSON 503，页面给自动刷新的等待页。"""
        if as_json:
            data = b'{"ok": false, "error": "starting", "detail": "backend booting"}'
            self.send_response(503)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Retry-After", "5")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        html = (
            "<!doctype html><meta charset='utf-8'>"
            "<meta http-equiv='refresh' content='6'>"
            "<title>VeriSpec · 正在准备</title>"
            "<style>body{margin:0;height:100vh;display:flex;align-items:center;"
            "justify-content:center;background:#0b0d12;color:#e6e8ef;"
            "font:15px/1.7 system-ui,-apple-system,'Segoe UI',sans-serif}"
            "div{text-align:center;max-width:32em;padding:2em}"
            "b{font-size:19px;letter-spacing:.02em}"
            "p{color:#8b93a7;margin:.9em 0 0}"
            ".bar{width:220px;height:2px;margin:1.6em auto 0;background:#1e2330;overflow:hidden}"
            ".bar i{display:block;height:100%;width:40%;background:#4d6bfe;"
            "animation:m 1.3s ease-in-out infinite}"
            "@keyframes m{0%{transform:translateX(-100%)}100%{transform:translateX(350%)}}"
            "</style><div><b>VeriSpec 正在准备界面</b>"
            "<p>首次部署需要安装并构建前端，通常 2–5 分钟。"
            "本页会自动刷新，无需手动操作。</p>"
            "<div class='bar'><i></i></div></div>"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)

    # ---- 转发 ----
    def _body(self):
        n = self.headers.get("Content-Length")
        if n:
            try:
                return self.rfile.read(int(n))
            except (ValueError, OSError):
                return b""
        if (self.headers.get("Transfer-Encoding") or "").lower() == "chunked":
            chunks = []
            while True:
                line = self.rfile.readline().strip()
                try:
                    size = int(line.split(b";")[0], 16)
                except ValueError:
                    break
                if size == 0:
                    self.rfile.readline()
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.read(2)
            return b"".join(chunks)
        return None

    def _forward(self):
        path = urllib.parse.urlparse(self.path).path
        bare = path.rstrip("/")
        is_ui_path = bare in UI_PAGES or path in UI_EXACT or path.startswith("/api/copilotkit/")
        is_api_path = path.startswith(API_PREFIXES) and not is_ui_path
        if is_api_path and not self.api_ready:
            return self._booting(as_json=True)
        if not is_api_path and not self.ui_ready:
            return self._booting()

        port = self._target()
        internal = "127.0.0.1:%d" % port
        body = self._body()

        headers = {}
        for k, v in self.headers.items():
            if k.lower() in HOP_HEADERS:
                continue
            headers[k] = v
        # serve.py 的来源校验只认本地；Next 侧也按内部地址自洽
        for name in ("Origin", "Referer"):
            if name in headers:
                headers[name] = "http://%s" % internal
        headers["Host"] = internal
        headers["X-Forwarded-Host"] = self.headers.get("Host", "")

        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=UPSTREAM_TIMEOUT)
            conn.request(self.command, self.path, body=body, headers=headers)
            resp = conn.getresponse()
        except Exception as e:
            self._plain(502, "上游 %s 不可用：%s" % (internal, e))
            return

        try:
            self.send_response(resp.status, resp.reason)
            for k, v in resp.getheaders():
                if k.lower() in HOP_HEADERS or k.lower() == "content-length":
                    continue
                self.send_header(k, v)
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            while True:
                chunk = resp.read(8192)
                if not chunk:
                    break
                self.wfile.write(b"%x\r\n" % len(chunk) + chunk + b"\r\n")
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def _plain(self, code, text):
        data = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = _forward
    do_POST = _forward
    do_PUT = _forward
    do_PATCH = _forward
    do_DELETE = _forward
    do_HEAD = _forward
    do_OPTIONS = _forward


def main():
    ap = argparse.ArgumentParser(description="VeriSpec 单端口网关")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")))
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--no-ui", action="store_true", help="只跑 API")
    args = ap.parse_args()

    os.chdir(ROOT)
    if args.no_ui:
        os.environ["VERISPEC_NO_UI"] = "1"

    # 先监听：云端健康检查只给 60 秒，而首次构建前端可能要几分钟，
    # 所以端口必须先对外可用，上游在后台慢慢起。
    httpd = ThreadingHTTPServer((args.host, args.port), Gateway)
    httpd.daemon_threads = True
    print("[gateway] 已监听 http://%s:%d（上游准备中）" % (args.host, args.port), flush=True)

    procs = []

    def bootstrap():
        try:
            procs.append(start_api())
            ui = ensure_ui()
            if ui:
                procs.append(ui)
        except Exception as e:
            print("[gateway] 上游启动异常：%s" % e, flush=True)

    threading.Thread(target=bootstrap, daemon=True, name="bootstrap").start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[gateway] stopped", flush=True)
    finally:
        for p in procs:
            try:
                p.terminate()
            except Exception:
                pass


if __name__ == "__main__":
    main()
