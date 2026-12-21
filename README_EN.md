# ProstoDesk Volunteer 0.1.1

This IPv4 rendezvous agent introduces two peers. It never registers PCs or relays sessions, screens, audio or files. Pair state expires from memory after 30 seconds. The operator receives the public key, public IP, version, heartbeat time and group nickname. Approximate location may be derived from the IP. The peer directory contains network endpoints and technical identifiers without contact information.

## Install on Debian 12 or 13

Allow outbound TCP 8445 and inbound UDP 43781. Forward UDP 43781 to one host if behind NAT. Extract the ZIP into a fresh directory and run as root there.

```bash
bash install.sh
systemctl status pdmatch --no-pager
journalctl -u pdmatch -n 30 --no-pager
```

Dependencies install automatically. Enter the 16 digits including leading zeros. For a group, enter a name or nickname when prompted. Leave the service running while approval is pending. Heartbeats run every minute. If UDP is unreachable, check firewall and NAT settings and retry installation. Contact the operator for blocked or expired registrations.

Run the installer again from the new distribution to upgrade. Keep /var/lib/pdmatch/identity private. The same key keeps the same M-ID. The installer prints a root-only backup location. Use bash install.sh --activate to resume incomplete registration. Stop with systemctl disable --now pdmatch and ask the operator to revoke the M-ID. Remove /usr/local/lib/pdmatch.py and /etc/systemd/system/pdmatch.service, then run systemctl daemon-reload. Keep the identity directory if you plan to return.
