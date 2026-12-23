#!/bin/sh
# Runs as root inside the Centurion-Tools Linux environment. Arguments: none. Files are read from /opt/centurion/src.
set -eu
SRC=/opt/centurion/src
OPT=/opt/centurion
SPIDERFOOT=0f815a203afebf05c98b605dba5cf0475a0ee5fd
SPIDERFOOT_SHA256=d5eaa95d612795e7c1da309324e98c9e1ac1c67afc5597c38f211f76bbac4ba0
WHATSMYNAME=abcb19d6809f0e963e353819c571133b45b6a106
WHATSMYNAME_SHA256=a8b8385bee4b4c79f1fcdd458749ec89ba9d8dab94230353d09020b90b436324
export DEBIAN_FRONTEND=noninteractive
echo 'Installing Python support'
apt-get update -qq
apt-get install -y -qq python3-venv ca-certificates curl >/dev/null
id centurion >/dev/null 2>&1 || useradd --create-home --shell /usr/sbin/nologin centurion
echo 'Installing Sherlock, Maigret and SpiderFoot'
rm -rf "$OPT/run.sh" "$OPT/names" "$OPT/spiderfoot" "$OPT/spiderfoot-env" "$OPT/lists"
python3 -m venv "$OPT/names"
"$OPT/names/bin/pip" install -q --disable-pip-version-check --require-hashes -r "$SRC/requirements.txt"
python3 -m venv "$OPT/spiderfoot-env"
"$OPT/spiderfoot-env/bin/pip" install -q --disable-pip-version-check --require-hashes -r "$SRC/requirements-spiderfoot.txt"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
curl -fsSL "https://github.com/smicallef/spiderfoot/archive/$SPIDERFOOT.tar.gz" -o "$work/spiderfoot.tar.gz"
curl -fsSL "https://raw.githubusercontent.com/WebBreacher/WhatsMyName/$WHATSMYNAME/wmn-data.json" -o "$work/wmn-data.json"
echo "$SPIDERFOOT_SHA256  $work/spiderfoot.tar.gz" | sha256sum -c --quiet
echo "$WHATSMYNAME_SHA256  $work/wmn-data.json" | sha256sum -c --quiet
mkdir "$OPT/spiderfoot"
tar -xzf "$work/spiderfoot.tar.gz" -C "$OPT/spiderfoot" --strip-components=1
site=$("$OPT/names/bin/python" -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')
python3 -I "$SRC/prepare.py" "$site/sherlock_project/resources/data.json" "$site/maigret/resources/data.json" "$work/wmn-data.json" "$OPT/spiderfoot" "$OPT/lists"
install -d -o centurion -g centurion -m 700 /var/lib/centurion
# The tools must not see Windows files or start Windows programs.
printf '[automount]\nenabled=false\n[interop]\nenabled=false\nappendWindowsPath=false\n[user]\ndefault=centurion\n' >/etc/wsl.conf
# Installed last: Centurion only uses an environment that has run.sh.
install -m 755 "$SRC/scan.py" "$OPT/scan.py"
install -m 755 "$SRC/run.sh" "$OPT/run.sh"
echo 'Centurion tools are ready'
