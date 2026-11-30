"""
وحدة لوحة الإحصائيات والتقارير - Point Dashboard
دوال نقية تعمل على DataFrame (بدون اتصال بقاعدة البيانات)، يستدعيها التطبيق الرئيسي.
"""
import io
import html
import datetime as _dt

import pandas as pd

EMPTY_LABEL = "غير محدد"


def clean_df(df: pd.DataFrame) -> pd.DataFrame:
    """ينظف القيم: يحول الفاضي/NULL إلى «غير محدد» ويشيل المسافات الزايدة."""
    out = df.copy()
    for c in out.columns:
        if out[c].dtype == object or str(out[c].dtype).startswith("string"):
            out[c] = out[c].astype("string").str.strip()
            out[c] = out[c].replace("", pd.NA)
    return out


def is_blank(series: pd.Series) -> pd.Series:
    return series.isna() | (series.astype("string").str.strip() == "")


def count_by(df: pd.DataFrame, col: str, top_n: int | None = None) -> pd.DataFrame:
    """جدول: القيمة | العدد | النسبة %  (مرتب تنازليًا)."""
    s = df[col].astype("string").str.strip()
    s = s.where(s.notna() & (s != ""), EMPTY_LABEL)
    vc = s.value_counts()
    total = int(vc.sum()) or 1
    res = pd.DataFrame({col: vc.index.astype(str), "العدد": vc.values})
    res["النسبة %"] = (res["العدد"] / total * 100).round(1)
    if top_n and len(res) > top_n:
        rest = res.iloc[top_n:]
        res = res.iloc[:top_n].copy()
        res.loc[len(res)] = ["أخرى", int(rest["العدد"].sum()), round(rest["العدد"].sum() / total * 100, 1)]
    return res


def cross_tab(df: pd.DataFrame, row_col: str, col_col: str, max_rows=30, max_cols=12) -> pd.DataFrame:
    a = df[row_col].astype("string").str.strip().fillna(EMPTY_LABEL).replace("", EMPTY_LABEL)
    b = df[col_col].astype("string").str.strip().fillna(EMPTY_LABEL).replace("", EMPTY_LABEL)
    ct = pd.crosstab(a, b, margins=True, margins_name="الإجمالي")
    body = ct.drop(index="الإجمالي", columns="الإجمالي")
    top_rows = body.sum(axis=1).sort_values(ascending=False).head(max_rows).index
    top_cols = body.sum(axis=0).sort_values(ascending=False).head(max_cols).index
    out = body.loc[top_rows, top_cols].copy()
    out["الإجمالي"] = out.sum(axis=1)
    out.index.name = row_col
    return out.reset_index()


def kpis(df: pd.DataFrame) -> dict:
    d = {"total": len(df)}
    if "الاجراء_المتخذ" in df.columns:
        d["no_action"] = int(is_blank(df["الاجراء_المتخذ"]).sum())
        d["with_action"] = d["total"] - d["no_action"]
    if "الحلول_المقترحة" in df.columns:
        d["no_solution"] = int(is_blank(df["الحلول_المقترحة"]).sum())
    return d


# ---------------------------------------------------------
# Excel
# ---------------------------------------------------------
def build_excel(df: pd.DataFrame, group_cols: list, title: str) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        k = kpis(df)
        summary = pd.DataFrame(
            [("العنوان", title), ("تاريخ التقرير", _dt.datetime.now().strftime("%Y-%m-%d %H:%M")),
             ("إجمالي النقاط", k["total"]),
             ("نقاط بدون إجراء متخذ", k.get("no_action", "")),
             ("نقاط بدون حلول مقترحة", k.get("no_solution", ""))],
            columns=["البند", "القيمة"])
        summary.to_excel(xw, sheet_name="ملخص", index=False)
        for c in group_cols:
            if c in df.columns:
                count_by(df, c).to_excel(xw, sheet_name=str(c)[:31], index=False)
        df.to_excel(xw, sheet_name="البيانات", index=False)
        for ws in xw.book.worksheets:
            ws.sheet_view.rightToLeft = True
            for col_cells in ws.columns:
                width = max((len(str(c.value)) if c.value is not None else 0) for c in col_cells[:200])
                ws.column_dimensions[col_cells[0].column_letter].width = min(max(width + 2, 10), 50)
    return buf.getvalue()


