# gen_zh_tw.py — 繁體中文翻譯覆寫層產生器

Frappe/ERPNext 官方的 `zh_TW.po` 幾乎是空的（frappe 0.7%、erpnext 0.0%），
但 `zh`（簡體）覆蓋率有 94.8% / 83.3%。

本腳本以 OpenCC `s2twp` 將 `zh` 轉為台灣繁體（含術語轉換），
輸出到 `dacit_core/locale/zh_TW.po`。

## 為何放在 dacit_core

`frappe.translate.get_translations_from_apps()` 依 `installed_apps` 順序
逐一 `update()` 合併，且以「來源字串」為 key。dacit_core 排在最後，
因此這裡的翻譯會覆寫 frappe 與 erpnext —— 且完全不需修改上游程式碼，
`bench update` 不會產生衝突。

優先順序：官方真人 zh_TW 翻譯 > OpenCC 由 zh 轉換。

## 使用方式

    uv venv /tmp/opencc-venv --python python3.14
    uv pip install --python /tmp/opencc-venv/bin/python opencc-python-reimplemented babel
    /tmp/opencc-venv/bin/python scripts/gen_zh_tw.py
    bench --site <site> compile-po-to-mo --app dacit_core --force
    bench --site <site> clear-cache

## 已知限制

機器轉換，會計與製造業術語仍需人工校對。
個別詞彙修正建議用 Frappe 的 `Translation` DocType（優先級高於所有 .po），
不要直接手改本檔 —— 重新產生時會被覆蓋。
系統性的用字問題請加進腳本裡的 `TW_FIXES`。
