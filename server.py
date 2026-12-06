# -*- coding: utf-8 -*-
"""JARVIS 本地服务端：静态 HUD + 聊天代理 + Edge TTS + 状态。
只用 Python 标准库 + edge-tts。只监听 127.0.0.1，不暴露到公网。
Key 只从本地 config.json 读，绝不打印、绝不写进日志。"""
import json
import os
import subprocess
import sys
import time
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
HOST = "127.0.0.1"
PORTS = [8765, 8766, 8767, 8768]

SYSTEM_PROMPT = (
    "你是 JARVIS，钢铁侠的智能管家。用中文回答，称呼用户为“先生”。"
    "语气冷静、精准、简练，带一点英式管家风度。回答不要太长，"
    "除非用户明确要求详细解释。不要透露你是哪个模型，也不要提及任何密钥。"
)


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def chat_with_gateway(message):
    cfg = load_config()
    url = cfg.get("base_url", "https://gateway.opensubs.site/v1").rstrip("/") + "/chat/completions"
    payload = json.dumps({
        "model": cfg.get("model", "gpt-6.2-sol"),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": message},
        ],
        "temperature": 0.7,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={
        "Content-Type": "application/json",
        "Accept": "application/json",
        # 网关会拦默认的 Python-urllib UA（403），用 OpenAI SDK 的 UA
        "User-Agent": "OpenAI/Python 1.0",
        "Authorization": "Bearer " + cfg["api_key"],
    }, method="POST")
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def synth_tts(text):
    import asyncio
    import edge_tts
    import tempfile
    text = text.strip()[:600]
    if not text:
        raise ValueError("empty text")
    tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
    tmp.close()
    try:
        async def _run():
            comm = edge_tts.Communicate(text, "zh-CN-YunyangNeural")
            await comm.save(tmp.name)
        asyncio.run(_run())
        with open(tmp.name, "rb") as f:
            data = f.read()
    finally:
        try:
            os.remove(tmp.name)
        except OSError:
            pass
    if len(data) < 1000:
        raise ValueError("tts output too small")
    return data


def gpu_status():
    info = {"gpu": "未知", "util": "未知", "mem_used": "未知",
            "mem_total": "未知", "temp": "未知"}
    try:
        out = subprocess.check_output(
            ["nvidia-smi",
             "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
             "--format=csv,noheader"],
            stderr=subprocess.STDOUT, timeout=10).decode("utf-8", "ignore").strip()
        if out:
            parts = [p.strip() for p in out.split(",")]
            if len(parts) >= 5:
                info = {"gpu": parts[0], "util": parts[1], "mem_used": parts[2],
                        "mem_total": parts[3], "temp": parts[4]}
    except Exception:
        pass
    return info


MIME = {".html": "text/html; charset=utf-8", ".css": "text/css",
        ".js": "application/javascript", ".json": "application/json",
        ".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (time.strftime("%H:%M:%S"), fmt % args))

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/status":
            try:
                model = load_config().get("model", "未知")
            except Exception:
                model = "未知"
            info = gpu_status()
            info["model"] = model
            info["time"] = time.strftime("%Y-%m-%d %H:%M:%S")
            info["online"] = True
            self._json(info)
            return
        if path == "/api/tts":
            qs = parse_qs(parsed.query)
            text = (qs.get("text") or [""])[0]
            if not text.strip():
                self._json({"error": "empty text"}, 400)
                return
            try:
                data = synth_tts(text)
            except Exception as e:
                self._json({"error": "tts failed: %s" % e}, 500)
                return
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        # 静态文件：只允许 BASE_DIR 下的常规文件
        rel = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
        if ".." in rel or rel.startswith("/"):
            self.send_error(404)
            return
        fpath = os.path.join(BASE_DIR, rel)
        if not os.path.isfile(fpath):
            self.send_error(404)
            return
        ext = os.path.splitext(fpath)[1].lower()
        with open(fpath, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", MIME.get(ext, "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/chat":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            message = (body.get("message") or "").strip()
        except Exception:
            self._json({"error": "bad json"}, 400)
            return
        if not message:
            self._json({"error": "empty message"}, 400)
            return
        try:
            reply = chat_with_gateway(message)
        except Exception as e:
            self._json({"error": "chat failed: %s" % e}, 500)
            return
        self._json({"reply": reply})


def main():
    for port in PORTS:
        try:
            server = ThreadingHTTPServer((HOST, port), Handler)
            break
        except OSError:
            continue
    else:
        print("ERROR: no free port in %s" % PORTS)
        return 1
    server.daemon_threads = True
    with open(os.path.join(BASE_DIR, "port.txt"), "w", encoding="utf-8") as f:
        f.write(str(port))
    print("JARVIS server running at http://%s:%d" % (HOST, port))
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
