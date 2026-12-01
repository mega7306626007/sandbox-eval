#!/bin/sh
# SBX_ALLOW: space-separated exact host names. "*" disables filtering (open mode).
set -eu
conf=/tmp/tinyproxy.conf
cat > "$conf" <<EOF
Port 3128
Listen 0.0.0.0
Timeout 600
MaxClients 100
Allow 0.0.0.0/0
ConnectPort 443
LogLevel Connect
EOF
if [ "${SBX_ALLOW:-}" != "*" ]; then
  : > /tmp/filter
  for h in ${SBX_ALLOW:-}; do
    printf '^%s$\n' "$(printf '%s' "$h" | sed 's/\./\\./g')" >> /tmp/filter
  done
  printf 'Filter "/tmp/filter"\nFilterDefaultDeny Yes\nFilterExtended Yes\n' >> "$conf"
fi
exec tinyproxy -d -c "$conf"
