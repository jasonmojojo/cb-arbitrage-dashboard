# -*- coding: utf-8 -*-
"""一键刷新（自动跑用）：集思录取数 -> 计算 -> 建页(注入进门游戏) -> 同步 publish。

设计要点：
- 【前置硬守卫】跑之前先预检 cookie：用当前 cookie 请求 cb_list_new，行数 >= MIN_ROWS
  视为有效；若失效（行数不足/请求异常），立即中止并报警，不回退旧快照、不出页面、
  不发布。cookie 失效时跑看板没有意义（用户明确要求）。
- 当日取数 >=150 行：用当日快照，口径日=当日。
- 当日取数降级(<150 行)或取数失败：自动回退最近一次完整快照(>=150 行)重算，
  口径日=该快照日期，页面如实标注非当日；绝不拿降级数据出页面。
- 任一步失败即中止，不覆盖上一版 HTML / publish/index.html（保留线上页面）。
- 不写出残缺页面：建页产物需通过完整性自检后才同步。

用法： python refresh_all.py
退出码：0=成功；1=失败/cookie失效(保留上一版)；2=成功但走了降级口径(可用于提示)。
"""
import subprocess, datetime, shutil, sys, os, json, glob, re, time

BASE = os.environ.get("CB_BASE") or r"C:/Users/13636/WorkBuddy/2026-11-23-13-41-01/cb_analysis"
PY = sys.executable
MIN_ROWS = 150
HTML = BASE + "/可转债到期收益率TOP10.html"
PUB = BASE + "/publish/index.html"
FLAG = BASE + "/refresh_status.json"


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
        raise RuntimeError("FAILED (%d): %s" % (r.returncode, " ".join(args)))
    return out


def snapshot_quality(path):
    """返回快照行数；损坏返回 -1。"""
    try:
        d = json.load(open(path, encoding="utf-8"))
        return len(d.get("rows", []))
    except Exception:
        return -1


def latest_complete_snapshot():
    """找最近一次 >=MIN_ROWS 行的完整快照，返回 (日期YYYYMMDD, 文件名, 行数)。"""
    cands = []
    for p in glob.glob(BASE + "/jisilu_raw_*.json"):
        m = re.search(r"jisilu_raw_(\d{8})\.json$", os.path.basename(p))
        if not m:
            continue
        n = snapshot_quality(p)
        if n >= MIN_ROWS:
            cands.append((m.group(1), os.path.basename(p), n))
    if not cands:
        return None
    cands.sort(reverse=True)  # 按日期倒序
    return cands[0]


def integrity_check():
    """建页产物完整性自检：游戏片段与行情主体都在。"""
    if not os.path.exists(HTML):
        return "HTML 不存在"
    s = open(HTML, encoding="utf-8").read()
    need = {
        "五子棋盘": "id=\"gateBoard\"",
        "斗地主手牌区": "id=\"ddzHand\"",
        "斗地主出牌按钮": "id=\"ddzPlay\"",
        "升级难度按钮": "id=\"gateUpgrade\"",
        "弃权答题按钮": "id=\"gateGiveUp\"",
        "答题答案校验": "v==='喵喵酱'",
        "行情表": "明细（点击任意行查看现金流）",
        "收尾闭合": "</html>",
    }
    missing = [k for k, v in need.items() if v not in s]
    return "缺: " + "、".join(missing) if missing else None


def precheck_cookie():
    """取数前预检 cookie 是否有效。返回 (ok, rows, detail)。
    判据：用当前 cookie 请求 cb_list_new，行数 >= MIN_ROWS 视为有效；
    行数不足(典型游客响应 30 行)或请求异常均视为失效。不打印/不写 cookie 值。
    """
    try:
        sys.path.insert(0, BASE)
        import fetch_jisilu as fj
        url = "https://www.jisilu.cn/data/cbnew/cb_list_new/?___jsl=LST___t=%d" % int(time.time() * 1000)
        d = fj.fetch(url)
        rows = d.get("rows", [])
        n = len(rows)
        if n >= MIN_ROWS:
            return True, n, "cookie有效，接口返回 %d 行" % n
        return False, n, "cookie疑似失效：接口仅返回 %d 行(< %d)，属游客/降级响应" % (n, MIN_ROWS)
    except Exception as e:
        return False, 0, "cookie预检请求异常：%s" % repr(e)


