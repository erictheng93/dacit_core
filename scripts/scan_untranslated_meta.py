import frappe, re, collections, json
from frappe.translate import get_all_translations
frappe.init(site="dev.localhost"); frappe.connect()
T=get_all_translations("zh-TW")
def un(s):
    if not s or not s.strip(): return False
    if re.fullmatch(r'[\W\d_]+', s): return False
    v=T.get(s); return v is None or v==s

res=collections.defaultdict(lambda: collections.defaultdict(list))
# DocType
for r in frappe.get_all("DocType", fields=["name","module","istable","issingle"], limit_page_length=0):
    if r.istable: continue          # 子表不直接顯示
    if un(r.name): res["DocType"][r.module or "?"].append(r.name)
# Report
for r in frappe.get_all("Report", fields=["name","module"], limit_page_length=0):
    if un(r.name): res["Report"][r.module or "?"].append(r.name)
# Module Def
for r in frappe.get_all("Module Def", fields=["name","module_name"], limit_page_length=0):
    if un(r.module_name): res["Module"][r.name].append(r.module_name)
# Role
for r in frappe.get_all("Role", fields=["name"], limit_page_length=0):
    if un(r.name): res["Role"]["-"].append(r.name)
# Print Format
for r in frappe.get_all("Print Format", fields=["name","module"], limit_page_length=0):
    if un(r.name): res["PrintFormat"][r.module or "?"].append(r.name)

for kind in res:
    tot=sum(len(v) for v in res[kind].values())
    print(f"\n  ### {kind}: 未翻譯 {tot} 條")
    for mod in sorted(res[kind], key=lambda k:-len(res[kind][k]))[:8]:
        items=res[kind][mod]
        print(f"    {mod:<22}{len(items):>4}  例: {', '.join(items[:3])}")
json.dump({k:{m:v for m,v in d.items()} for k,d in res.items()},
          open("/tmp/claude-1000/-home-tesla/d06b4cfc-a450-4a41-bcc8-206dcbcd2705/scratchpad/scan3.json","w"),
          ensure_ascii=False, indent=1)
