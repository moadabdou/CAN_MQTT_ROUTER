#!/usr/bin/env bash
set -euo pipefail
repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$repo_dir/.scratch/tools"
task_dir="$(mktemp -d "$repo_dir/.scratch/can-utils.XXXXXX")"
trap 'rm -rf "$task_dir"' EXIT
curl -fsSL --retry 3 https://codeload.github.com/linux-can/can-utils/tar.gz/01083a64ebf28cc716efe2d2fd51c141042ae34b -o "$task_dir/source.tar.gz"
printf '%s  %s\n' b84a963b5a92888ae3b7d183af388b1152f51db1427b0701649e8c315b891bb2 "$task_dir/source.tar.gz" | sha256sum -c -
mkdir "$task_dir/src"
tar -xzf "$task_dir/source.tar.gz" --strip-components=1 -C "$task_dir/src"
cmake -S "$task_dir/src" -B "$task_dir/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$task_dir/build" --parallel 2 --target cangen canplayer
cp "$task_dir/build/cangen" "$task_dir/build/canplayer" "$repo_dir/.scratch/tools/"
printf '%s\n' 'can-utils v2025.01 commit 01083a64ebf28cc716efe2d2fd51c141042ae34b' > "$repo_dir/.scratch/tools/can-utils-version.txt"