def write_flag(status, asof, row_count, degraded, detail=""):
    payload = {
        "status": status, "asof": asof, "row_count": row_count,
        "degraded": degraded, "detail": detail,
        "refreshed_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    json.dump(payload, open(FLAG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    today = datetime.datetime.now().strftime("%Y%m%d")
    degraded = False
    detail = ""

    # 0) cookie 前置硬守卫：失效立即中止，不回退、不出页面、不发布。
    print("\n===== COOKIE 预检 =====")
    ok, rows, info = precheck_cookie()
    print("[预检] " + info)
    if not ok:
        msg = "cookie失效，已停止看板运行：" + info + "（未取数/未建页/未覆盖上一版/未发布）"
        print("\n[中止] " + msg)
        write_flag("failed", today, rows, True, msg)
        return 1

    # 1) 取数。失败或降级都按边界回退最近完整快照。
    try:
        run([PY, "fetch_jisilu.py"])
        raw = "jisilu_raw_%s.json" % today
        n = snapshot_quality(BASE + "/" + raw)
        if n >= MIN_ROWS:
            asof, row_count = today, n
            print("\n[取数] 当日完整快照：%s | %d 行" % (raw, n))
        else:
            degraded = True
            detail = "当日取数 %d 行(< %d)，触发完整性守卫" % (n, MIN_ROWS)
            print("\n[取数] " + detail + "，回退最近完整快照")
    except RuntimeError as e:
        degraded = True
        detail = "当日取数失败：%s" % str(e)
        print("\n[取数] " + detail + "，回退最近完整快照")

    if degraded:
        best = latest_complete_snapshot()
        if not best:
            msg = "无可用完整快照(>=%d 行)，中止刷新，保留上一版" % MIN_ROWS
            print("\n[中止] " + msg)
            write_flag("failed", today, 0, True, msg)
            return 1
        asof, raw, row_count = best
        print("[回退] 采用 %s | %d 行 | 口径日 %s（非当日）" % (raw, row_count, asof))

    # 2) 计算
    try:
        run([PY, "compute_jisilu.py", asof, raw])
    except RuntimeError as e:
        write_flag("failed", asof, row_count, degraded, "计算失败：" + str(e))
        return 1

    # 3) 建页（build_html.py 自动注入进门游戏片段）
    try:
        run([PY, "build_html.py"])
    except RuntimeError as e:
        write_flag("failed", asof, row_count, degraded, "建页失败：" + str(e))
        return 1

    # 4) 完整性自检：不过则不同步，保留上一版 publish
    err = integrity_check()
    if err:
        msg = "建页产物自检失败：" + err + "，不覆盖上一版"
        print("\n[中止] " + msg)
        write_flag("failed", asof, row_count, degraded, msg)
        return 1

    # 5) 同步到 publish
    if not os.path.isdir(BASE + "/publish"):
        os.makedirs(BASE + "/publish", exist_ok=True)
    shutil.copyfile(HTML, PUB)
    print("\n[同步] publish/index.html 已更新")

    write_flag("ok" if not degraded else "ok_degraded", asof, row_count, degraded, detail)
    print("\n[DONE] 口径日=%s | 行数=%d | %s | 游戏已保留 | publish 已同步" %
          (asof, row_count, "当日" if not degraded else "降级回退(非当日)"))
    return 2 if degraded else 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception as e:
        print("\n[FATAL] " + repr(e))
        try:
            write_flag("failed", "", 0, False, "未预期异常：" + repr(e))
        except Exception:
            pass
        code = 1
    sys.exit(code)
