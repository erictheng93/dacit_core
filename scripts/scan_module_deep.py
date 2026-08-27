import frappe, re, json, collections
from frappe.translate import get_all_translations
import sys
SITE = sys.argv[1] if len(sys.argv) > 1 else "dev.localhost"
MODULE = sys.argv[2] if len(sys.argv) > 2 else "Stock"
frappe.init(site=SITE); frappe.connect()
T=get_all_translations("zh-TW")
def un(s):
    s=(s or "").strip()
    if not s: return False
    if re.fullmatch(r'[\W\d_]+', s): return False
    v=T.get(s); return v is None or v==s

# 目標 DocType 集合：Stock 模組 + Stock Workspace 連結到的
targets=set(d.name for d in frappe.get_all("DocType", filters={"module":MODULE}, limit_page_length=0))
# 一個模組可能對應多個 Workspace，且名稱不一定等於模組名
# （例如 Accounts 模組的 Workspace 是 Financial Reports 與 Invoicing）。
# 因此依 module 欄位查詢，而非以模組名當 Workspace 名。
ws_names=[w.name for w in frappe.get_all("Workspace", filters={"module":MODULE},
                                         fields=["name"], limit_page_length=0)]
if not ws_names:
    print(f"  (模組 {MODULE} 沒有對應的 Workspace，僅掃描其 DocType)")
print(f"  Workspace: {', '.join(ws_names) if ws_names else '無'}")
reports=set()
for wn in ws_names:
    w=frappe.get_doc("Workspace", wn)
    for l in w.links:
        if l.link_type=="DocType" and l.link_to: targets.add(l.link_to)
        elif l.link_type=="Report" and l.link_to: reports.add(l.link_to)
# 含子表
for dt in list(targets):
    for f in frappe.get_all("DocField", filters={"parent":dt,"fieldtype":["in",["Table","Table MultiSelect"]]},
                            fields=["options"], limit_page_length=0):
        if f.options: targets.add(f.options)

out=collections.defaultdict(list)

# 1. DocType 名稱
for dt in sorted(targets):
    if un(dt): out["DocType 名稱"].append(dt)
# 2. Report 名稱
for r in sorted(reports):
    if un(r): out["Report 名稱"].append(r)

rows=frappe.db.sql("""
  SELECT parent, fieldname, label, description, fieldtype, options
  FROM tabDocField WHERE parent IN %(t)s
""", {"t": tuple(targets)}, as_dict=True)
rows += frappe.db.sql("""
  SELECT dt AS parent, fieldname, label, description, fieldtype, options
  FROM `tabCustom Field` WHERE dt IN %(t)s
""", {"t": tuple(targets)}, as_dict=True)

seen=set()
for r in rows:
    if un(r.label) and r.label not in seen:
        seen.add(r.label); out["欄位標籤"].append(f"{r.parent} :: {r.label}")
    if r.description:
        d=re.sub(r'<[^>]+>','',r.description).strip()
        if un(d) and d not in seen:
            seen.add(d); out["欄位說明"].append(d)
    if r.fieldtype=="Select" and r.options:
        # naming_series 是單據編號規則，不是顯示文字 —— 翻譯會破壞單據編號。
        # 依欄位名稱判斷，比用字串樣式比對可靠（例如 "DT-" 不含 # 或 .YYYY.）。
        # 編號規則欄位不只叫 naming_series（例如 Import Supplier Invoice.invoice_series），
        # 因此同時比對欄位名結尾與選項樣式，兩者任一符合即視為編號格式。
        is_series_field = (r.fieldname or "").endswith("series")
        bucket = "下拉選項"
        for opt in r.options.split("\n"):
            opt=opt.strip()
            looks_like_series = bool(re.search(r'[-.]#|\.YYYY\.|\.MM\.|\.YY\.', opt))
            b = "下拉選項(編號格式,不可翻)" if (is_series_field or looks_like_series) else bucket
            if un(opt) and opt not in seen:
                seen.add(opt); out[b].append(f"{r.parent}.{r.fieldname} :: {opt}")

print(f"  目標 DocType {len(targets)} 個、Report {len(reports)} 個\n")
for k in ("DocType 名稱","Report 名稱","欄位標籤","下拉選項","下拉選項(編號格式,不可翻)","欄位說明"):
    print(f"  {k:<26}{len(out[k]):>5} 條")
json.dump(out, open(f"/tmp/{MODULE.lower().replace(chr(32),chr(95))}_untranslated.json","w"),
          ensure_ascii=False, indent=1)
