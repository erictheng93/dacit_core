"""從 zh(簡體) 以 OpenCC s2twp 產生 zh_TW 繁體中文覆寫層，寫入 dacit_core。

優先順序：既有的官方真人 zh_TW 翻譯 > OpenCC 由 zh 轉換 + 台灣用語校正。
輸出單一 po，由 dacit_core 最後載入以覆寫 frappe / erpnext。
"""

import re
import sys
import urllib.request
from pathlib import Path

import opencc
from babel.messages.catalog import Catalog
from babel.messages.pofile import read_po, write_po

BENCH = Path("/home/tesla/frappe-bench")
SRC_APPS = ["frappe", "erpnext"]
OUT = BENCH / "apps/dacit_core/dacit_core/locale/zh_TW.po"
MANUAL = BENCH / "apps/dacit_core/dacit_core/locale/manual_zh_TW.po"

# 第四層來源：Crowdin 上游 develop 分支的 zh_TW。
#
# 該檔掛著 zh_TW 之名，實測 70.3% 內容是簡體字（zh-CN 被填入 zh-TW 欄位），
# 因此不能直接採用；但它是一份 10,395 條的額外語料，經 OpenCC + TW_RULES
# 轉換後可補上 version-16 的 zh.po 未涵蓋的字串。
#
# 僅作為 zh.po 沒有翻譯時的遞補，優先序低於 zh.po。
CROWDIN_SOURCES = {
    "erpnext": "https://raw.githubusercontent.com/frappe/erpnext/develop/erpnext/locale/zh_TW.po",
    "frappe": "https://raw.githubusercontent.com/frappe/frappe/develop/frappe/locale/zh_TW.po",
}
CACHE = Path(__file__).resolve().parent / ".cache"

cc = opencc.OpenCC("s2twp")


# ---------------------------------------------------------------------------
# 台灣用語校正規則
#
# 每條規則為 (pattern, replacement, when)：
#   pattern     — 正規表示式
#   replacement — 取代字串
#   when        — None 表無條件；否則為 callable(msgid) -> bool，
#                 僅在原文符合條件時才套用（處理一詞多義）
#
# 順序重要：較長字串須排在較短者之前，避免被部分替換。
# 僅收錄經實際掃描確認的高信心規則；語境相依且無法用原文判別者，
# 留待人工以 Translation DocType 處理。
# ---------------------------------------------------------------------------

def _src_has(*words):
    lowered = [w.lower() for w in words]
    return lambda msgid: any(w in msgid.lower() for w in lowered)


def _src_lacks(*words):
    lowered = [w.lower() for w in words]
    return lambda msgid: not any(w in msgid.lower() for w in lowered)


TW_RULES = [
    # --- 字形：s2twp 產出港澳用字 ---
    (r"賬", "帳", None),                    # 台灣會計慣用「帳」

    # --- 一般用語 ---
    (r"質量", "品質", None),                # 台灣「質量」= mass
    (r"計劃", "計畫", None),
    (r"登入名", "登入帳號", None),
    (r"傢俱", "家具", None),
    (r"型別", "類型", None),                # 「型別」多指程式語言的 type
    (r"許可權", "權限", None),               # s2twp 誤用微軟術語，台灣 ERP 用「權限」

    # --- ERPNext 單據名稱（較長者優先）---
    (r"移動型別", "庫存異動類型", None),      # Stock Entry Type，不含「物料移動」
    (r"銷售出庫", "送貨單", None),           # Delivery Note
    (r"物料移動", "庫存異動", None),          # Stock Entry

    # --- 電子郵件（長字串優先）---
    (r"電子郵箱", "電子信箱", None),
    (r"郵件地址", "電子郵件地址", None),
    (r"郵箱", "信箱", None),

    # --- 介面與流程 ---
    (r"模板", "範本", None),
    (r"禁用", "停用", None),
    (r"工作流(?!程)", "工作流程", None),      # 保護既有的「工作流程」
    (r"質檢", "品檢", None),
    (r"審批", "簽核", None),
    (r"儀表盤", "儀表板", None),
    (r"回車", "Enter ", None),
    (r"字段", "欄位", None),
    (r"幫助", "說明", None),
    (r"手機號(?!碼)", "手機號碼", None),
    (r"標籤頁", "頁籤", None),
    (r"選項卡", "頁籤", None),
    (r"下拉框", "下拉選單", None),
    (r"校驗", "驗證", None),
    (r"憑據", "憑證", None),
    (r"服務端", "伺服器端", None),
    (r"定時任務", "排程任務", None),
    (r"響應", "回應", None),
    (r"獲取", "取得", None),
    (r"序列號", "序號", None),

    # --- 製造 / 技術 ---
    (r"原材料", "原物料", None),
    (r"秘鑰", "金鑰", None),
    (r"例項", "實例", None),

    # --- 一詞多義：需依原文判別 ---
    # 「訪問」在 ERPNext 同時有 Access(存取) 與 Visit(到訪) 兩義。
    # 僅在原文不含 visit 時才轉為「存取」，避免 Maintenance Visit 等被誤改。
    (r"訪問", "存取", _src_lacks("visit")),
    # 「後臺 / 前臺」僅在原文明確為 background 時轉為背景 / 前景。
    (r"後臺", "背景", _src_has("background")),
    (r"前臺", "前景", _src_has("background")),
    # 「撤銷」在台灣可指 revoke，僅在原文為 undo 時改為「復原」。
    (r"撤銷", "復原", _src_has("undo")),
]

