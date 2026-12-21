#!/bin/bash
set -euo pipefail
install_volunteer() {
    if (( EUID != 0 )); then
        echo 'Виконайте команду від root або через sudo bash.' >&2
        return 1
    fi
    umask 077
    work=$(mktemp -d)
    trap 'rm -rf -- "$work"' EXIT
    cd "$work"
    if ! command -v unzip >/dev/null; then
        apt-get update
        apt-get install -y unzip
    fi
    repo=Shtaba09/PDMatchmakeVolunteers
    zip=PDMatchmakeVolunteers-0.1.1.zip
    digest=debefde162f66ccf7f42d887766c35005b2b527a6f541e4c9a07124c06ed1f3c
    fetch() {
        curl --proto '=https' --proto-redir '=https' --connect-timeout 15 --max-time 120 --retry 2 -fsSL "$1" -o "$zip"
    }
    if ! fetch "https://github.com/$repo/releases/download/v0.1.1/$zip"; then
        fetch "https://raw.githubusercontent.com/$repo/ab83f3f6b56e3a89b726f80ff4fbd0c711c27a18/releases/0.1.1/$zip"
    fi
    printf '%s  %s\n' "$digest" "$zip" | sha256sum -c -
    unzip -q "$zip" install.sh agent.py pdmatch.service
    umask 022
    bash ./install.sh "$@" </dev/tty
}
install_volunteer "$@"
