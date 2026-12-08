# -*- coding: utf-8 -*-
"""集思录版计算：消费 jisilu_raw_YYYYMMDD.json -> YTM TOP10 + 临期套利 + 联动。
口径：YTM/溢价率直接取集思录计算字段，不再自行现金流折现。
用法: python compute_jisilu.py 20261123 jisilu_raw_20261123.json
"""
import json, datetime, sys, os

BASE = os.environ.get("CB_BASE") or r"C:/Users/13636/WorkBuddy/2026-11-23-13-41-01/cb_analysis"
ASOF = sys.argv[1] if len(sys.argv) >= 2 else "20261123"
RAW = sys.argv[2] if len(sys.argv) >= 3 else "jisilu_raw_%s.json" % ASOF
asof_date = datetime.datetime.strptime(ASOF, "%Y%m%d").date()

# 用户要求：仅保留现价 ≤ 100 元的转债（price > 100 剔除）
PRICE_MAX = 100.0
# 用户要求：仅保留 YTM > 5% 的转债（ytm_rt ≤ 5 或缺失剔除）
YTM_MIN = 5.0

p = json.load(open(BASE + "/" + RAW, encoding="utf-8"))
cells = [r["cell"] for r in p["rows"]]

# 用户反馈退市等人工排除（双重保险；集思录当日列表已无 127033）
try:
    exclusions = json.load(open(BASE + "/exclusions.json", encoding="utf-8"))
except Exception:
    exclusions = {}
# 统一为纯6位代码集合
excl_codes = {k.split(".")[0] for k in exclusions}


def ts_code(c):
    market = str(c.get("market_cd") or "")
    suf = "SH" if market.startswith("sh") else "SZ"
    return c["bond_id"] + "." + suf


def num(v):
    return v if isinstance(v, (int, float)) else None


excl = {"no_price": 0, "price_over_100": 0, "no_maturity": 0, "matured": 0, "user_excluded": 0,
        "ytm_le_5": 0, "ytm_missing": 0}

enriched = []
for c in cells:
    code = c.get("bond_id", "")
    if code in excl_codes:
        excl["user_excluded"] += 1
        continue
    price = num(c.get("price"))
    if not price or price <= 0:
        excl["no_price"] += 1
        continue
    if price > PRICE_MAX:
        excl["price_over_100"] += 1
        continue
    md = c.get("maturity_dt")
    if not md:
        excl["no_maturity"] += 1
        continue
    mat = datetime.date.fromisoformat(md)
    days = (mat - asof_date).days
    if days <= 0:
        excl["matured"] += 1
        continue
    ytm = num(c.get("ytm_rt"))
    # 用户要求：仅保留 YTM > 5%（>5，不含等于5；缺失 YTM 也剔除）
    if ytm is None:
        excl["ytm_missing"] += 1
        continue
    if ytm <= YTM_MIN:
        excl["ytm_le_5"] += 1
        continue
    bond_value = num(c.get("bond_value"))
    bp = num(c.get("bond_premium_rt"))       # 纯债溢价率
    cushion = round((bond_value - price) / price * 100, 2) if (bond_value and price) else (round(-bp, 2) if bp is not None else None)
    amt = num(c.get("curr_iss_amt"))         # 亿元
    enriched.append({
        "ts_code": ts_code(c), "name": c.get("bond_nm", ""),
        "stk": c.get("stock_nm", ""), "stk_code": c.get("stock_id", ""),
        "price": price, "pct_chg": num(c.get("increase_rt")),
        "maturity": md.replace("-", ""), "days_left": days,
        "years": num(c.get("year_left")),
        "coupon": num(c.get("int_debt_rate")),
        "call_price": bond_value,             # 债底（集思录纯债价值），非到期赎回价
        "bond_value": bond_value,
        "cb_over_rate": num(c.get("premium_rt")),
        "bond_over_rate": bp,
        "rating": c.get("rating_cd"),
        "remain_size": amt * 1e8 if amt is not None else None,
        "ytm": round(ytm, 2) if ytm is not None else None,
        "cashflows": [],                      # 集思录不提供逐期票息表
        "cushion": cushion,
    })

# ---------- YTM TOP10 ----------
top = sorted([x for x in enriched if x["ytm"] is not None],
             key=lambda x: x["ytm"], reverse=True)[:10]
