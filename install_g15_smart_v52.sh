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
helper=/usr/local/bin/g15-smart-read-v52
rule=/etc/sudoers.d/g15-smart-read-v52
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
temp_helper=$(mktemp /usr/local/bin/.g15-smart-v52.XXXXXX)
temp_rule=$(mktemp /etc/sudoers.d/.g15-smart-v52.XXXXXX)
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

def read_sysfs(path):
    try:
        with open(path, encoding="ascii") as f:
            return f.read(128).strip()
    except (OSError, UnicodeError):
        return None


def disk_sequence(name, sys_root="/sys"):
    seq = read_sysfs(os.path.join(sys_root, "class/block", name, "diskseq"))
    return seq if seq and seq.isdecimal() and int(seq) > 0 else None


def usb_bridge_id(name, sys_root="/sys"):
    # Nejbližší nadřazené skutečné USB zařízení, nikoli libovolný USB hub.
    if not valid_name(name):
        return None
    root = os.path.realpath(sys_root)
    path = os.path.realpath(os.path.join(root, "class/block", name, "device"))
    while path.startswith(root + os.sep):
        vendor = read_sysfs(os.path.join(path, "idVendor"))
        product = read_sysfs(os.path.join(path, "idProduct"))
        if vendor and product and re.fullmatch(r"[a-fA-F0-9]{4}", vendor) and re.fullmatch(r"[a-fA-F0-9]{4}", product):
            return vendor.lower() + ":" + product.lower()
        path = os.path.dirname(path)
    return None


def read_once(program, device, mode="auto"):
    # Typ zařízení je pevně omezený a vybírá jej pouze pomocník.
    # SAT a SNT JMicron jen pro ověřené převodníky; žádné testy ani zápisy.
    if mode not in ("auto", "sat", "sntjmicron"):
        raise ValueError("Nepovolený režim SMART")
    command = [program, "-j", "-i", "-H", "-A"]
    if mode != "auto":
        command += ["-d", mode]
    command.append(device)
    res = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=25,
                         env={"PATH":"/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL":"C", "HOME":"/root"},
                         check=False)
    try:
        doc = json.loads(res.stdout)
    except ValueError:
        doc = {}
    if not isinstance(doc, dict):
        doc = {}
    smartctl = doc.get("smartctl")
    msgs = smartctl.get("messages", []) if isinstance(smartctl, dict) else []
    messages = " ".join(str(item.get("string", "")) for item in msgs if isinstance(item, dict)) if isinstance(msgs, list) else ""
    messages = (messages + " " + res.stderr + " " + (res.stdout if not doc else "")).lower()
    return doc, res.returncode, "unknown usb bridge" in messages, (
        "attribute check" in messages or "smart status not supported" in messages
        or "ata output registers missing" in messages)


def has_data(doc):
    return any(doc.get(key) for key in ("smart_status", "temperature", "power_on_time",
                                       "ata_smart_attributes", "nvme_smart_health_information_log"))


def read_payload(program, device):
    name = os.path.basename(device)
    seq = disk_sequence(name)
    if not valid_name(name) or device_path(name) != device:
        return {"g15_smart":{"error":"device_changed"}}, 2
    bridge = usb_bridge_id(name) if name.startswith("sd") else None
    doc, code, unknown, attribute_only = read_once(program, device)
    if seq is not None and (disk_sequence(name) != seq or device_path(name) != device):
        return {"g15_smart":{"error":"device_changed"}}, 2
    mode = "auto"
    error = None
    # JMicron ověřený na Dellu příkazem -d sntjmicron -H -A.
    # Některé USB můstky v režimu auto vrátí pouze obecná SCSI data.
    # NVMe protokol ověříme skutečným zdravotním logem, nikoli názvem USB.
    nvme_log = doc.get("nvme_smart_health_information_log")
    use_jmicron = bridge == "152d:a583" and not nvme_log and not doc.get("ata_smart_attributes")
    use_sat = bridge == "7825:a2a4" and unknown and not has_data(doc)
    if (use_sat or use_jmicron) and seq is not None:
        if disk_sequence(name) != seq or device_path(name) != device or usb_bridge_id(name) != bridge:
            return {"g15_smart":{"error":"device_changed"}}, 2
        mode = "sntjmicron" if use_jmicron else "sat"
        doc, code, _, attribute_only = read_once(program, device, mode=mode)
        if disk_sequence(name) != seq or device_path(name) != device or usb_bridge_id(name) != bridge:
            return {"g15_smart":{"error":"device_changed"}}, 2
        if mode == "sntjmicron":
            log = doc.get("nvme_smart_health_information_log")
            if not isinstance(log, dict) or not log:
                # Nezaměnit částečný obecný SMART za úspěšný přístup k NVMe.
                return {"g15_smart":{"error":"jmicron_failed"}, "smartctl":{"exit_status":code}}, code or 2
        elif not has_data(doc):
            error = "sat_failed"
    elif unknown and not has_data(doc):
        error = "unknown_usb_bridge"
    elif not has_data(doc):
        error = "read_failed"
    allowed = ("smart_status", "temperature", "power_on_time", "power_cycle_count",
               "nvme_smart_health_information_log", "rotation_rate")
    out = {k: doc[k] for k in allowed if k in doc}
    # Samotný model NVMe (ne sériové číslo) může odhalit skutečný disk
    # i když USB převodník v lsblk hlásí pouze vlastní značku.
    model = doc.get("model_name")
    if doc.get("nvme_smart_health_information_log") and isinstance(model, str) and 0 < len(model) <= 128 and model.isprintable():
        out["model_name"] = model.strip()
    # Z ATA předáváme jen omezené atributy, ne identifikátory a surové zprávy.
    ata = doc.get("ata_smart_attributes", {})
    table = ata.get("table", []) if isinstance(ata, dict) else []
    if isinstance(table, list):
        filtered = []
        for attr in table[:256]:
            if not isinstance(attr, dict) or type(attr.get("id")) is not int:
                continue
            item = {key: attr[key] for key in ("id", "value", "worst", "thresh")
                    if type(attr.get(key)) is int}
            if isinstance(attr.get("name"), str) and re.fullmatch(r"[A-Za-z0-9_+-]{1,64}", attr["name"]):
                item["name"] = attr["name"]
            raw = attr.get("raw")
            if isinstance(raw, dict):
                item["raw"] = {}
                if type(raw.get("value")) is int:
                    item["raw"]["value"] = raw["value"]
                value = raw.get("string")
                if isinstance(value, str) and len(value) <= 64 and (
                    re.fullmatch(r"\d{1,12}h(?:\+\d{1,2}m(?:\+\d{1,2}(?:\.\d{1,3})?s)?)?", value)
                    or re.fullmatch(r"-?\d{1,3}(?: \(Min/Max -?\d{1,3}/-?\d{1,3}\))?", value)):
                    item["raw"]["string"] = value
            filtered.append(item)
        if filtered:
            out["ata_smart_attributes"] = {"table":filtered}
    out["smartctl"] = {"exit_status": code}
    out["g15_smart"] = {"mode":mode, "error":error, "health_attribute_only":attribute_only}
    return out, code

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
    except subprocess.TimeoutExpired:
        print(json.dumps({"g15_smart":{"error":"timeout"}}))
        return 2
    except (OSError, ValueError):
        print(json.dumps({"g15_smart":{"error":"read_failed"}}))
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
