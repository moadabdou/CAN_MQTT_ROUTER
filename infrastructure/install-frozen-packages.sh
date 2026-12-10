#!/bin/sh
# Resolve only signed snapshot metadata; accept alternate payload mirrors by SHA256.
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get -o APT::Update::Error-Mode=any -o Acquire::Retries=3 update
plan="$(mktemp)"
trap 'rm -f "$plan"' EXIT
apt-get -o Acquire::ForceHash=SHA256 --print-uris --yes --no-install-recommends install "$@" > "$plan"
mkdir -p /var/cache/apt/archives /usr/local/share/can-mqtt-build
while read -r quoted filename size checksum; do
    case "$quoted" in
        "'https://snapshot.ubuntu.com/ubuntu/20261209T000000Z/pool/"*)
            uri=${quoted#\'}; uri=${uri%\'}
            case "$checksum" in SHA256:*) ;; *) echo 'Missing trusted SHA256' >&2; exit 1 ;; esac
            case "$filename" in */*|'') echo 'Invalid package filename' >&2; exit 1 ;; esac
            relative=${uri#https://snapshot.ubuntu.com/ubuntu/20261209T000000Z/}
            target="/var/cache/apt/archives/$filename"
            # These are the same immutable package bytes from signed snapshot metadata.
            # Some snapshot payload endpoints return 5xx; no version/hash fallback occurs.
            if ! /usr/lib/apt/apt-helper -o Acquire::Retries=3 download-file "https://archive.ubuntu.com/ubuntu/$relative" "$target" "$checksum"; then
                /usr/lib/apt/apt-helper -o Acquire::Retries=3 download-file "$uri" "$target" "$checksum"
            fi
            ;;
    esac
done < "$plan"
cp "$plan" /usr/local/share/can-mqtt-build/package-downloads.lock
apt-get --no-download --yes --no-install-recommends install "$@"
dpkg-query -W > /usr/local/share/can-mqtt-build/package-versions.tsv
rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb
