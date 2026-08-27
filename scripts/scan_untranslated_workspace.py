import frappe, json, re, collections
from frappe.translate import get_all_translations
frappe.init(site="dev.localhost"); frappe.connect()
T = get_all_translations("zh-TW")

def untranslated(s):
    if not s or not s.strip(): return False
    if re.fullmatch(r'[\W\d_]+', s): return False
    v = T.get(s)
    return (v is None) or (v == s)

buckets = collections.defaultdict(set)
ws = frappe.get_all("Workspace", fields=["name","label","module","content"])
pmod = {w.name: (w.module or "(無模組)") for w in ws}

for w in ws:
    mod = pmod[w.name]
    if untranslated(w.label): buckets[mod].add(w.label)
    if w.content:
        try:
            for blk in json.loads(w.content):
                if blk.get("type") in ("header","paragraph"):
                    raw = (blk.get("data") or {}).get("text") or ""
                    # header 的 msgid 是「含 HTML 的原始字串」
                    if untranslated(raw):
                        buckets[mod].add(raw)
        except Exception as e:
            print(f"  ! {w.name} content 解析失敗: {e}")

for dt, fld in [("Workspace Shortcut","label"), ("Workspace Link","label"),
                ("Workspace Number Card","label"), ("Workspace Chart","label")]:
    try:
        rows = frappe.get_all(dt, fields=["parent", fld], limit_page_length=0)
    except Exception: continue
    for r in rows:
        if untranslated(r.get(fld)):
            buckets[pmod.get(r.parent, "(未知)")].add(r.get(fld))

for dt, fld in (("Number Card","label"), ("Dashboard Chart","chart_name")):
    for r in frappe.get_all(dt, fields=["name", fld, "module"], limit_page_length=0):
        if untranslated(r.get(fld)):
            buckets[r.get("module") or "(無模組)"].add(r.get(fld))

total=sum(len(v) for v in buckets.values())
print(f"\n  修正後未翻譯總數: {total}\n")
for m in sorted(buckets, key=lambda k:-len(buckets[k])):
    print(f"  {m:<24}{len(buckets[m]):>4}")
json.dump({k:sorted(v) for k,v in buckets.items()},
          open("/tmp/claude-1000/-home-tesla/d06b4cfc-a450-4a41-bcc8-206dcbcd2705/scratchpad/ws2.json","w"),
          ensure_ascii=False, indent=1)
