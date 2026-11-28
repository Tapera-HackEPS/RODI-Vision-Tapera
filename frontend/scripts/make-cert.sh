#!/bin/sh
# Self-signed cert for the Vite dev server so a phone on the same Wi-Fi gets HTTPS (needed for the live camera).
# Extra IPs can be passed as arguments: npm run cert -- 192.168.1.20
# The phone shows a warning once: accept it ("Avanzado" > "Continuar").
set -e
cd "$(dirname "$0")/.."
mkdir -p .cert
IPS="$*"
for ifc in en0 en1; do IPS="$IPS $(ipconfig getifaddr $ifc 2>/dev/null || true)"; done
SAN="DNS:localhost,IP:127.0.0.1"
for ip in $IPS; do SAN="$SAN,IP:$ip"; done
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=rodi-dev" \
  -addext "subjectAltName=$SAN" -keyout .cert/key.pem -out .cert/cert.pem 2>/dev/null
echo "Cert for $SAN in frontend/.cert (restart npm run dev)"
