# -*- coding: utf-8 -*-
"""通过 GitHub Blob API 下载 TOEFL 5072 词表 JSON（用于扩充 FCE）。"""
import urllib.request
import json
import base64
import os
import urllib.parse

BASE = r"D:\workbuddy_space\TOOL\wordlock\data\raw"
REPO = "wutao667/english-vocab-lists"
NAME = "TOEFL单词表_5072词.json"


def api_get(path):
    url = "https://api.github.com/repos/%s/%s" % (REPO, path.lstrip("/"))
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/vnd.github+json",
    })
    return json.load(urllib.request.urlopen(req, timeout=60))


os.makedirs(BASE, exist_ok=True)
meta = api_get("contents/toefl/%s" % urllib.parse.quote(NAME))
sha = meta["sha"]
blob = api_get("git/blobs/%s" % sha)
raw = base64.b64decode(blob["content"])
out = os.path.join(BASE, "toefl.json")
with open(out, "wb") as f:
    f.write(raw)
data = json.loads(raw.decode("utf-8"))
print("toefl sha=", sha[:10], "bytes=", len(raw), "items=", len(data))
print("sample:", json.dumps(data[0], ensure_ascii=False))
