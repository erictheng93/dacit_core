#!/usr/bin/env bash
#
# 重新產生 zh-TW 翻譯並套用到站台。
#
# bench update 之後務必執行本腳本 —— 上游的 zh.po 可能新增或修改字串，
# 而 zh_TW.po 是產生物，不會自動跟著更新。
#
# 用法:
#   ./scripts/update-translations.sh [site]
#
# 環境變數:
#   BENCH_DIR    bench 根目錄（預設由腳本位置推算）
#   OPENCC_VENV  OpenCC 工具環境（預設 /tmp/opencc-venv，不存在時自動建立）
#   NO_SCAN=1    略過未翻譯字串掃描
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$SCRIPT_DIR")"
BENCH_DIR="${BENCH_DIR:-$(cd "$APP_DIR/../.." && pwd)}"
OPENCC_VENV="${OPENCC_VENV:-/tmp/opencc-venv}"
SITE="${1:-}"

info() { printf '\n\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m [!]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m [x]\033[0m %s\n' "$*" >&2; exit 1; }

[ -f "$BENCH_DIR/sites/common_site_config.json" ] \
  || die "找不到 bench：$BENCH_DIR（可用 BENCH_DIR 指定）"

# 未指定站台時採用 default_site
if [ -z "$SITE" ]; then
  SITE="$(python3 -c "
import json
d=json.load(open('$BENCH_DIR/sites/common_site_config.json'))
print(d.get('default_site',''))
" 2>/dev/null || true)"
  [ -n "$SITE" ] || die "未指定站台，且 common_site_config.json 無 default_site"
  info "使用預設站台：$SITE"
fi

# --- 1. 工具環境 ---
if [ ! -x "$OPENCC_VENV/bin/python" ]; then
  info "建立 OpenCC 工具環境：$OPENCC_VENV"
  command -v uv >/dev/null || die "找不到 uv，請先 pipx install uv"
  uv venv "$OPENCC_VENV" --python python3.14
  uv pip install --python "$OPENCC_VENV/bin/python" \
      opencc-python-reimplemented babel
fi

# --- 2. 產生 po ---
info "產生 zh_TW.po（--refresh 會重新下載上游 develop 語料）"
"$OPENCC_VENV/bin/python" "$SCRIPT_DIR/gen_zh_tw.py" --refresh

# --- 3. 編譯 mo ---
# 這一步不能省。Frappe 執行期讀的是 .mo，不是 .po；
# 只改 .po 而沒編譯，畫面不會有任何變化。
info "編譯 .po → .mo"
cd "$BENCH_DIR"
bench --site "$SITE" compile-po-to-mo --app dacit_core --force

# --- 4. 清快取 ---
info "清除站台快取"
bench --site "$SITE" clear-cache

# --- 5. 掃描未翻譯字串 ---
if [ "${NO_SCAN:-0}" != "1" ]; then
  info "掃描未翻譯字串"
  cd "$BENCH_DIR/sites"
  for s in scan_untranslated_workspace scan_untranslated_meta scan_untranslated_field; do
    if [ -f "$SCRIPT_DIR/$s.py" ]; then
      printf '\n--- %s ---\n' "$s"
      "$BENCH_DIR/env/bin/python" "$SCRIPT_DIR/$s.py" 2>&1 | tail -20
    fi
  done
  cd "$BENCH_DIR"
fi

# --- 6. 提示變更 ---
info "完成"
cd "$APP_DIR"
if [ -n "$(git status --porcelain 2>/dev/null)" ]; then
  warn "翻譯檔有變更，尚未提交："
  git status --short | sed 's/^/     /'
  printf '\n  提交方式：\n'
  printf '    cd %s\n' "$APP_DIR"
  printf '    git add -A && git commit -m "chore(i18n): 同步上游更新" && git push\n\n'
else
  echo "  翻譯檔無變更（上游沒有新增或修改字串）"
fi

warn "瀏覽器請按 Ctrl+Shift+R 強制重新整理，一般 F5 清不掉前端快取"