json.dump(top, open(BASE + "/ytm_top.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- 临期套利 ----------
near = [x for x in enriched if 0 < x["days_left"] <= 365]
opps = [x for x in near if (x["cushion"] or 0) > 0 and (x["ytm"] or 0) > 0]
for x in opps:
    x["score"] = round(x["cushion"] * 0.5 + x["ytm"] * 0.5, 2)
    x["abs_return"] = x["cushion"]           # 口径近似：债底回归空间
opps.sort(key=lambda x: x["score"], reverse=True)
near_payload = {
    "asof": str(asof_date),
    "sample_total": len(enriched),
    "near_count": len(near),
    "opp_count": len(opps),
    "list": opps[:10],
    "user_exclusions": exclusions,
    "source": p["source"],
    "fetched_at": p["fetched_at"],
    "cushion_def": "(集思录纯债价值 − 现价) / 现价",
    "price_max": PRICE_MAX,
    "price_over_100_excluded": excl["price_over_100"],
    "ytm_min": YTM_MIN,
    "ytm_le_5_excluded": excl["ytm_le_5"],
    "ytm_missing_excluded": excl["ytm_missing"],
}
json.dump(near_payload, open(BASE + "/near_due.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- 联动 ----------
rows = []
for x in enriched:
    cb_chg = x["pct_chg"]
    stk_chg = num(next((c for c in cells if c.get("bond_id") == x["ts_code"].split(".")[0]), {}).get("sincrease_rt"))
    rows.append({
        "ts_code": x["ts_code"], "name": x["name"],
        "stk_code": x["stk_code"], "stk_name": x["stk"],
        "cb_price": x["price"], "cb_chg": cb_chg, "stk_chg": stk_chg,
        "gap": round(cb_chg - stk_chg, 4) if (cb_chg is not None and stk_chg is not None) else None,
        "cb_over_rate": x["cb_over_rate"], "bond_over_rate": x["bond_over_rate"],
        "rating": x["rating"], "remain_size": x["remain_size"],
    })
linked = [r for r in rows if r["stk_chg"] is not None]
with_prem = [r for r in rows if r["cb_over_rate"] is not None]
top_gain = sorted([r for r in linked if r["cb_chg"] is not None],
                  key=lambda x: x["cb_chg"], reverse=True)[:10]
high_prem = sorted(with_prem, key=lambda x: x["cb_over_rate"], reverse=True)[:5]
neg_prem = sorted([r for r in with_prem if r["cb_over_rate"] < 0],
                  key=lambda x: x["cb_over_rate"])[:5]
lag = sorted([r for r in linked if r["cb_chg"] is not None and (r["stk_chg"] or 0) > 0],
             key=lambda x: x["gap"])[:10]
link_payload = {
    "asof": ASOF, "cb_total": len(rows), "linked": len(linked),
    "no_stk": len(rows) - len(linked),
    "neg_prem_count": len([r for r in with_prem if r["cb_over_rate"] < 0]),
    "top_gain": top_gain, "high_prem": high_prem, "neg_prem": neg_prem, "lag": lag,
    "source": p["source"],
}
json.dump(link_payload, open(BASE + "/link.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- 策略2：小规模 + 低溢价 + 中高评级（独立成池，不套用现价≤100 / YTM>5） ----------
RANK = {"AAA": 9, "AA+": 8, "AA": 7, "AA-": 6, "A+": 5, "A": 4, "A-": 3,
        "BBB+": 2, "BBB": 1, "BBB-": 0, "CC": -1, "C": -2}
S2_SIZE_MAX_YI = 5.0      # 剩余规模 ≤ 5 亿
S2_PREM_MAX = 60.0        # 转股溢价率 ≤ 60%
S2_RATING_MIN = "A-"      # 信用评级 ≥ A-
S2_PRICE_MAX = 130.0      # 现价 ≤ 130 元（用户新增口径）
RATING_FLOOR = RANK[S2_RATING_MIN]

s2 = []
for c in cells:
    amt = num(c.get("curr_iss_amt"))       # 剩余规模（亿元）
    prem = num(c.get("premium_rt"))        # 转股溢价率（%）
    rating = str(c.get("rating_cd") or "")
    price = num(c.get("price"))            # 现价（元）
    if amt is None or prem is None or not rating or price is None:
        continue
    if amt > S2_SIZE_MAX_YI or prem > S2_PREM_MAX or RANK.get(rating, -99) < RATING_FLOOR:
        continue
    if price > S2_PRICE_MAX:
        continue
    md = c.get("maturity_dt")
    days = (datetime.date.fromisoformat(md) - asof_date).days if md else None
    ytm = num(c.get("ytm_rt"))
    s2.append({
        "ts_code": ts_code(c), "name": c.get("bond_nm", ""),
        "stk": c.get("stock_nm", ""), "stk_code": c.get("stock_id", ""),
        "price": price, "pct_chg": num(c.get("increase_rt")),
        "size_yi": amt, "premium": prem, "rating": rating,
        "ytm": round(ytm, 2) if ytm is not None else None,
        "days_left": days, "maturity": md.replace("-", "") if md else None,
    })
s2.sort(key=lambda x: x["size_yi"])         # 按剩余规模升序
s2_payload = {
    "asof": str(asof_date),
    "source": p["source"],
    "fetched_at": p["fetched_at"],
    "market_total": len(cells),
    "total_hits": len(s2),
    "independent": True,
    "conditions": {
        "size_max_yi": S2_SIZE_MAX_YI, "premium_max_pct": S2_PREM_MAX,
        "rating_min": S2_RATING_MIN, "price_max_yuan": S2_PRICE_MAX,
        "sort": "剩余规模升序", "take": 10,
    },
    "list": s2[:10],
}
json.dump(s2_payload, open(BASE + "/strategy2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- 策略3：全市场 YTM 为正（独立成池，按 YTM 降序，全部保留） ----------
# 不套用策略1的现价≤100 / YTM>5，也不套用策略2的小规模低溢价评级口径。
# 仅排除人工登记退市名单；ytm_rt > 0（严格大于0，缺失剔除），按 YTM 从高到低排序。
S3_YTM_GT = 0.0
s3 = []
for c in cells:
    code = c.get("bond_id", "")
    if code in excl_codes:          # 沿用人工排除名单（中装转2已退市）
        continue
    ytm = num(c.get("ytm_rt"))
    if ytm is None or ytm <= S3_YTM_GT:   # 仅保留 YTM > 0
        continue
    md = c.get("maturity_dt")
    days = (datetime.date.fromisoformat(md) - asof_date).days if md else None
    amt = num(c.get("curr_iss_amt"))
    s3.append({
        "ts_code": ts_code(c), "name": c.get("bond_nm", ""),
        "stk": c.get("stock_nm", ""), "stk_code": c.get("stock_id", ""),
        "price": num(c.get("price")), "pct_chg": num(c.get("increase_rt")),
        "ytm": round(ytm, 2),
        "days_left": days, "maturity": md.replace("-", "") if md else None,
        "rating": c.get("rating_cd"),
        "cb_over_rate": num(c.get("premium_rt")),
        "bond_value": num(c.get("bond_value")),
        "size_yi": amt,
    })
s3.sort(key=lambda x: x["ytm"], reverse=True)
s3_payload = {
    "asof": str(asof_date),
    "source": p["source"],
    "fetched_at": p["fetched_at"],
    "market_total": len(cells),
    "total_hits": len(s3),
    "independent": True,
    "conditions": {"ytm_gt": S3_YTM_GT, "sort": "YTM 降序", "take": "全部"},
    "list": s3,
}
json.dump(s3_payload, open(BASE + "/strategy3.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("asof", ASOF, "| source", p["source"], "| enriched", len(enriched), "| excl", excl)
print("MISSING_RATES= (none, 集思录口径无需逐期票息表)")
print("near", len(near), "| opps", len(opps), "| neg_prem", link_payload["neg_prem_count"])
print("--- YTM TOP10 ---")
for x in top:
    print(f'{x["ts_code"]} {x["name"]:9s} YTM={x["ytm"]:7.2f}% price={x["price"]:8.3f} days={x["days_left"]:4d} rating={str(x["rating"]):8s}')
print("--- 临期套利 TOP10 ---")
for x in near_payload["list"]:
    print(f'{x["ts_code"]} {x["name"]:9s} 折价垫={x["cushion"]:6.2f}% YTM={x["ytm"]:7.2f}% days={x["days_left"]:4d} score={x["score"]:6.2f} {x["stk"]}')
print("--- 策略2（独立成池）命中", len(s2), "只 | TOP10 ---")
for x in s2_payload["list"]:
    print(f'{x["ts_code"]} {x["name"]:9s} 规模={x["size_yi"]:5.2f}亿 溢价={x["premium"]:6.2f}% 评级={x["rating"]:4s} price={x["price"]:8.3f}')
print("--- 策略3（全市场 YTM>0，独立成池）命中", len(s3), "只 | YTM降序 TOP10 ---")
for x in s3_payload["list"][:10]:
    print(f'{x["ts_code"]} {x["name"]:9s} YTM={x["ytm"]:7.2f}% price={x["price"]} rating={str(x["rating"]):8s}')
