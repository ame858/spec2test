#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${1:-$ROOT/_scratch/spec}"
mkdir -p "$OUT_DIR"

download() {
  local url="$1" target="$2" expected="$3"
  if [ ! -f "$target" ]; then
    echo "[download] $(basename "$target")"
    curl -fL --retry 3 -A "Mozilla/5.0" -o "$target" "$url"
  fi
  local actual
  if command -v sha256sum >/dev/null 2>&1; then
    actual="$(sha256sum "$target" | awk '{print toupper($1)}')"
  else
    actual="$(shasum -a 256 "$target" | awk '{print toupper($1)}')"
  fi
  if [ "$actual" != "$expected" ]; then
    echo "[fatal] SHA256 mismatch: $target" >&2
    exit 1
  fi
  echo "[ok] $(basename "$target") SHA256=$actual"
}

download \
  "https://www.etsi.org/deliver/etsi_ts/138500_138599/13852301/19.06.00_60/ts_13852301v190600p.pdf" \
  "$OUT_DIR/v19.pdf" \
  "A9EECE54BE6ADE9EE5EA94D8AFA98CA2FABA8633109CC59016360C80825B798E"

download \
  "https://www.etsi.org/deliver/etsi_ts/138300_138399/138331/19.04.00_60/ts_138331v190400p.pdf" \
  "$OUT_DIR/t38331.pdf" \
  "D44A0CBAB5035B66BFB3395EE1982CE7247742B86E312FF1E92AC0C1A2BDBB1F"
