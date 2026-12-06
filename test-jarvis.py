# -*- coding: utf-8 -*-
"""启动/连接 JARVIS 服务并测试 chat/tts/index，写 test-log.txt。"""
import json
import os
import subprocess
import sys
import time
import urllib.request
import urllib.error
import urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
PY = r"D:\LiveTalking\python312\python.exe"
PORT = 8765
LOG = os.path.join(BASE, "test-log.txt")


def get(path, timeout=15):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (PORT, path),
                                timeout=timeout) as r:
        return r.status, r.read()


def main():
    lines = []

    def log(s):
        lines.append(s)
        print(s)

    proc = None
    up = False
    try:
        st, _ = get("/api/status", timeout=5)
        up = (st == 200)
    except Exception:
        up = False
    if up:
        log("server: already running on %d" % PORT)
    else:
        log("server: starting ...")
        proc = subprocess.Popen([PY, os.path.join(BASE, "server.py")],
                                cwd=BASE, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        for _ in range(30):
            time.sleep(1)
            try:
                st, _ = get("/api/status", timeout=5)
                if st == 200:
                    up = True
                    break
            except Exception:
                pass
        log("server: started" if up else "server: FAILED to start")
        if not up:
            proc.terminate()
            write(lines)
            return 1
    # index
    try:
        st, body = get("/", timeout=10)
        log("index: HTTP %d, %d bytes" % (st, len(body)))
    except Exception as e:
        log("index: FAILED %s" % e)
    # status
    try:
        st, body = get("/api/status", timeout=10)
        d = json.loads(body.decode("utf-8"))
        log("status: HTTP %d gpu=%s util=%s temp=%s mem=%s/%s model=%s" % (
            st, d.get("gpu"), d.get("util"), d.get("temp"),
            d.get("mem_used"), d.get("mem_total"), d.get("model")))
    except Exception as e:
        log("status: FAILED %s" % e)
    # chat
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:%d/api/chat" % PORT,
            data=json.dumps({"message": "你是谁"}, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=90) as r:
            d = json.loads(r.read().decode("utf-8"))
        log("chat: HTTP %d reply=%s" % (r.status, d.get("reply", "")[:200]))
    except Exception as e:
        log("chat: FAILED %s" % e)
    # tts
    try:
        q = urllib.parse.quote("你好，先生，我是贾维斯")
        st, data = get("/api/tts?text=" + q, timeout=90)
        p = os.path.join(BASE, "test-tts.mp3")
        with open(p, "wb") as f:
            f.write(data)
        log("tts: HTTP %d, %d bytes -> test-tts.mp3" % (st, len(data)))
    except Exception as e:
        log("tts: FAILED %s" % e)
    if proc:
        proc.terminate()
        log("server: stopped")
    write(lines)
    return 0


def write(lines):
    with open(LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
