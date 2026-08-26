"""從 zh(簡體) 以 OpenCC s2twp 產生 zh_TW 覆寫層，寫入 dacit_core。

優先順序：既有的真人 zh_TW 翻譯 > OpenCC 由 zh 轉換。
輸出為單一 po，交由 dacit_core 最後載入以覆寫 frappe/erpnext。
"""
import sys
from pathlib import Path
from babel.messages.pofile import read_po, write_po
from babel.messages.catalog import Catalog
import opencc

BENCH = Path("/home/tesla/frappe-bench")
SRC_APPS = ["frappe", "erpnext"]
OUT = BENCH / "apps/dacit_core/dacit_core/locale/zh_TW.po"

cc = opencc.OpenCC("s2twp")

# OpenCC s2twp 之後的台灣用語校正。
# 僅收錄高信心、非語境相依的替換；語境相依者留待人工以 Translation DocType 處理。
TW_FIXES = [
    ("賬", "帳"),          # s2twp 產出港澳用字，台灣會計慣用「帳」
    ("質量", "品質"),      # 台灣「質量」= mass；品管語境須為「品質」
    ("計劃", "計畫"),      # 台灣標準用字
    ("登入名", "登入帳號"),
    ("傢俱", "家具"),
    # --- 台灣產業慣用語（語境相依，經人工確認後才加入）---
    # 順序重要：較長字串須排在較短者之前，避免被部分替換。
    ("移動型別", "庫存異動類型"),   # Stock Entry Type，不含「物料移動」故須單獨處理
    ("銷售出庫", "送貨單"),         # Delivery Note
    ("物料移動", "庫存異動"),       # Stock Entry
    ("型別", "類型"),               # 台灣商用單據語境用「類型」，「型別」多指程式語言的 type
]

def tw_polish(text: str) -> str:
    for a, b in TW_FIXES:
        text = text.replace(a, b)
    return text



def load(app, lang):
    p = BENCH / f"apps/{app}/{app}/locale/{lang}.po"
    if not p.exists():
        return None
    with open(p, "rb") as f:
        return read_po(f)

out = Catalog(
    locale="zh_TW",
    domain="messages",
    project="dacit_core",
    copyright_holder="Dacit",
    charset="utf-8",
)

stats = {"kept": 0, "converted": 0, "skipped": 0, "identical": 0}
seen = set()

for app in SRC_APPS:
    zh = load(app, "zh")
    tw = load(app, "zh_TW")
    if zh is None:
        print(f"  !! {app}: 無 zh.po", file=sys.stderr)
        continue
    tw_map = {}
    if tw:
        for m in tw:
            if m.id and m.string:
                tw_map[(m.id, m.context)] = m.string

    for msg in zh:
        if not msg.id:            # header
            continue
        key = (msg.id, msg.context)
        if key in seen:
            continue
        src = msg.string
        if not src:
            stats["skipped"] += 1
            continue

        human = tw_map.get(key)
        if human:
            final, kind = human, "kept"
        else:
            final = tw_polish(cc.convert(src))
            kind = "identical" if final == src else "converted"

        seen.add(key)
        stats[kind] += 1
        # 全形/半形與字形皆相同者仍寫入：確保覆寫層完整、不回落到簡體
        out.add(msg.id, final, context=msg.context,
                locations=msg.locations, flags=msg.flags)

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "wb") as f:
    write_po(f, out, width=None, sort_output=True)

print(f"  真人 zh_TW 保留 : {stats['kept']}")
print(f"  OpenCC 已轉換   : {stats['converted']}")
print(f"  轉換後無差異    : {stats['identical']}  (原文即為繁體或純符號/數字)")
print(f"  zh 未翻譯而略過 : {stats['skipped']}")
print(f"  輸出總條目      : {len(out) - 1}")
print(f"  輸出檔          : {OUT}")
