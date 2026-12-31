#!/usr/bin/env bash
# Source this helper, then call ensure_venv with an absolute target path.
ensure_venv() {
  local target="$1" exe version candidate
  if [[ -x "$target/bin/python" ]] && "$target/bin/python" -m pip --version >/dev/null 2>&1; then return; fi
  if [[ -e "$target" ]]; then
    mv "$target" "$target.incomplete.$(date +%s).$$"
    echo "Preserved incomplete environment beside $target"
  fi
  for candidate in python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys; assert sys.version_info[:2] in ((3,11),(3,12))' 2>/dev/null; then
      exe="$candidate"; break
    fi
  done
  [[ -n "${exe:-}" ]] || { echo 'Install Python 3.11 or 3.12.' >&2; return 1; }
  if ! "$exe" -m venv "$target"; then
    version=$("$exe" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
    if command -v apt-get >/dev/null && command -v sudo >/dev/null && sudo -n true 2>/dev/null; then
      sudo -n apt-get update && sudo -n apt-get install -y "python${version}-venv" || return 1
      "$exe" -m venv "$target" || return 1
    else
      echo "Install the matching venv package: sudo apt-get install python${version}-venv; then rerun." >&2
      return 1
    fi
  fi
  "$target/bin/python" -m pip --version
}
