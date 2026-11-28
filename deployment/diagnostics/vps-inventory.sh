#!/usr/bin/env bash
# F2.1: diagnóstico de solo lectura. No requiere root.
set -u
export LC_ALL=C
section(){ printf '\n===== %s =====\n' "$1"; }
section "Sistema"
grep -E '^(PRETTY_NAME|VERSION_ID)=' /etc/os-release 2>/dev/null || true
uname -m
section "CPU y carga"
nproc
uptime | sed -E 's/^.*load average:/load average:/'
section "Memoria y swap"
free -h
section "Disco e inodos (raíz)"
df -h /
df -i /
section "Herramientas"
for cmd in python3 uv git cloudflared docker systemctl ufw nft; do
  if command -v "$cmd" >/dev/null 2>&1; then
    printf '%s: instalado\n' "$cmd"
    case "$cmd" in python3|uv|git|cloudflared|docker) "$cmd" --version 2>/dev/null | head -n 1 ;; esac
  else printf '%s: no encontrado\n' "$cmd"; fi
done
section "Puertos TCP (direcciones anonimizadas)"
if command -v ss >/dev/null; then
  ss -H -lnt | awk '{a=$4; p=a; sub(/^.*:/,"",p); sub(/:[^:]*$/,"",a); if(a=="127.0.0.1"||a=="[::1]"||a=="::1") s="loopback"; else if(a=="0.0.0.0"||a=="*"||a=="[::]"||a=="::") s="todas"; else s="especifica"; print s, p}' | sort -u
fi
section "Servicios activos (revisar nombres antes de compartir)"
if command -v systemctl >/dev/null; then
 systemctl list-units --type=service --state=running --no-legend --no-pager --plain 2>/dev/null | awk '{print $1}'
fi
section "Fin"
printf '%s\n' 'No se han modificado configuraciones. Revisar nombres de servicios antes de compartir.'
