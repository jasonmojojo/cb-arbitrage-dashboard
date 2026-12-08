# -*- coding: utf-8 -*-
"""一键刷新：集思录取数 -> 计算(含现价<=100元过滤) -> 建页 -> 同步到 publish 目录。
任一步失败即中止，不写出残缺页面（保留上一版 HTML）。
用法: python run_daily.py
"""
import subprocess, datetime, shutil, sys, os

BASE = os.environ.get("CB_BASE") or r"C:/Users/13636/WorkBuddy/2026-11-23-13-41-01/cb_analysis"
PY = sys.executable
asof = datetime.datetime.now().strftime("%Y%m%d")
raw = "jisilu_raw_%s.json" % asof


def run(args):
    print("\n===== RUN: %s =====" % " ".join(args))
    r = subprocess.run(args, cwd=BASE, capture_output=True)
    out = (r.stdout or b"").decode("utf-8", errors="replace")
    err = (r.stderr or b"").decode("utf-8", errors="replace")
    if out:
        print(out)
    if r.returncode != 0:
        if err:
            print(err)
        raise SystemExit("FAILED (%d): %s" % (r.returncode, " ".join(args)))


run([PY, "fetch_jisilu.py"])
run([PY, "compute_jisilu.py", asof, raw])
run([PY, "build_html.py"])

src = BASE + "/可转债到期收益率TOP10.html"
dst_dir = BASE + "/publish"
if not os.path.isdir(dst_dir):
    os.makedirs(dst_dir, exist_ok=True)
shutil.copyfile(src, dst_dir + "/index.html")
print("\nDAY=%s | synced publish/index.html | %s" % (asof, src))
