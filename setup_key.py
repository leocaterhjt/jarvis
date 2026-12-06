# -*- coding: utf-8 -*-
"""从 LiveTalking 的 llm.py 里提取 OpenSubs Key，写进本目录的 config.json。
Key 不打印、不写日志。只在笔记本本地运行。"""
import ast
import json
import os
import re
import sys

LLM_PY = r"D:\LiveTalking\LiveTalking-main\llm.py"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def extract(text):
    # 1) AST：找 LLM_PROVIDERS 里的 opensubs
    try:
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and t.id == "LLM_PROVIDERS":
                        val = ast.literal_eval(node.value)
                        entry = val.get("opensubs") or {}
                        if entry.get("api_key"):
                            return entry
    except Exception:
        pass
    # 2) 正则兜底：在 opensubs 附近找 api_key
    m = re.search(r"opensubs.{0,600}?api_key['\"]?\s*[:=]\s*['\"]([^'\"]+)['\"]",
                  text, re.S)
    if m:
        return {"api_key": m.group(1),
                "base_url": "https://gateway.opensubs.site/v1",
                "model": "gpt-6.2-sol"}
    # 3) 兜底：找 sk- 开头的长 token
    m = re.search(r"sk-[A-Za-z0-9_\-]{16,}", text)
    if m:
        return {"api_key": m.group(0),
                "base_url": "https://gateway.opensubs.site/v1",
                "model": "gpt-6.2-sol"}
    return None


def main():
    if not os.path.exists(LLM_PY):
        print("ERROR llm.py not found:", LLM_PY)
        return 1
    with open(LLM_PY, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    entry = extract(text)
    if not entry or not entry.get("api_key"):
        print("ERROR could not extract key from llm.py")
        return 1
    cfg = {"base_url": entry.get("base_url", "https://gateway.opensubs.site/v1"),
           "model": entry.get("model", "gpt-6.2-sol"),
           "api_key": entry["api_key"]}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    print("OK config written to", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