_COMPILED = [(re.compile(p), r, w) for p, r, w in TW_RULES]


def tw_polish(text: str, msgid: str) -> str:
    for pattern, repl, when in _COMPILED:
        if when is None or when(msgid):
            text = pattern.sub(repl, text)
    return text


# ---------------------------------------------------------------------------


def load(app, lang):
    p = BENCH / f"apps/{app}/{app}/locale/{lang}.po"
    if not p.exists():
        return None
    with open(p, "rb") as f:
        return read_po(f)


def load_crowdin(app, refresh=False):
    """取得上游 develop 分支的 zh_TW，含本地快取。

    網路不通或下載失敗時回傳空 dict —— 這一層是加分項，
    不應讓整個產生流程失敗。
    """
    url = CROWDIN_SOURCES.get(app)
    if not url:
        return {}
    CACHE.mkdir(parents=True, exist_ok=True)
    cached = CACHE / f"{app}_develop_zh_TW.po"
    if refresh or not cached.exists():
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                cached.write_bytes(r.read())
        except Exception as e:
            if not cached.exists():
                print(f"  !! {app}: 無法取得上游 develop zh_TW（{e}），略過此來源",
                      file=sys.stderr)
                return {}
            print(f"  !! {app}: 更新失敗，改用既有快取（{e}）", file=sys.stderr)
    try:
        with open(cached, "rb") as f:
            return {(m.id, m.context): m.string
                    for m in read_po(f) if m.id and m.string}
    except Exception as e:
        print(f"  !! {app}: 快取解析失敗（{e}），略過此來源", file=sys.stderr)
        return {}


def main():
    out = Catalog(
        locale="zh_TW",
        domain="messages",
        project="dacit_core",
        copyright_holder="Dacit",
        charset="utf-8",
    )

    # 人工翻譯層：上游 zh 也沒翻的字串，OpenCC 無從轉換，由人工補上。
    manual = {}
    if MANUAL.exists():
        with open(MANUAL, "rb") as f:
            for m in read_po(f):
                if m.id and m.string:
                    manual[(m.id, m.context)] = m.string

    stats = {"manual": 0, "kept": 0, "converted": 0, "identical": 0,
             "crowdin": 0, "skipped": 0}
    refresh = "--refresh" in sys.argv
    polished = 0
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

        crowdin = load_crowdin(app, refresh=refresh)

        for msg in zh:
            if not msg.id:  # header
                continue
            key = (msg.id, msg.context)
            if key in seen:
                continue
            # 人工層優先：即使 zh 未翻譯也要納入
            if key in manual:
                seen.add(key)
                stats["manual"] += 1
                out.add(msg.id, manual[key], context=msg.context,
                        locations=msg.locations, flags=msg.flags)
                continue

            src = msg.string
            kind_override = None
            if not src:
                # zh 沒翻譯時，改用上游 develop 的 zh_TW 作為語料
                src = crowdin.get(key)
                if not src:
                    stats["skipped"] += 1
                    continue
                kind_override = "crowdin"

            human = tw_map.get(key)
            if human:
                final, kind = human, "kept"
            else:
                converted = cc.convert(src)
                final = tw_polish(converted, msg.id)
                if final != converted:
                    polished += 1
                kind = kind_override or ("identical" if final == src else "converted")

            seen.add(key)
            stats[kind] += 1
            out.add(msg.id, final, context=msg.context,
                    locations=msg.locations, flags=msg.flags)

    # 人工層中不存在於任何 zh.po 的 msgid（例如僅出現在 Workspace 的字串），
    # 上面的迴圈走不到，必須在此補上，否則會被靜默丟棄。
    for (msgid, ctx), text in manual.items():
        if (msgid, ctx) in seen:
            continue
        seen.add((msgid, ctx))
        stats["manual"] += 1
        out.add(msgid, text, context=ctx)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "wb") as f:
        write_po(f, out, width=None, sort_output=True)

    print(f"  人工翻譯層採用      : {stats['manual']}")
    print(f"  官方真人 zh_TW 保留 : {stats['kept']}")
    print(f"  OpenCC 已轉換       : {stats['converted']}")
    print(f"  取自上游 develop    : {stats['crowdin']}")
    print(f"  轉換後無差異        : {stats['identical']}")
    print(f"  zh 未翻譯而略過     : {stats['skipped']}")
    print(f"  再經台灣用語校正    : {polished} 條")
    print(f"  輸出總條目          : {len(out) - 1}")
    print(f"  輸出檔              : {OUT}")


if __name__ == "__main__":
    main()
