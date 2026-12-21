#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
[[ $EUID == 0 ]] || { echo 'Запустіть через sudo'; exit 1; }
source /etc/os-release
[[ $ID == debian && $VERSION_ID =~ ^1[23]$ && -d /run/systemd/system ]] || exit 1
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3 python3-cryptography python3-websockets ca-certificates
id pdmatch >/dev/null 2>&1 || useradd --system --home-dir /var/lib/pdmatch --shell /usr/sbin/nologin pdmatch
install -d -m 700 -o pdmatch -g "$(id -gn pdmatch)" /var/lib/pdmatch
install -d /usr/local/lib
src=$PWD
was_active=$(systemctl is-active pdmatch || true)
was_enabled=$(systemctl is-enabled pdmatch || true)
agent=/usr/local/lib/pdmatch.py
unit=/etc/systemd/system/pdmatch.service
state=/var/lib/pdmatch
mkdir -p /var/backups
backup=$(mktemp -d /var/backups/pdmatch.XXXXXXXX)
echo "Резервна копія $backup"
for f in "$agent" "$unit" "$state/identity" "$state/mid"; do
    if [[ -f $f ]]; then cp -p "$f" "$backup/"; fi
done
rollback(){
    systemctl stop pdmatch || true
    if [[ $was_enabled != enabled ]]; then systemctl disable pdmatch || true; fi
    for f in "$agent" "$unit"; do
        if [[ -f $backup/${f##*/} ]]; then cp -p "$backup/${f##*/}" "$f"; else rm -f "$f"; fi
    done
    systemctl daemon-reload
    if [[ $was_active == active ]]; then systemctl start pdmatch; fi
}
trap 'rollback' ERR
if [[ $was_active == active ]]; then systemctl stop pdmatch; fi
install -m 644 "$src/agent.py" "$agent"
install -m 644 "$src/pdmatch.service" "$unit"
cd /
runuser -u pdmatch -- /usr/bin/python3 -I -B -c "import runpy; runpy.run_path('$agent')"
systemctl daemon-reload
if [[ ! -f $state/identity || ( ! -f $state/mid && $was_active != active && $was_enabled != enabled ) || ${1:-} == --activate ]]; then
    runuser -u pdmatch -- /usr/bin/python3 -I "$agent" activate
fi
systemctl enable pdmatch
systemctl reset-failed pdmatch || true
systemctl restart pdmatch
sleep 2
systemctl is-active pdmatch
trap - ERR
