#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
[[ $EUID == 0 ]] || { echo 'Запустіть через sudo'; exit 1; }
source /etc/os-release
[[ $ID == debian && $VERSION_ID =~ ^1[23]$ && -d /run/systemd/system ]] || exit 1
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3 python3-cryptography ca-certificates
id pdmatch >/dev/null 2>&1 || useradd --system --home-dir /var/lib/pdmatch --shell /usr/sbin/nologin pdmatch
install -d -m 700 -o pdmatch -g "$(id -gn pdmatch)" /var/lib/pdmatch
install -d /usr/local/lib
install -m 644 agent.py /usr/local/lib/pdmatch.py
install -m 644 pdmatch.service /etc/systemd/system/pdmatch.service
systemctl daemon-reload
was_active=$(systemctl is-active pdmatch 2>/dev/null || true)
if [[ ! -f /var/lib/pdmatch/identity || $was_active != active && ! -f /etc/systemd/system/multi-user.target.wants/pdmatch.service || ${1:-} == --activate ]]; then
    cd /
    runuser -u pdmatch -- /usr/bin/python3 -I /usr/local/lib/pdmatch.py activate
fi
systemctl enable pdmatch
systemctl restart pdmatch
systemctl is-active pdmatch
