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
if [ "${SBX_ALLOW:-}" = "*" ]; then
  # open mode: any public host name, but never IP literals, single-label names (other containers,
  # localhost) or internal/link-local names (host.containers.internal, *.local) -- the host and LAN stay unreachable
  printf '%s\n' '^[0-9.]+$' '^\[?[0-9a-fA-F:]+\]?$' '^[^.]+$' '(^|\.)(internal|local|localhost|lan|home|arpa)$' > /tmp/filter
  printf 'Filter "/tmp/filter"\nFilterDefaultDeny No\nFilterExtended Yes\n' >> "$conf"
else
  : > /tmp/filter
  for h in ${SBX_ALLOW:-}; do
    printf '^%s$\n' "$(printf '%s' "$h" | sed 's/\./\\./g')" >> /tmp/filter
  done
  printf 'Filter "/tmp/filter"\nFilterDefaultDeny Yes\nFilterExtended Yes\n' >> "$conf"
fi
exec tinyproxy -d -c "$conf"
