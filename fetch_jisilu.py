# -*- coding: utf-8 -*-
"""从集思录可转债列表接口取数并落盘（cookie 从用户提供的 env 文件读取，不写入产物）。"""
import urllib.request, json, time, datetime, os, sys

BASE = os.environ.get("CB_BASE") or r"C:/Users/13636/WorkBuddy/2026-11-23-13-41-01/cb_analysis"
COOKIE_FILE = os.environ.get("CB_COOKIE_FILE") or r"W:/投研/可转债/集思录cookie/jisilu_cookie.txt"
COOKIE_KEY = "kbz_newcookie"
# 快照完整性守卫：集思录常态约 300 行，明显偏少说明响应被降级/截断，拒绝落盘。
MIN_ROWS = int(os.environ.get("CB_MIN_ROWS", "150"))


def load_cookie():
    # 云端优先从环境变量取原始 cookie 值（不落盘、不进日志）；本地回退到文件。
    env = os.environ.get("JISILU_COOKIE")
    if env:
        return env.split(COOKIE_KEY + "=", 1)[1].strip() if COOKIE_KEY + "=" in env else env.strip()
    for ln in open(COOKIE_FILE, encoding="utf-8-sig", errors="replace"):
        s = ln.strip()
        # 支持 coockie=kbz_newcookie=xxx 或 kbz_newcookie=xxx 两种写法
        if COOKIE_KEY + "=" in s:
            return s.split(COOKIE_KEY + "=", 1)[1].strip()
    raise RuntimeError("cookie key not found (env JISILU_COOKIE / file " + COOKIE_FILE + ")")


def fetch(url):
    H = {
        "Cookie": COOKIE_KEY + "=" + load_cookie(),
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36",
        "Referer": "https://www.jisilu.cn/data/cbnew/",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "X-Requested-With": "XMLHttpRequest",
    }
    # 集思录偶发连接超时（尤其云端数据中心出口），重试几次再判定失败。
    last = None
    for attempt in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=25)
            raw = r.read()
            return json.loads(raw.decode("utf-8"))
        except Exception as e:
            last = e
            if attempt < 3:
                time.sleep(3 * (attempt + 1))
    raise RuntimeError("jisilu fetch failed after 4 attempts: %r" % (last,))


if __name__ == "__main__":
    url = "https://www.jisilu.cn/data/cbnew/cb_list_new/?___jsl=LST___t=%d" % int(time.time() * 1000)
    d = fetch(url)
    rows = d.get("rows", [])
    if not rows:
        raise RuntimeError("0 rows from jisilu")
    if len(rows) < MIN_ROWS:
        raise RuntimeError(
            "degraded snapshot: only %d rows (< %d); refusing to write incomplete data"
            % (len(rows), MIN_ROWS)
        )
    ts = datetime.datetime.now().strftime("%Y%m%d")
    out = BASE + "/jisilu_raw_%s.json" % ts
    payload = {
        "source": "jisilu.cn /data/cbnew/cb_list_new/",
        "cookie_source": "env:JISILU_COOKIE" if os.environ.get("JISILU_COOKIE") else "file:" + COOKIE_FILE,
        "fetched_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "total": d.get("total"),
        "row_count": len(rows),
        "rows": rows,
    }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    print("saved:", out, "| rows:", len(rows), "| total:", d.get("total"))
