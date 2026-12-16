#!/bin/bash
# Publishes the network state to the OmniShell bar as the var "net":
#   ethernet  any wired port (not Wi-Fi, not Thunderbolt bridge) is up with an IPv4 address
#   wifi      Wi-Fi has an IPv4 address
#   offline   neither
# Ethernet wins even when Wi-Fi is also connected. Read by
# shell/sketchy/widgets/status/init.luau via ctx.data.vars.net.
# Runs from launchd (com.tforne.omniwm-net-status).
export PATH="/opt/homebrew/bin:/usr/sbin:/sbin:/usr/bin:/bin"

INTERVAL=5          # seconds between checks
REPUBLISH=12        # re-send every N checks even if unchanged (OmniWM restarts lose vars)

ports() {
  # "<port name>\t<device>" for every hardware port
  networksetup -listallhardwareports 2>/dev/null \
    | awk -F': ' '/^Hardware Port:/{p=$2} /^Device:/{print p "\t" $2}'
}

has_ip() { ipconfig getifaddr "$1" >/dev/null 2>&1; }

state() {
  local wifi_dev="" name dev
  while IFS=$'\t' read -r name dev; do
    case "$name" in
      Wi-Fi) wifi_dev=$dev; continue ;;
      "Thunderbolt Bridge"|Thunderbolt\ [0-9]*|"Bluetooth PAN"|iPhone*) continue ;;
    esac
    case "$dev" in en*) ;; *) continue ;; esac
    if ifconfig "$dev" 2>/dev/null | grep -q 'status: active' && has_ip "$dev"; then
      echo ethernet; return
    fi
  done < <(ports)
  if [ -n "$wifi_dev" ] && has_ip "$wifi_dev"; then echo wifi; else echo offline; fi
}

last="" n=0
while true; do
  cur=$(state)
  if [ "$cur" != "$last" ] || [ $((n % REPUBLISH)) -eq 0 ]; then
    omniwmctl shell set net "$cur" >/dev/null 2>&1 && last=$cur
  fi
  n=$((n + 1))
  sleep "$INTERVAL"
done
