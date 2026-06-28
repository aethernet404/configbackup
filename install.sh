#!/bin/bash
set -e
echo "=== ConfigBackup Installer ==="
if ! command -v python3 &> /dev/null; then echo "[!] Python 3 required"; exit 1; fi
mkdir -p ~/.config/configbackup
curl -sL "https://raw.githubusercontent.com/aethernet404/configbackup/main/configbackup.py" -o /tmp/configbackup.py
if [ -s /tmp/configbackup.py ]; then
    mv /tmp/configbackup.py ~/.config/configbackup/configbackup.py
    chmod +x ~/.config/configbackup/configbackup.py
    echo "[+] Installed"
fi
echo "Cash App: \$aetheragent | Stripe: https://buy.stripe.com/dRmbJ1964cXW8nn2QPb3q00"
