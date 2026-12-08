# -*- coding: utf-8 -*-
"""生成单页 HTML：首屏临期债套利提醒 + 全市场 YTM TOP10。日期全部由数据驱动。"""
import json, os

BASE = os.environ.get("CB_BASE") or r"C:/Users/13636/WorkBuddy/2026-11-23-13-41-01/cb_analysis"
data = json.load(open(BASE + "/ytm_top.json", encoding="utf-8"))[:10]
near = json.load(open(BASE + "/near_due.json", encoding="utf-8"))
s2 = json.load(open(BASE + "/strategy2.json", encoding="utf-8"))
try:
    s3 = json.load(open(BASE + "/strategy3.json", encoding="utf-8"))
except Exception:
    s3 = {"asof": "", "source": "", "fetched_at": "",
          "market_total": 0, "total_hits": 0, "independent": True,
          "conditions": {"ytm_gt": 0, "sort": "YTM 降序", "take": "全部"}, "list": []}
ASOF = near["asof"].replace("-", "")  # 统一为 20261120
DATE_DASH = f"{ASOF[:4]}-{ASOF[4:6]}-{ASOF[6:]}"
EXCL_HTML = "；".join(
    "%s（%s）" % (v.get("name", ""), k)
    for k, v in near.get("user_exclusions", {}).items()
) or "无"

# 高抛低吸策略：用户自定义价格阈值（仅按快照价机械标注，非投资建议、未做回测）
STRATEGY_TP = 125.0    # 止盈线：现价 > 125
STRATEGY_BUY = 105.0   # 进货线：现价 < 105

def fmt_pct(v):
    if v is None: return "—"
    return f"{v:.2f}%"

def fmt_num(v, spec=".2f", dash="—"):
    """None 安全数值格式化：缺失值显示占位符，不再抛 TypeError。"""
    if v is None: return dash
    return format(v, spec)

def fmt_yuan(v, spec=".3f"):
    if v is None: return "—"
    return "¥" + format(v, spec)

def pct_class(v):
    if v is None: return "flat"
    if v > 0: return "up"
    if v < 0: return "down"
    return "flat"

def ytm_level(y):
    if y is None: return "ytm-low"
    if y >= 20: return "ytm-hot"
    if y >= 10: return "ytm-mid"
    return "ytm-low"

# ---------- 高抛低吸策略标注（用户规则：>125 止盈，<105 进货，区间内持有）----------
def strat_signal(price):
    if price is None: return ("—", "sig-hold")
    if price > STRATEGY_TP: return ("止盈区", "sig-tp")
    if price < STRATEGY_BUY: return ("进货区", "sig-buy")
    return ("持有区", "sig-hold")

strategy_rows = []
sig_count = {"止盈区": 0, "进货区": 0, "持有区": 0}
for i, d in enumerate(data, 1):
    price = d["price"]
    sig, sig_cls = strat_signal(price)
    sig_count[sig] += 1
    to_tp = (STRATEGY_TP - price) / price * 100 if price else 0   # 距止盈涨幅空间
    to_buy = (price - STRATEGY_BUY) / price * 100 if price else 0  # 距进货线（正=高于进货线）
    strategy_rows.append(f"""      <tr>
        <td class="rank card-head"><span class="rank-badge rank-{i if i<=3 else 'n'}">{i}</span></td>
        <td class="bond card-head"><div class="bond-name">{d['name']}</div><div class="bond-code">{d['ts_code']}</div></td>
        <td class="num" data-label="现价">{fmt_yuan(price)}</td>
        <td class="num" data-label="信号"><span class="sig-badge {sig_cls}">{sig}</span></td>
        <td class="num" data-label="距止盈涨">{fmt_num(to_tp)}<span class="unit">%</span></td>
        <td class="num {('up' if to_buy<0 else 'muted')}" data-label="高于进货线">{'+' if to_buy>0 else ''}{fmt_num(to_buy)}<span class="unit">%</span></td>
        <td class="num" data-label="YTM"><span class="ytm-badge {ytm_level(d['ytm'])}">{fmt_num(d['ytm'])}%</span></td>
        <td class="num" data-label="剩余">{d['days_left']}<span class="unit">天</span></td>
      </tr>""")

# ---------- 临期债提醒行 ----------
near_rows = []
for i, d in enumerate(near["list"], 1):
    tags = []
    if d["stk"] and "ST" in str(d["stk"]): tags.append("正股ST")
    if d["rating"] and str(d["rating"]).startswith(("CC", "C", "BBB")): tags.append("低评级")
    if d["days_left"] < 60: tags.append("超短期")
    if d["remain_size"] and d["remain_size"] < 2e8: tags.append("小规模")
    tag_html = "".join(f'<span class="tag tag-warn">{t}</span>' for t in tags)
    chg = d["pct_chg"]; chg_sign = "+" if (chg or 0) > 0 else ""
    cushion_cls = "op-good" if d["cushion"] >= 5 else ("op-mid" if d["cushion"] >= 1 else "op-low")
    near_rows.append(f"""      <tr class="data-row">
        <td class="rank card-head"><span class="rank-badge rank-{i if i<=3 else 'n'}">{i}</span></td>
        <td class="bond card-head"><div class="bond-name">{d['name']}</div><div class="bond-code">{d['ts_code']}</div></td>
        <td class="stk" data-label="正股">{d['stk'] or '—'} {tag_html}</td>
        <td class="num" data-label="现价">{fmt_yuan(d['price'])}</td>
        <td class="num {pct_class(chg)}" data-label="涨跌幅">{chg_sign}{fmt_pct(chg)}</td>
        <td class="num" data-label="债底价">{fmt_yuan(d['call_price'], 'g')}</td>
        <td class="num" data-label="折价垫"><span class="op-badge {cushion_cls}">+{fmt_num(d['cushion'])}%</span></td>
        <td class="num" data-label="YTM"><span class="ytm-badge {ytm_level(d['ytm'])}">{fmt_num(d['ytm'])}%</span></td>
        <td class="num" data-label="剩余">{d['days_left']}<span class="unit">天</span></td>
        <td class="num" data-label="评级"><span class="rating">{d['rating'] or '—'}</span></td>
      </tr>""")