# ---------------------------------------------------------
# HTML report (قابل للطباعة / حفظ PDF من المتصفح)
# ---------------------------------------------------------
_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
*{box-sizing:border-box} body{font-family:'Cairo','Segoe UI',Tahoma,sans-serif;background:#f4f7fb;color:#1b2a3b;margin:0;padding:24px}
.page{max-width:900px;margin:auto;background:#fff;border-radius:16px;padding:32px;box-shadow:0 4px 20px rgba(20,40,80,.08)}
.hero{background:linear-gradient(135deg,#084c91,#0b6bcb 60%,#2fa0e0);color:#fff;border-radius:14px;padding:22px 26px;margin-bottom:22px}
.hero h1{margin:0;font-size:1.7rem;font-weight:800}.hero p{margin:6px 0 0;opacity:.9}
.kpis{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:24px}
.kpi{flex:1;min-width:150px;background:#f4f7fb;border:1px solid #e3e8ef;border-radius:12px;padding:14px 16px}
.kpi b{display:block;font-size:1.8rem;color:#0b6bcb;font-weight:800}.kpi span{color:#5b6b80;font-weight:600;font-size:.9rem}
h2{border-right:5px solid #0b6bcb;padding-right:10px;font-size:1.2rem;margin:28px 0 10px}
table{width:100%;border-collapse:collapse;font-size:.95rem}
th{background:#0b6bcb;color:#fff;padding:8px 10px;text-align:right}
td{padding:7px 10px;border-bottom:1px solid #e3e8ef}tr:nth-child(even) td{background:#f9fbfd}
.bar{background:#e3e8ef;border-radius:6px;height:12px;min-width:120px}.bar i{display:block;height:12px;border-radius:6px;background:#0b6bcb}
.num{text-align:center;white-space:nowrap}
.foot{margin-top:28px;color:#8a97a8;font-size:.8rem;text-align:center}
@media print{body{background:#fff;padding:0}.page{box-shadow:none;max-width:none;padding:12px}h2{break-after:avoid}table{break-inside:auto}tr{break-inside:avoid}}
"""


def _table_html(res: pd.DataFrame) -> str:
    name = res.columns[0]
    mx = max(int(res["العدد"].max()), 1)
    rows = "".join(
        f"<tr><td>{html.escape(str(r[name]))}</td><td class='num'>{int(r['العدد']):,}</td>"
        f"<td class='num'>{r['النسبة %']}%</td>"
        f"<td><div class='bar'><i style='width:{int(r['العدد']) / mx * 100:.0f}%'></i></div></td></tr>"
        for _, r in res.iterrows())
    return (f"<table><tr><th>{html.escape(str(name))}</th><th>العدد</th><th>النسبة</th><th></th></tr>{rows}</table>")


def build_html_report(df: pd.DataFrame, group_cols: list, title: str, filters_note: str = "") -> bytes:
    k = kpis(df)
    cards = [("إجمالي النقاط", k["total"])]
    if "no_action" in k:
        cards += [("بإجراء متخذ", k["with_action"]), ("بدون إجراء", k["no_action"])]
    if "no_solution" in k:
        cards.append(("بدون حلول مقترحة", k["no_solution"]))
    kp = "".join(f"<div class='kpi'><b>{v:,}</b><span>{html.escape(l)}</span></div>" for l, v in cards)
    sections = "".join(
        f"<h2>توزيع النقاط حسب: {html.escape(c)}</h2>{_table_html(count_by(df, c, top_n=25))}"
        for c in group_cols if c in df.columns)
    note = f"<p>{html.escape(filters_note)}</p>" if filters_note else ""
    now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    doc = (f"<!doctype html><html lang='ar' dir='rtl'><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
           f"<style>{_CSS}</style></head><body><div class='page'>"
           f"<div class='hero'><h1>{html.escape(title)}</h1><p>تاريخ التقرير: {now}</p>{note}</div>"
           f"<div class='kpis'>{kp}</div>{sections}"
           f"<div class='foot'>للحفظ كـ PDF: اطبع الصفحة (Ctrl+P) واختر «حفظ كـ PDF» — Point Manager</div>"
           f"</div></body></html>")
    return doc.encode("utf-8")
