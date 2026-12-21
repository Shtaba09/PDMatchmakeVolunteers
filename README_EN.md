# ProstoDesk Volunteer 0.1.1

This IPv4 rendezvous agent introduces two peers. It never registers PCs or relays sessions, screens, audio or files. Pair state expires from memory after 30 seconds. The operator receives the public key, public IP, version, heartbeat time and group nickname. Approximate location may be derived from the IP. The peer directory contains network endpoints and technical identifiers without contact information.

## Install or update from GitHub

Debian 12 or 13 with systemd. Allow outbound TCP 8445 and inbound UDP 43781. Behind NAT forward UDP 43781 to one host. Once your organizer confirms readiness, run in a terminal as root.

```bash
curl -fsSL https://raw.githubusercontent.com/Shtaba09/PDMatchmakeVolunteers/main/get.sh | bash
```

For sudo, replace `| bash` with `| sudo bash`. If curl is missing, first run `apt-get update && apt-get install -y curl ca-certificates` as root. The script fetches the release ZIP or its pinned GitHub copy, verifies SHA-256, unpacks it, runs the installer and cleans up.

[GitHub Release v0.1.1](https://github.com/Shtaba09/PDMatchmakeVolunteers/releases/tag/v0.1.1) · [ZIP](releases/0.1.1/PDMatchmakeVolunteers-0.1.1.zip) · [SHA-256](releases/0.1.1/SHA256SUMS.txt)

### Check the service

```bash
systemctl status pdmatch --no-pager
journalctl -u pdmatch -n 30 --no-pager
```

Dependencies install automatically. Enter the 16 digits including leading zeros. For a group, enter a name or nickname when prompted. Leave the service running while approval is pending. Heartbeats run every minute. If UDP is unreachable, check firewall and NAT settings and retry installation. Contact the operator for blocked or expired registrations.

Repeat the same command to update. Keep /var/lib/pdmatch/identity private. The same key keeps the same M-ID. The installer prints a root-only backup location. Use `| bash -s -- --activate` to resume incomplete registration. Stop with systemctl disable --now pdmatch and ask the operator to revoke the M-ID. Remove /usr/local/lib/pdmatch.py and /etc/systemd/system/pdmatch.service, then run systemctl daemon-reload. Keep the identity directory if you plan to return.
