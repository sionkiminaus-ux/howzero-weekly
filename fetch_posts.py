"""grid json의 릴스마다 오픈퍼널 get_post로 캡션·댓글·좋아요를 받는다. python3 fetch_posts.py data/grid_<날짜>.json"""
import json, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
cfg = json.load(open(os.path.expanduser("~/.claude.json")))["mcpServers"]["openfunnel"]
H = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", **cfg["headers"]}
def call(name, args):
    req = urllib.request.Request(cfg["url"], json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}).encode(), H)
    raw = urllib.request.urlopen(req, timeout=120).read().decode()
    for line in raw.splitlines():
        if line.startswith("data:"): raw = line[5:]
    r = json.loads(raw)["result"]
    return "\n".join(c.get("text", "") for c in r.get("content", []))
grid = json.load(open(sys.argv[1]))
codes = [h.rstrip("/").split("/")[-1] for h in grid]
def one(c):
    try: return c, call("get_post", {"workspace": "howzero", "url": f"https://www.instagram.com/reel/{c}/"})
    except Exception as e: return c, f"ERR {e}"
with ThreadPoolExecutor(5) as ex: res = dict(ex.map(one, codes))
out = sys.argv[1].replace("grid_", "posts_")
json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
print(out, sum(not v.startswith("ERR") for v in res.values()), "/", len(res))