# ---------- TOP10 明细行 ----------
rows_html = []
for i, d in enumerate(data, 1):
    chg = d["pct_chg"]
    chg_sign = "+" if (chg or 0) > 0 else ""
    chg_cls = pct_class(chg)
    flag_parts = []
    if d["price"] < 100: flag_parts.append("折价")
    if d["days_left"] < 30: flag_parts.append("临近到期")
    if d["rating"] and str(d["rating"]).startswith(("CC", "C", "BBB")): flag_parts.append("低评级")
    if d["stk"] and ("ST" in d["stk"]): flag_parts.append("正股ST")
    flags = "".join(f'<span class="tag tag-warn">{f}</span>' for f in flag_parts)
    rows_html.append(f"""      <tr class="data-row card-row" data-idx="{i}" onclick="toggleFlow({i})">
        <td class="rank card-head"><span class="rank-badge rank-{i if i<=3 else 'n'}">{i}</span></td>
        <td class="bond card-head">
          <div class="bond-name">{d['name']} {flags}</div>
          <div class="bond-code">{d['ts_code']}</div>
        </td>
        <td class="stk" data-label="正股">{d['stk'] or '—'}</td>
        <td class="num" data-label="收盘价">{fmt_yuan(d['price'])}</td>
        <td class="num {chg_cls}" data-label="涨跌幅">{chg_sign}{fmt_pct(chg)}</td>
        <td class="num" data-label="YTM"><span class="ytm-badge {ytm_level(d['ytm'])}">{fmt_num(d['ytm'])}%</span></td>
        <td class="num" data-label="剩余">{d['days_left']}<span class="unit">天</span></td>
        <td class="num" data-label="到期日">{d['maturity'][:4]}-{d['maturity'][4:6]}-{d['maturity'][6:]}</td>
        <td class="num" data-label="债底价">{fmt_yuan(d['call_price'], 'g')}</td>
        <td class="num" data-label="评级"><span class="rating">{d['rating'] or '—'}</span></td>
        <td class="num muted" data-label="转股溢价">{fmt_pct(d['cb_over_rate'])}</td>
        <td class="num muted" data-label="纯债溢价">{fmt_pct(d['bond_over_rate'])}</td>
      </tr>
      <tr class="flow-row" id="flow-{i}">
        <td colspan="12">
          <div class="flow-box">
            <div class="flow-head">集思录口径字段（每百元面值）</div>
            <div class="flow-line"><span class="flow-label">现价 / 债底</span><code>{fmt_yuan(d['price'])} / {fmt_yuan(d['call_price'])}</code></div>
            <div class="flow-line"><span class="flow-label">到期收益率</span><code>YTM {fmt_num(d['ytm'])}%（集思录 ytm_rt）</code></div>
            <div class="flow-line"><span class="flow-label">折价安全垫</span><code>{fmt_num(d['cushion'])}%（债底相对现价）</code></div>
            <div class="flow-note">YTM、转股溢价率、纯债价值均为集思录计算字段，非本页自行折现。剩余 {d['days_left']} 天（{d['years']} 年），到期日 {d['maturity'][:4]}-{d['maturity'][4:6]}-{d['maturity'][6:]}，剩余规模 ¥{(d['remain_size'] or 0)/1e8:.2f} 亿。集思录为第三方数据源，字段口径由集思录定义。</div>
          </div>
        </td>
      </tr>""")

bars = []
ytm_vals = [d["ytm"] for d in data if d.get("ytm") is not None]
mx = max(ytm_vals) if ytm_vals else 0
for i, d in enumerate(data, 1):
    w = (d["ytm"] / mx * 100) if (d.get("ytm") is not None and mx > 0) else 0
    bars.append(f"""        <div class="bar-item">
          <div class="bar-label">{i}. {d['name']}</div>
          <div class="bar-track"><div class="bar-fill {ytm_level(d['ytm'])}" style="width:{w:.1f}%"></div></div>
          <div class="bar-val">{fmt_num(d['ytm'])}%</div>
        </div>""")

# ---------- 策略2 行（独立成池：小规模 + 低溢价 + 中高评级）----------
s2_rows = []
for i, d in enumerate(s2["list"], 1):
    prem_cls = "prem-low" if d["premium"] <= 30 else ("prem-mid" if d["premium"] <= 50 else "prem-high")
    ytm = d["ytm"]
    ytm_txt = f"{ytm:.2f}%" if ytm is not None else "—"
    s2_rows.append(f"""      <tr>
        <td class="rank card-head"><span class="rank-badge rank-{i if i<=3 else 'n'}">{i}</span></td>
        <td class="bond card-head"><div class="bond-name">{d['name']}</div><div class="bond-code">{d['ts_code']}</div></td>
        <td class="stk" data-label="正股">{d['stk'] or '—'}</td>
        <td class="num" data-label="剩余规模"><b>{fmt_num(d['size_yi'])}</b><span class="unit">亿</span></td>
        <td class="num" data-label="转股溢价"><span class="prem-badge {prem_cls}">{fmt_num(d['premium'])}%</span></td>
        <td class="num" data-label="评级"><span class="rating">{d['rating']}</span></td>
        <td class="num" data-label="现价">{fmt_yuan(d['price'])}</td>
        <td class="num" data-label="YTM">{ytm_txt}</td>
        <td class="num" data-label="剩余">{d['days_left'] if d['days_left'] is not None else '—'}<span class="unit">天</span></td>
      </tr>""")

