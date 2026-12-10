#!/usr/bin/env bash
set -euo pipefail
task_dir="$(mktemp -d)"
trap 'rm -rf "$task_dir"' EXIT
curl -fsSL --retry 3 https://github.com/rhysd/actionlint/releases/download/v1.7.7/actionlint_1.7.7_linux_amd64.tar.gz -o "$task_dir/actionlint.tar.gz"
printf '%s  %s\n' 023070a287cd8cccd71515fedc843f1985bf96c436b7effaecce67290e7e0757 "$task_dir/actionlint.tar.gz" | sha256sum -c -
tar -xzf "$task_dir/actionlint.tar.gz" -C "$task_dir" actionlint
"$task_dir/actionlint"
