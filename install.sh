#!/bin/bash

set -euo pipefail
umask 077

if [[ $# -gt 1 ]]; then
    printf '用法：%s [SwiftBar 插件目录]\n' "$0" >&2
    exit 2
fi

plugin_dir="${1:-$(/usr/bin/defaults read com.ameba.SwiftBar PluginDirectory 2>/dev/null || true)}"
if [[ ! -d "$plugin_dir" ]]; then
    printf '%s\n' '请先在 SwiftBar 中设置插件目录，或把目录路径作为第一个参数。' >&2
    exit 1
fi

plugin_dir="$(CDPATH= cd -- "$plugin_dir" && pwd -P)"
source_dir="$(CDPATH= cd -- "$(/usr/bin/dirname "$0")" && pwd -P)"
python_bin="${PYTHON3:-python3}"
if ! "$python_bin" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    printf '%s\n' '需要 Python 3.11 或更新版本。可以通过 PYTHON3 指定解释器路径。' >&2
    exit 1
fi

runtime="$plugin_dir/.ccfddl"
venv="$runtime/.venv"
/bin/mkdir -p "$runtime"
if [[ ! -x "$venv/bin/python3" ]]; then
    "$python_bin" -m venv "$venv"
fi
"$venv/bin/python3" -m pip --disable-pip-version-check install -r "$source_dir/requirements.txt"

stage="$(/usr/bin/mktemp -d "$runtime/install.XXXXXX")"
trap '/bin/rm -rf "$stage"' EXIT
/usr/bin/install -m 0644 "$source_dir/ccfddl.py" "$stage/ccfddl.py"
/usr/bin/install -m 0755 "$source_dir/ccfddl.1m.sh" "$stage/ccfddl.1m.sh"

watchlist="$runtime/watchlist.txt"
if [[ ! -e "$watchlist" ]]; then
    printf '%s\n' '# 每行一个会议简称或领域代码/文件名。留空时显示全部未来截稿。' > "$watchlist"
fi

legacy="$plugin_dir/ccfddl.1h.py"
backup=
if [[ -f "$legacy" || -L "$legacy" ]]; then
    backup="$(/usr/bin/mktemp -d "$runtime/backup.XXXXXX")"
fi

/bin/mv -f "$stage/ccfddl.py" "$runtime/ccfddl.py"
/bin/mv -f "$stage/ccfddl.1m.sh" "$plugin_dir/ccfddl.1m.sh"
if [[ -n "$backup" ]]; then
    /bin/mv "$legacy" "$backup/ccfddl.1h.py"
    printf '旧版脚本已备份至 %s\n' "$backup/ccfddl.1h.py"
fi
printf '已安装 %s\n' "$plugin_dir/ccfddl.1m.sh"
