#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
# Dell G15 Control Center – Fotyi (Dejmon), vývoj s ChatGPT, 2026.
# Jednorázové zřízení přesně omezeného oprávnění pro přihlášeného uživatele.
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
umask 077
die() { printf '%s\n' "$*" >&2; exit 1; }
[ "$(id -u)" -eq 0 ] || die "Spusťte jednorázově přes sudo /bin/sh."
account=${SUDO_USER:-}
case "$account" in ""|*[!a-z0-9_-]*|[0-9-]*)
    die "Nelze bezpečně určit uživatele, který spustil sudo.";;
esac
[ "$(id -u "$account")" -ne 0 ] || die "Oprávnění musí patřit běžnému uživateli."
[ -x /usr/bin/python3 ] && command -v visudo >/dev/null || die "Je vyžadován Python 3 a sudo/visudo."
[ -x /usr/sbin/smartctl ] || [ -x /usr/bin/smartctl ] || die "Nejdříve je třeba mít nainstalovaný smartmontools."
for dir in /usr/local/bin /etc/sudoers.d; do
    [ -d "$dir" ] && [ ! -L "$dir" ] || die "Neplatný systémový adresář: $dir"
    [ "$(stat -c %u "$dir")" -eq 0 ] || die "Adresář nevlastní root: $dir"
    mode=$(stat -c %a "$dir")
    [ "$(( 0$mode & 022 ))" -eq 0 ] || die "Adresář není bezpečně chráněný: $dir"
done
visudo -c >/dev/null || die "Stávající konfigurace sudoers není platná."
helper=/usr/local/bin/g15-smart-read-v49
rule=/etc/sudoers.d/g15-smart-read-v49
temp_helper=
temp_rule=
made_helper=0
made_rule=0
committed=0
cleanup() {
    if [ "$committed" = 0 ]; then
        [ "$made_rule" = 0 ] || rm -f -- "$rule"
        [ "$made_helper" = 0 ] || rm -f -- "$helper"
    fi
    [ -z "$temp_helper" ] || rm -f -- "$temp_helper"
    [ -z "$temp_rule" ] || rm -f -- "$temp_rule"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
temp_helper=$(mktemp /usr/local/bin/.g15-smart-v49.XXXXXX)
temp_rule=$(mktemp /etc/sudoers.d/.g15-smart-v49.XXXXXX)
cat > "$temp_helper" <<'PYTHON_HELPER'
#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
# Dell G15 Control Center – Fotyi (Dejmon), vývoj s ChatGPT, 2026.
# Vyhrazený pomocník: žádné parametry, pouze jméno jednoho celého disku na stdin.
import json
import os
import re
import stat
import subprocess
import sys

def valid_name(name):
    return isinstance(name, str) and re.fullmatch(r"(?:nvme[0-9]+n[0-9]+|sd[a-z]+)", name) is not None

def device_path(name, sys_root="/sys", dev_root="/dev"):
    if not valid_name(name):
        return None
    base = os.path.join(sys_root, "class/block", name)
    path = os.path.join(dev_root, name)
    try:
        # Musí jít o skutečný disk z kernelu, nikoli oddíl či virtuální zařízení.
        if (not os.path.exists(os.path.join(base, "device"))
                or os.path.exists(os.path.join(base, "partition"))):
            return None
        info = os.stat(path, follow_symlinks=False)
        if not stat.S_ISBLK(info.st_mode):
            return None
        with open(os.path.join(base, "dev"), encoding="ascii") as f:
            expected = f.read(64).strip()
        if expected != f"{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}":
            return None
        return path
    except (OSError, ValueError):
        return None

def smart_program():
    for path in ("/usr/sbin/smartctl", "/usr/bin/smartctl"):
        try:
            info = os.stat(path)
            if (stat.S_ISREG(info.st_mode) and info.st_uid == 0
                    and not info.st_mode & 0o022 and os.access(path, os.X_OK)):
                return path
        except OSError:
            pass
    return None

def read_payload(program, device):
    # Žádný shell, přepínače zadány napevno, prostředí zcela nové.
    res = subprocess.run([program, "-j", "-H", "-A", device],
                         capture_output=True, text=True, errors="replace", timeout=30,
                         env={"PATH":"/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL":"C", "HOME":"/root"},
                         check=False)
    doc = json.loads(res.stdout)
    if not isinstance(doc, dict):
        raise ValueError("Chybí strukturovaná data")
    allowed = ("smart_status", "temperature", "power_on_time", "power_cycle_count",
               "nvme_smart_health_information_log", "ata_smart_attributes")
    # Nepropouštíme identifikační údaje ani surové diagnostické zprávy.
    out = {k: doc[k] for k in allowed if k in doc}
    out["smartctl"] = {"exit_status": res.returncode}
    return out, res.returncode

def main():
    if os.geteuid() != 0 or len(sys.argv) != 1:
        return 2
    try:
        name = sys.stdin.buffer.readline(64).decode("ascii").rstrip("\n")
    except (UnicodeError, OSError):
        return 2
    device = device_path(name)
    program = smart_program()
    if not device or not program:
        print("Disk nebo smartmontools nejsou dostupné.", file=sys.stderr)
        return 2
    try:
        payload, code = read_payload(program, device)
        print(json.dumps(payload, ensure_ascii=True))
        return code if 0 <= code <= 255 else 2
    except (OSError, ValueError, subprocess.TimeoutExpired):
        print("SMART se nepodařilo přečíst.", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
PYTHON_HELPER
printf '%s ALL=(root) NOPASSWD: NOSETENV: %s ""\n' "$account" "$helper" > "$temp_rule"
chmod 0755 "$temp_helper"
chmod 0440 "$temp_rule"
chown root:root "$temp_helper" "$temp_rule"
# Ověření nového pravidla před jeho aktivací.
visudo -cf "$temp_rule" >/dev/null || die "Ověření nového pravidla sudoers selhalo."
if [ -e "$helper" ] || [ -L "$helper" ]; then
    [ -f "$helper" ] && [ ! -L "$helper" ] && [ "$(stat -c '%u:%a' "$helper")" = 0:755 ] &&
        cmp -s "$temp_helper" "$helper" || die "Existující pomocník se liší; nepřepisuji jej."
fi
if [ -e "$rule" ] || [ -L "$rule" ]; then
    [ -f "$rule" ] && [ ! -L "$rule" ] && [ "$(stat -c '%u:%a' "$rule")" = 0:440 ] &&
        cmp -s "$temp_rule" "$rule" || die "Existující pravidlo se liší; nepřepisuji jej."
fi
# Atomická aktivace bez přepsání cizích souborů.
if [ ! -e "$helper" ]; then
    ln -T -- "$temp_helper" "$helper"
    made_helper=1
fi
if [ ! -e "$rule" ]; then
    ln -T -- "$temp_rule" "$rule"
    made_rule=1
fi
visudo -c >/dev/null || die "Kontrola úplné konfigurace selhala; nové soubory odstraňuji."
committed=1
printf 'Hotovo. Pouze čtení SMART pro uživatele %s je povoleno bez opakovaného hesla.\n' "$account"
