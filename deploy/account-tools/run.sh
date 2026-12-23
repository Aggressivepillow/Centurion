#!/bin/sh
# Started as root by Centurion for each search. Hides what WSL shares with the Windows desktop, then runs scan.py as the
# centurion user with no way back to root. WSL gives every Linux environment the Windows clipboard and sound through
# /mnt/wslg, and a door to Windows programs through /run/WSL. The search tools need none of it.
set -eu
if [ "${1:-}" != hidden ]; then exec unshare --mount --propagation private -- "$0" hidden; fi
names=$(cat /etc/resolv.conf)   # usually a link into /mnt/wsl, and needed to find websites
for shared in /mnt/wslg /mnt/wsl /run/WSL /tmp/.X11-unix; do
    if [ -e "$shared" ]; then mount -t tmpfs -o nosuid,nodev,noexec,size=64k,mode=755 none "$shared"; fi
done
if [ ! -e /etc/resolv.conf ]; then printf '%s\n' "$names" >"$(readlink -m /etc/resolv.conf)"; fi
cd /
exec setpriv --reuid=centurion --regid=centurion --init-groups --no-new-privs --bounding-set=-all --inh-caps=-all \
    env -i PATH=/usr/bin:/bin HOME=/home/centurion LANG=C.UTF-8 /opt/centurion/scan.py
