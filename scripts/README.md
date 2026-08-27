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

## 翻譯優先順序

由高至低，`gen_zh_tw.py` 依序套用：

1. `dacit_core/locale/manual_zh_TW.po` — **人工翻譯層**
2. `frappe|erpnext/locale/zh_TW.po` — 上游官方真人翻譯（40 條）
3. `frappe|erpnext/locale/zh.po` 經 OpenCC s2twp + TW_RULES 轉換

### 人工翻譯層 manual_zh_TW.po

上游連 `zh`（簡體）都沒翻的字串，OpenCC 無從轉換，須人工補上。
本檔由人維護，重新產生時**不會被覆蓋**，請放心編輯。

新增翻譯後同樣要重新產生並編譯：

    /tmp/opencc-venv/bin/python scripts/gen_zh_tw.py
    bench --site <site> compile-po-to-mo --app dacit_core --force
    bench --site <site> clear-cache

## 掃描工具

找出畫面上仍未翻譯的字串，不必逐頁瀏覽：

    cd ~/frappe-bench/sites
    ../env/bin/python ../apps/dacit_core/scripts/scan_untranslated_workspace.py
    ../env/bin/python ../apps/dacit_core/scripts/scan_untranslated_meta.py
    ../env/bin/python ../apps/dacit_core/scripts/scan_untranslated_field.py

前者掃 Workspace 的 Number Card / Chart / Shortcut / Link / 區塊標題；
第二支掃 DocType / Report / Module Def / Role / Print Format，
第三支掃 DocField 與 Custom Field 的欄位標籤（使用者填表時看到的文字）。

單一模組的深度掃描（含下拉選項與欄位說明）：

    ../env/bin/python ../apps/dacit_core/scripts/scan_module_deep.py dev.localhost Stock

會涵蓋該模組所有 DocType（含子表）、Workspace 連結到的 DocType 與 Report、
欄位標籤、Select 下拉選項、欄位說明文字。

模組名稱與 Workspace 名稱不一定相同，且一個模組可能有多個 Workspace
（例如 `Accounts` 模組對應 `Financial Reports` 與 `Invoicing` 兩個工作區，
沒有名為 `Accounts` 的工作區）。腳本以 `module` 欄位查詢，不必自行對照。

**下拉選項不可全部翻譯**：單據編號格式（`MAT-STE-.YYYY.-`）是編號規則不是顯示
文字，翻譯會破壞單據編號；國際條碼標準（`EAN-13`、`GTIN-14`）亦須保持原樣。
輸出依模組分組，把結果貼進 `manual_zh_TW.po` 翻譯後重新產生即可。

注意：Workspace 區塊標題的 msgid 是**含 HTML 的完整字串**
（如 `<span class="h4"><b>Reports &amp; Masters</b></span>`），
剝掉 HTML 後查表會得到偽陽性。

## 已知限制

機器轉換，會計與製造業術語仍需人工校對。
個別詞彙修正建議用 Frappe 的 `Translation` DocType（優先級高於所有 .po），
不要直接手改本檔 —— 重新產生時會被覆蓋。
系統性的用字問題請加進腳本裡的 `TW_RULES`。

## TW_RULES 規則引擎

每條規則為 `(pattern, replacement, when)`：

- `pattern` — 正規表示式，支援 lookahead 保護（如 `工作流(?!程)` 避免產生「工作流程程」）
- `when` — `None` 表無條件；否則為 `callable(msgid) -> bool`，依**原文**判斷是否套用

`when` 用於處理一詞多義。例如「訪問」在 ERPNext 同時有 Access(存取) 與
Visit(到訪) 兩義，規則以 `_src_lacks("visit")` 限定，避免
`Enter Visit Details` 被誤改為「輸入存取明細」。

新增規則前請先掃描實際出現的語境，不要憑印象套用兩岸詞表。