# ---------- 策略3 行（全市场 YTM>0，按 YTM 降序，全部保留）----------
s3_rows = []
for i, d in enumerate(s3["list"], 1):
    chg = d.get("pct_chg")
    chg_sign = "+" if (chg or 0) > 0 else ""
    size_txt = f"{d['size_yi']:.3f}" if d.get("size_yi") is not None else "—"
    ytm_txt = f"{d['ytm']:.2f}" if d.get("ytm") is not None else "—"
    s3_rows.append(f"""      <tr>
        <td class="rank card-head"><span class="rank-badge rank-{i if i<=3 else 'n'}">{i}</span></td>
        <td class="bond card-head"><div class="bond-name">{d['name']}</div><div class="bond-code">{d['ts_code']}</div></td>
        <td class="stk" data-label="正股">{d.get('stk') or '—'}</td>
        <td class="num" data-label="现价">{fmt_yuan(d.get('price'))}</td>
        <td class="num {pct_class(chg)}" data-label="涨跌幅">{chg_sign}{fmt_pct(chg)}</td>
        <td class="num" data-label="YTM"><span class="ytm-badge {ytm_level(d.get('ytm'))}">{ytm_txt}%</span></td>
        <td class="num" data-label="剩余规模">{size_txt}<span class="unit">亿</span></td>
        <td class="num muted" data-label="转股溢价">{fmt_pct(d.get('cb_over_rate'))}</td>
        <td class="num" data-label="评级"><span class="rating">{d.get('rating') or '—'}</span></td>
        <td class="num" data-label="债底价">{fmt_yuan(d.get('bond_value'), 'g')}</td>
        <td class="num" data-label="剩余">{d['days_left'] if d.get('days_left') is not None else '—'}<span class="unit">天</span></td>
      </tr>""")

s3_hits = s3.get("total_hits", 0)
s3_list_len = len(s3.get("list", []))
s3_top = s3["list"][0] if s3.get("list") else {}
s3_top_ytm = s3_top.get("ytm") if s3_top else None

avg_ytm = sum(ytm_vals) / len(ytm_vals) if ytm_vals else 0
discount_cnt = sum(1 for d in data if d["price"] < 100)

