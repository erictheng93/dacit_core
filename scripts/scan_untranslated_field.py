import frappe, re, collections, json
from frappe.translate import get_all_translations
frappe.init(site="dev.localhost"); frappe.connect()
T=get_all_translations("zh-TW")
def un(s):
    if not s or not s.strip(): return False
    if re.fullmatch(r'[\W\d_]+', s): return False
    v=T.get(s); return v is None or v==s

dt_mod = {d.name: (d.module or "?") for d in
          frappe.get_all("DocType", fields=["name","module"], limit_page_length=0)}

rows = frappe.db.sql("""
    SELECT parent, label, fieldtype, fieldname
    FROM tabDocField
    WHERE label IS NOT NULL AND label != ''
""", as_dict=True)
custom = frappe.db.sql("""
    SELECT dt AS parent, label, fieldtype, fieldname
    FROM `tabCustom Field`
    WHERE label IS NOT NULL AND label != ''
""", as_dict=True)
rows += custom

by_mod = collections.defaultdict(set)
by_dt  = collections.defaultdict(set)
seen_lbl = set()
for r in rows:
    lbl = (r.label or "").strip()
    if not un(lbl): continue
    mod = dt_mod.get(r.parent, "?")
    by_mod[mod].add(lbl)
    by_dt[(mod, r.parent)].add(lbl)
    seen_lbl.add(lbl)

print(f"  DocField+CustomField 有標籤者: {len(rows)}")
print(f"  未翻譯的『相異標籤』數: {len(seen_lbl)}\n")
print(f"  {'模組':<24}{'相異標籤':>8}")
print("  "+"-"*34)
for m in sorted(by_mod, key=lambda k:-len(by_mod[k])):
    print(f"  {m:<24}{len(by_mod[m]):>8}")

json.dump({"by_mod":{k:sorted(v) for k,v in by_mod.items()},
           "by_dt":{f"{m}|{d}":sorted(v) for (m,d),v in by_dt.items()}},
          open("/tmp/claude-1000/-home-tesla/d06b4cfc-a450-4a41-bcc8-206dcbcd2705/scratchpad/fields.json","w"),
          ensure_ascii=False, indent=1)
