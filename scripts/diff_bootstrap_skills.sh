#!/usr/bin/env bash
# Compare two Git snapshots with the same analyzer, without switching branches.
set -euo pipefail

if (( $# != 2 )); then
    echo "Usage: $0 <old-revision> <new-revision>" >&2
    exit 2
fi

scripts=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
python=${PYTHON:-python3}
cd "$(git rev-parse --show-toplevel)"

resolve() {
    git rev-parse --verify --quiet --end-of-options "$1^{commit}" || {
        echo "Unknown revision: $1" >&2
        return 1
    }
}

old=$(resolve "$1")
new=$(resolve "$2")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

build() {
    local dir="$work/$1"
    mkdir -p "$dir/source"
    git archive "$2" | tar -x -C "$dir/source"
    "$scripts/bootstrap_skill.sh" --source "$dir/source" --output "$dir/skill" \
        --no-sync --python "$python" --enhance-level 0 >"$dir/build.log" 2>&1 || {
        status=$?
        cat "$dir/build.log" >&2
        exit "$status"
    }
}

build old "$old"
build new "$new"

"$python" - "$work" "$1" "$2" <<'PY'
import json
import sys
from pathlib import Path


def snapshot(side):
    skill = Path(sys.argv[1]) / side / "skill"
    refs = skill / "references"
    patterns = refs / "patterns/summary.json"
    settings = refs / "config_patterns/config_patterns.json"
    # The analyzer omits a report when there are no matches.
    count = json.loads(patterns.read_bytes())["statistics"]["total"] if patterns.exists() else 0
    options = json.loads(settings.read_bytes())["total_settings"] if settings.exists() else 0
    inventory = json.loads((skill / ".skill-seekers-references.json").read_bytes())
    api = {
        name.removeprefix("api_reference/"): digest
        for name, digest in inventory.items()
        if name.startswith("api_reference/")
    }
    return count, options, api


old_patterns, old_settings, before = snapshot("old")
new_patterns, new_settings, after = snapshot("new")
print(f"{sys.argv[2]} -> {sys.argv[3]}")
print(f"Patterns: {old_patterns} -> {new_patterns} ({new_patterns - old_patterns:+d})")
print(f"Settings: {old_settings} -> {new_settings} ({new_settings - old_settings:+d})")
print("API references:" if before != after else "API references: unchanged")
for name in sorted(before.keys() | after.keys()):
    if name not in before:
        print("+", name)
    elif name not in after:
        print("-", name)
    elif before[name] != after[name]:
        print("~", name)
PY
