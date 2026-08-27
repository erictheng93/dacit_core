# Dacit Core

Dacit 的 ERPNext v16 客製 app。

目前主要內容是**繁體中文（zh-TW）翻譯覆寫層** —— ERPNext 官方的 zh_TW
翻譯覆蓋率僅 frappe 0.7%、erpnext 0.0%，本 app 補上超過 15,000 條。

## 安裝

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app https://github.com/erictheng93/dacit_core.git --branch version-16
bench --site <site> install-app dacit_core
```

安裝後啟用繁體中文：

```bash
bench --site <site> execute frappe.client.set_value \
  --args '["System Settings","System Settings","language","zh-TW"]'
bench --site <site> clear-cache
```

> `System Settings.language` 才是決定介面語言的關鍵。
> `common_site_config.json` 的 `lang` 在 Guest 請求下不會生效，
> 登入頁會退回英文。

## 環境需求

| 項目 | 版本 |
|---|---|
| Frappe | v16 |
| ERPNext | v16 |
| Python | 3.14 |
| Node | >= 24 |
| MariaDB | >= 10.6（collation 須為 `utf8mb4_unicode_ci`） |

MariaDB 11.4+ 的預設 collation 是 `utf8mb4_uca1400_ai_ci`，與 Frappe DDL 使用的
`utf8mb4_unicode_ci` 不同，JOIN 時會觸發 `Illegal mix of collations`。
請於 `/etc/mysql/mariadb.conf.d/` 設定 `collation-server = utf8mb4_unicode_ci`。

## 繁體中文翻譯層

### 為什麼放在這個 app

`frappe.translate.get_translations_from_apps()` 會依 `installed_apps` 的順序
逐一 `update()` 合併翻譯，且**以來源字串為 key**。`dacit_core` 排在
`['frappe', 'erpnext', 'dacit_core']` 的最後，因此這裡的翻譯會覆寫
frappe 與 erpnext —— **完全不需修改上游程式碼**，`bench update` 不會產生衝突。

### 三層優先順序

由高至低：

1. `dacit_core/locale/manual_zh_TW.po` — **人工翻譯層**（927 條）
2. 上游官方真人翻譯 `frappe|erpnext/locale/zh_TW.po`（40 條）
3. `zh.po`（簡體）經 OpenCC `s2twp` 轉換 + 台灣用語校正規則

第 3 層由 `scripts/gen_zh_tw.py` 產生。上游 `zh` 覆蓋率為 frappe 94.8%、
erpnext 83.3%，轉換後即可得到大部分繁體翻譯；`zh` 也沒翻的部分由第 1 層補上。

詳細維護方式見 [`scripts/README.md`](scripts/README.md)。

### 重新產生翻譯

```bash
uv venv /tmp/opencc-venv --python python3.14
uv pip install --python /tmp/opencc-venv/bin/python opencc-python-reimplemented babel
/tmp/opencc-venv/bin/python scripts/gen_zh_tw.py
bench --site <site> compile-po-to-mo --app dacit_core --force
bench --site <site> clear-cache
```

**不要手動編輯 `locale/zh_TW.po`** —— 它是產生物，重跑會被覆蓋。
要改個別詞彙請編輯 `locale/manual_zh_TW.po`（人工層，永不被覆蓋），
系統性的用字問題則加進 `scripts/gen_zh_tw.py` 的 `TW_RULES`。

### 找出未翻譯字串

四支掃描工具（在 `sites` 目錄下執行）：

```bash
cd ~/frappe-bench/sites
../env/bin/python ../apps/dacit_core/scripts/scan_untranslated_workspace.py
../env/bin/python ../apps/dacit_core/scripts/scan_untranslated_meta.py
../env/bin/python ../apps/dacit_core/scripts/scan_untranslated_field.py
../env/bin/python ../apps/dacit_core/scripts/scan_module_deep.py dev.localhost Stock
```

### 涵蓋範圍

全部 21 個模組的 DocType 名稱、Report 名稱、欄位標籤、下拉選項、欄位說明
均已完成，剩餘項目皆為刻意保留（技術縮寫、國際標準、單據編號格式等）。

**尚未涵蓋**：`frappe.throw()` / `msgprint()` 的執行期訊息。
這類字串散在 Python 原始碼中，掃描工具抓不到，且上游 `zh` 本身約有
1,900 條未翻譯。建議遇到才補進 `manual_zh_TW.po`。

## 開發

```bash
bench --site <site> set-config developer_mode 1
```

本 app 使用 `pre-commit` 進行格式化與 lint：

```bash
cd apps/dacit_core
pre-commit install
```

工具鏈：ruff、eslint、prettier、pyupgrade。

## 授權

**GPLv3**（見 [`license.txt`](license.txt)）。

本 app 的翻譯檔 `dacit_core/locale/zh_TW.po` 衍生自 ERPNext 與 Frappe
的 `zh.po` 與 `zh_TW.po`。ERPNext 採 **GPLv3**、Frappe Framework 採
**MIT**，衍生作品中受 GPLv3 約束的部分使整體採用 GPLv3。

`scripts/` 下的工具程式為原創，惟為簡化授權一併適用 GPLv3。