html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>转债策略--喵喵看板 · {DATE_DASH}</title>
<style>
  :root{{
    --bg:#f4f5f7; --card:#ffffff; --border:#e4e7ec; --ink:#1f2329; --muted:#6b7280;
    --red:#c6272e; --red-soft:#fbe9ea; --up:#d93025; --down:#12924a; --accent:#b3272d;
  }}
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
    background:var(--bg);color:var(--ink);line-height:1.6;padding:28px 18px 56px}}
  .wrap{{max-width:1280px;margin:0 auto}}
  header{{margin-bottom:18px}}
  .eyebrow{{font-size:12px;letter-spacing:2px;color:var(--accent);font-weight:700;text-transform:uppercase}}
  h1{{font-size:29px;font-weight:800;margin:6px 0 8px;letter-spacing:-.5px}}
  .subtitle{{color:var(--muted);font-size:14px}}
  .caliber{{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}}
  .caliber span{{background:var(--card);border:1px solid var(--border);border-radius:999px;
    padding:5px 13px;font-size:12px;color:#444}}
  .caliber b{{color:var(--accent)}}

  /* 临期债每日提醒 · 首屏醒目 */
  .alert{{background:linear-gradient(135deg,#fff6f4 0%,#fff 42%);border:1px solid #f3c9c4;border-left:5px solid var(--red);
    border-radius:14px;margin:0 0 22px;box-shadow:0 4px 18px rgba(198,39,46,.08);overflow:hidden}}
  .alert-h{{display:flex;align-items:center;gap:10px;padding:14px 20px 10px;flex-wrap:wrap}}
  .bell{{width:30px;height:30px;border-radius:9px;background:var(--red);color:#fff;display:inline-flex;
    align-items:center;justify-content:center;font-size:16px}}
  .alert-title{{font-size:18px;font-weight:800;color:var(--accent)}}
  .alert-date{{margin-left:auto;font-size:12px;color:var(--muted);background:#fff;border:1px solid var(--border);
    border-radius:999px;padding:4px 11px}}
  .alert-lead{{padding:0 20px 12px;font-size:13px;color:#5c4a2e}}
  .alert-lead b{{color:var(--accent);font-weight:800}}
  .alert-stat{{display:inline-flex;gap:16px;flex-wrap:wrap;margin-top:4px}}
  .alert-stat span{{background:#fff;border:1px solid #f3d9d6;border-radius:8px;padding:3px 10px;font-size:12px;color:#7a4b48}}
  .alert-table-wrap{{overflow-x:auto;border-top:1px solid #f3d9d6}}
  .alert-table{{width:100%;border-collapse:collapse;font-size:13px;min-width:840px}}
  .alert-table thead th{{background:#fff8f7;text-align:left;padding:9px 12px;font-size:12px;color:#9a5a56;
    font-weight:700;border-bottom:1px solid #f3d9d6;white-space:nowrap}}
  .alert-table tbody td{{padding:9px 12px;border-bottom:1px solid #fdeeeb;white-space:nowrap}}
  .alert-table tbody tr:last-child td{{border-bottom:none}}
  .alert-note{{background:#fff9f2;border-top:1px solid #f3d9d6;padding:11px 20px;font-size:12px;color:#7a5a34;line-height:1.7}}
  .alert-note b{{color:#a8550a}}
  .op-badge{{display:inline-block;padding:3px 9px;border-radius:7px;font-weight:800;font-size:13px}}
  .op-good{{background:var(--accent);color:#fff}} .op-mid{{background:var(--red-soft);color:var(--accent)}}
  .op-low{{background:#f6f7f8;color:#555}}

  /* 高抛低吸策略 */
  .strategy{{background:linear-gradient(135deg,#fff9f4 0%,#fff 46%);border:1px solid #f0d8b8;border-left:5px solid #d98a00;
    border-radius:14px;margin:0 0 22px;box-shadow:0 3px 14px rgba(217,138,0,.07);overflow:hidden}}
  .strategy .panel-h::before{{background:#d98a00}}
  .strategy .panel-b{{padding:16px 20px 18px}}
  .strat-rule{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}}
  .strat-rule span{{background:#fff;border:1px solid #f0d8b8;border-radius:999px;padding:5px 13px;font-size:12px;color:#7a5a2e}}
  .strat-rule b{{color:#b26a00}}
  .strat-stat{{display:inline-flex;gap:14px;flex-wrap:wrap;margin-bottom:12px}}
  .strat-stat span{{background:#fff;border:1px solid #f0d8b8;border-radius:8px;padding:3px 10px;font-size:12px;color:#7a5a2e}}
  .strat-stat b{{font-size:14px}}
  .sig-badge{{display:inline-block;padding:3px 11px;border-radius:7px;font-weight:800;font-size:12px}}
  .sig-buy{{background:#fdf0e0;color:#b26a00;border:1px solid #f5d9ac}}
  .sig-tp{{background:var(--red-soft);color:var(--accent);border:1px solid #f3c9c4}}
  .sig-hold{{background:#f0f1f3;color:#555}}
  .strategy table{{min-width:820px;font-size:12.5px}}
  .strategy thead th{{background:#fff8f0;color:#9a6a2e}}
  .strategy tbody td{{padding:10px 12px}}
  .strat-note{{font-size:12px;color:#7a5a2e;line-height:1.75;margin-top:12px;background:#fffaf3;border-top:1px solid #f0d8b8;padding:11px 14px;border-radius:8px}}
  .strat-note b{{color:#a8550a}}

  /* 策略2：小规模+低溢价+中高评级 */
  .strategy2{{background:linear-gradient(135deg,#f2fbf8 0%,#fff 46%);border:1px solid #bfe3d4;border-left:5px solid #12924a;
    border-radius:14px;margin:0 0 22px;box-shadow:0 3px 14px rgba(18,146,74,.07);overflow:hidden}}
  .strategy2 .panel-h::before{{background:#12924a}}
  .strategy2 .panel-b{{padding:16px 20px 18px}}
  .strategy2 thead th{{background:#f2fbf8;color:#2e6b4f}}
  .strategy2 tbody td{{padding:10px 12px}}
  .strategy2 table{{min-width:860px;font-size:12.5px}}
  .prem-badge.prem-low{{background:#e6f4ea;color:#0b7a3b}}
  .prem-badge.prem-high{{background:#fbe9ea;color:var(--accent)}}
  .prem-badge.prem-mid{{background:#f0f1f3;color:#555}}
  .s2-note{{font-size:12px;color:#3d6b52;line-height:1.75;margin-top:12px;background:#f4fbf7;border-top:1px solid #bfe3d4;padding:11px 14px;border-radius:8px}}
  .s2-note b{{color:#0b7a3b}}

  /* 策略3：全市场 YTM 为正，YTM 降序 */
  .strategy3{{background:linear-gradient(135deg,#f6f4fd 0%,#fff 46%);border:1px solid #d8d0f0;border-left:5px solid #6b46c1;
    border-radius:14px;margin:0 0 22px;box-shadow:0 3px 14px rgba(107,70,193,.07);overflow:hidden}}
  .strategy3 .panel-h::before{{background:#6b46c1}}
  .strategy3 .panel-b{{padding:16px 20px 18px}}
  .strategy3 thead th{{background:#f6f4fd;color:#5b3fa0}}
  .strategy3 tbody td{{padding:9px 12px}}
  .strategy3 table{{min-width:940px;font-size:12.5px}}
  .s3-note{{font-size:12px;color:#554681;line-height:1.75;margin-top:12px;background:#faf8ff;border-top:1px solid #d8d0f0;padding:11px 14px;border-radius:8px}}
  .s3-note b{{color:#5b3fa0}}
  .s3-hint{{font-size:12px;color:#6b46c1;background:#f6f4fd;border:1px dashed #d8d0f0;border-radius:8px;
    padding:9px 14px;margin-bottom:12px}}
  .s3-hint b{{font-weight:800}}
  .s3-toggle{{display:inline-block;cursor:pointer;user-select:none;background:#6b46c1;color:#fff;border:none;
    border-radius:8px;padding:7px 16px;font-size:12.5px;font-weight:700;margin-top:12px}}
  .s3-toggle:hover{{background:#5b3fa0}}
  .s3-collapsed{{display:none}}

  .link-sub{{font-size:12px;color:var(--muted);font-weight:500;margin-left:8px}}

  .cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:0 0 22px}}
  .card{{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:18px 20px;
    box-shadow:0 2px 10px rgba(20,30,50,.04)}}
  .card .k{{font-size:12px;color:var(--muted);margin-bottom:6px}}
  .card .v{{font-size:26px;font-weight:800;color:var(--accent)}}
  .card .v small{{font-size:13px;color:var(--muted);font-weight:500}}
  .panel{{background:var(--card);border:1px solid var(--border);border-radius:14px;margin-bottom:18px;
    box-shadow:0 2px 10px rgba(20,30,50,.04);overflow:hidden}}
  .panel-h{{padding:15px 20px;border-bottom:1px solid var(--border);font-weight:700;font-size:15px;
    display:flex;align-items:center;gap:8px}}
  .panel-h::before{{content:"";width:4px;height:16px;background:var(--accent);border-radius:2px}}
  .panel-b{{padding:18px 20px}}
  .chart{{display:flex;flex-direction:column;gap:11px}}
  .bar-item{{display:flex;align-items:center;gap:12px}}
  .bar-label{{width:120px;flex:none;font-size:13px;font-weight:600}}
  .bar-track{{flex:1;background:#f0f1f3;border-radius:6px;height:16px;overflow:hidden}}
  .bar-fill{{height:100%;border-radius:6px;background:#e08a8e;transition:width .6s ease}}
  .bar-fill.ytm-hot{{background:linear-gradient(90deg,#c6272e,#e04b52)}}
  .bar-fill.ytm-mid{{background:linear-gradient(90deg,#d4575d,#e3868b)}}
  .bar-val{{width:62px;text-align:right;font-variant-numeric:tabular-nums;font-weight:700;font-size:13px;color:var(--accent)}}
  .table-scroll{{overflow-x:auto}}
  table{{width:100%;border-collapse:collapse;font-size:13px;min-width:1080px}}
  thead th{{background:#fafbfc;text-align:left;padding:11px 12px;font-size:12px;color:var(--muted);
    font-weight:600;border-bottom:1px solid var(--border);white-space:nowrap}}
  tbody td{{padding:12px;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
  .data-row{{cursor:pointer;transition:background .15s}}
  .data-row:hover{{background:#fdf6f6}}
  .rank{{width:46px}}
  .rank-badge{{display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;
    border-radius:7px;font-size:12px;font-weight:700;background:#f0f1f3;color:#555}}
  .rank-1{{background:var(--accent);color:#fff}} .rank-2{{background:#d4575d;color:#fff}}
  .rank-3{{background:#e08a8e;color:#fff}}
  .bond-name{{font-weight:700;font-size:13.5px;display:flex;align-items:center;gap:5px;flex-wrap:wrap}}
  .bond-code{{font-size:11px;color:var(--muted);font-variant-numeric:tabular-nums;margin-top:2px}}
  .stk{{color:#374151}}
  .num{{font-variant-numeric:tabular-nums;text-align:right}}
  .unit{{font-size:11px;color:var(--muted);margin-left:2px}}
  .up{{color:var(--up)!important;font-weight:700}} .down{{color:var(--down)!important;font-weight:700}}
  .flat{{color:var(--muted)}}
  .muted{{color:var(--muted)}}
  .ytm-badge{{display:inline-block;padding:3px 10px;border-radius:7px;font-weight:800;font-size:13px}}
  .ytm-hot{{background:var(--accent);color:#fff}}
  .ytm-mid{{background:var(--red-soft);color:var(--accent)}}
  .ytm-low{{background:#f6f7f8;color:#444}}
  .rating{{background:#f0f1f3;padding:2px 7px;border-radius:5px;font-size:11px;font-weight:600}}
  .tag{{font-size:10px;padding:1px 6px;border-radius:4px;font-weight:600}}
  .tag-warn{{background:#fff3e0;color:#b26a00;border:1px solid #ffe0b2}}
  .flow-row{{display:none}}
  .flow-row.flow-open{{display:table-row}}
  .flow-row td{{background:#fafbfc;padding:0 12px 12px}}
  .flow-box{{border:1px dashed var(--border);border-radius:10px;padding:12px 16px;margin-top:2px}}
  .flow-head{{font-weight:700;font-size:12px;color:var(--accent);margin-bottom:8px}}
  .flow-line{{display:flex;gap:12px;font-size:12px;margin-bottom:5px;align-items:baseline}}
  .flow-label{{width:80px;flex:none;color:var(--muted)}}
  .flow-line code{{background:#fff;border:1px solid var(--border);padding:2px 8px;border-radius:5px;color:#333}}
  .flow-note{{font-size:11px;color:var(--muted);margin-top:8px;border-top:1px solid var(--border);padding-top:8px}}
  .risk{{background:#fffaf3;border:1px solid #ffe0b2}}
  .risk .panel-h::before{{background:#e08a00}}
  .risk ul{{margin:0;padding-left:20px;font-size:13px;color:#5c4a2e}}
  .risk li{{margin-bottom:7px}}
  details{{font-size:13px}}
  summary{{cursor:pointer;font-weight:700;color:var(--muted);padding:14px 20px;list-style:none}}
  summary::before{{content:"▸ ";color:var(--accent)}}
  details[open] summary::before{{content:"▾ "}}
  .ledger{{padding:0 20px 18px;color:#444}}
  .ledger code{{background:#f4f5f7;padding:2px 6px;border-radius:4px;font-size:12px}}
  .ledger p{{margin-bottom:6px}}
  .disclaimer{{background:#eef1f5;border:1px solid #dde2e9;border-radius:12px;padding:16px 20px;
    font-size:13px;color:#4b5563;margin-top:6px}}
  .disclaimer b{{color:#374151}}
  footer{{text-align:center;color:var(--muted);font-size:12px;margin-top:24px}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="eyebrow">Convertible Bond · Strategy Meow Board 🐱</div>
    <h1>转债策略--喵喵看板 <span style="font-size:22px">🐱</span>，喵喵~</h1>
    <div class="subtitle">策略 1 高 YTM（现价 ≤ 100 元 且 YTM &gt; 5%）+ 策略 2 小规模低溢价中高评级（现价 ≤ 130 元）+ 策略 3 全市场 YTM 为正（按 YTM 降序） · 数据来源：集思录（jisilu.cn）</div>
    <div class="caliber">
      <span>口径日 <b>{DATE_DASH} 收盘</b>（集思录当日快照 {near.get('fetched_at','')[11:16]}）</span>
      <span>可判定样本 <b>{near['sample_total']} 只</b>（全市场 {near.get('price_over_100_excluded',0)} 只现价 &gt;100 元、{near.get('ytm_le_5_excluded',0) + near.get('ytm_missing_excluded',0)} 只 YTM ≤5% 或缺席已剔除）</span>
      <span>价格口径 <b>现价 / 每百元面值</b> · 筛选 <b>现价 ≤100 元</b> 且 <b>YTM &gt;5%</b></span>
      <span>YTM <b>集思录计算值 ytm_rt</b></span>
    </div>
  </header>

  <div class="panel">
    <div class="panel-h">TOP {len(data)} 明细（点击任意行查看现金流）</div>
    <div class="table-scroll">
    <table>
      <thead><tr>
        <th>#</th><th>转债</th><th>正股</th><th class="num">收盘价</th><th class="num">涨跌幅</th>
        <th class="num">YTM</th><th class="num">剩余</th><th class="num">到期日</th>
        <th class="num">债底价</th><th>评级</th><th class="num">转股溢价</th><th class="num">纯债溢价</th>
      </tr></thead>
      <tbody>
{chr(10).join(rows_html)}
      </tbody>
    </table>
    </div>
  </div>

  <div class="panel strategy">
    <div class="panel-h">高抛低吸策略标注 <span class="link-sub">按用户设定价格阈值机械标注 · 快照价 ¥{STRATEGY_BUY:.0f} / ¥{STRATEGY_TP:.0f}</span></div>
    <div class="panel-b">
      <div class="strat-rule">
        <span>规则：<b>现价 &lt; ¥{STRATEGY_BUY:.0f}</b> → 进货区（开始建仓）</span>
        <span><b>¥{STRATEGY_BUY:.0f} ≤ 现价 ≤ ¥{STRATEGY_TP:.0f}</b> → 持有区</span>
        <span><b>现价 &gt; ¥{STRATEGY_TP:.0f}</b> → 止盈区（卖出兑现）</span>
      </div>
      <div class="strat-stat">
        <span>进货区 <b class="up">{sig_count['进货区']}</b> 只</span>
        <span>持有区 <b>{sig_count['持有区']}</b> 只</span>
        <span>止盈区 <b class="down">{sig_count['止盈区']}</b> 只</span>
      </div>
      <div class="table-scroll"><table>
        <thead><tr>
          <th>#</th><th>转债</th><th class="num">现价</th><th>策略信号</th>
          <th class="num">距止盈(¥{STRATEGY_TP:.0f})还需涨</th><th class="num">现价高于进货线(¥{STRATEGY_BUY:.0f})</th>
          <th class="num">YTM</th><th class="num">剩余</th>
        </tr></thead>
        <tbody>
{chr(10).join(strategy_rows)}
        </tbody>
      </table></div>
      <div class="strat-note">
        <b>⚠️ 这是按您设定规则的机械标注，不是可执行的交易建议。</b>当前入选样本已按您要求限定为<b>现价 ≤100 元、YTM&gt;5%</b>，故 {sig_count['进货区']} 只全部落在「进货区」，止盈线 ¥{STRATEGY_TP:.0f} 对当前样本暂不触发——这是筛选口径与阈值联动的结果，并非选债信号。<br>
        <b>边界：</b>未做回测，不含资金管理、分批建仓、成交时点与冲击成本；价格取口径日快照，非实时；低评级/正股 ST 标的的高 YTM 多为风险定价，达到止盈价前存在违约、强赎、下修等不确定性；本模块未计入强赎/回售/下修条款与利息税。
      </div>
    </div>
  </div>

  <div class="panel strategy2">
    <div class="panel-h">策略 2 · 小规模低溢价中高评级 <span class="link-sub">独立成池 · 集思录全市场 {s2['market_total']} 只中命中 {s2['total_hits']} 只 · 按剩余规模升序 TOP{len(s2['list'])}</span></div>
    <div class="panel-b">
      <div class="strat-rule">
        <span>条件一：<b>剩余规模 ≤ {s2['conditions']['size_max_yi']:.0f} 亿</b></span>
        <span>条件二：<b>转股溢价率 ≤ {s2['conditions']['premium_max_pct']:.0f}%</b></span>
        <span>条件三：<b>信用评级 ≥ {s2['conditions']['rating_min']}</b></span>
        <span>条件四：<b>现价 ≤ {s2['conditions']['price_max_yuan']:.0f} 元</b></span>
      </div>
      <div class="strat-stat">
        <span>命中 <b>{s2['total_hits']}</b> 只</span>
        <span>最小规模 <b>{s2['list'][0]['size_yi']:.2f}</b> 亿</span>
        <span>最低溢价 <b>{min(x['premium'] for x in s2['list']):.2f}%</b></span>
      </div>
      <div class="table-scroll"><table>
        <thead><tr>
          <th>#</th><th>转债</th><th>正股</th><th class="num">剩余规模</th>
          <th class="num">转股溢价率</th><th class="num">评级</th>
          <th class="num">现价</th><th class="num">YTM</th><th class="num">剩余</th>
        </tr></thead>
        <tbody>
{chr(10).join(s2_rows)}
        </tbody>
      </table></div>
      <div class="s2-note">
        <b>口径说明：</b>策略 2 为<b>独立选池</b>，不套用策略 1 的「现价 ≤100 元、YTM&gt;5%」过滤；按用户新增口径叠加<b>现价 ≤130 元</b>。三条件（小规模、低溢价、评级 A- 以上）与现价 ≤100 元完全不重叠（叠加则命中 0 只），故放宽至 ≤130 元后命中 {s2['total_hits']} 只。评级口径按 AAA&gt;AA+&gt;AA&gt;AA-&gt;A+&gt;A&gt;A- 排序，A- 及以上保留；剩余规模取集思录 <code>curr_iss_amt</code>、转股溢价率取 <code>premium_rt</code>、现价取 <code>price</code>，均为集思录字段。<br>
        <b>边界：</b>现价上限 ¥130 下仍有多只 YTM 为负，系价格高于到期赎回价所致；规模小、低溢价不等于低风险，部分债临近强赎/转股，条款博弈风险高。本模块为按您设定条件的<b>数据事实标注，非投资建议、未做回测</b>，未计入强赎/回售/下修条款、利息税与流动性冲击。
      </div>
    </div>
  </div>

  <div class="panel strategy3">
    <div class="panel-h">策略 3 · 全市场 YTM 为正（YTM 降序） <span class="link-sub">独立成池 · 集思录全市场 {s3.get('market_total',0)} 只中命中 {s3_hits} 只 · 全部按 YTM 从高到低排列</span></div>
    <div class="panel-b">
      <div class="s3-hint">
        口径：<b>YTM（集思录 ytm_rt）&gt; 0</b>，含正股 ST、低评级、高价债等全部 YTM 转正标的；不套用策略 1（现价 ≤100 / YTM&gt;5）与策略 2（小规模低溢价评级）条件。仅剔除已登记退市名单。命中 <b>{s3_hits}</b> 只，榜首 <b>{s3_top.get('name','—')}</b> YTM <b>{fmt_num(s3_top_ytm)}%</b>。
      </div>
      <div class="strat-stat">
        <span>命中 <b>{s3_hits}</b> 只</span>
        <span>榜首 YTM <b>{fmt_num(s3_top_ytm)}%</b></span>
        <span>现价 ≤100 元 <b>{sum(1 for x in s3['list'] if x.get('price') is not None and x['price']<=100)}</b> 只</span>
        <span>现价 &gt;100 元 <b>{sum(1 for x in s3['list'] if x.get('price') is not None and x['price']>100)}</b> 只</span>
      </div>
      <div class="table-scroll"><table>
        <thead><tr>
          <th>#</th><th>转债</th><th>正股</th><th class="num">现价</th><th class="num">涨跌幅</th>
          <th class="num">YTM</th><th class="num">剩余规模</th><th class="num">转股溢价</th>
          <th>评级</th><th class="num">债底价</th><th class="num">剩余</th>
        </tr></thead>
        <tbody>
{chr(10).join(s3_rows)}
        </tbody>
      </table></div>
      <div class="s3-note">
        <b>口径说明：</b>策略 3 为<b>独立选池</b>，从集思录全市场 {s3.get('market_total',0)} 只中取 <code>ytm_rt</code> &gt; 0 的全部 {s3_hits} 只，按 <b>YTM 从高到低排序</b>，全量展示（Top10 榜单之外亦保留）。YTM 为集思录计算字段（<code>ytm_rt</code>，含其息税假设），本页不自行折现。<br>
        <b>边界：</b>YTM 为正≠无风险：榜单含正股 ST、低评级、临近到期（年化被放大）及零成交（价格陈旧）标的，高 YTM 多为风险定价；现价高于到期赎回价的债到期兑付可能亏损。本模块为按您设定条件的<b>数据事实标注，非投资建议、未做回测</b>，未计入强赎/回售/下修条款、利息税、资金管理、交易成本与流动性冲击。
      </div>
    </div>
  </div>

  <div class="alert">
    <div class="alert-h">
      <span class="bell">🔔</span>
      <span class="alert-title">每日临期债 · 套利机会提醒</span>
      <span class="alert-date">口径日 {DATE_DASH}</span>
    </div>
    <div class="alert-lead">
      截至口径日，剩余 1 年内到期的可转债共 <b>{near['near_count']} 只</b>；其中现价低于集思录纯债价值（债底）且 YTM 为正的 <b>{near['opp_count']} 只</b>。下表按「折价安全垫 × 0.5 + YTM × 0.5」复合分取前 {len(near['list'])}。
      <div class="alert-stat">
        <span>榜首折价垫 +{near['list'][0]['cushion']:.2f}%</span>
        <span>榜首 YTM {near['list'][0]['ytm']:.2f}%</span>
        <span>平均剩余 {sum(x['days_left'] for x in near['list'])//len(near['list'])} 天</span>
      </div>
    </div>
    <div class="alert-table-wrap">
    <table class="alert-table">
      <thead><tr>
        <th>#</th><th>转债</th><th>正股 / 提示</th><th class="num">现价</th><th class="num">涨跌幅</th>
        <th class="num">债底价</th><th class="num">折价安全垫</th><th class="num">YTM</th>
        <th class="num">剩余</th><th>评级</th>
      </tr></thead>
      <tbody>
{chr(10).join(near_rows)}
      </tbody>
    </table>
    </div>
    <div class="alert-note">
      <b>⚠️ 这不是无风险套利。</b>「折价安全垫」= (集思录纯债价值 − 现价) / 现价，衡量现价相对债底的回归空间，仅在发行人<b>足额兑付</b>时才可实现。榜单前列多为 ST 正股、低评级（CC/BBB）标的，高折价本质是市场对违约风险的定价，到期兑付存在不确定性。超短期标的（&lt;60天）绝对收益很小、年化 YTM 被放大，参考价值有限。本模块未计入强赎 / 回售 / 下修条款与利息税，也未按冲击成本调整。以上为数据事实，不构成投资建议。
    </div>
  </div>

  <div class="cards">
    <div class="card"><div class="k">榜首 YTM</div><div class="v">{data[0]['ytm']:.2f}<small> %</small></div></div>
    <div class="card"><div class="k">入选平均 YTM（{len(data)} 只）</div><div class="v">{avg_ytm:.2f}<small> %</small></div></div>
    <div class="card"><div class="k">面值折价（现价&lt;100）</div><div class="v">{discount_cnt}<small> / {len(data)} 只</small></div></div>
    <div class="card"><div class="k">临期套利候选</div><div class="v">{near['opp_count']}<small> / {near['near_count']} 只</small></div></div>
  </div>

  <div class="panel">
    <div class="panel-h">收益率分布</div>
    <div class="panel-b"><div class="chart">
{chr(10).join(bars)}
    </div></div>
  </div>

  <div class="panel risk">
    <div class="panel-h">风险提示：为什么这些债的 YTM 这么高？</div>
    <div class="panel-b"><ul>
      <li><b>高 YTM 多为风险定价，而非无风险收益。</b>榜单中 {data[0]['name'] if data else '—'}（YTM {fmt_pct(data[0]['ytm']) if data else '—'}）、闻泰/宏图/三房（正股 *ST）等，高收益率反映的是市场对未来偿债能力的担忧，到期足额兑付存在不确定性。</li>
      <li><b>临近到期标的的年化 YTM 会被放大。</b>剩余天数极少的标的，微小价差折算成年化后 YTM 会被显著放大，绝对收益其实很小，参考价值有限。</li>
      <li><b>零成交导致价格陈旧。</b>当日零成交（涨跌幅为 0 且前收=收盘）的标的，其收盘价为前收价，YTM 基于该静态价格计算，未必反映可实际成交的收益率。</li>
      <li><b>流动性差异大。</b>小规模标的剩余规模可低至千万级，而高评级大规模债可达数十亿；小规模标的冲击成本高，实际成交价可能明显偏离。</li>
      <li>YTM、溢价率、债底均为集思录计算字段；未计入强赎/回售/下修条款与利息税，为"持有至到期且不违约"假设下的测算值，非官方承诺收益。</li>
    </ul></div>
  </div>

  <div class="panel">
    <details>
      <summary>数据口径、取数台账与边界说明（点击展开）</summary>
      <div class="ledger">
        <p><b>数据来源：</b>全部来自集思录（jisilu.cn）可转债列表接口 <code>/data/cbnew/cb_list_new/</code>，以用户提供的登录 Cookie 鉴权获取；抓取时间 {near.get('fetched_at','')}。本版已按用户要求<b>从 Tushare 切换为集思录</b>，不再使用任何 Tushare 接口。原始响应落盘 <code>jisilu_raw_{ASOF}.json</code> 可复核。</p>
        <p><b>取数量：</b>集思录当日全场 {near['sample_total']} 只（{DATE_DASH} 收盘后快照）；字段含现价、涨跌幅、到期收益率 ytm_rt、转股溢价率 premium_rt、纯债价值 bond_value、纯债溢价率、正股涨跌 sincrease_rt、到期日、剩余规模、评级、正股代码。</p>
        <p><b>筛选与排除：</b>按用户要求<b>仅保留现价 ≤100 元、且 YTM &gt;5% 的转债</b>：全市场 {near.get('price_over_100_excluded',0)} 只现价 &gt;100 元的债、{near.get('ytm_le_5_excluded',0)} 只 YTM ≤5% 及 {near.get('ytm_missing_excluded',0)} 只 YTM 缺失的债，已从全部板块（TOP 明细、高抛低吸策略、临期提醒）剔除；以同时满足两条件的存续标的为有效样本（{near['sample_total']} 只）。临期口径为剩余 ≤365 天且 &gt;0 天（{near['near_count']} 只），套利候选另需现价 &lt; 集思录纯债价值且 YTM&gt;0（{near['opp_count']} 只）。集思录当日列表已不含中装转2（127033.SZ）。</p>
        <p><b>人工排除名单：</b>{EXCL_HTML}。中装转2系用户反馈退市后人工登记排除；集思录当日列表已无该债，双重确认。名单保存在 <code>exclusions.json</code>，如需恢复可移除。</p>
        <p><b>计算口径：</b>YTM 直接采用集思录计算字段 <code>ytm_rt</code>（集思录口径，含其息税假设），本页<b>不自行做现金流折现</b>；转股溢价率、纯债价值、纯债溢价率同为集思录字段。折价安全垫 = (集思录纯债价值 − 现价) / 现价；复合分 = 折价安全垫 × 0.5 + YTM × 0.5。上述均为集思录<b>计算值</b>，非官方披露字段，口径由集思录定义。</p>
        <p><b>策略 1（高 YTM + 高抛低吸标注）：</b>按用户设定阈值 <code>{STRATEGY_BUY:.0f}</code> / <code>{STRATEGY_TP:.0f}</code> 对快照价机械分段：现价 &lt; {STRATEGY_BUY:.0f} 为进货区、{STRATEGY_BUY:.0f}–{STRATEGY_TP:.0f} 为持有区、&gt; {STRATEGY_TP:.0f} 为止盈区；「距止盈还需涨」=(止盈线−现价)/现价、「高于进货线」=(现价−进货线)/现价，均为快照价计算值。该规则<b>未经回测、非投资建议</b>，未含资金管理与交易成本，当前样本全部入选进货区系现价 ≤100 元筛选口径所致。</p>
        <p><b>策略 2（小规模 + 低溢价 + 中高评级 + 现价≤130）：</b><b>独立成池</b>，从集思录全市场 {s2['market_total']} 只筛选：剩余规模 <code>curr_iss_amt</code> ≤ {s2['conditions']['size_max_yi']:.0f} 亿、转股溢价率 <code>premium_rt</code> ≤ {s2['conditions']['premium_max_pct']:.0f}%、评级 <code>rating_cd</code> ≥ {s2['conditions']['rating_min']}（AAA&gt;AA+&gt;AA&gt;AA-&gt;A+&gt;A&gt;A-），并按用户新增口径叠加现价 <code>price</code> ≤ {s2['conditions']['price_max_yuan']:.0f} 元，命中 {s2['total_hits']} 只，按剩余规模升序取 TOP{len(s2['list'])}。不套用策略 1 的现价 ≤100 / YTM&gt;5 口径（叠加 ≤100 则 0 命中）。同样<b>未经回测、非投资建议</b>。</p>
        <p><b>策略 3（全市场 YTM 为正 · YTM 降序）：</b><b>独立成池</b>，从集思录全市场 {s3.get('market_total',0)} 只中取 <code>ytm_rt</code> &gt; 0（严格大于 0，缺失剔除）的全部 {s3_hits} 只，仅剔除人工登记退市名单，按 YTM 从高到低排序并<b>全量展示</b>；不套用策略 1（现价 ≤100 / YTM&gt;5）与策略 2（小规模低溢价评级）口径。YTM 榜首 {s3_top.get('name','—')}（{fmt_num(s3_top_ytm)}%）。同样<b>未经回测、非投资建议</b>；YTM 为正可能来自风险定价、临近年化放大或陈旧价格，不代表无风险收益。</p>
        <p><b>边界与缺失：</b>集思录为第三方数据源，非交易所/Tushare 官方接口，字段定义与精度以其为准；已退市债不在其列表中；价格与规模差异导致的可成交性未纳入测算；未计入强赎/回售/下修条款与利息税。</p>
      </div>
    </details>
  </div>

  <div class="disclaimer">
    <b>免责声明：</b>以上结果为按您设定条件过滤出的数据事实，不构成投资建议；股市有风险，历史表现不预示未来收益，决策需自担风险。
  </div>

  <footer>YTM 与折价安全垫均为集思录计算值，数据截至 {DATE_DASH} 收盘 · 云端每 5 分钟自动更新，页面每 30 秒自动刷新<br>
    <a href="可转债牛散跟踪.html" style="color:var(--accent);font-weight:700;text-decoration:none">→ 查看可转债牛散跟踪（疑似个人持有人）</a>
  </footer>
</div>
<script>
function toggleFlow(i){{
  var el=document.getElementById('flow-'+i);
  el.classList.toggle('flow-open');
}}
</script>
</body>
</html>"""

# ---- 注入进门验证游戏片段（五子棋 / 弃权答题 / 升级斗地主），与数据刷新解耦 ----
def _inject_gate(doc):
    def frag(name):
        p = BASE + "/" + name
        return open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    css, gate_html, js = frag("gate_css.fragment"), frag("gate_html.fragment"), frag("gate_js.fragment")
    if not (css and gate_html and js):
        print("WARN: gate fragments missing; page built without entry game")
        return doc
    doc = doc.replace("</style>", css + "\n</style>", 1)
    doc = doc.replace("<body>\n", "<body>\n" + gate_html + "\n", 1)
    doc = doc.replace("</script>", "\n" + js + "\n</script>", 1)
    return doc

html = _inject_gate(html)

# ---- 云端分钟级自动刷新：仅当门禁已通过时，每 30 秒拉取最新版本（不打断游戏） ----
AUTO_REFRESH_JS = """
<script>
(function(){{
  try{{
    if(sessionStorage.getItem('meow_board_gomoku_passed')!=='1') return;
  }}catch(e){{ return; }}
  var tick=30000;
  var timer=setInterval(function(){{
    if(document.hidden) return;
    var u=location.pathname+'?t='+Date.now();
    location.replace(u);
  }}, tick);
}})();
</script>
"""
doc_end = html.rfind("</body>")
if doc_end != -1:
    html = html[:doc_end] + AUTO_REFRESH_JS + html[doc_end:]

out = BASE + "/可转债到期收益率TOP10.html"
open(out, "w", encoding="utf-8").write(html)
print("written:", out, len(html), "chars | asof", DATE_DASH)
