#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
umask 077
export HW12_SEED_DEMO_DATA=1

children=()
cleanup() {
    for pid in "${children[@]}"; do
        kill "$pid" 2>/dev/null || true
    done
    wait || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

python3 -m web_service &
children+=("$!")
python3 -m web_ui &
children+=("$!")
wait "${children[1]}"
