# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
# Dejmon Control Center (DCC) – vývoj ve spolupráci s ChatGPT.
# V57: jednoznačná registrace vlastní služby oznamovací oblasti v GNOME/Zorin. Původní ID, konfigurace a pomocníci zůstávají.
# SPDX-License-Identifier: GPL-3.0-only
import os
# V49: na X11 upřednostnit stabilní vykreslení jednoduchých panelů přes Cairo.
# Explicitní nastavení uživatele GSK_RENDERER má vždy přednost.
_original_renderer = os.environ.get("GSK_RENDERER")
if os.environ.get("XDG_SESSION_TYPE", "").lower() == "x11":
    os.environ.setdefault("GSK_RENDERER", "cairo")

try:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Graphene", "1.0")
    from gi.repository import Gtk, Gdk, Graphene, GLib, GObject, Gio
except (ImportError, ValueError) as exc:
    raise SystemExit("Chybí Python GI / GTK4 / Graphene. Missing Python GI / GTK4 / Graphene.\n"
                     "Debian/Ubuntu: sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-graphene-1.0\n"
                     + str(exc)) from exc
import glob
import re
import sys
import subprocess
import platform
import shutil
import tempfile
import threading
import time
import math
import json
import stat
import base64
import zlib

# Katalog je pevně daný: uživatelský text nikdy netvoří příkaz instalace.
# ID Flatpaků slouží pouze k rozpoznávání už nainstalovaných programů.
# Instalujeme z repozitářů APT, které si zvolil správce počítače.
APP_TOOLS = (
    ("thonny", 0, "Thonny", "text-x-script-symbolic", "Editor Pythonu", ("thonny",), ("org.thonny.Thonny",), "thonny"),
    ("geany", 0, "Geany", "accessories-text-editor-symbolic", "Programátorský editor", ("geany",), ("org.geany.Geany",), "geany"),
    ("okteta", 0, "Okteta", "text-x-generic-symbolic", "Hexadecimální editor", ("okteta",), ("org.kde.okteta",), "okteta"),
    ("terminal", 1, "Terminál", "utilities-terminal-symbolic", "Příkazová řádka", ("x-terminal-emulator", "gnome-terminal", "xfce4-terminal", "mate-terminal", "konsole", "xterm"), (), "xterm"),
    ("calculator", 1, "Kalkulačka", "accessories-calculator-symbolic", "Kalkulačka", ("gnome-calculator", "galculator", "mate-calc", "kcalc"), ("org.gnome.Calculator", "org.kde.kcalc"), "gnome-calculator"),
    ("bluefish", 1, "Web editor", "web-browser-symbolic", "Bluefish – HTML, CSS a JavaScript", ("bluefish",), ("nl.openoffice.bluefish", "org.bluefish.Bluefish"), "bluefish"),
    ("inkscape", 2, "Inkscape", "applications-graphics-symbolic", "Vektorová grafika SVG", ("inkscape",), ("org.inkscape.Inkscape",), "inkscape"),
    ("gimp", 2, "GIMP", "image-x-generic-symbolic", "Úprava rastrové grafiky", ("gimp",), ("org.gimp.GIMP",), "gimp"),
    ("gpick", 2, "Barvy", "color-select-symbolic", "Gpick – výběr barev HEX a RGB", ("gpick",), (), "gpick"),
    ("kruler", 3, "Pravítko", "insert-object-symbolic", "KRuler – měření na obrazovce", ("kruler",), ("org.kde.kruler",), "kruler"),
    ("meld", 3, "Meld", "view-dual-symbolic", "Porovnání souborů a zdrojového kódu", ("meld",), ("org.gnome.meld",), "meld"),
    ("sqlite", 3, "SQLite", "drive-harddisk-symbolic", "DB Browser for SQLite", ("sqlitebrowser",), ("org.sqlitebrowser.sqlitebrowser",), "sqlitebrowser"),
    ("gitg", 3, "Gitg", "folder-documents-symbolic", "Správa a prohlížení repozitáře Git", ("gitg",), ("org.gnome.gitg",), "gitg"),
)
TOOLS_BY_KEY = {tool[0]: tool for tool in APP_TOOLS}

def child_environment():
    # Cairo používá pouze tento panel, nikoli spouštěné editory a další aplikace.
    env = os.environ.copy()
    if _original_renderer is None:
        env.pop("GSK_RENDERER", None)
    else:
        env["GSK_RENDERER"] = _original_renderer
    return env

def parse_apt_candidates(text):
    candidates = {}
    package = None
    for line in (text or "").splitlines():
        if line and not line[0].isspace() and line.endswith(":"):
            package = line[:-1].split(":")[0]
        elif package and line.strip().startswith("Candidate:"):
            value = line.split(":", 1)[1].strip()
            if value and value != "(none)":
                candidates[package] = value
    return candidates

def scan_app_tools():
    flatpak = shutil.which("flatpak")
    flatpak_text = command_text([flatpak, "list", "--app", "--columns=application"], timeout=8) if flatpak else ""
    flatpaks = {line.strip() for line in (flatpak_text or "").splitlines() if line.strip()}
    apt_cache = shutil.which("apt-cache")
    apt_get = os.access("/usr/bin/apt-get", os.X_OK)
    sudo = os.access("/usr/bin/sudo", os.X_OK)
    packages = sorted({tool[-1] for tool in APP_TOOLS} | {"xdg-utils", "xdg-user-dirs"})
    apt_text = command_text([apt_cache, "policy", *packages], timeout=8) if apt_cache and apt_get and sudo else None
    candidates = parse_apt_candidates(apt_text)
    result = {}
    for key, _, label, _, desc, native, ids, pkg in APP_TOOLS:
        commands = []
        for executable in native:
            path = shutil.which(executable)
            if path:
                commands.append((path,))
        if flatpak:
            commands.extend((flatpak, "run", app_id) for app_id in ids if app_id in flatpaks)
        result[key] = {"commands": commands, "package": pkg, "candidate": candidates.get(pkg),
                       "uncertain": not commands and bool(ids and flatpak and flatpak_text is None)}
    path = shutil.which("xdg-open")
    result["downloads"] = {"commands": [(path,)] if path else [], "package": "xdg-utils",
                           "candidate": candidates.get("xdg-utils"), "uncertain": False}
    return result

def terminal_install_command(packages):
    # Pouze balíčky z pevného katalogu, žádný shell a žádné automatické -y.
    allowed = {tool[-1] for tool in APP_TOOLS} | {"xdg-utils", "smartmontools"}
    if not packages or any(pkg not in allowed for pkg in packages):
        return None
    if not all(os.access(path, os.X_OK) for path in ("/usr/bin/sudo", "/usr/bin/apt-get")):
        return None
    args = ["/usr/bin/sudo", "/usr/bin/apt-get", "install", *packages]
    # Použijeme nativní terminál; Flatpak terminál může být izolovaný.
    for name, prefix in (("x-terminal-emulator", ["-e"]), ("gnome-terminal", ["--"]),
                         ("xfce4-terminal", ["--execute"]), ("mate-terminal", ["-x"]),
                         ("konsole", ["-e"]), ("xterm", ["-e"])):
        path = shutil.which(name)
        if path:
            return [path, *prefix, *args]
    return None

# Čtení hardwaru bez administrátorských oprávnění. Volitelný sys_root
# dovoluje ověřit detekci nad testovacími daty i bez skutečného notebooku.
def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as stream:
            return stream.read().strip()
    except OSError:
        return None


def read_number(path):
    try:
        number = float(read_text(path))
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def sys_entries(sys_root, category):
    return sorted(glob.glob(os.path.join(sys_root, category, "*")))


def command_text(args, timeout=2):
    try:
        result = subprocess.run(args, capture_output=True, text=True,
                                errors="replace", timeout=timeout, check=False,
                                env={**os.environ, "LC_ALL": "C"})
        return result.stdout if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def pci_names():
    result = {}
    for line in (command_text(["lspci", "-Dnn"]) or "").splitlines():
        # lspci -Dnn: adresa, název třídy [kód], popis zařízení.
        match = re.match(r"^(\S+)\s+.*?\s+\[[0-9a-fA-F]{4}\]:\s+(.*)$", line)
        if match:
            result[match.group(1).lower()] = match.group(2).strip()
    return result


def hardware_driver(path):
    link = os.path.join(path, "driver")
    return os.path.basename(os.path.realpath(link)) if os.path.islink(link) else None


def hardware_name(path, names):
    real = os.path.realpath(path)
    address = os.path.basename(real).lower()
    if address in names:
        return names[address]
    # USB síťové adaptéry mají popis na rodičovském USB zařízení.
    for candidate in (real, os.path.dirname(real)):
        product = read_text(os.path.join(candidate, "product"))
        if product:
            manufacturer = read_text(os.path.join(candidate, "manufacturer"))
            return " ".join(dict.fromkeys(filter(None, (manufacturer, product))))
    vendor = read_text(os.path.join(path, "vendor"))
    device = read_text(os.path.join(path, "device"))
    if vendor and device:
        return f"PCI {vendor.removeprefix('0x')}:{device.removeprefix('0x')}"
    return hardware_driver(path) or "Model neposkytnut ovladačem"


def detect_graphics(names, sys_root="/sys"):
    cards = []
    for path in sys_entries(sys_root, "bus/pci/devices"):
        try:
            if int(read_text(os.path.join(path, "class")), 16) >> 16 != 0x03:
                continue
        except (TypeError, ValueError):
            continue
        description = hardware_name(path, names)
        driver = hardware_driver(path)
        cards.append(f"{description}\n{os.path.basename(path)}" +
                     (f" · {driver}" if driver else " · Bez aktivního ovladače"))
    # Na ARM a jiných ne-PCI platformách mohou existovat pouze DRM zařízení.
    if not cards:
        seen = set()
        for path in sys_entries(sys_root, "class/drm"):
            if not re.fullmatch(r"card\d+", os.path.basename(path)):
                continue
            device = os.path.join(path, "device")
            if not os.path.exists(device) or os.path.realpath(device) in seen:
                continue
            seen.add(os.path.realpath(device))
            cards.append(f"{hardware_name(device, names)} · {os.path.basename(path)}")
    return cards


def detect_cpu_cores(sys_root="/sys"):
    pairs = set()
    for path in sys_entries(sys_root, "devices/system/cpu"):
        if not re.fullmatch(r"cpu\d+", os.path.basename(path)):
            continue
        if read_text(os.path.join(path, "online")) == "0":
            continue
        package = read_text(os.path.join(path, "topology/physical_package_id"))
        core = read_text(os.path.join(path, "topology/core_id"))
        if package is not None and core is not None and package != "-1" and core != "-1":
            pairs.add((package, core))
    return len(pairs) if pairs else None


def classify_disk(name, transport, rotational):
    if transport == "usb":
        return "USB úložiště – typ neověřen"
    if transport == "nvme" or re.fullmatch(r"nvme\d+n\d+", name):
        return "NVMe"
    if name.startswith("mmcblk"):
        return "eMMC"
    return ("SSD" if str(rotational).lower() in ("0", "false") else
            "HDD" if str(rotational).lower() in ("1", "true") else "Disk")


def disk_transport(name, transport, sys_root="/sys"):
    path = os.path.join(sys_root, "class/block", name)
    # USB může být v lsblk nevyplněné nebo označeno jako SCSI/SATA.
    if re.search(r"/usb\d+(?:/|$)", os.path.realpath(path)):
        return "usb"
    return str(transport or "").lower()


def detect_disk_records(sys_root="/sys", use_lsblk=True):
    before = snapshot_disk_keys(sys_root)
    # lsblk -d zobrazuje celá zařízení, ne jejich oddíly; i nepřipojené disky.
    devices = {}
    data = command_text(["lsblk", "-d", "-b", "-J", "-o",
                         "NAME,TYPE,SIZE,MODEL,TRAN,ROTA"]) if use_lsblk else None
    if data:
        try:
            for disk in json.loads(data).get("blockdevices", []):
                name = disk.get("name")
                if disk.get("type") == "disk" and isinstance(name, str):
                    devices[name] = disk
        except (ValueError, TypeError, AttributeError):
            pass
    # Fallback i doplnění neúplných výsledků: skutečná bloková zařízení ze sysfs.
    for path in sys_entries(sys_root, "class/block"):
        name = os.path.basename(path)
        if os.path.exists(os.path.join(path, "partition")) or not os.path.exists(os.path.join(path, "device")):
            continue
        # Optické jednotky nejsou disky.
        if name.startswith("sr"):
            continue
        devices.setdefault(name, {})
    result = []
    for name, disk in sorted(devices.items()):
        if (re.match(r"^(?:loop|ram|zram|dm-|md\d|nbd|rbd|zd\d)", name)
                or re.fullmatch(r"mmcblk\d+(?:boot\d+|rpmb)", name)):
            continue
        path = os.path.join(sys_root, "class/block", name)
        model = disk.get("model") or read_text(os.path.join(path, "device/model"))
        try:
            size = int(disk.get("size"))
            if size < 0:
                size = None
        except (TypeError, ValueError):
            sectors = read_number(os.path.join(path, "size"))
            size = int(sectors * 512) if sectors is not None and sectors >= 0 else None
        transport = disk_transport(name, disk.get("tran"), sys_root)
        rota = disk.get("rota")
        if rota is None:
            rota = read_text(os.path.join(path, "queue/rotational"))
        kind = classify_disk(name, transport, rota)
        if not disk_snapshot_matches(name, before, sys_root):
            continue
        result.append({"name": name, "kind": kind, "model": str(model or "Model nedostupný").strip(),
                       "size": size, "transport": transport, "cache_key": before[name]})
    return result


def detect_disks(sys_root="/sys", use_lsblk=True):
    return [format_disk_record(record) for record in detect_disk_records(sys_root, use_lsblk)]


# V49: čtení disků a SMART bez zápisů do zařízení. Žádné automatické
# probouzení disků diagnostikou SMART ani automatická žádost o oprávnění.
def parse_disk_tree(raw, usage=shutil.disk_usage, sys_root="/sys"):
    """Fyzické disky a jejich připojené souborové systémy z lsblk JSON."""
    if not raw:
        return None
    try:
        roots = json.loads(raw)["blockdevices"]
        if not isinstance(roots, list):
            return None
    except (ValueError, KeyError, TypeError):
        return None
    nodes, edges = {}, {}

    def visit(items, parent=None):
        for item in items:
            if not isinstance(item, dict):
                continue
            name = item.get("kname") or item.get("name")
            if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name):
                continue
            node = nodes.setdefault(name, {})
            for key, value in item.items():
                if key != "children" and value is not None:
                    if key == "mountpoints":
                        points = value if isinstance(value, list) else [value]
                        node[key] = sorted(set(node.get(key, [])) | {p for p in points if isinstance(p, str)})
                    else:
                        node[key] = value
            for ancestor in (parent, item.get("pkname")):
                if isinstance(ancestor, str) and ancestor != name:
                    edges.setdefault(ancestor, set()).add(name)
            children = item.get("children")
            if isinstance(children, list):
                visit(children, name)

    visit(roots)
    root_known = any("/" in node.get("mountpoints", []) for node in nodes.values())
    usages = {}
    result = []
    for name, node in sorted(nodes.items()):
        if (node.get("type") != "disk" or re.match(r"^(?:loop|ram|zram|dm-|md\d|nbd|rbd|zd\d|sr\d)", name)
                or re.fullmatch(r"mmcblk\d+(?:boot\d+|rpmb)", name)):
            continue
        reachable, pending = set(), [name]
        while pending:
            current = pending.pop()
            if current in reachable:
                continue
            reachable.add(current)
            pending.extend(edges.get(current, ()))
        filesystems = []
        for child in sorted(reachable):
            entry = nodes.get(child, {})
            points = [p for p in entry.get("mountpoints", []) if p.startswith("/")]
            if not points:
                continue
            # Více přípojných bodů téhož blokového zařízení nepočítáme dohromady.
            point = "/" if "/" in points else points[0]
            key = entry.get("maj:min") or child
            if (key, point) not in usages:
                try:
                    stat = usage(point)
                    usages[key, point] = (stat.total, stat.used, stat.free)
                except (OSError, ValueError):
                    usages[key, point] = None
            filesystems.append({"device": child, "mounts": points,
                                "fstype": entry.get("fstype"), "usage": usages[key, point]})
        try:
            capacity = int(node.get("size"))
            if capacity < 0:
                capacity = None
        except (ValueError, TypeError):
            capacity = None
        transport = disk_transport(name, node.get("tran"), sys_root)
        kind = classify_disk(name, transport, node.get("rota"))
        root = any("/" in fs["mounts"] for fs in filesystems)
        result.append({"name": name, "model": str(node.get("model") or "Model nedostupný").strip(),
                       "size": capacity, "kind": kind, "transport": transport,
                       "root": root if root_known else None, "filesystems": filesystems})
    return result


def disk_temperatures(name, sys_root="/sys"):
    """Přiřadit pouze senzory, jejichž vztah k zařízení lze ověřit."""
    values = []
    nvme = re.fullmatch(r"(nvme\d+)n\d+", name)
    for base in sys_entries(sys_root, "class/hwmon"):
        chip = read_text(os.path.join(base, "name"))
        if chip == "nvme" and nvme:
            parts = os.path.realpath(base).split(os.sep)
            if nvme.group(1) not in parts:
                continue
        elif chip == "drivetemp":
            if not os.path.exists(os.path.join(base, "device", "block", name)):
                continue
        else:
            continue
        for path in sorted(glob.glob(os.path.join(base, "temp*_input"))):
            value = read_number(path)
            if value is not None and -273150 <= value <= 250000:
                label = read_text(path[:-6] + "_label") or os.path.basename(path)[:-6]
                # Význam nepojmenovaných snímačů nehádáme.
                values.append(f"{label}: {value/1000:.1f} °C")
    return values


def disk_cache_key(name, sys_root="/sys"):
    # diskseq přiděluje jádro při registraci zařízení. Samotné jméno
    # /dev/nvme0n1 nestačí, po odpojení může patřit jinému disku.
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name):
        return None
    base = os.path.join(sys_root, "class/block", name)
    seq = read_text(os.path.join(base, "diskseq"))
    if seq and seq.isdecimal() and int(seq) > 0:
        return (name, seq)
    return None  # bez spolehlivé identity neuchovávat staré čtení přes nový inventář


def snapshot_disk_keys(sys_root="/sys"):
    return {os.path.basename(path): disk_cache_key(os.path.basename(path), sys_root)
            for path in sys_entries(sys_root, "class/block")}


def disk_snapshot_matches(name, before, sys_root="/sys"):
    return (name in before and os.path.exists(os.path.join(sys_root, "class/block", name))
            and before[name] == disk_cache_key(name, sys_root))


def disk_record_current(disk, sys_root="/sys"):
    return (os.path.exists(os.path.join(sys_root, "class/block", disk["name"]))
            and disk.get("cache_key") == disk_cache_key(disk["name"], sys_root))


def prune_smart_cache(cache, sys_root="/sys"):
    stale = {key for key in cache if key != disk_cache_key(key[0], sys_root)}
    for key in stale:
        del cache[key]
    return stale


def disk_identity(disk, rows=()):
    kind, model = disk["kind"], disk["model"]
    fields = dict(rows)
    if disk["transport"] == "usb":
        media = fields.get("Typ média podle SMART")
        if media in ("SSD", "HDD", "NVMe"):
            kind = f"{media} · USB"
            model = fields.get("Model disku podle SMART") or model
    elif disk["transport"] and disk["transport"] != "nvme":
        kind += f" · {disk['transport'].upper()}"
    return kind, model


def format_disk_record(disk, rows=(), language="cs"):
    kind, model = disk_identity(disk, rows)
    size = disk["size"]
    capacity = (f"{size/1e9:.1f} GB ({size/2**30:.1f} GiB)"
                if size is not None else "Kapacita nedostupná")
    return f"/dev/{disk['name']} · {translate_ui(kind, language)}\n{model}\n{translate_ui(capacity, language)}"


def disk_temperature_limits(name, sys_root="/sys"):
    nvme = re.fullmatch(r"(nvme\d+)n\d+", name)
    if not nvme:
        return None, None
    for base in sys_entries(sys_root, "class/hwmon"):
        if (read_text(os.path.join(base, "name")) != "nvme"
                or nvme.group(1) not in os.path.realpath(base).split(os.sep)):
            continue
        def read_limit(suffix):
            value = read_number(os.path.join(base, "temp1_" + suffix))
            return value / 1000 if value is not None and 0 < value <= 250000 else None
        return read_limit("max"), read_limit("crit")
    return None, None


def scan_disk_inventory():
    before = snapshot_disk_keys()
    raw = command_text(["lsblk", "--tree", "-J", "-b", "-o",
                        "NAME,KNAME,TYPE,PKNAME,SIZE,MODEL,TRAN,ROTA,FSTYPE,MOUNTPOINTS,MAJ:MIN"], timeout=8)
    disks = parse_disk_tree(raw)
    if disks is not None:
        stable = []
        for disk in disks:
            name = disk["name"]
            if not disk_snapshot_matches(name, before):
                continue
            disk["temperatures"] = disk_temperatures(name)
            disk["limits"] = disk_temperature_limits(name)
            disk["cache_key"] = before[name]
            if disk_record_current(disk):
                stable.append(disk)
        return stable
    return disks


def smartctl_path():
    for path in ("/usr/sbin/smartctl", "/usr/bin/smartctl"):
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


SMART_HELPER = "/usr/local/bin/g15-smart-read-v49"
SMART_HELPER_V51 = "/usr/local/bin/g15-smart-read-v51"
SMART_HELPER_V52 = "/usr/local/bin/g15-smart-read-v52"


def smart_helper_available(name, path=None):
    if not re.fullmatch(r"(?:nvme[0-9]+n[0-9]+|sd[a-z]+)", name):
        return False
    if path is None:
        return any(smart_helper_available(name, p) for p in (SMART_HELPER_V52, SMART_HELPER_V51, SMART_HELPER))
    try:
        info = os.stat(path, follow_symlinks=False)
        return (stat.S_ISREG(info.st_mode) and info.st_uid == 0
                and not info.st_mode & 0o022 and os.access(path, os.X_OK)
                and os.access("/usr/bin/sudo", os.X_OK))
    except OSError:
        return False


def smart_read_command(name, sys_root="/sys", dev_root="/dev"):
    # Povolen je jen existující celý fyzický disk, nikoli libovolný argument.
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name):
        return None
    if (re.match(r"^(?:loop|ram|zram|dm-|md\d|nbd|rbd|zd\d|sr\d)", name)
            or re.fullmatch(r"mmcblk\d+(?:boot\d+|rpmb)", name)):
        return None
    base = os.path.join(sys_root, "class/block", name)
    device = os.path.join(dev_root, name)
    if not os.path.exists(os.path.join(base, "device")) or os.path.exists(os.path.join(base, "partition")):
        return None
    try:
        if not stat.S_ISBLK(os.stat(device).st_mode):
            return None
    except OSError:
        return None
    program = smartctl_path()
    if not program:
        return None
    args = [program, "-j", "-H", "-A", device]
    for helper_path in (SMART_HELPER_V52, SMART_HELPER_V51, SMART_HELPER):
        if not smart_helper_available(name, helper_path):
            continue
        # Bez argumentů. Jméno disku putuje přes stdin a root pomocník
        # jej nezávisle znovu ověří.
        return ["/usr/bin/sudo", "-n", "--", helper_path]
    if os.access(device, os.R_OK | os.W_OK):
        return args
    if os.access("/usr/bin/pkexec", os.X_OK):
        return ["/usr/bin/pkexec", *args]
    return None


def parse_smart_json(raw, exit_code=0):
    """Pouze standardizované hodnoty; žádné sériové číslo ani surový log."""
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            return None
    except (ValueError, TypeError):
        return None
    def safe_dict(value):
        return value if isinstance(value, dict) else {}
    def integer(value):
        return value if type(value) is int and 0 <= value < 2**128 else None
    def counter(key):
        value = nvme.get(key)
        # smartctl může přesné velké čítače uvádět i jako desetinný řetězec.
        exact = nvme.get(key + "_s")
        if isinstance(exact, str) and re.fullmatch(r"[0-9]{1,39}", exact):
            return integer(int(exact))
        return integer(value)
    def data_units(key):
        units = counter(key)
        if units is None:
            return "Nedostupné"
        size = units * 512000  # NVMe: jednotka 1000 × 512 B, ne LBA disku
        if size >= 10**12:
            return f"{size/10**12:.2f} TB"
        if size >= 10**9:
            return f"{size/10**9:.2f} GB"
        if size >= 10**6:
            return f"{size/10**6:.2f} MB"
        return f"{size:,} B".replace(",", " ")
    def fmt(value, unit=""):
        v = integer(value)
        return f"{v:,}".replace(",", " ") + unit if v is not None else "Nedostupné"
    metadata = safe_dict(data.get("g15_smart"))
    rpm = integer(data.get("rotation_rate"))
    status = safe_dict(data.get("smart_status")).get("passed")
    nvme = safe_dict(data.get("nvme_smart_health_information_log"))
    ata = safe_dict(data.get("ata_smart_attributes")).get("table")
    temp = safe_dict(data.get("temperature")).get("current", nvme.get("temperature"))
    hours = safe_dict(data.get("power_on_time")).get("hours", nvme.get("power_on_hours"))
    cycles = data.get("power_cycle_count", nvme.get("power_cycles"))
    table = {item["id"]: item for item in ata
             if isinstance(item, dict) and type(item.get("id")) is int} if isinstance(ata, list) else {}
    if integer(hours) is None:
        attr = table.get(9, {})
        raw = safe_dict(attr.get("raw"))
        if attr.get("name") == "Power_On_Hours":
            hours = integer(raw.get("value"))
        elif attr.get("name") == "Power_On_Hours_and_Msec":
            match = re.fullmatch(r"(\d{1,12})h(?:\+.*)?", str(raw.get("string", "")))
            if match:
                hours = int(match.group(1))
    if integer(cycles) is None and table.get(12, {}).get("name") == "Power_Cycle_Count":
        cycles = integer(safe_dict(table[12].get("raw")).get("value"))
    if temp is None:
        # ATA teplota může mít složené raw pole; bereme jen výslovný text.
        attr = table.get(194, {})
        if attr.get("name") == "Temperature_Celsius":
            match = re.fullmatch(r"(-?\d{1,3})(?: \(Min/Max -?\d{1,3}/-?\d{1,3}\))?", str(safe_dict(attr.get("raw")).get("string", "")))
            if match:
                temp = int(match.group(1))
    code = safe_dict(data.get("smartctl")).get("exit_status", exit_code)
    if type(code) is not int or not 0 <= code <= 255:
        code = exit_code if type(exit_code) is int and 0 <= exit_code <= 255 else 255
    if metadata.get("error") == "device_changed":
        return None
    if not (type(status) is bool or nvme or ata or hours is not None or temp is not None):
        return None
    health = ("SMART bez hlášeného selhání" if status is True else
              "SMART hlásí selhání" if status is False else "Nedostupné")
    if status is True and metadata.get("health_attribute_only") is True:
        health = "SMART bez hlášeného selhání – pouze kontrola atributů"
    rows = [("Stav SMART", health)]
    if metadata.get("mode") == "sat":
        rows.append(("Rozhraní SMART", "USB · SAT"))
    elif metadata.get("mode") == "sntjmicron":
        rows.append(("Rozhraní SMART", "USB · NVMe (JMicron)"))
    if nvme:
        rows.append(("Typ média podle SMART", "NVMe"))
    elif rpm is not None and rpm <= 100000:
        rows.append(("Typ média podle SMART", "SSD" if rpm == 0 else "HDD"))
        if rpm > 0:
            rows.append(("Jmenovité otáčky disku", f"{rpm} RPM"))
    if nvme or (rpm is not None and rpm <= 100000):
        model = data.get("model_name")
        if isinstance(model, str) and 0 < len(model) <= 128 and model.isprintable() and model.strip():
            rows.append(("Model disku podle SMART", model.strip()))
    if metadata.get("health_attribute_only") is True:
        rows.append(("Omezení SMART", "Převodník nevrátil úplnou odpověď ATA; výsledek vychází z kontroly atributů."))
    if isinstance(temp, (int, float)) and not isinstance(temp, bool) and math.isfinite(temp) and -273 <= temp <= 250:
        rows.append(("Teplota SMART", f"{temp:g} °C"))
    else:
        rows.append(("Teplota SMART", "Nedostupné"))
    rows.extend([("Provozní hodiny", fmt(hours, " h")),
                 ("Celková doba provozu", f"{hours//24:,} d · {hours%24} h".replace(",", " ")
                  if integer(hours) is not None else "Nedostupné"),
                 ("Počet zapnutí", fmt(cycles))])
    if nvme:
        wear = integer(nvme.get("percentage_used"))
        rows.extend([("Odhad využité životnosti NVMe", fmt(wear, " %")),
                     ("Odhad zbývající životnosti NVMe", fmt(max(0, 100-wear) if wear is not None else None, " %")),
                     ("Dostupná rezervní kapacita", fmt(nvme.get("available_spare"), " %")),
                     ("Celkem přečteno", data_units("data_units_read")),
                     ("Celkem zapsáno", data_units("data_units_written")),
                     ("Nekorektní vypnutí", fmt(counter("unsafe_shutdowns"))),
                     ("Chyby integrity dat", fmt(counter("media_errors"))),
                     ("Záznamy v protokolu chyb", fmt(counter("num_err_log_entries"))),
                     ("Kritické varování NVMe", fmt(nvme.get("critical_warning"))),
                     ("Doba nad varovnou teplotou", fmt(counter("warning_temp_time"), " min")),
                     ("Doba nad kritickou teplotou", fmt(counter("critical_comp_time"), " min"))])
        sensors = nvme.get("temperature_sensors")
        if isinstance(sensors, list):
            for num, val in enumerate(sensors[:8], 1):
                if type(val) in (int, float) and math.isfinite(val) and -273 <= val <= 250:
                    rows.append((f"Teplotní snímač {num} (SMART)", f"{val:g} °C"))
        if counter("num_err_log_entries"):
            rows.append(("Význam protokolu chyb", "Záznamy mohou zahrnovat i odmítnuté příkazy; nejde o totéž co chyby integrity dat."))

    else:
        rows.append(("Zbývající životnost", "Nedostupné – závisí na výrobci a modelu"))
        # Identifikátory ATA jsou výrobcem definované. Význam potvrzuje i název
        # atributu z databáze smartmontools; neznámé položky neodhadujeme.
        captions = {
            "Retired_Block_Count": "Vyřazené bloky",
            "Reallocated_Sector_Ct": "Přemapované sektory",
            "Reported_Uncorrect": "Nahlášené neopravitelné chyby",
            "Current_Pending_Sector": "Čekající sektory",
            "Offline_Uncorrectable": "Neopravitelné sektory offline",
            "UDMA_CRC_Error_Count": "Chyby rozhraní CRC",
            "Unexpect_Power_Loss_Ct": "Neočekávané výpadky napájení",
            "Power-Off_Retract_Count": "Nouzová zatažení hlav",
            "Start_Stop_Count": "Počet rozběhů a zastavení",
            "G-Sense_Error_Rate": "Záznamy snímače otřesů",
            "Load_Cycle_Count": "Cykly parkování hlav",
            "Multi_Zone_Error_Rate": "Chyby více zón",
            "Program_Fail_Count": "Chyby programování NAND",
            "Erase_Fail_Count": "Chyby mazání NAND",
            "Reallocated_Event_Count": "Události přemapování",
        }
        for attr, item in sorted(table.items()):
            attr_name = item.get("name")
            value = safe_dict(item.get("raw")).get("value")
            caption = captions.get(attr_name) if isinstance(attr_name, str) else None
            if caption is None and attr in (5, 187, 197, 198, 199):
                caption = "Atribut výrobce"
            if caption:
                rows.append((f"ATA {attr} – {caption} (raw)", fmt(value)))
            if attr_name == "SSD_Life_Left":
                normalized = integer(item.get("value"))
                rows.append(("ATA 231 – normalizovaná hodnota výrobce", fmt(normalized)))
            if attr_name in ("Lifetime_Writes_GiB", "Lifetime_Reads_GiB") and integer(value) is not None:
                rows.append(("Celkem zapsáno" if attr_name == "Lifetime_Writes_GiB" else "Celkem přečteno", fmt(value, " GiB")))
    if code == 0:
        rows.append(("Návratový kód smartctl", "0 · čtení bez hlášené chyby"))
    else:
        hints = []
        if code & 1:
            hints.append("chyba parametrů příkazu")
        if code & 2:
            hints.append("zařízení nelze otevřít nebo identifikovat")
        if code & 4:
            hints.append("selhal některý diagnostický příkaz nebo kontrola dat")
        if code & 8:
            hints.append("SMART hlásí selhání")
        if code & 240:
            hints.append("další varování specifická pro typ disku")
        rows.append(("Upozornění smartctl", f"Návratový kód {code}: " + "; ".join(hints) +
                     ". Samotný kód nemusí znamenat poruchu disku."))
    return rows


def read_disk_smart(name):
    command = smart_read_command(name)
    if not command:
        return None, "SMART není dostupný: zařízení, smartmontools nebo systémové ověření chybí."
    try:
        helper = command[-1] in (SMART_HELPER, SMART_HELPER_V51, SMART_HELPER_V52)
        result = subprocess.run(command, capture_output=True, text=True, errors="replace",
                                input=name + "\n" if helper else None,
                                timeout=70 if helper else 120,
                                env={**os.environ, "LC_ALL": "C"}, check=False)
    except subprocess.TimeoutExpired:
        return None, "Vypršel čas pro ověření nebo čtení SMART."
    except OSError:
        return None, "Nástroj SMART se nepodařilo spustit."
    # smartctl vrací bitovou masku i při úspěšném čtení varovných hodnot.
    rows = parse_smart_json(result.stdout, result.returncode)
    if rows is None:
        try:
            doc = json.loads(result.stdout)
            meta = doc.get("g15_smart", {}) if isinstance(doc, dict) else {}
            reason = meta.get("error") if isinstance(meta, dict) else None
        except (ValueError, TypeError):
            reason = None
        if reason == "device_changed":
            return None, "Disk se během měření změnil. Znovu načtěte seznam disků."
        if reason == "unknown_usb_bridge":
            if command[-1] in (SMART_HELPER, SMART_HELPER_V51):
                return None, "USB SMART nebylo rozpoznáno starším pomocníkem. Pro ověřený převodník JMicron nainstalujte pomocníka V52."
            return None, "USB převodník není ověřen pro SMART. Podporu SMART nelze potvrdit; nejde o důkaz poruchy disku."
        if reason == "sat_failed":
            return None, "Ověřený převodník SAT neposkytl údaje SMART. Může jít o omezení převodníku nebo disku."
        if reason == "jmicron_failed":
            return None, "Ověřený převodník JMicron neposkytl údaje NVMe SMART. Podporu nebo stav disku nelze potvrdit."
        if reason == "read_failed":
            return None, "Zařízení neposkytlo údaje SMART. Podporu nebo stav disku nelze potvrdit."
        if reason == "timeout":
            return None, "Vypršel čas pro ověření nebo čtení SMART."
        if helper:
            if command[-1] == SMART_HELPER:
                return None, "Starší pomocník SMART nevrátil údaje. Pro diagnostiku USB je k dispozici pomocník V52."
            return None, "Pomocník SMART nevrátil údaje. Ověřte jednorázovou instalaci a oprávnění nebo podporu disku."
        return None, "SMART nelze přečíst – ověření bylo zrušeno, přístup odepřen nebo zařízení SMART neposkytuje."
    return rows, None


DISPLAY_INTERVALS = (0, 2, 5, 10)  # 0 = dosavadní výchozí 2/5 s


def display_settings_path():
    return os.path.join(os.path.dirname(layout_file_path()), "display-settings.json")


def load_display_interval(path):
    try:
        with open(path, encoding="utf-8") as file:
            value = json.loads(file.read(1024)).get("interval")
        return value if type(value) is int and value in DISPLAY_INTERVALS else 0
    except (OSError, ValueError, TypeError, AttributeError):
        return 0


def save_display_interval(path, value):
    if type(value) is not int or value not in DISPLAY_INTERVALS:
        return False
    if load_display_interval(path) == value:
        return True
    folder = os.path.dirname(path)
    tmp = None
    try:
        os.makedirs(folder, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as file:
            tmp = file.name
            json.dump({"interval": value}, file)
        os.replace(tmp, path)
        return True
    except OSError:
        return False
    finally:
        if tmp is not None and os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def detect_network(names, sys_root="/sys"):
    adapters = []
    for path in sys_entries(sys_root, "class/net"):
        interface = os.path.basename(path)
        device = os.path.join(path, "device")
        wireless = any(os.path.exists(os.path.join(path, item)) for item in ("wireless", "phy80211"))
        if not wireless and not os.path.exists(device):
            continue  # bez virtuálních rozhraní, tunelů a loopbacku
        kind = "Wi-Fi" if wireless else "Ethernet" if read_text(os.path.join(path, "type")) == "1" else "Síť"
        driver = hardware_driver(device)
        adapters.append(f"{interface} · {kind}\n{hardware_name(device, names)}" +
                        (f" · {driver}" if driver else ""))
    return adapters


def detect_power(sys_root="/sys"):
    batteries, supplies = [], []
    for path in sys_entries(sys_root, "class/power_supply"):
        name = os.path.basename(path)
        kind = read_text(os.path.join(path, "type"))
        if kind == "Battery":
            if read_text(os.path.join(path, "present")) != "0":
                batteries.append(path)
        elif kind:
            online = read_text(os.path.join(path, "online"))
            state = {"1": "připojeno", "0": "odpojeno"}.get(online, "stav nedostupný")
            kinds = {"Mains": "Síťový adaptér", "USB": "USB", "USB_C": "USB-C",
                     "USB_PD": "USB Power Delivery", "UPS": "UPS", "Wireless": "Bezdrátové napájení"}
            supplies.append(f"{name} · {kinds.get(kind, kind)} · {state}")
    return batteries, supplies


def battery_name(path):
    model = read_text(os.path.join(path, "model_name"))
    make = read_text(os.path.join(path, "manufacturer"))
    name = os.path.basename(path)
    if make or model:
        name += " · " + " ".join(dict.fromkeys(filter(None, (make, model))))
    if read_text(os.path.join(path, "scope")) == "Device":
        name += " (příslušenství)"
    return name


def detect_fan_sensors(sys_root="/sys", model=""):
    groups = []
    for directory in sys_entries(sys_root, "class/hwmon"):
        chip = read_text(os.path.join(directory, "name")) or os.path.basename(directory)
        items = []
        for path in sorted(glob.glob(os.path.join(directory, "fan*_input"))):
            match = re.fullmatch(r"fan(\d+)_input", os.path.basename(path))
            if not match:
                continue
            n = int(match.group(1))
            original = read_text(path[:-6] + "_label")
            label = (original or "").lower()
            # Pouze známé pořadí ověřeného G15; u jiných čipů se role nehádá.
            if any(word in label for word in ("cpu", "processor")):
                caption, group = "Otáčky ventilátoru procesoru", "Procesor (CPU)"
            elif any(word in label for word in ("gpu", "video")):
                caption, group = "Otáčky ventilátoru grafiky", "Grafická karta (GPU)"
            elif model.lower().removeprefix("dell ") == "g15 5530" and chip == "alienware_wmi" and n in (1, 2):
                caption, group = (("Otáčky ventilátoru procesoru", "Procesor (CPU)") if n == 1
                                  else ("Otáčky ventilátoru grafiky", "Grafická karta (GPU)"))
            else:
                caption, group = original or f"Ventilátor {n}", "Ostatní ventilátory"
            source = f"{chip} · {original or 'fan'+str(n)} · {os.path.basename(directory)}/fan{n}_input"
            items.append((group, caption, source, os.path.realpath(path)))
        if items:
            groups.append((chip, items))
    # Dell často vystavuje stejné otáčky přes několik alternativních ovladačů.
    # Použijeme nejúplnější čitelný zdroj, při shodě ověřený Alienware.
    aliases = {"alienware_wmi": 0, "dell_ddv": 1, "dell_smm": 2}
    dell = [(chip, items) for chip, items in groups if chip in aliases]
    selected = [(chip, items) for chip, items in groups if chip not in aliases]
    if dell:
        selected.append(min(dell, key=lambda group: (
            -sum(read_number(item[3]) is not None for item in group[1]),
            -len(group[1]), aliases[group[0]])))
    found = {}
    for _, items in selected:
        for item in items:
            found.setdefault(item[3], item)
    priority = {"Procesor (CPU)": 0, "Grafická karta (GPU)": 1, "Ostatní ventilátory": 2}
    return sorted(found.values(), key=lambda item: (priority[item[0]], item[2]))


def list_window_geometry(text, xid):
    # wmctrl -lG: ID, plocha, X, Y, šířka, výška, počítač, titulek.
    for line in (text or "").splitlines():
        columns = line.split(None, 7)
        if len(columns) < 7:
            continue
        try:
            if int(columns[0], 16) == xid:
                x, y, width, height = map(int, columns[2:6])
                if width > 0 and height > 0:
                    return x, y, width, height
        except ValueError:
            continue
    return None


def window_center_target(monitor, window_size):
    x, y, width, height = monitor
    w, h = window_size
    return x + max(0, (width - w) // 2), y + max(0, (height - h) // 2)


# V49: rozmístění oken, bez přepisování uživatelem nastavených pozic.
LAYOUT_KEYS = ("info", "temperatures", "battery", "fans", "about", "apps", "disks", "preferences")


def window_geometries(text):
    result = {}
    for line in (text or "").splitlines():
        columns = line.split(None, 7)
        if len(columns) < 7:
            continue
        try:
            xid = int(columns[0], 16)
            x, y, w, h = map(int, columns[2:6])
            if w > 0 and h > 0:
                result[xid] = (x, y, w, h)
        except ValueError:
            pass
    return result


def overlap_area(a, b):
    return (max(0, min(a[0]+a[2], b[0]+b[2])-max(a[0], b[0])) *
            max(0, min(a[1]+a[3], b[1]+b[3])-max(a[1], b[1])))


def clamp_window_position(area, size, point, margin=0):
    ax, ay, aw, ah = area
    w, h = size
    mx = min(margin, max(0, (aw-w)//2))
    my = min(margin, max(0, (ah-h)//2))
    return (min(max(point[0], ax+mx), ax+max(mx, aw-w-mx)),
            min(max(point[1], ay+my), ay+max(my, ah-h-my)))


def choose_window_position(area, size, role, main_rect=None, others=(), gap=10):
    ax, ay, aw, ah = area
    w, h = size
    left, top = ax+gap, ay+gap
    right, bottom = ax+aw-w-gap, ay+ah-h-gap
    cx, cy = window_center_target(area, size)
    preferred = {
        "info": (left, top), "temperatures": (right, top),
        "battery": (left, bottom), "fans": (right, bottom),
        "about": (cx, top),
    }.get(role, (cx, cy))
    # Kandidáty tvoří hrany dostupné pracovní plochy i již otevřených oken.
    # Pokud nelze vše umístit bez překrytí, nejdřív chráníme hlavní panel.
    xs, ys = {left, right, cx, preferred[0]}, {top, bottom, cy, preferred[1]}
    obstacles = tuple(others) + ((main_rect,) if main_rect else ())
    for x, y, ow, oh in obstacles:
        xs.update((x, x-w-gap, x+ow+gap, x+ow-w))
        ys.update((y, y-h-gap, y+oh+gap, y+oh-h))
    candidates = {clamp_window_position(area, size, (x, y), gap) for x in xs for y in ys}
    def score(point):
        rect = (*point, w, h)
        main_overlap = overlap_area(rect, main_rect) if main_rect else 0
        secondary_overlap = sum(overlap_area(rect, item) for item in others)
        distance = abs(point[0]-preferred[0])+abs(point[1]-preferred[1])
        return (main_overlap, secondary_overlap, distance, point)
    return min(candidates, key=score)


def layout_file_path():
    root = os.environ.get("XDG_CONFIG_HOME", "")
    if not os.path.isabs(root):
        root = os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(root, "g15-control-center", "window-layout.json")


def load_window_layout(path):
    try:
        with open(path, encoding="utf-8") as file:
            content = json.loads(file.read(8192))
        if not isinstance(content, dict):
            return {}
        result = {}
        for role, rect in content.items():
            if role in LAYOUT_KEYS and isinstance(rect, list) and len(rect) == 4:
                if all(type(value) is int for value in rect):
                    x, y, w, h = rect
                    if abs(x) <= 100000 and abs(y) <= 100000 and 100 <= w <= 20000 and 100 <= h <= 20000:
                        result[role] = tuple(rect)
        return result
    except (OSError, ValueError, TypeError):
        return {}


def save_window_layout(path, layouts):
    # Jen souřadnice, nikoliv identifikátory hardwaru; atomický zápis pouze při změně.
    if load_window_layout(path) == layouts:
        return True
    folder = os.path.dirname(path)
    tmp = None
    try:
        os.makedirs(folder, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as file:
            tmp = file.name
            json.dump(layouts, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(tmp, path)
        return True
    except OSError:
        return False
    finally:
        if tmp is not None and os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


class WindowLayout:
    # Výchozí velikosti v logických pixelech. Výška -1 = přirozený obsah.
    defaults = {"info": (530, 560, .54), "temperatures": (530, 560, .54),
                "battery": (490, -1, .41), "fans": (490, -1, .41),
                "about": (530, 220, .22), "apps": (540, 620, .65), "disks": (600, 590, .65), "preferences": (510, 690, .78)}

    def __init__(self, display):
        self.display = display
        self.entries = {}
        self.path = layout_file_path()
        self.saved = load_window_layout(self.path)
        self.wmctrl = shutil.which("wmctrl")
        self.x11 = None
        try:
            gi.require_version("GdkX11", "4.0")
            from gi.repository import GdkX11
            if isinstance(display, GdkX11.X11Display):
                self.x11 = GdkX11
        except (ImportError, ValueError, AttributeError):
            pass
        self.enabled = bool(self.wmctrl and self.x11)
        self.last_save_ok = True
        self.pending = []
        self.closing = False

    def register(self, role, win, content, scroll=None):
        entry = {"win": win, "content": content, "scroll": scroll,
                 "generation": 0, "placing": False, "queued": False,
                 "running": False, "deadline": False, "target": None,
                 "size": None, "checks": 0, "attempts": 0, "last": None,
                 "manual": False, "track": 0, "requires_active": False}
        self.entries[role] = entry
        # Životní cyklus funguje i na Waylandu bez wmctrl.
        if role == "main":
            win.connect("close-request", self.close_main)
        else:
            win.connect("close-request", lambda *_: self.close_secondary(role))
        if not self.enabled:
            return
        win.connect("map", lambda *_: self.schedule(role))
        win.connect("notify::is-active", lambda *_: self.schedule(role))
        win.connect("realize", lambda w: self.connect_surface(role, w))

    def connect_surface(self, role, win):
        surface = win.get_surface()
        if surface is not None:
            surface.connect("notify::state", lambda *_: self.schedule(role))

    def xid(self, entry):
        try:
            surface = entry["win"].get_surface()
            return int(self.x11.X11Surface.get_xid(surface)) if surface is not None else None
        except (AttributeError, TypeError, ValueError, RuntimeError):
            return None

    def monitor(self, role="main"):
        # Vedlejší okna se přednostně rozmístí na monitoru hlavního panelu.
        try:
            for key in ("main", role):
                entry = self.entries.get(key)
                if entry:
                    surface = entry["win"].get_surface()
                    if surface is not None:
                        monitor = self.display.get_monitor_at_surface(surface)
                        if monitor is not None:
                            return monitor
            monitors = self.display.get_monitors()
            return monitors.get_item(0) if monitors.get_n_items() else None
        except (AttributeError, RuntimeError):
            return None

    @staticmethod
    def monitor_rect(monitor, work=False):
        geometry = monitor.get_geometry()
        if work:
            try:
                area = monitor.get_workarea()
                if area.width > 0 and area.height > 0:
                    geometry = area
            except (AttributeError, TypeError, RuntimeError):
                # Wayland / jiná verze GDK: malá rezerva pro systémovou lištu.
                return (geometry.x+12, geometry.y+12,
                        max(1, geometry.width-24), max(1, geometry.height-60))
        return geometry.x, geometry.y, geometry.width, geometry.height

    def areas(self, role):
        monitor = self.monitor(role)
        if monitor is None:
            return None
        # X11 souřadnice wmctrl jsou fyzické pixely.
        rect = self.monitor_rect(monitor)
        work = self.monitor_rect(monitor, True)
        if self.enabled and work == rect:
            # Některé správce oken pracovní plochu neposkytují.
            x, y, w, h = rect
            work = (x+8, y+8, max(1,w-16), max(1,h-48))
        scale = max(1, monitor.get_scale_factor())
        # Uloženou polohu na dalším stále připojeném monitoru zachováme.
        saved = self.saved.get(role)
        if role != "main" and saved and self.enabled:
            monitors = self.display.get_monitors()
            candidates = []
            for index in range(monitors.get_n_items()):
                other = monitors.get_item(index)
                other_scale = max(1, other.get_scale_factor())
                other_rect = tuple(v*other_scale for v in self.monitor_rect(other))
                area = overlap_area(saved, other_rect)
                if area >= min(saved[2],100)*min(saved[3],100):
                    candidates.append((area, other, other_scale))
            if candidates:
                _, monitor, scale = max(candidates, key=lambda item: item[0])
                rect = self.monitor_rect(monitor)
                work = self.monitor_rect(monitor, True)
        return (tuple(v*scale for v in rect), tuple(v*scale for v in work), scale)

    def prepare_size(self, role):
        entry = self.entries[role]
        win, scroll = entry["win"], entry["scroll"]
        monitor = self.areas(role)
        aw, ah, scale = (monitor[1][2], monitor[1][3], monitor[2]) if monitor else (1280, 900, 1)
        aw, ah = aw // scale, ah // scale
        width, height, ratio = self.defaults[role]
        saved = self.saved.get(role)
        if saved and self.enabled:
            width, height = saved[2] // scale, saved[3] // scale
        else:
            limit = max(140, int(ah*ratio)-6)
            if height > 0:
                height = min(height, limit)
            if scroll is not None:
                # Za běžných rozměrů se vejdou dvě okna nad sebe.
                scroll.set_max_content_height(max(56, limit-116))
        if scroll is not None:
            scroll.set_propagate_natural_height(not bool(saved and self.enabled))
        win.set_default_size(min(width, max(100, aw-20)),
                             min(height, max(100, ah-20)) if height > 0 else -1)

    def open(self, role):
        if self.closing:
            return
        entry = self.entries[role]
        if entry["win"].get_visible():
            entry["win"].unminimize()
            entry["win"].present()
            return
        if not any(key == role for key, _ in self.pending):
            self.pending.append((role, False))
        self.drain()

    def drain(self):
        # Jedna operace rozmístění v danou chvíli. Nepracujeme se starými
        # pozicemi oken, která dosud čekají na nové umístění po resetu.
        if self.closing or not self.pending:
            return False
        if any(entry["placing"] and (role != "main" or self.eligible(entry))
               for role, entry in self.entries.items()):
            return False
        role, resetting = self.pending.pop(0)
        entry = self.entries[role]
        self.prepare_size(role)
        self.begin(role)
        if not resetting:
            entry["win"].present()
        self.schedule(role)
        if self.enabled and not entry["deadline"]:
            entry["deadline"] = True
            GLib.timeout_add(2600, self.watchdog, role, entry["generation"])
        if not self.enabled:
            GLib.idle_add(self.drain)
        return False

    def start_main(self, minimized):
        entry = self.entries["main"]
        self.begin("main", requires_active=minimized)
        if minimized:
            entry["win"].minimize()
            entry["win"].set_visible(True)
        else:
            entry["win"].present()
        self.schedule("main")

    def begin(self, role, requires_active=False):
        entry = self.entries[role]
        entry.update(generation=entry["generation"]+1, placing=self.enabled,
                     queued=False, running=False, deadline=False, target=None,
                     size=None, checks=0, attempts=0,
                     requires_active=requires_active)
        # Nikdy nemapujeme průhlednou kopii obsahu; GTK a kompozitor
        # dostanou od prvního snímku skutečný panel.

    @staticmethod
    def valid(entry, generation):
        return entry["placing"] and entry["generation"] == generation

    def eligible(self, entry):
        if not entry["win"].get_mapped():
            return False
        surface = entry["win"].get_surface()
        if surface is None or surface.get_state() & Gdk.ToplevelState.MINIMIZED:
            return False
        return not entry["requires_active"] or entry["win"].is_active()

    def schedule(self, role):
        entry = self.entries[role]
        if not entry["placing"] or entry["queued"] or entry["running"] or not self.eligible(entry):
            return
        generation = entry["generation"]
        if not entry["deadline"]:
            entry["deadline"] = True
            GLib.timeout_add(2600, self.watchdog, role, generation)
        entry["queued"] = True
        GLib.timeout_add(40 if entry["attempts"] == 0 else 85, self.probe, role, generation)

    def watchdog(self, role, generation):
        entry = self.entries[role]
        if self.valid(entry, generation):
            if self.eligible(entry):
                self.finish(role, generation)
            else:
                entry["deadline"] = False
                if role != "main":
                    self.finish(role, generation)
        return False

    def probe(self, role, generation):
        entry = self.entries[role]
        if not self.valid(entry, generation):
            return False
        entry["queued"] = False
        if not self.eligible(entry):
            return False
        xid = self.xid(entry)
        monitor = self.areas(role)
        if not xid or not monitor or entry["attempts"] >= 10:
            self.finish(role, generation)
            return False
        entry["attempts"] += 1
        entry["running"] = True
        def worker():
            rects = window_geometries(command_text([self.wmctrl, "-lG"], timeout=.65))
            GLib.idle_add(self.after_probe, role, generation, xid, monitor, rects)
        threading.Thread(target=worker, daemon=True).start()
        return False

    def after_probe(self, role, generation, xid, monitor, rects):
        entry = self.entries[role]
        if not self.valid(entry, generation):
            return False
        entry["running"] = False
        if not self.eligible(entry):
            return False
        actual = rects.get(xid)
        if actual is None:
            self.schedule(role)
            return False
        screen, work, scale = monitor
        size = actual[2:]
        if entry["target"] is None or entry["size"] != size:
            entry["size"] = size
            if role == "main":
                target = clamp_window_position(work, size, window_center_target(screen, size))
            elif role in self.saved:
                target = clamp_window_position(work, size, self.saved[role][:2], 8)
            else:
                main = None
                others = []
                waiting = {key for key, _ in self.pending}
                for key, other in self.entries.items():
                    if (key == role or key in waiting or not other["win"].get_visible()
                            or not other["win"].get_mapped()):
                        continue
                    if other["placing"] and other["target"] and other["size"]:
                        rect = (*other["target"], *other["size"])
                    else:
                        rect = rects.get(self.xid(other))
                    if key == "main":
                        main = rect
                    elif rect:
                        others.append(rect)
                target = choose_window_position(work, size, role, main, others, gap=10*scale)
            entry["target"] = target
            entry["checks"] = 0

        target = entry["target"]
        at_target = abs(actual[0]-target[0]) <= 8 and abs(actual[1]-target[1]) <= 8
        entry["last"] = actual
        if at_target:
            entry["checks"] += 1
            if entry["checks"] >= 2:
                self.finish(role, generation)
            else:
                self.schedule(role)
            return False
        entry["checks"] = 0
        entry["running"] = True
        def worker():
            # Zrušený požadavek (ruční přesun/zavření) už nikdy neopakujeme.
            if self.valid(entry, generation):
                command_text([self.wmctrl, "-ir", hex(xid), "-e",
                              f"0,{target[0]},{target[1]},-1,-1"], timeout=.65)
            GLib.idle_add(self.after_move, role, generation)
        threading.Thread(target=worker, daemon=True).start()
        return False

    def after_move(self, role, generation):
        entry = self.entries[role]
        if self.valid(entry, generation):
            entry["running"] = False
            self.schedule(role)
        return False

    def finish(self, role, generation=None):
        entry = self.entries[role]
        if generation is not None and not self.valid(entry, generation):
            return
        entry.update(placing=False, queued=False, running=False, deadline=False)
        if self.pending and not self.closing:
            GLib.idle_add(self.drain)

    def manual_move(self, role, resize=False):
        entry = self.entries.get(role)
        if not entry:
            return
        if resize and entry["scroll"] is not None:
            entry["scroll"].set_propagate_natural_height(False)
        if self.enabled:
            self.pending = [(key, reset) for key, reset in self.pending if key != role]
            self.finish(role)
            if role != "main":
                entry["manual"] = True
                entry["track"] += 1
                token = entry["track"]
                # Jeden zápis po ustálení ručně přemístěného okna, žádné
                # pravidelné zápisy na disk při běžném monitorování.
                GLib.timeout_add(700, self.track_probe, role, token, 0, entry["last"], 0)

    def track_probe(self, role, token, count, previous, stable):
        entry = self.entries[role]
        if token != entry["track"] or not entry["manual"] or not entry["win"].get_visible():
            return False
        xid = self.xid(entry)
        if not xid:
            return False
        def worker():
            rect = window_geometries(command_text([self.wmctrl, "-lG"], timeout=.65)).get(xid)
            GLib.idle_add(self.track_result, role, token, count, previous, stable, rect)
        threading.Thread(target=worker, daemon=True).start()
        return False

    def track_result(self, role, token, count, previous, stable, actual):
        entry = self.entries[role]
        if token != entry["track"] or not entry["manual"] or not entry["win"].get_visible():
            return False
        stable = stable+1 if actual is not None and actual == previous else 0
        if actual is not None and stable >= 2 and actual != entry["last"]:
            entry["last"] = actual
            self.saved[role] = actual
            self.last_save_ok = save_window_layout(self.path, self.saved)
        elif count < 10:
            GLib.timeout_add(700, self.track_probe, role, token, count+1, actual, stable)
        return False

    def capture(self, roles):
        if not self.enabled:
            return
        wanted = [role for role in roles if self.entries[role]["manual"]
                  and self.entries[role]["win"].get_visible()]
        if not wanted:
            return
        # Před zavřením máme ještě platné X11 ID a jeho skutečnou geometrii.
        rects = window_geometries(command_text([self.wmctrl, "-lG"], timeout=.4))
        changed = False
        for role in wanted:
            entry = self.entries[role]
            rect = rects.get(self.xid(entry))
            if rect is not None and self.saved.get(role) != rect:
                self.saved[role] = rect
                changed = True
            entry["track"] += 1
        if changed:
            self.last_save_ok = save_window_layout(self.path, self.saved)

    def close_secondary(self, role):
        self.pending = [(key, reset) for key, reset in self.pending if key != role]
        self.capture((role,))
        self.finish(role)
        return False  # původní hide-on-close

    def close_main(self, *_):
        self.closing = True
        self.pending.clear()
        self.capture(tuple(role for role in self.entries if role != "main"))
        for role, entry in self.entries.items():
            self.finish(role)
            if role != "main":
                entry["win"].set_visible(False)
                entry["win"].destroy()
        return False

    def reset(self):
        self.saved.clear()
        self.last_save_ok = save_window_layout(self.path, self.saved)
        queued = {key for key, _ in self.pending}
        self.pending.clear()
        for role, entry in self.entries.items():
            entry["manual"] = False
            entry["track"] += 1
            self.finish(role)
        for role in LAYOUT_KEYS:
            entry = self.entries[role]
            if entry["win"].get_visible():
                self.pending.append((role, True))
            elif role in queued:
                self.pending.append((role, False))
        if self.enabled:
            self.begin("main")
            self.schedule("main")
        else:
            self.drain()
        # Ponecháme existující okna namapovaná, žádné znovuvykreslení
        # průhledného obsahu při jejich skrývání a následném otevření.
        return self.last_save_ok


def read_protected_serial():
    # Ověření provádí Polkit; aplikace heslo nikdy nečte ani neukládá.
    pkexec = "/usr/bin/pkexec"
    if not os.access(pkexec, os.X_OK):
        return None, "Systémové ověření Polkit není dostupné."
    source = "/sys/class/dmi/id/product_serial"
    if os.path.isfile(source) and os.path.isfile("/usr/bin/cat"):
        args = ["/usr/bin/cat", source]
    else:
        dmidecode = next((path for path in ("/usr/sbin/dmidecode", "/usr/bin/dmidecode")
                         if os.access(path, os.X_OK)), None)
        if not dmidecode:
            return None, "Systém neposkytuje soubor ani nástroj se sériovým číslem."
        args = [dmidecode, "-s", "system-serial-number"]
    try:
        result = subprocess.run([pkexec, "--disable-internal-agent", *args],
                                stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, errors="replace", timeout=90, check=False)
    except subprocess.TimeoutExpired:
        return None, "Čas pro ověření oprávnění vypršel."
    except OSError:
        return None, "Systémové ověření se nepodařilo spustit."
    if result.returncode == 126:
        return None, "Ověření bylo zrušeno."
    if result.returncode == 127:
        return None, "Oprávnění nebylo uděleno nebo ověření není dostupné."
    if result.returncode != 0:
        return None, f"Systém číslo neposkytl (chyba {result.returncode})."
    serial = result.stdout.strip()
    if (not serial or len(serial) > 160 or not serial.isprintable()
            or serial.casefold() in {"none", "unknown", "not specified", "default string",
                                     "to be filled by o.e.m.", "system serial number",
                                     "not available", "0"}):
        return None, "Firmware neposkytl platné sériové číslo."
    return serial, None



# V50 – pouze rozhraní; překlad nesmí měnit systémová data ani příkazy.
UI_TRANSLATIONS = {
    'Zobrazit panel': 'Show panel',
    'Skrýt panel': 'Hide panel',
    'Ukončit program': 'Quit application',
    'Skrýt do oznamovací oblasti': 'Hide to notification area',
    'Oznamovací oblast není dostupná': 'Notification area is unavailable',
    'Registrace ikony potvrzena.': 'Tray icon registration confirmed.',
    'Čekám na potvrzení registrace ikony.': 'Waiting for tray icon registration.',
    'Oznamovací oblast není dostupná.': 'Notification area is unavailable.',
    'Panel skryt do oznamovací oblasti.': 'Panel hidden in the notification area.',
    'Nejdříve zavřete otevřený dialog.': 'Close the open dialog first.',
    'Schování panelu nebylo potvrzeno.': 'Panel hiding was not confirmed.',
    'Editor Pythonu': 'Python editor',
    'Programátorský editor': 'Code editor',
    'Hexadecimální editor': 'Hex editor',
    'Terminál': 'Terminal',
    'Příkazová řádka': 'Command line',
    'Kalkulačka': 'Calculator',
    'Bluefish – HTML, CSS a JavaScript': 'Bluefish – HTML, CSS and JavaScript',
    'Vektorová grafika SVG': 'SVG vector graphics',
    'Úprava rastrové grafiky': 'Raster image editing',
    'Barvy': 'Colors',
    'Gpick – výběr barev HEX a RGB': 'Gpick – HEX and RGB color picker',
    'Pravítko': 'Ruler',
    'KRuler – měření na obrazovce': 'KRuler – on-screen ruler',
    'Porovnání souborů a zdrojového kódu': 'Compare files and source code',
    'Správa a prohlížení repozitáře Git': 'Manage and browse Git repositories',
    'Model neposkytnut ovladačem': 'Model not reported by driver',
    'Bez aktivního ovladače': 'No active driver',
    'Kapacita nedostupná': 'Capacity unavailable',
    'Model nedostupný': 'Model unavailable',
    'Nedostupné': 'Unavailable',
    'Nedostupná': 'Unavailable',
    'Stav SMART': 'SMART status',
    'SMART bez hlášeného selhání': 'SMART reports no failure',
    'SMART hlásí selhání': 'SMART reports failure',
    'Teplota SMART': 'SMART temperature',
    'Provozní hodiny': 'Power-on hours',
    'Celková doba provozu': 'Total power-on time',
    'Počet zapnutí': 'Power cycles',
    'Odhad využité životnosti NVMe': 'Estimated NVMe endurance used',
    'Odhad zbývající životnosti NVMe': 'Estimated NVMe endurance remaining',
    'Dostupná rezervní kapacita': 'Available spare capacity',
    'Celkem přečteno': 'Total read',
    'Celkem zapsáno': 'Total written',
    'Nekorektní vypnutí': 'Unsafe shutdowns',
    'Chyby integrity dat': 'Data integrity errors',
    'Záznamy v protokolu chyb': 'Error log entries',
    'Kritické varování NVMe': 'NVMe critical warning',
    'Doba nad varovnou teplotou': 'Time above warning temperature',
    'Doba nad kritickou teplotou': 'Time above critical temperature',
    'Význam protokolu chyb': 'Error log meaning',
    'Záznamy mohou zahrnovat i odmítnuté příkazy; nejde o totéž co chyby integrity dat.': 'Entries may include rejected commands; they are not the same as data integrity errors.',
    'Zbývající životnost': 'Remaining endurance',
    'Nedostupné – závisí na výrobci a modelu': 'Unavailable – depends on manufacturer and model',
    'ATA {} – {} (raw)': 'ATA {} – {} (raw)',
    'Přemapované sektory': 'Reallocated sectors',
    'Nahlášené neopravitelné chyby': 'Reported uncorrectable errors',
    'Čekající sektory': 'Pending sectors',
    'Neopravitelné sektory offline': 'Offline uncorrectable sectors',
    'Chyby rozhraní CRC': 'Interface CRC errors',
    'Návratový kód smartctl': 'smartctl exit code',
    '0 · čtení bez hlášené chyby': '0 · no read error reported',
    'chyba parametrů příkazu': 'invalid command arguments',
    'zařízení nelze otevřít nebo identifikovat': 'cannot open or identify device',
    'selhal některý diagnostický příkaz nebo kontrola dat': 'a diagnostic command or data check failed',
    'další varování specifická pro typ disku': 'other drive-specific warnings',
    'Upozornění smartctl': 'smartctl warning',
    'Návratový kód {}: {}. Samotný kód nemusí znamenat poruchu disku.': 'Exit code {}: {}. The code alone does not necessarily indicate drive failure.',
    'SMART není dostupný: zařízení, smartmontools nebo systémové ověření chybí.': 'SMART unavailable: missing device, smartmontools or system authorization.',
    'Vypršel čas pro ověření nebo čtení SMART.': 'SMART authorization or read timed out.',
    'Nástroj SMART se nepodařilo spustit.': 'Could not start SMART tool.',
    'Pomocník SMART nevrátil údaje. Ověřte jednorázovou instalaci a oprávnění nebo podporu disku.': 'SMART helper returned no data. Check its installation, authorization or drive support.',
    'SMART nelze přečíst – ověření bylo zrušeno, přístup odepřen nebo zařízení SMART neposkytuje.': 'Could not read SMART – authorization cancelled, access denied or device does not support SMART.',
    'Síť': 'Network',
    'stav nedostupný': 'status unavailable',
    'připojeno': 'connected',
    'odpojeno': 'disconnected',
    'Síťový adaptér': 'AC adapter',
    'Bezdrátové napájení': 'Wireless power',
    '{} (příslušenství)': '{} (accessory)',
    'Otáčky ventilátoru procesoru': 'CPU fan speed',
    'Otáčky ventilátoru grafiky': 'GPU fan speed',
    'Ventilátor {}': 'Fan {}',
    'Procesor (CPU)': 'Processor (CPU)',
    'Grafická karta (GPU)': 'Graphics (GPU)',
    'Ostatní ventilátory': 'Other fans',
    'Systémové ověření Polkit není dostupné.': 'Polkit authorization unavailable.',
    'Systém neposkytuje soubor ani nástroj se sériovým číslem.': 'System provides no serial-number file or tool.',
    'Čas pro ověření oprávnění vypršel.': 'Authorization timed out.',
    'Systémové ověření se nepodařilo spustit.': 'Could not start system authorization.',
    'Ověření bylo zrušeno.': 'Authorization cancelled.',
    'Oprávnění nebylo uděleno nebo ověření není dostupné.': 'Authorization denied or unavailable.',
    'Systém číslo neposkytl (chyba {}).': 'System did not return a serial number (error {}).',
    'Firmware neposkytl platné sériové číslo.': 'Firmware did not return a valid serial number.',
    'Podrž a táhni pro přesunutí lišty': 'Hold and drag to move the panel',
    'Zavřít Dejmon Control Center': 'Close Dejmon Control Center',
    'Kopírovat': 'Copy',
    'Vybrat vše': 'Select all',
    'Kopírování selhalo – zkusit znovu': 'Copy failed – retry',
    'Skryto – sériové číslo se hromadně nekopíruje': 'Hidden – serial number excluded from bulk copy',
    'Podrž a táhni pro přesunutí okna': 'Hold and drag to move the window',
    'Zavřít toto okno': 'Close this window',
    'Podrž levé tlačítko a táhni pro změnu velikosti okna': 'Hold left mouse button and drag to resize',
    'Kopírovat vše': 'Copy all',
    'Zkopírovat všechny údaje tohoto okna, kromě chráněného sériového čísla': 'Copy all data in this window except the protected serial number',
    'Zkopírováno': 'Copied',
    'Kopírování selhalo': 'Copy failed',
    'Systém': 'System',
    'Informace o počítači a systému': 'Computer and system information',
    'DCC – Informace o systému': 'DCC – System information',
    'INFORMACE O SYSTÉMU': 'SYSTEM INFORMATION',
    'Zobrazit': 'Reveal',
    'Zobrazit sériové číslo po systémovém ověření': 'Reveal serial number after system authorization',
    '{} dostupných měření': '{} available readings',
    '{} snímačů otáček': '{} speed sensors',
    'Žádná dostupná baterie': 'No battery available',
    'POČÍTAČ': 'COMPUTER',
    'Výrobce': 'Manufacturer',
    'Model notebooku': 'Laptop model',
    'Sériové číslo (Service Tag)': 'Serial number (Service Tag)',
    'Základní deska': 'Motherboard',
    'Verze BIOSu': 'BIOS version',
    'Datum BIOSu': 'BIOS date',
    'PROCESOR A GRAFIKA': 'CPU AND GRAPHICS',
    'Procesor': 'Processor',
    'Fyzická jádra CPU': 'Physical CPU cores',
    'Logická CPU vlákna': 'Logical CPU threads',
    'Grafické adaptéry': 'Graphics adapters',
    'Aktuální vytížení CPU': 'Current CPU usage',
    'PAMĚŤ A ÚLOŽIŠTĚ': 'MEMORY AND STORAGE',
    'Využití RAM': 'RAM usage',
    'Systémový souborový systém – volné místo': 'System filesystem – free space',
    'Rozpoznané fyzické disky': 'Detected physical drives',
    'SÍŤOVÝ HARDWARE': 'NETWORK HARDWARE',
    'Wi-Fi a fyzické síťové adaptéry': 'Wi-Fi and physical network adapters',
    'NAPÁJENÍ A SNÍMAČE': 'POWER AND SENSORS',
    'Rozpoznané baterie': 'Detected batteries',
    'Napájecí zdroje': 'Power supplies',
    'Teplotní senzory': 'Temperature sensors',
    'Ventilátory': 'Fans',
    'OPERAČNÍ SYSTÉM': 'OPERATING SYSTEM',
    'Distribuce': 'Distribution',
    'Kernel Linux': 'Linux kernel',
    'Architektura': 'Architecture',
    'Název počítače': 'Hostname',
    'Doba běhu systému': 'System uptime',
    'Skryto': 'Hidden',
    'Čekám na ověření…': 'Waiting for authorization…',
    'Skrýt': 'Hide',
    'Zkusit znovu': 'Retry',
    'Neznámý systém': 'Unknown system',
    'Měřím…': 'Measuring…',
    '{} GiB volných z {} GiB': '{} GiB free of {} GiB',
    'Načítám…': 'Loading…',
    'Připraveno · {}': 'Ready · {}',
    'nativní aplikace': 'native application',
    'Flatpak se nepodařilo ověřit': 'Could not verify Flatpak',
    'Chybí · balíček nyní nelze ověřit': 'Missing · package could not be verified',
    'Chybí · APT: {}': 'Missing · APT: {}',
    'Kliknutím zobrazíte možnost instalace.': 'Click to view installation options.',
    'Spustit': 'Launch',
    'Instalovat': 'Install',
    'Zjistit': 'Check',
    'Kontrolu se nepodařilo dokončit. Zkuste znovu.': 'Could not complete the check. Retry.',
    'Dostupné nástroje: {} / {}': 'Available tools: {} / {}',
    'Zjišťuji nainstalované aplikace…': 'Checking installed applications…',
    'Kontrola nedokončena': 'Check incomplete',
    'Zkuste znovu načíst dostupnost aplikací.': 'Retry the application availability check.',
    'Aplikace není dostupná': 'Application unavailable',
    '{} nebyla nalezena. Balíček {} se v místní nabídce APT nepodařilo ověřit. Lze použít správce softwaru distribuce a poté znovu načíst stav.': '{} was not found. Package {} could not be verified in the local APT catalog. Use your distribution software manager and refresh.',
    'Chybí aplikace: {}': 'Missing application: {}',
    'Balíček: {}': 'Package: {}',
    'Dostupná verze: {}': 'Available version: {}',
    'Instalace proběhne z nastavených repozitářů. APT zobrazí změny a vyžádá potvrzení.': 'Installation uses configured repositories. APT displays changes and asks for confirmation.',
    'Zrušit': 'Cancel',
    'Kopírovat příkaz': 'Copy command',
    'Instalovat v terminálu': 'Install in terminal',
    'Terminál nelze spustit': 'Could not launch terminal',
    'Program nelze spustit': 'Could not launch application',
    'Zjištěná aplikace se nespustila. Zkontrolujte instalaci.': 'The detected application did not launch. Check installation.',
    'Skripty': 'Scripts',
    'Otevřít složku pro stahování': 'Open downloads folder',
    'Vyber SVG': 'Select SVG',
    'Otevřít': 'Open',
    'SVG obrázky': 'SVG images',
    'Uložit jako PNG nebo PDF (podle přípony)': 'Save as PNG or PDF (by extension)',
    'Převést': 'Convert',
    'Neplatný formát': 'Invalid format',
    'Zadej název s příponou .png nebo .pdf.': 'Use a filename ending in .png or .pdf.',
    'Neplatný cíl': 'Invalid destination',
    'Zdrojový soubor nelze přepsat.': 'Cannot overwrite the source file.',
    'Převod se nezdařil.': 'Conversion failed.',
    'Převod dokončen': 'Conversion complete',
    'Převod se nepodařil': 'Conversion failed',
    'Převod SVG': 'Convert SVG',
    'Převod SVG na PNG nebo PDF': 'Convert SVG to PNG or PDF',
    'DCC – Dostupnost aplikací': 'DCC – Application availability',
    'DOSTUPNOST APLIKACÍ': 'APPLICATION AVAILABILITY',
    'Znovu načíst': 'Refresh',
    '✿ Ventilátory': '✿ Fans',
    'DCC – Ventilátory': 'DCC – Fans',
    'OTÁČKY VENTILÁTORŮ': 'FAN SPEEDS',
    'Načítám otáčky…': 'Reading fan speeds…',
    'mez ovladače s bezpečnostní rezervou': 'driver limit with safety margin',
    'výchozí ochranná hranice programu': 'default software protection threshold',
    'mez není dostupná': 'limit unavailable',
    'Červená od {} °C – {}': 'Red from {} °C – {}',
    'Ovladač neposkytuje teplotní mez.': 'Driver provides no temperature limit.',
    'Nejvyšší hlášená teplota procesoru': 'Highest reported CPU temperature',
    'Nejvyšší hlášená teplota grafiky': 'Highest reported GPU temperature',
    'Nejvyšší z dostupných teplotních snímačů': 'Highest available temperature reading',
    'Čitelné snímače otáček: {} / {} · aktualizace každé {} s': 'Readable fan sensors: {} / {} · refresh every {} s',
    'Ovladače neposkytují snímače otáček ventilátorů.': 'Drivers provide no fan speed sensors.',
    'Řízení BIOS': 'BIOS control',
    'Ventilátory řídí automaticky BIOS počítače.': 'Fans are controlled automatically by the computer BIOS.',
    'Vypnuto: řízení BIOS. Zapnuto: ruční řízení.': 'Off: BIOS control. On: manual control.',
    'Požadavek {} % pro oba ventilátory (boost {}; nikoliv přesné RPM).': 'Request {} % for both fans (boost {}; not exact RPM).',
    'Jemná regulace požadavku po 1 %. Potvrďte tlačítkem Použít.': 'Fine-tune the request in 1% steps. Confirm with Apply.',
    'Použít': 'Apply',
    'Nastavit zvolený požadavek na oba ventilátory': 'Apply the selected request to both fans',
    'Zvolená hodnota čeká na potvrzení tlačítkem Použít.': 'Selected value waiting for Apply.',
    'Nastavuji chlazení…': 'Setting cooling…',
    'Ochrana chlazení: {}. Přepínám na BIOS.': 'Cooling protection: {}. Switching to BIOS.',
    'Maximální požadavek neověřen.': 'Maximum request not verified.',
    'Ochrana chlazení: {}. BIOS převzal řízení.': 'Cooling protection: {}. BIOS has taken control.',
    'Ochrana chlazení: {}. BIOS nepotvrzen, nastaven požadavek 100 %. Pozastavte zátěž.': 'Cooling protection: {}. BIOS not confirmed, 100% requested. Pause workload.',
    'OCHRANA SELHALA: {}. Pozastavte zátěž! {}': 'PROTECTION FAILED: {}. Pause workload! {}',
    'Nastaven požadavek {} % · boost {} pro oba ventilátory.': 'Requested {}% · boost {} for both fans.',
    'Požadavek nelze ověřit nebo nastavení selhalo: {}': 'Could not verify request or setting failed: {}',
    'Hodnota se neshoduje.': 'Value mismatch.',
    'Ruční řízení aktivní.': 'Manual control active.',
    'Automatické řízení BIOS aktivní.': 'Automatic BIOS control active.',
    'Změnu režimu nelze ověřit: {}': 'Mode change could not be verified: {}',
    'Profil se neshoduje.': 'Profile mismatch.',
    'Ruční řízení': 'Manual control',
    'Ruční režim custom je aktivní.': 'Custom manual mode is active.',
    'Režim neověřen': 'Mode unverified',
    'Pouze měření': 'Monitoring only',
    'Testovací instalační balíček: pouze měření. Ruční regulaci aktivujeme až po ověření oprávnění.': 'Test installation package: monitoring only. Manual control requires verified authorization.',
    'Ruční řízení na tomto modelu není ověřené.': 'Manual control has not been verified for this model.',
    'Ruční režim nyní nelze zapnout: {}': 'Manual mode cannot be enabled now: {}',
    '♨ Teploty': '♨ Temperatures',
    'DCC – Teploty': 'DCC – Temperatures',
    'TEPLOTNÍ SENZORY': 'TEMPERATURE SENSORS',
    'Načítám senzory…': 'Reading sensors…',
    'Procesor – celý čip': 'Processor – package',
    'Jádro procesoru {}': 'CPU core {}',
    'Procesor – {}': 'Processor – {}',
    'Procesor – snímač Dell': 'Processor – Dell sensor',
    'Grafická karta – snímač Dell': 'Graphics – Dell sensor',
    'Operační paměť (RAM)': 'Memory (RAM)',
    'Paměť RAM – SODIMM': 'RAM – SODIMM',
    'Paměť RAM – SODIMM {}': 'RAM – SODIMM {}',
    'Napájení a ostatní': 'Power and other',
    'Nabíjecí obvod': 'Charging circuit',
    'Neidentifikované snímače Dell': 'Unidentified Dell sensors',
    'Snímač Dell {} – umístění neověřeno': 'Dell sensor {} – location unverified',
    'Souhrnná teplota SSD': 'SSD composite temperature',
    'Doplňkový snímač SSD – {}': 'Additional SSD sensor – {}',
    'Teplota disku – {}': 'Drive temperature – {}',
    'Baterie': 'Battery',
    'Teplota baterie – {}': 'Battery temperature – {}',
    'Teplota Wi-Fi modulu': 'Wi-Fi module temperature',
    'Grafická karta – {}': 'Graphics – {}',
    'Grafický snímač – {}': 'Graphics sensor – {}',
    'Ostatní snímače': 'Other sensors',
    'Snímač – {}': 'Sensor – {}',
    'Další teplotní zóny': 'Other thermal zones',
    'Teplotní zóna – {}': 'Thermal zone – {}',
    '{}: {} °C (ochranná mez {} °C)': '{}: {} °C (protection limit {} °C)',
    'měření CPU nebo GPU není dostupné': 'CPU or GPU temperature unavailable',
    'nelze ověřit profil ventilátorů': 'fan profile could not be verified',
    'Nalezeno senzorů: {} · aktualizace každé {} s': 'Sensors found: {} · refresh every {} s',
    'Žádné dostupné teplotní senzory v systému.': 'No temperature sensors available.',
    '▣ Baterie': '▣ Battery',
    'DCC – Baterie': 'DCC – Battery',
    'STAV BATERIE': 'BATTERY STATUS',
    'Načítám údaje…': 'Loading data…',
    'Kapacita a životnost': 'Capacity and health',
    'Aktuální nabití': 'Current charge',
    'Zdraví baterie': 'Battery health',
    'plná / původní kapacita': 'full / design capacity',
    'Počet nabíjecích cyklů': 'Charge cycles',
    'Provozní údaje': 'Operating data',
    'Teplota baterie': 'Battery temperature',
    'Aktuální odběr / výkon': 'Current power draw / power',
    'power_now nebo proud × napětí': 'power_now or current × voltage',
    'Napětí baterie': 'Battery voltage',
    'Nalezeno baterií: {}': 'Batteries found: {}',
    'Žádná dostupná baterie.': 'No battery available.',
    'Aktualizace každé {} s': 'Refresh every {} s',
    'Nabíjí se': 'Charging',
    'Vybíjí se': 'Discharging',
    'Plně nabitá': 'Fully charged',
    'Nenabíjí se': 'Not charging',
    'Neznámý stav': 'Unknown status',
    'DCC – Disky a SMART': 'DCC – Drives and SMART',
    'DISKY A SMART': 'DRIVES AND SMART',
    'Načítám disky…': 'Reading drives…',
    'SMART je jednorázové omezené čtení; může probudit disk. Bez opakovaného hesla po instalaci pomocníka; jinak systémové ověření. Neprovádí test ani opravu.': 'SMART is a limited one-time read and may wake a drive. No repeated password after helper installation; otherwise system authorization. Does not test or repair the drive.',
    'Znovu načíst disky': 'Refresh drives',
    'Chybí smartmontools': 'Missing smartmontools',
    'Volitelný nástroj pro čtení SMART. Instalaci potvrdíte v terminálu.': 'Optional SMART reading tool. Confirm installation in the terminal.',
    'Čtu SMART… případně potvrďte systémové ověření.': 'Reading SMART… confirm system authorization if prompted.',
    'Ponecháno měření z {}': 'Retaining reading from {}',
    'Načteno SMART': 'SMART read',
    'Disk se změnil. Znovu načtěte seznam disků.': 'Drive changed. Refresh drive list.',
    'Disk se během měření změnil. Znovu načtěte seznam disků.': 'Drive changed during the read. Refresh drive list.',
    'SMART se nepodařilo zpracovat.': 'Could not process SMART data.',
    'Načítám fyzické disky a připojené souborové systémy…': 'Reading physical drives and mounted filesystems…',
    'Inventář lsblk není dostupný. Předchozí výpis zůstává; nemusí být aktuální.': 'lsblk inventory unavailable. The previous listing is retained and may be outdated.',
    'Nalezeno disků: {} · načteno {}': 'Drives found: {} · read at {}',
    'Systémový disk (obsahuje zjištěný /)': 'System drive (contains detected /)',
    'Další disk (dle lsblk)': 'Other drive (according to lsblk)',
    'Systémový disk nelze určit': 'System drive could not be identified',
    'Teploty ze senzorů: {}': 'Sensor temperatures: {}',
    'Composite · varovná mez: {} · kritická mez: {} (hwmon)': 'Composite · warning limit: {} · critical limit: {} (hwmon)',
    'Žádný zjištěný připojený souborový systém; obsazenost neznámá.': 'No mounted filesystem detected; usage unknown.',
    'souborový systém': 'filesystem',
    'Využito {} / {} GiB ({} %) · dostupné {} GiB': 'Used {} / {} GiB ({} %) · available {} GiB',
    'Obsazenost nedostupná.': 'Usage unavailable.',
    'SMART zatím nenačten.': 'SMART not yet read.',
    'Načíst SMART': 'Read SMART',
    'Nabídnout instalaci smartmontools': 'Offer smartmontools installation',
    'Uloženo v paměti · SMART z {}': 'Cached · SMART from {}',
    'Obsazenost patří souborovým systémům, nikoli celému fyzickému disku. U sdílených svazků se údaje mohou opakovat; RAID, Btrfs a podobné konfigurace nemusí být úplně přiřazeny.': 'Usage refers to filesystems, not entire physical drives. Shared volumes may repeat; RAID, Btrfs and similar configurations may not be fully mapped.',
    'Podrobná diagnostika disků': 'Detailed drive diagnostics',
    'DCC – O programu': 'DCC – About',
    'O PROGRAMU': 'ABOUT',
    'DCC – Přizpůsobení panelu': 'DCC – Panel customization',
    'Kontakt na autora': 'Contact the author',
    'Nezávislý projekt': 'Independent project',
    'Dejmon Control Center (DCC) není vytvořen, podporován ani schválen společností Dell. Označení Dell slouží pouze k identifikaci kompatibilního hardwaru.': 'Dejmon Control Center (DCC) is not created, supported or endorsed by Dell. The Dell name is used solely to identify compatible hardware.',
    'Monitorování počítače, chlazení a rychlý přístup k nástrojům v Linuxu.': 'Computer monitoring, cooling and quick access to Linux tools.',
    'Autor projektu': 'Project author',
    'Miroslav Fotyi (Dejmon) – návrh, požadavky a testování. © 2026 Miroslav Fotyi (Dejmon).': 'Miroslav Fotyi (Dejmon) – design, requirements and testing. © 2026 Miroslav Fotyi (Dejmon).',
    'Autorské označení': 'Attribution',
    'Svobodný software GNU GPL v3.0. Použití, úpravy a šíření podle GPL v3, včetně komerčního použití. Úplná licence: COPYING.': 'Free software under GNU GPL v3.0. Use, modification and distribution under GPL v3, including commercial use. Full license: COPYING.',
    'Společný vývoj': 'Joint development',
    'Vývoj ve spolupráci s ChatGPT – návrh, programování a úpravy. Vývoj zahájen v roce 2026.': 'Developed in collaboration with ChatGPT – design, programming and improvements. Development began in 2026.',
    'Kompatibilita': 'Compatibility',
    'Neoficiální nástroj. Automaticky rozpoznává hardware poskytovaný ovladači Linuxu. Ruční regulace je ověřována pro Dell G15 5530; na dalších modelech pouze dostupné měření. Ochrana teplot funguje jen při běhu hlavního programu. Zavřením se nastavení nemění.': 'Unofficial tool. Automatically detects hardware exposed by Linux drivers. Manual control is being verified for Dell G15 5530; other models support available monitoring only. Thermal protection works only while the main program is running. Closing does not change settings.',
    '⚙ Nastavení': '⚙ Settings',
    'PRŮHLEDNOST LIŠTY': 'PANEL OPACITY',
    'INTERVAL ZOBRAZENÍ': 'DISPLAY INTERVAL',
    'Výchozí': 'Default',
    'Výchozí: teploty a ventilátory 2 s, baterie a systém 5 s.': 'Default: temperatures and fans 2 s, battery and system 5 s.',
    'Ochranná kontrola: stále 2 s': 'Protection check: always 2 s',
    'Inventář hardwaru má vlastní interval. SMART se čte jen na vyžádání.': 'Hardware inventory has its own interval. SMART is read on demand only.',
    'Interval měření': 'Measurement interval',
    'Nastavení se nepodařilo uložit.': 'Could not save settings.',
    'Disky a SMART': 'Drives and SMART',
    'Obnovit výchozí rozmístění': 'Restore default window layout',
    'Zapomenout ručně nastavené rozměry a polohy oken': 'Forget manually set window sizes and positions',
    'Nastavení oken': 'Window settings',
    'Uložené rozmístění se nepodařilo přepsat.': 'Could not overwrite saved layout.',
    'Dostupnost aplikací': 'Application availability',
    'ⓘ O programu': 'ⓘ About',
    'Přizpůsobení panelu': 'Customize panel',
    'PŘIZPŮSOBENÍ PANELU': 'CUSTOMIZE PANEL',
    'Jazyk rozhraní': 'Interface language',
    'Zobrazované pracovní nástroje': 'Visible work tools',
    'Systém, chlazení, teploty, baterie a nastavení zůstávají vždy dostupné.': 'System, cooling, temperatures, battery and settings remain available.',
    'Obnovit výchozí': 'Restore defaults',
    'Uložit nastavení': 'Save settings',
    'Nastavení uloženo.': 'Settings saved.',
    'Jazyk se změní po příštím spuštění programu.': 'Language changes on the next program start.',
    'Kontrola systému a závislostí': 'System and dependency check',
    'ZÁKLADNÍ SOUČÁSTI': 'CORE COMPONENTS',
    'VOLITELNÉ SOUČÁSTI A OVLADAČE': 'OPTIONAL COMPONENTS AND DRIVERS',
    'Dostupné': 'Available',
    'Nenalezeno': 'Not found',
    'Přítomno · oprávnění neověřena': 'Present · permissions unverified',
    'Nepoužívá se v této relaci': 'Not used in this session',
    'Neověřeno': 'Unverified',
    'Kontrola pouze čte stav, nic automaticky neinstaluje.': 'The check reads status only; it installs nothing automatically.',
    'Základní funkce': 'Core features',
    'Rozšířené informace o PCI': 'Extended PCI information',
    'Přehled disků': 'Drive inventory',
    'Otevírání složek': 'Open folders',
    'Uživatelské složky': 'User directories',
    'Rozmístění oken X11': 'X11 window placement',
    'Systémové ověřování': 'System authorization',
    'Instalace aplikací z APT': 'Install applications from APT',
    'Podpora Flatpak': 'Flatpak support',
    'Čtení SMART': 'SMART reading',
    'Pomocník SMART': 'SMART helper',
    'Pomocníci ručního řízení G15': 'G15 manual control helpers',
    'Dostupné snímače hwmon': 'Available hwmon sensors',
    'Kontrola se nezdařila.': 'Check failed.',
    'USB úložiště – typ neověřen': 'USB storage – media type unverified',
    'SMART bez hlášeného selhání – pouze kontrola atributů': 'SMART reports no failure – attribute check only',
    'Rozhraní SMART': 'SMART interface',
    'Typ média podle SMART': 'Media type reported by SMART',
    'Jmenovité otáčky disku': 'Nominal disk rotation rate',
    'Omezení SMART': 'SMART limitations',
    'Převodník nevrátil úplnou odpověď ATA; výsledek vychází z kontroly atributů.': 'The bridge did not return a complete ATA response; result is based on attribute checks.',
    'Vyřazené bloky': 'Retired blocks',
    'Neočekávané výpadky napájení': 'Unexpected power losses',
    'Nouzová zatažení hlav': 'Emergency head retracts',
    'Počet rozběhů a zastavení': 'Start/stop count',
    'Záznamy snímače otřesů': 'G-sense event count',
    'Cykly parkování hlav': 'Head load cycles',
    'Chyby více zón': 'Multi-zone errors',
    'Chyby programování NAND': 'NAND program errors',
    'Chyby mazání NAND': 'NAND erase errors',
    'Události přemapování': 'Reallocation events',
    'Atribut výrobce': 'Vendor-specific attribute',
    'ATA 231 – normalizovaná hodnota výrobce': 'ATA 231 – vendor normalized value',
    'USB převodník není ověřen pro SMART. Podporu SMART nelze potvrdit; nejde o důkaz poruchy disku.': 'USB bridge not verified for SMART. SMART support could not be confirmed; this does not demonstrate drive failure.',
    'Ověřený převodník SAT neposkytl údaje SMART. Může jít o omezení převodníku nebo disku.': 'Verified SAT bridge did not provide SMART data. This may be a bridge or drive limitation.',
    'Zařízení neposkytlo údaje SMART. Podporu nebo stav disku nelze potvrdit.': 'No SMART data returned. Support or drive health cannot be confirmed.',
    'Starší pomocník SMART nevrátil údaje. Pro diagnostiku USB je k dispozici pomocník V52.': 'Older SMART helper returned no data. Helper V52 is available for USB diagnostics.',
    'Model disku podle SMART': 'Drive model reported by SMART',
    'Teplotní snímač {} (SMART)': 'Temperature Sensor {} (SMART)',
    'Disk odpojen nebo změněn. Obnovte seznam disků.': 'Drive disconnected or changed. Refresh the drive list.',
    'Graphene / PyGObject': 'Graphene / PyGObject',
    'Ověřený převodník JMicron neposkytl údaje NVMe SMART. Podporu nebo stav disku nelze potvrdit.': 'The verified JMicron bridge did not return NVMe SMART data. Support or drive health cannot be confirmed.',
    'USB SMART nebylo rozpoznáno starším pomocníkem. Pro ověřený převodník JMicron nainstalujte pomocníka V52.': 'The older helper did not recognize USB SMART. Install helper V52 for the verified JMicron bridge.',
}
UI_PATTERNS = tuple(
    (re.compile(re.escape(key).replace(r"\{\}", "(.+?)"), re.DOTALL), value)
    for key, value in sorted(UI_TRANSLATIONS.items(), key=lambda item: -len(item[0]))
    if "{}" in key
)

def translate_ui(message, language="cs", depth=0):
    if language != "en" or not isinstance(message, str) or not message or depth > 5:
        return message
    if message in UI_TRANSLATIONS:
        return UI_TRANSLATIONS[message]
    # Bez zbytečných regulárních výrazů pro běžné číselné hodnoty a názvy.
    if not re.search(r"[ěščřžýáíéůúťďňĚŠČŘŽÝÁÍÉŮÚŤĎŇ]", message) and not any(
            x in message for x in ("Procesor", "Teplota", "Skripty", "SMART", "Nastaven", "ATA ", "Barvy", "odpojeno")):
        prefix, sep, suffix = message.partition(": ")
        if sep and prefix in UI_TRANSLATIONS:
            return UI_TRANSLATIONS[prefix] + sep + translate_ui(suffix, language, depth+1)
        return message
    for pattern, target in UI_PATTERNS:
        match = pattern.fullmatch(message)
        if match:
            return target.format(*(translate_ui(part, language, depth+1) for part in match.groups()))
    # Složené výpisy: ponecháme názvy modelů, ovladačů, cesty i čísla.
    for delimiter in ("\n", " · ", "; ", ": "):
        if delimiter in message:
            parts = message.split(delimiter)
            return delimiter.join(translate_ui(part, language, depth+1) for part in parts)
    return message

def format_smart_row(caption, value, language="cs"):
    """Přeložit název a hodnotu zvlášť, nikoli odhadovat jazyk celého řádku."""
    # Model je identita hardware, nikoli text rozhraní.
    displayed_value = value if caption == "Model disku podle SMART" else translate_ui(value, language)
    return f"{translate_ui(caption, language)}: {displayed_value}"


# Pevný katalog a pořadí; systémové tlačítko a chlazení nejsou volitelné.
PANEL_TOOL_ORDER = ("thonny", "geany", "okteta", "terminal", "downloads", "calculator",
                    "bluefish", "inkscape", "gimp", "svg", "gpick", "kruler", "meld", "sqlite", "gitg")

def panel_preferences_path():
    return os.path.join(os.path.dirname(layout_file_path()), "panel-preferences.json")

def validate_panel_preferences(value):
    if not isinstance(value, dict):
        value = {}
    language = value.get("language")
    if language not in ("cs", "en"):
        language = "cs"
    shown = value.get("visible_tools")
    # Prázdný seznam je platný; nesmí skrýt povinné ovládací prvky.
    if not isinstance(shown, list) or not all(isinstance(item, str) for item in shown):
        shown = list(PANEL_TOOL_ORDER)
    return {"language": language, "visible_tools": [key for key in PANEL_TOOL_ORDER if key in shown]}

def load_panel_preferences(path):
    try:
        with open(path, encoding="utf-8") as file:
            return validate_panel_preferences(json.loads(file.read(16384)))
    except (OSError, ValueError, TypeError):
        return validate_panel_preferences({})

def save_panel_preferences(path, value):
    value = validate_panel_preferences(value)
    if load_panel_preferences(path) == value:
        return True
    tmp = None
    try:
        folder = os.path.dirname(os.path.abspath(path))
        os.makedirs(folder, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as file:
            tmp = file.name
            json.dump(value, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(tmp, path)
        return True
    except OSError:
        return False
    finally:
        if tmp is not None and os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass

def panel_tool_rows(visible):
    keys = ["system"] + [key for key in PANEL_TOOL_ORDER if key in visible]
    return [keys[i:i+4] for i in range(0, len(keys), 4)]

def scan_dependencies():
    # Bez spuštění příkazů, sudo, SMART čtení či dotazů na síť.
    def installed(*commands):
        return "Dostupné" if all(shutil.which(command) for command in commands) else "Nenalezeno"
    packaged = os.path.realpath(__file__) == "/usr/lib/dell-control-center/control_center.py"
    base = "/usr/lib/dell-control-center" if packaged else "/usr/local/bin"
    helpers = all(os.access(os.path.join(base, name), os.X_OK)
                  for name in ("g15-fan-mode", "g15-fan-set"))
    chips = sorted({name for path in sys_entries("/sys", "class/hwmon")
                    if (name := read_text(os.path.join(path, "name")))})
    # Argument je pouze syntakticky platný název pro kontrolu samotného pomocníka.
    return [
        ("ZÁKLADNÍ SOUČÁSTI", [
            ("Python 3", platform.python_version()),
            ("GTK 4", "Dostupné"),
            ("Graphene / PyGObject", "Dostupné"),
            ("Rozšířené informace o PCI · lspci", installed("lspci")),
            ("Přehled disků · lsblk", installed("lsblk")),
            ("Otevírání složek · xdg-open", installed("xdg-open")),
            ("Uživatelské složky · xdg-user-dir", installed("xdg-user-dir")),
            ("Dostupné snímače hwmon", ", ".join(chips) or "Nenalezeno"),
        ]),
        ("VOLITELNÉ SOUČÁSTI A OVLADAČE", [
            ("Rozmístění oken X11 · wmctrl", installed("wmctrl") if os.environ.get("XDG_SESSION_TYPE", "").lower() == "x11"
             else "Nepoužívá se v této relaci"),
            ("Systémové ověřování · pkexec", installed("pkexec")),
            ("Instalace aplikací z APT", installed("apt-cache", "apt-get", "sudo")),
            ("Podpora Flatpak", installed("flatpak")),
            ("Čtení SMART · smartctl", "Dostupné" if smartctl_path() else "Nenalezeno"),
            ("Pomocník SMART", "Přítomno · oprávnění neověřena" if smart_helper_available("nvme0n1") else "Nenalezeno"),
            ("Pomocníci ručního řízení G15", "Přítomno · oprávnění neověřena" if helpers else "Nenalezeno"),
        ]),
    ]

# V57: schválená ikona DCC, vložená v malých ARGB pixmapách.
DCC_TRAY_PIXMAPS = (
    (16,
     'eNodkktQW3UYxf/35kUCNCEYKEwgQALlIY9SG4FQQwIh3PCwMU0wkBAIIBC0U4YilUIEWnkHA0UrTC2143RcOXYGXTjjoisX6k7r'
     'Qseys6OSdGMqw7n3b/Ssvjlnzrc48yMsSwbLPjj8We37LKbs3I6ntkXiaS0rcTW3Hi+bPYiXhQ+S90r8FJf0HVuxNC76+JT3QSA3'
     '+hthGDJaFH1CZXWzlChqBcLqqVRTKzAGq5AbWqMNS7eE6nBEyOhfFAhTQIm0SCASAyWyaip5+bo/c/PwafqlewKRVR0z0nyIi0wn'
     'WW/OoMYzjOLQJhqa2uHuGUJBYAmlzhGwBgsYSc4/jEyX/FH1q9xz/7mci/KMtAQMyQAp7UB2awjh6TnMzS/jvcgOvH1BzN9YhdVq'
     'B9s+D1ZVfMJKtZRIzjxL4aIJhWOLJ4wO0lQtRJJcpOSbeMvoTVQGVtA4fhtF9ssoaXsDlf1LUNuCICQFhNFQRlIc+68vtb/PpylL'
     'cW0mzE/N3eQju/fhHRqHsqiOv/XgSz44HcHMxse4uriOt6fewcb2LsYmpmlhcWOctSwnxLZNXp1ZjpHJGTg7XPzU5HV0u3tgt3Vi'
     'sH8Yvl4/Ri5Pwv2qB86ubgwOjGCwb5imKwrj4taNhNyyzBPjRUiHJsB09YJ0eiEavgJxuwvE6QNpbE16vWBcAbDuAEhyT9IdpEyV'
     'NS6zLiXk9k2e5JtAzraBmF2QNXuR1jGMNG6IV1yaguLCAJTtY3y6KwRJkxukrhPkgouSzIp4im01IbZvCRpNJXzdPZCklkFjsENV'
     '7oW8egKlo/uofOse5C+OQVXihDLfgqzcGowFg1RXeD4usa0n2JZNXmcw8RMzYSj0HFSlHEhWHTS9Cyhc/Qj67X2ofAsgmbVQFHBo'
     '8Xdj/jsddQRMcVFT9G9RS4SvqHfi3Oxt6Ov8kGsbQMR50F5bh/jdCCRza9CGwiCSPChOm9HY5zlp+Z5Qo78mJjVvP5e0bfOnC02o'
     '5nw4ZVqAPMcINqcZpHwKFTtfo+TOt0murkKU/Uoyq0d2wxiKbZVCTsnZZ7LW6KFy4GGSffNxLrcL/85P0Nc6oH4pBLXnK2Sv/Yns'
     '2SdQOz49yagZQMG5i2gO/3CsOr+a5Lfhl/T+z1/X7f4upDj26RluUag3OegLehdNLZumCssnVBX4hqa7D6jcuEVTDSGakdcqVBvt'
     'VGedFeTcnqdg7w+SVI/2w6ePma47R6R2/Igx34iJuLsx8WsPY7KBR0fSwKOYyPlFTNS2d8SaF/4ixis/ss67Xu3O/91/AZRqv7s='
    ),
    (22,
     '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'
     'bVhCRkf/B1NdVSQ='
    ),
    (32,
     'eNpVV2lUVFe2PrduIUVRRTFVFVUFxTyPyiQgk8ogiig0owiKCjigogEBAY2KgqIYh6gkMYq2dNJJbDOZODxN7ERXp42v1bSJCkKG'
     '11mrn60v63Ve5H6H+3aBvVb6x7fOvWf6zt7nO3ufwxhjCrZFpoL5rpHlrtSL/POwY3975L93ZNR7z/Akdg+NWnvuj3oTfHq+oe9v'
     'Rr17h0bNrTdGzS3XR6177o962upsbd33R726H1D5YKL06h4a9uke/tzv0A/bIj+SvArkCS6RvTlZFk+WdRnXxv5u3X5PVue+Jgth'
     'TTLzWSEz65JJeFfRfzVhscy8FslKP/p2zpPzet+W5x56T2a6HNnOu0xmllLqW0l9/oWq5+OXyUJwo2yf9cqPblv/Whn66bNfr6Fh'
     '+pUx2X3dzXFmKH/G1PFjgiZaEhwjJIVjqKTQRUjMIVhizCopNBGSW8wCKf/j61LqwLtS7n9+Lc2+80BKeOWslPT+dUkXniMJahqj'
     'CZUEbRh9hzxH6JigjqS542TikDXrvqjwuwwbd+ScH+VnxpZbEnMtHlPoEiBoYyBoIghhEJwjqZMntJ7x8F2zBZqaNnimlSDoL08Q'
     'saWPx6VkIy55NqLb9sDt2k9wj0yDYIqFaKA5lF4Q1AEQVH6EQAgOIRAco54J2qmcGSoe6zpuW6L/KZ8IfvOfsjLt4DNBHUvcU6lP'
     'KI0LhuBE/AoTfEvrkHThGjT5C6G0hnP9jquwK96KuLAYxGfMR3DcTARbA2CX1wbnLdfBPKeCJeWDRWbReFfitkKYQrD3p+/giTUw'
     'h2myXc5rL5rOSo/Mvd+OM59aSdDEgKmJW0VrdgwAEw2wT54P883voPAJgae7F+ZUrOG5x27A3hKDgMhEXtXQzLcffBX1TZ2Y4hGB'
     'qNa3MLukHrHTM6GseQlCUC6twYn4LQSvyTU4hNBeRIwLIetvGF764alh5/1xZl5E/o6y+UkS7H2oD/mM2UNYcxqssAsiY/zG3YcY'
     'OP1bfubVw3jr3Hnk5pfwi//xCfbt70Pr5nbs7OnFh+fexksHD6Bh1UooPZIgFJ+FIGqJ1wzBzrYGmlsVJAkO4aTJpSPu3UNPDN0P'
     'J/nV4dSPeO2o7xRP4tdAEVcPIaEZJnMgfnvhz1TvDIN3ON68eAPnrnyBxXWNNhFB5WrFH64/gH9EwsT/BBIWQ+j8jHSgI07LBD8j'
     'fqYKJv4w27kYcdv58Kmh+8E48ygnn9v4fSDaW6Ck9YoqT9g5mLjCJwuRSXP59v53+ert/dhy/BLSitchs2wDWg68wzfuOo684uW8'
     'dPkmrN92lDfs6OeFLQMIGbwD+6wSiEpnKNVeE3aJpEWFg83+EOKvttn/nL+U7Ce9qWh9zImgImgILmBKWrc1A6qUSu5U0AzNom7Y'
     'V/TDvfo0fGsH4FV1FC65W8DCSzElpQaOxZ1wqdgDlSXtuS+cCY7ETfMwHenKy3YebbFhxL2H+Hts/GUQteHU5sZrV67HqcG3+Ksn'
     'B/nKda0Ttu84dIK3bt/N6xqayIdeMIfOxObuo6ht7ubVzfvAdKE8tmg9bz90Bun5Vfzlo6/zQ0f60bqlC0UllXxjy1bbWnhz64t8'
     'RmaBxESLrPAh/5P9+u6hcWYqB8UMMMGZ37p9V6pZthzJKTP4F7e/4n947wNcvnIVvXt7kZo6aVNmbiG/dPUqH3zjDf746U+YlZHJ'
     '7z8cxqXLl/nlK59gSU0NIqOi+K279/jxk6e4LMuYO28Bv3DlU56ZtYDmMBL/hP+fTPCbK8guXzgbg/i5S9cRFp2A9OyF2LW/n3cf'
     'PoktPQfQ3LkdCTNmIiAkktdu3M4bO7p5y4596Ni5D/1n3sfmrl5sbN/Jdx18HcERcZiakMF37OvnrV19fG3TZvT1/w57jgzC1eAn'
     'MaW3LFgX/8t+mZls/P5w01n5ylXNvLF1Bza17ZD8/YOQmjmH16xuQeWS1SgrreINL2zF8rVt8PX2x8KSaslV5yYZ3I2ICAjnyTNm'
     'IX1mHuoaNvFVjZsRHR3PFxSUSq6OToiIikfxolqIghPxW215ZMRt10PiH548f3ZWsJR5nHXvB8stAHNyo7NC+nP2ANNSSbazcIpt'
     'GtKQijTqSvUx8WAzc6ndlbOdfWCNLdTuCuZA7WrSnY7mmJoIlpxJ9qnB7LRgJsoNhmiyuXTE1cbfMzx5/jSBXHjnMyj8YqBIncfF'
     'wye42PsKxMOnuLjvGJRnPoByRx/EnkNc2dYNZe8RiIMXICZnQ2zpgaJ+E0R3K1eeeo8rj5yGuP84aBxXnDjLha4DXKRS7D7GhcOn'
     'JcE/UmbG34y49jwi/qFJ++29uVC9Fcq1PRAX1nJhZRcX6tohzK8GyynnrHQ92NJWsIhUsHkrOKvr4mxNF5gv2Te9EKzpCFjWEs7W'
     '9XK2hPwwvwZCVhkXKjdwoaieixv3c7GmGcKsEoliqy1PT9q/+5HMzJUT+Y4pjOQ7E+mT/ORIMdDOQP4kXfjPoDOXDlN0LszTCmGO'
     'K4U5oRiWqAJYZiyHJbYM5ulFVD8fpuA0mCMyofOKpbEUb+0NENU0L3MgqKFQWSSFluKPZ8Xk/u9+ND7BTzlPawhDeUUNElPzoFBT'
     'rtAnQBMyn0eklcEYUwZT8kp4ZDYR2ri56BBMi4/DUHgQxvxeeKRugDGlgRsTl8EYns9DU0owxTcHzI00o/BAcEwa4mleZmeRmL0f'
     'xb9Km/6f6HcPy4IX+Zh5YVZOIe/o7ORNTZvgqI/gTJ8Gj9hy7h6ay5lvGfl+NeVV2ofiASgrX0fW3o9R/fEwXNe9RXvyMumzASxs'
     'BeXgedwSOQdaW0x0n8rnF1Tg94Pv8wsf/ZFXV62S3DwiZcFSTvHv0VMD2T/Br/DBjMx8vn/vXt7U3AKVnu4eplx4T6+G1kr3Es9M'
     'iJZ0CEkrMWXWGjhbo1BKcSX3vQ+hd6H8klFL+WoZRHMqBGMS1wekwCmqHObgfHT2VWP9x2o0XFLzloE0JE1fIDN94Yi+99unhj3E'
     'b11K9vsgNS2Pl3fsQzXFXZUb8fuWwj+5CkrXYDDDNAgukVyV34SCDz+BKioF4k6yuXgVTH+6i8y3P4KYusLWh85mJLTGMOhjq0gL'
     'Fahpycai8wIWX52C8t5gJEybQ/ovGtHvtfGPjAueSyg/BPH6ZfXQL+3m2XVbERKTDRawFP6kM+boDYVbBJ3nMLgUbEQe2a249z9w'
     'aNjKVSvpjPQcRe7PY9DkrqG+gRQzQmGntXJT3CJYptWiclMW+UlEzkUlFu4NkeJi8ugeWDRi6P32iWHP6DjTV8AzKB01dasltvcW'
     '/DcewLz8KggRjfCNmQtm7wWFC+VnxyAIybXQr9gIsZ72Oo3WdvkuFF6B8Cmi2JZJ+rDdIXSUy+xN3Bi1AH7JzVjQmoGQPzIE3WRI'
     'Ouwtxcfk2+x/NMHfS/yeS6FyCkXl0tWIr3sB1Rub6V5XBG1GH4z+yTSXL1fobHfDaVCELaOYtgJmaxhS/voQKdIYXDJLwOLXQqD9'
     'EjRTuUB9Gd1hPEJzYEzcwIuWlSOnNQuzW2djYWOp5O2XSPGvfES/e/SxcfcoxYJaiamj4eAajrQZOQiheyzzb+HuZRfhpKe7q0sM'
     'ZxbajxDSdhTl+vLPoev9GjkfDCHttT9hSutNsJJP6Xy0chZIWjbPopgcAjfv6XBI7yf9ZMDFORo6TTjUGrrL2wfIzG/FiL5n9Cuv'
     'o4/HWcRmSXCluOaaTuOo9O6A44Z/8PyuC/D1j4ZnVB48E6rhOauTey08Aa+lN+C9/SmCBn7mQafG4NPxGJ4VV2GZ/wosaU0Uj8ph'
     'CstCYHgSpnfcAZt7DcyyHMyd7NIljAlO8eOKmPYb5iOPd4We57JDyQfPmEsWRGsJ3Xn7MeeYjIEvf0Jnz0l4TyuG2jcPquClUEa3'
     'Q0yjs192jYuNd7li2/dc0TrCxcrPIM4ahBi7C8qwdbAPrITKdy5MMSWo3TaIlvM/Y1rnf0OMfBEKU94z5pQuqxed7wg4N+YR/0j+'
     '0dL3X+MsvP0Z81rMI5e8y9tJz/WN3Vi0tg8p+Y0ITlwE36RlsCSvgSmjE6bcl2AqHIC57PcwF56ER+4BeNjqk9fBkrgCPvFVCIgv'
     'Q2zWSmRX7UBFXSeva38Z1oWDvzBjwbgQ2fGDZf/f3IP+/JPtDTQv6uIvsnE76SC8/RdF6Loxpk2h9xYjGCSmSpSYvkZifjslFn1a'
     'YhmXJPE3X0q61V9L+vYhybXpvjSl8rbEsj+TWPw7Egs+IDFzo8R0eZTnA2kO7RjNNcZ0qb8I/itkIaJNNu36Pi/07P/++v1ZEHn+'
     'p++NPd/J9gVvyMrINbLomS0rLLMpTs6RBZ9SWQisp3dpmyzE7JFZ4jGZpZ+RWfZZmc1+W2YpJ2QWd1BmUV0yC31BFvxrKL4XToxV'
     'eObKone+rIxeL6sW/O47jz3fF4S+849/ewM/L81Tb/59m/fp/7vu1vVgWN12h3B7WNNuw1+GHdtuEW4Oa9puDmnavhzSUr22486Q'
     'tvMrW/sQ9RvS0L9jx91hApX3hm1w6Lj3QL31m2u67kdbzAM/e4S9/+jXnP8PauAc4g=='
    ),
    (48,
     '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'
    ),
    (64,
     'eNqNewd4FVW39p45J7333nvvIQmEkEJCCAQSPnonoYXeQUBBBGmCSm8qHUFQAQWkJAgqCDZAUEFEQMH2fRZact7l/GvPHNR7//v/'
     'zz3Ps56ZM7Nnz373Wutda83sEeL//pm67979z//p3S9dGt3z8s8bu57/9XDluT/eLf/ofmP7Dx80tT/38GT5uftN5eceNrU//6ix'
     '7PyjppLzj06Wyv/nHslj8lxj+YePmkrPctsPjWPtzz5squT2nT7DyaqPLY2VHzU3tv9Iv16/tvT8oxMVHzXLtidkn6Wy37OPGotZ'
     'Sj6U+w+bSrj/wjMPm4rPPmxs9+GjxnZnHxwqOXN/Y9mHv44s//yn5PaXP/0bgaKoQtPE/+Jn6m60M7MM6n7p9qnqjx4+bP36PS1+'
     'zR+a/7yfNbeptzSXCV9rLuOuaS5jr/L2qrEd+5XmMuYLliuay2iWUZc159GXeZ9l1OeaS8Ml3rKMvqiLw/BPNTHwfU30e0+zqz/P'
     '5z7TnBs+4+1Fo53envvQ+/mCt/+DNMjtl1b5SnMd/7XmPfuOFrby9/vJr907XnDuQc/CL27/Q6/a/wZ7YcWx8+erLzzQMnaT5jLi'
     'cxKttzSLpAXNInZGi4gc3yLCR7GMbBFhw3k7goW3YfUsdS0idLBVBrEM5GMsEbwfM8yQWJbIAS1eWUNaKgY+01I+eH5LUL7spy+f'
     '5+uiWCLl9f1aREg/o4/QIdY+5bbOuFeovN8w6xh4LOENLGOaReTEFhH/9J+i1UuaQ/1FLWyH5WT6x/dSUo426Xotamz8/2Ef0/n9'
     '62jX+EhzH3ftkUhfxeMZBTW8L9TgrlADqqD4VUDxac9SylJibH1LDPEpZmnH+7z1Ywngc4FlUCM6QQR3hDm4A0Q479umUe/xc7BG'
     '0/CsplHdktUQIhoirBI2AcUQvm2hhJRD8Zf9cH8+RUa/Urz/KXxPbzmOMuuYyqH6VUINrLaoYb15LkY+EqkrNafx3/ye2NTcLenE'
     'p//THDz+P7X96ZtawVGtRak60SxipvC4+/L9GbMX38ejEMItH4pbKyiu2SyZVsnSt0Luu/G+O5/zzOWx5PF8FfLcVfC5PBT2mkjz'
     'Tp+jtNLelJLXleo/+AwFjD8dGnp89jXSS3shIbuSxjaeoXYjZ/EcxenXK165Rp9umdb7pENx+adkQHFmccm0jovbu7XmMci568j3'
     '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'
     'bBFxk1tEwvRmkTybc415zSLjWZYlzSJzMf+f3yxSnm4RiXwufnqLiJ/G+diUZhEzgXO10S3cD/cpv3flfkMHNevfxYbwveQ9g3sa'
     '29D+xn0jR3E/c/40td/Ned1dLemg9kb0jpshwmPePzH+P78BFn9/+9014MXzx+Le+OVh9LbftIBlP2tu069r9uMua3ajPtXsGj7R'
     '7Mdc0BzGXNQcxvJ2rNx+rjmM+1scdbmiOY7/QnMY/6XmOPGa5jT5uuY49aYuTtO/M2TaLc1xyg3NcRLL5G80hynf8D6347YOk65p'
     'DhOvag4TvjRk4lfWrfHfjsV2/Fea3SRuM/W65jzne83nxf/cC9nxx6GIXXc7uzxxyvgEXGLrvvt/8w245AXJiX99/+741MExwTuu'
     'bgzcdfttz+13jrlv//4dj+13DnvtvHvY+9W7R3x33eEty867R7x33TnkJc/tuHvYd7f+/4jvjjuH+Nxh3513DvntvntItuf9w36v'
     '3jkUsEs/Jtse8t7+3WHvHd9zW27PfXhv+577uXOI73nEi/vR93fePcT3lfuHPbfdOeTG7Vy23jnitv37fe7bb6/02HlrqMfGLxNE'
     '3c6/8PyD6/777/8AeqovzA=='
    ),
)

# V57: oznamovací oblast přes uživatelskou sběrnici D-Bus (bez root a GTK3).
# Rozhraní StatusNotifierItem používané prostředími GNOME a KDE.
class DccTray:
    ITEM = "org.kde.StatusNotifierItem"
    WATCHER = "org.kde.StatusNotifierWatcher"
    MENU = "com.canonical.dbusmenu"
    ITEM_PATH = "/StatusNotifierItem"
    MENU_PATH = "/MenuBar"
    WATCHER_PATH = "/StatusNotifierWatcher"

    def __init__(self, translate, show, hide, quit_panel, changed):
        self.translate = translate
        self.actions = {1: show, 2: hide, 3: quit_panel}
        self.changed = changed
        self.ready = False
        self.stopped = False
        self.connection = None
        self.service_name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"
        self.service_owner_id = 0
        self.service_acquired = False
        self.last_registration_state = None
        self.ids = []
        self.pending = False
        self.timer = 0
        self.subscription = 0
        self.closed_handler = 0
        self.owner_generation = 0
        self.cancel = Gio.Cancellable()
        self.icons = [(size, size, zlib.decompress(base64.b64decode(data)))
                      for size, data in DCC_TRAY_PIXMAPS]
        self.icon_variant = GLib.Variant("a(iiay)", self.icons)
        self.item_props = {
            "Category": ("s", "ApplicationStatus"), "Id": ("s", "dejmon-control-center"),
            "Title": ("s", "Dejmon Control Center"), "Status": ("s", "Active"),
            "WindowId": ("i", 0), "IconName": ("s", ""), "IconThemePath": ("s", ""),
            "OverlayIconName": ("s", ""), "OverlayIconPixmap": ("a(iiay)", []),
            "AttentionIconName": ("s", ""), "AttentionIconPixmap": ("a(iiay)", []),
            "AttentionMovieName": ("s", ""), "ItemIsMenu": ("b", False),
            "Menu": ("o", self.MENU_PATH),
            "ToolTip": ("(sa(iiay)ss)", ("", [], "Dejmon Control Center", "")),
        }
        self.menu_props = {"Version": ("u", 4), "TextDirection": ("s", "ltr"),
                           "Status": ("s", "normal"), "IconThemePath": ("as", [])}
        self.labels = {1: "Zobrazit panel", 2: "Skrýt panel", 3: "Ukončit program"}

    @staticmethod
    def _xml(name, props, methods):
        # Všechny podpisy jsou pevné konstanty, nikoliv uživatelský vstup.
        return Gio.DBusNodeInfo.new_for_xml(
            '<node><interface name="' + name + '">' +
            ''.join('<property name="' + key + '" type="' + typ +
                    '" access="read"/>' for key, typ in props) +
            ''.join('<method name="' + method + '">' +
                    ''.join('<arg type="' + typ + '" direction="' + direction + '"/>'
                            for direction, types in (("in", inputs), ("out", outputs))
                            for typ in types) + '</method>'
                    for method, inputs, outputs in methods) +
            '</interface></node>')

    def start(self):
        Gio.bus_get(Gio.BusType.SESSION, self.cancel, self._connected, None)

    def _connected(self, _source, result, _data):
        if self.stopped:
            return
        try:
            self.connection = Gio.bus_get_finish(result)
            # Zorin vrací argument registrace doslova. Obecná cesta
            # /StatusNotifierItem proto nedokazuje, kterému procesu ikona patří.
            # Nejdříve skutečně získáme vlastní dobře známé jméno služby.
            self.service_owner_id = Gio.bus_own_name_on_connection(
                self.connection, self.service_name, Gio.BusNameOwnerFlags.DO_NOT_QUEUE,
                self._service_acquired, self._service_lost)
        except (GLib.Error, RuntimeError, TypeError, ValueError) as exc:
            print("DCC tray:", exc, file=sys.stderr)
            self.stop()

    def _service_acquired(self, connection, name):
        if self.stopped or name != self.service_name or connection != self.connection:
            return
        self.service_acquired = True
        try:
            item = self._xml(self.ITEM,
                [(key, value[0]) for key, value in self.item_props.items()] +
                [("IconPixmap", "a(iiay)")],
                [(name, ["i", "i"], []) for name in
                 ("Activate", "SecondaryActivate", "ContextMenu")] +
                [("Scroll", ["i", "s"], [])])
            menu = self._xml(self.MENU,
                [(key, value[0]) for key, value in self.menu_props.items()],
                [("GetLayout", ["i", "i", "as"], ["u", "(ia{sv}av)"]),
                 ("GetGroupProperties", ["ai", "as"], ["a(ia{sv})"]),
                 ("GetProperty", ["i", "s"], ["v"]),
                 ("Event", ["i", "s", "v", "u"], []),
                 ("EventGroup", ["a(isvu)"], ["ai"]),
                 ("AboutToShow", ["i"], ["b"]),
                 ("AboutToShowGroup", ["ai"], ["ai", "ai"])])
            # Uchovat introspekci po celou dobu registrace.
            self.introspection = (item, menu)
            self.ids.append(self.connection.register_object(
                self.ITEM_PATH, item.interfaces[0], self._item_call, self._item_property, None))
            self.ids.append(self.connection.register_object(
                self.MENU_PATH, menu.interfaces[0], self._menu_call, self._menu_property, None))
            if not all(self.ids):
                raise RuntimeError("D-Bus object registration failed")
            self.closed_handler = self.connection.connect("closed", self._bus_closed)
            self.subscription = self.connection.signal_subscribe(
                "org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged",
                "/org/freedesktop/DBus", self.WATCHER, Gio.DBusSignalFlags.NONE,
                self._watcher_changed, None)
            self.timer = GLib.timeout_add_seconds(2, self.poll)
            self.poll()
        except (GLib.Error, RuntimeError, TypeError, ValueError) as exc:
            print("DCC tray:", exc, file=sys.stderr)
            self.stop()

    def _service_lost(self, _connection, _name):
        # Bez vlastního jména nesmíme schovat panel.
        if not self.stopped:
            self.stop()

    def _set_ready(self, value):
        value = bool(value)
        if value != self.ready:
            self.ready = value
            self.changed(value)

    def _bus_closed(self, *_):
        self.stop()

    def _watcher_changed(self, *_):
        if not self.stopped:
            self.owner_generation += 1
            self._set_ready(False)
            self.poll()

    def poll(self):
        if self.stopped:
            return False
        if not self.connection or not self.service_acquired or self.pending:
            return True
        self.pending = True
        generation = self.owner_generation
        self.connection.call(
            self.WATCHER, self.WATCHER_PATH, "org.freedesktop.DBus.Properties",
            "GetAll", GLib.Variant("(s)", (self.WATCHER,)),
            GLib.VariantType.new("(a{sv})"), Gio.DBusCallFlags.NO_AUTO_START,
            1800, self.cancel, self._properties_done, generation)
        return True

    @classmethod
    def registration_matches(cls, unique, items, owned_service=None):
        # Různé hostitele vracejí buď jméno z registrace, nebo jej normalizují.
        # Samotná cesta objektu nikdy nestačí k ověření vlastní ikony.
        names = [name for name in (unique, owned_service) if name]
        expected = {value for name in names for value in
                    (name, name + cls.ITEM_PATH, name + "@" + cls.ITEM_PATH)}
        return bool(expected.intersection(items))

    def _properties_done(self, connection, result, generation):
        self.pending = False
        if self.stopped:
            return
        try:
            values = connection.call_finish(result).unpack()[0]
        except GLib.Error:
            self._set_ready(False)
            return
        if generation != self.owner_generation:
            self.poll()
            return
        host = values.get("IsStatusNotifierHostRegistered") is True
        items = values.get("RegisteredStatusNotifierItems", [])
        unique = connection.get_unique_name()
        registered = self.service_acquired and self.registration_matches(
            unique, items, self.service_name)
        state = (host, registered)
        if state != self.last_registration_state:
            self.last_registration_state = state
            print("DCC systray: " + self.translate(
                "Registrace ikony potvrzena." if host and registered else
                "Čekám na potvrzení registrace ikony." if host else
                "Oznamovací oblast není dostupná."), flush=True)
        self._set_ready(host and registered)
        if host and not registered:
            self.pending = True
            connection.call(self.WATCHER, self.WATCHER_PATH, self.WATCHER,
                "RegisterStatusNotifierItem", GLib.Variant("(s)", (self.service_name,)),
                None, Gio.DBusCallFlags.NO_AUTO_START, 1800, self.cancel,
                self._registered, generation)

    def _registered(self, connection, result, generation):
        self.pending = False
        if self.stopped:
            return
        try:
            connection.call_finish(result)
        except GLib.Error:
            self._set_ready(False)
            return
        # Registrace ještě sama o sobě neznamená funkční oznamovací oblast.
        # Příští kontrola ověří přítomnost položky i hostitele.
        if generation != self.owner_generation:
            self.poll()

    def _item_property(self, _conn, _sender, _path, _iface, prop):
        if prop == "IconPixmap":
            return self.icon_variant
        typ, value = self.item_props[prop]
        return GLib.Variant(typ, value)

    def _menu_property(self, _conn, _sender, _path, _iface, prop):
        typ, value = self.menu_props[prop]
        return GLib.Variant(typ, value)

    def _queue_action(self, item):
        def run():
            if not self.stopped:
                self.actions[item]()
            return False
        GLib.idle_add(run)

    def _item_call(self, _conn, _sender, _path, _iface, method, params, invocation):
        invocation.return_value(GLib.Variant("()", ()))
        if method in ("Activate", "SecondaryActivate", "ContextMenu"):
            self._queue_action(1)

    def _node_properties(self, item, names):
        if item == 0:
            all_props = {"children-display": GLib.Variant("s", "submenu")}
        elif item in self.labels:
            all_props = {"label": GLib.Variant("s", self.translate(self.labels[item])),
                         "enabled": GLib.Variant("b", True), "visible": GLib.Variant("b", True)}
        else:
            raise ValueError("Unknown menu item")
        return {key: value for key, value in all_props.items() if not names or key in names}

    def _layout(self, item, depth, names):
        props = self._node_properties(item, names)
        children = [GLib.Variant("(ia{sv}av)", self._layout(child, 0, names))
                    for child in self.labels] if item == 0 and depth != 0 else []
        return (item, props, children)

    def _event(self, item, event):
        if item not in (0, *self.labels):
            return False
        if event == "clicked" and item in self.labels:
            self._queue_action(item)
        return True

    def _menu_call(self, _conn, _sender, _path, _iface, method, params, invocation):
        args = params.unpack()
        try:
            if method == "GetLayout":
                value = GLib.Variant("(u(ia{sv}av))", (1, self._layout(*args)))
            elif method == "GetGroupProperties":
                ids, names = args
                if not ids:
                    ids = [0, *self.labels]
                value = GLib.Variant("(a(ia{sv}))", ([
                    (item, self._node_properties(item, names))
                    for item in ids if item in (0, *self.labels)],))
            elif method == "GetProperty":
                item, name = args
                value = GLib.Variant("(v)", (self._node_properties(item, [name])[name],))
            elif method == "Event":
                if not self._event(args[0], args[1]):
                    raise ValueError("Unknown menu item")
                value = GLib.Variant("()", ())
            elif method == "EventGroup":
                errors = [item for item, event, _, _ in args[0] if not self._event(item, event)]
                value = GLib.Variant("(ai)", (errors,))
            elif method == "AboutToShow":
                self._node_properties(args[0], [])
                value = GLib.Variant("(b)", (False,))
            elif method == "AboutToShowGroup":
                value = GLib.Variant("(aiai)", ([], [
                    item for item in args[0] if item not in (0, *self.labels)]))
            else:
                raise ValueError("Unknown menu method")
            invocation.return_value(value)
        except (ValueError, KeyError, TypeError):
            invocation.return_dbus_error("com.canonical.dbusmenu.Error.InvalidMenuItem",
                                        "Invalid menu item or property")

    def stop(self):
        if self.stopped:
            return
        self.stopped = True
        self.cancel.cancel()
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if self.connection:
            if self.subscription:
                self.connection.signal_unsubscribe(self.subscription)
            if self.closed_handler:
                self.connection.disconnect(self.closed_handler)
            for registration in self.ids:
                if registration:
                    self.connection.unregister_object(registration)
        self.ids.clear()
        self.service_acquired = False
        if self.service_owner_id:
            owner_id, self.service_owner_id = self.service_owner_id, 0
            Gio.bus_unown_name(owner_id)
        self._set_ready(False)


def blocking_tray_dialog(tops, own_windows, app):
    """Return a real visible application dialog, not an internal GTK window."""
    for index in range(tops.get_n_items()):
        top = tops.get_item(index)
        if top in own_windows or not top.get_visible():
            continue
        if not isinstance(top, Gtk.Dialog) and not top.get_modal():
            continue
        parent = top.get_transient_for()
        while parent is not None and parent not in own_windows:
            parent = parent.get_transient_for()
        if parent is not None or top.get_application() == app:
            return top
    return None


class TrayVisibility:
    """Keep the original window lifecycle; never hide without a registered tray."""
    def __init__(self, show_window, hide_windows, update_button):
        self.show_window = show_window
        self.hide_windows = hide_windows
        self.update_button = update_button
        self.ready = False
        self.hidden = False
        self.waiting = False
        self.timer = 0
        self.stopped = False

    def start(self, minimized):
        if minimized:
            self.waiting = True
            self.timer = GLib.timeout_add(4500, self._timeout)
            if self.ready:
                self.changed(True)
        else:
            self.show()

    def _cancel_wait(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        self.waiting = False

    def _timeout(self):
        self.timer = 0
        if self.waiting and not self.stopped:
            self.show()
        return False

    def show(self):
        if self.stopped:
            return
        self._cancel_wait()
        self.hidden = False
        self.show_window()

    def hide(self):
        if self.stopped:
            return
        if not self.ready:
            self.show()
            return
        self._cancel_wait()
        self.hidden = bool(self.hide_windows())

    def changed(self, ready):
        if self.stopped:
            return
        self.ready = ready
        self.update_button(ready)
        if ready and self.waiting:
            self.hide()
        elif not ready and self.hidden:
            self.show()

    def stop(self):
        self.stopped = True
        self._cancel_wait()


class G15Control(Gtk.Application):
    def __init__(self, start_minimized=False):
        # V57: společné ID brání souběhu s V53; neměnit před řízenou migrací.
        super().__init__(application_id="cz.g15.controlcenter")
        self.start_minimized = start_minimized
        self.opacity = 0.88
        self.provider = Gtk.CssProvider()
        self.main_window = None
        self.tray = None
        self.tray_visibility = None

    def do_shutdown(self):
        if self.tray_visibility:
            self.tray_visibility.stop()
        if self.tray:
            self.tray.stop()
        Gtk.Application.do_shutdown(self)

    def update_style(self):
        a = self.opacity
        css = f"""
        window.g15-surface {{ background: transparent; }}
        .toolbar {{
            background: rgba(16,27,44,{a});
            border: 2px solid #168cff;
            border-radius: 12px;
            padding: 7px;
        }}
        .g15-surface button {{
            background: #1b2b40;
            color: white;
            border: 1px solid #60748b;
            border-radius: 8px;
            padding: 8px 11px;
            font-size: 13px;
            font-weight: bold;
        }}
        .g15-surface button:hover {{ background: #245080; }}
        .toolbar button.tool-tile.missing-tool {{
            background: #192333;
            color: #a9bacd;
            border: 1px dashed #8190a3;
        }}
        .toolbar button.tool-tile.missing-tool label {{ color: #b7c5d6; }}
        .toolbar button.tool-tile.missing-tool:hover {{ background: #304050; }}
        .toolbar button.tool-tile {{
            padding: 2px 6px;
            min-height: 28px;
        }}
        .toolbar button.compact {{
            padding: 5px 8px;
            min-height: 24px;
        }}
        .toolbar label.panel-title {{
            color: #e5edf8;
            font-size: 13px;
            font-weight: bold;
        }}
        .toolbar separator {{
            background: #52657b;
            min-height: 1px;
        }}
        window.g15-temperature-window {{
            background-color: #121f31;
        }}
        .g15-temperature-window checkbutton, .g15-temperature-window expander {{
            color: #ffffff;
        }}
        .g15-temperature-window checkbutton check,
        .g15-temperature-window checkbutton radio {{
            background-color: #1b2b40;
            color: #ffffff;
            border: 1px solid #8190a3;
        }}
        .g15-temperature-window checkbutton check:checked,
        .g15-temperature-window checkbutton radio:checked {{
            background-color: #168cff;
            color: #ffffff;
        }}
        .g15-temperature-window label selection {{
            background-color: #2672bd;
            color: #ffffff;
        }}
        popover.g15-popup > contents {{
            background-color: #121f31;
            color: #ffffff;
            border: 1px solid #60748b;
            border-radius: 8px;
            padding: 6px;
        }}
        popover.g15-popup label, popover.g15-popup modelbutton {{
            color: #ffffff;
        }}
        popover.g15-popup button {{
            background-color: #1b2b40;
            color: #ffffff;
            border: 1px solid #60748b;
            border-radius: 6px;
            padding: 5px 10px;
        }}
        popover.g15-popup button:hover {{
            background-color: #245080;
        }}
        popover.g15-popup button.interval-option:checked {{
            background-color: #245080;
            border-color: #168cff;
            color: #ffffff;
        }}
        popover.menu > contents {{
            background-color: #121f31;
            color: #ffffff;
        }}
        popover.menu modelbutton, popover.menu modelbutton label {{ color: #ffffff; }}
        popover.menu modelbutton:hover {{ background-color: #245080; }}
        popover.menu modelbutton:disabled, popover.menu modelbutton:disabled label {{ color: #a9bacd; }}
        .g15-temperature-window button.monitor-control {{
            background: #1b2b40;
            color: #ffffff;
            border: 1px solid #60748b;
            border-radius: 8px;
            padding: 5px 8px;
            min-width: 24px;
            min-height: 22px;
            font-weight: bold;
        }}
        .g15-temperature-window button.monitor-control:hover {{
            background: #245080;
        }}
        .temperature-panel {{
            background-color: #121f31;
            color: #ffffff;
            border: 2px solid #168cff;
            border-radius: 10px;
            padding: 10px;
        }}
        .temperature-panel label {{
            color: #ffffff;
        }}
        .temperature-panel label.temperature-heading {{
            color: #85c7ff;
            font-weight: bold;
            font-size: 15px;
        }}
        .temperature-panel label.temperature-source {{
            color: #a9bacd;
            font-size: 11px;
        }}
        .temperature-panel label.temperature-value {{
            font-weight: bold;
        }}
        /* Vyšší specificita zajistí, že barvy přebijí výchozí bílou */
        .temperature-panel label.temperature-white {{ color: #ffffff; }}
        .temperature-panel label.temperature-green {{ color: #20d94a; }}
        .temperature-panel label.temperature-blue {{ color: #168cff; }}
        .temperature-panel label.temperature-red {{ color: #ff3b30; }}
        .battery-panel label.info-section-heading {{
            color: #168cff;
            font-weight: bold;
        }}
        .battery-panel label.info-field-label {{
            color: #ffffff;
        }}
        .battery-panel {{
            background-color: #121f31;
            color: #ffffff;
            border: 2px solid #168cff;
            border-radius: 10px;
            padding: 10px;
        }}
        .battery-panel label {{
            color: #ffffff;
        }}
        .mini-control {{
            padding: 0;
            min-width: 24px;
            min-height: 22px;
            font-size: 10px;
            border-radius: 5px;
        }}
        .g15-surface button.selected {{
            background: #087c25;
            border-color: #20d94a;
        }}
        .brand {{
            color: white;
            font-size: 18px;
            font-weight: bold;
            padding: 7px;
        }}
        .fan-mode-label {{
            color: #168cff;
            font-size: 13px;
            font-weight: bold;
            padding: 0 5px;
        }}
        .toolbar label.fan-feedback {{
            color: #ff9a91;
            font-size: 12px;
        }}
        .toolbar label.fan-feedback.success {{
            color: #20d94a;
        }}
        .toolbar label.fan-request {{
            color: #85c7ff;
            font-weight: bold;
        }}
        .fan-mode-label.manual {{
            color: #20d94a;
        }}
        switch.fan-mode {{
            background-color: #168cff;
            border: 1px solid #168cff;
        }}
        switch.fan-mode:checked {{
            background-color: #087c25;
            border-color: #20d94a;
        }}
        switch.fan-mode slider {{
            background-color: #111111;
            border: 1px solid #000000;
        }}
        """
        self.provider.load_from_data(css.encode())
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), self.provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def do_activate(self):
        existing = self.main_window
        if existing is not None:
            if self.tray_visibility:
                self.tray_visibility.show()
            else:
                existing.unminimize()
                existing.present()
            return
        preferences_path = panel_preferences_path()
        preferences = load_panel_preferences(preferences_path)
        language = preferences["language"]
        def tr(message):
            return translate_ui(message, language)
        self.update_style()

        window = Gtk.ApplicationWindow(application=self)
        self.main_window = window
        window.add_css_class("g15-surface")
        window.set_title(tr("DEJMON CONTROL CENTER – V57"))
        window.set_default_size(690, 310)
        window.set_decorated(False)
        window.set_resizable(False)
        layout = WindowLayout(window.get_display())

        # Kompaktní V49: čtyři řady nástrojů a dvě řady Dell G15.
        bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        bar.add_css_class("toolbar")
        bar.set_margin_top(5)
        bar.set_margin_start(5)
        bar.set_margin_end(5)
        bar.set_margin_bottom(5)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        bar.append(header)

        drag_button = Gtk.Button(label=tr("⋮"))
        drag_button.add_css_class("mini-control")
        drag_button.set_size_request(24, 22)
        drag_button.set_tooltip_text(tr("Podrž a táhni pro přesunutí lišty"))
        header.append(drag_button)

        header_title = Gtk.Label(label=tr("Dejmon Control Center – V57"))
        header_title.add_css_class("panel-title")
        header_title.set_hexpand(True)
        header_title.set_xalign(0)
        header.append(header_title)

        tray_button = Gtk.Button(label="−")
        tray_button.add_css_class("mini-control")
        tray_button.set_size_request(24, 22)
        tray_button.set_sensitive(False)
        tray_button.set_tooltip_text(tr("Oznamovací oblast není dostupná"))
        header.append(tray_button)

        close_button = Gtk.Button(label=tr("×"))
        close_button.add_css_class("mini-control")
        close_button.set_size_request(24, 22)
        close_button.set_tooltip_text(tr("Zavřít Dejmon Control Center"))
        header.append(close_button)

        app_rows = []
        for _ in range(4):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            row.set_homogeneous(True)
            app_rows.append(row)
            bar.append(row)

        bar.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
        row_fans = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        row_tools = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        row_tools.set_homogeneous(True)
        bar.append(row_fans)
        row_presets = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        row_presets.set_homogeneous(True)
        bar.append(row_presets)
        row_fine = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        bar.append(row_fine)
        fan_feedback = Gtk.Label()
        fan_feedback.set_xalign(0)
        fan_feedback.set_wrap(True)
        fan_feedback.add_css_class("fan-feedback")
        fan_feedback.set_visible(False)
        bar.append(fan_feedback)
        bar.append(row_tools)

        def tool_tile(label, icon, tooltip):
            btn = Gtk.Button()
            btn.add_css_class("tool-tile")
            btn.set_tooltip_text(tr(tooltip))
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            content.set_halign(Gtk.Align.CENTER)
            content.set_valign(Gtk.Align.CENTER)
            picture = Gtk.Image.new_from_icon_name(icon)
            picture.set_pixel_size(16)
            content.append(picture)
            title_label = Gtk.Label(label=tr(label))
            title_label.set_wrap(True)
            title_label.set_max_width_chars(19)
            content.append(title_label)
            btn.set_child(content)
            return btn

        # GestureDrag začne přesun až při skutečném tažení.
        # Souřadnice převedeme z tlačítka do souřadnic okna.
        drag_gesture = Gtk.GestureDrag()
        drag_gesture.set_button(1)
        drag_gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

        def begin_window_move(gesture, start_x, start_y):
            event = gesture.get_current_event()
            surface = window.get_surface()
            device = gesture.get_device()

            if event is None or surface is None or device is None:
                return

            local_point = Graphene.Point().init(start_x, start_y)
            success, window_point = drag_button.compute_point(
                window,
                local_point
            )

            if not success:
                return

            layout.manual_move("main")
            surface.begin_move(
                device,
                1,
                window_point.x,
                window_point.y,
                event.get_time()
            )

        drag_gesture.connect("drag-begin", begin_window_move)
        drag_button.add_controller(drag_gesture)

        close_button.connect("clicked", lambda button: window.close())

        def raise_main(controller, *_args):
            if not window.is_active():
                window.present()

        # Nezabíráme gesto: tlačítka a přetažení zůstanou funkční.
        focus_click = Gtk.GestureClick(button=1)
        focus_click.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        focus_click.connect("pressed", raise_main)
        bar.add_controller(focus_click)

        def set_live_text(label, message, translated=False):
            if not translated:
                message = tr(message)
            if label.get_text() == message:
                return
            bounds = label.get_selection_bounds() if label.get_selectable() else (False, 0, 0)
            label.set_text(message)
            if bounds[0]:
                label.select_region(min(bounds[1], len(message)), min(bounds[2], len(message)))

        def clipboard_text(widget, message):
            # GdkClipboard.set_text není v GI dostupné; používáme GValue.
            try:
                content = Gdk.ContentProvider.new_for_value(GObject.Value(str, message))
                return widget.get_clipboard().set_content(content)
            except (TypeError, ValueError, RuntimeError, GLib.Error):
                return False

        def copy_label(label):
            bounds = label.get_selection_bounds()
            message = label.get_text()
            if bounds[0]:
                message = message[bounds[1]:bounds[2]]
            return clipboard_text(label, message)

        def make_copyable(label):
            label.set_selectable(True)
            # Vlastní čitelné menu jen pro pravé tlačítko (Ctrl+C zůstává
            # standardní funkcí Gtk.Label). Žádné nefunkční Vložit/Upravit.
            gesture = Gtk.GestureClick(button=3)
            gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
            def show_copy_menu(controller, _n_press, x, y):
                controller.set_state(Gtk.EventSequenceState.CLAIMED)
                current = getattr(label, "_g15_copy_popup", None)
                if current is not None:
                    current.popdown()
                    return
                menu = Gtk.Popover()
                menu.add_css_class("g15-popup")
                menu.set_parent(label)
                label._g15_copy_popup = menu
                rect = Gdk.Rectangle()
                rect.x, rect.y, rect.width, rect.height = int(x), int(y), 1, 1
                menu.set_pointing_to(rect)
                actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                copy = Gtk.Button(label=tr("Kopírovat"))
                select = Gtk.Button(label=tr("Vybrat vše"))
                def on_copy(_button):
                    if copy_label(label):
                        menu.popdown()
                    else:
                        copy.set_label(tr("Kopírování selhalo – zkusit znovu"))
                def on_select(_button):
                    menu.popdown()
                    label.grab_focus()
                    label.select_region(0, -1)
                def on_closed(_popover):
                    if getattr(label, "_g15_copy_popup", None) is menu:
                        label._g15_copy_popup = None
                    if menu.get_parent() is label:
                        menu.unparent()
                copy.connect("clicked", on_copy)
                select.connect("clicked", on_select)
                actions.append(copy)
                actions.append(select)
                menu.set_child(actions)
                menu.connect("closed", on_closed)
                menu.popup()
            def close_menu_on_unmap(widget):
                menu = getattr(widget, "_g15_copy_popup", None)
                if menu is not None:
                    menu.popdown()
                    if menu.get_parent() is widget:
                        menu.unparent()
                    widget._g15_copy_popup = None
            label.connect("unmap", close_menu_on_unmap)
            gesture.connect("pressed", show_copy_menu)
            label.add_controller(gesture)
            return label

        def copy_document(widget):
            # Čteme aktuální data ze všech řádků, včetně odrolovaných.
            # Export je obyčejný text; žádné tlačítko nebo ověřovací údaje.
            if isinstance(widget, Gtk.Label):
                if getattr(widget, "_g15_serial", False):
                    return tr("Skryto – sériové číslo se hromadně nekopíruje")
                return widget.get_text().strip()
            if isinstance(widget, Gtk.ScrolledWindow):
                child = widget.get_child()
                return copy_document(child) if child is not None else ""
            if not isinstance(widget, (Gtk.Box, Gtk.Viewport)):
                return ""
            parts = []
            child = widget.get_first_child()
            while child is not None:
                value = copy_document(child)
                if value:
                    parts.append(value)
                child = child.get_next_sibling()
            horizontal = isinstance(widget, Gtk.Box) and widget.get_orientation() == Gtk.Orientation.HORIZONTAL
            if horizontal:
                return " | ".join(parts)
            return "\n".join(parts)

        def monitoring_header(dialog, panel, title, role):
            # Používáme stejný mechanismus přesunu jako hlavní panel.
            dialog.set_decorated(False)
            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

            handle = Gtk.Button(label=tr("⋮"))
            handle.add_css_class("monitor-control")
            handle.set_tooltip_text(tr("Podrž a táhni pro přesunutí okna"))
            header.append(handle)

            make_copyable(title)
            title.set_hexpand(True)
            title.set_xalign(0)
            header.append(title)

            close = Gtk.Button(label=tr("×"))
            close.add_css_class("monitor-control")
            close.set_tooltip_text(tr("Zavřít toto okno"))
            close.connect("clicked", lambda button: dialog.close())
            header.append(close)

            gesture = Gtk.GestureDrag()
            gesture.set_button(1)
            gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

            def begin_monitor_move(controller, start_x, start_y):
                event = controller.get_current_event()
                surface = dialog.get_surface()
                device = controller.get_device()
                if event is None or surface is None or device is None:
                    return
                point = Graphene.Point().init(start_x, start_y)
                success, window_point = handle.compute_point(dialog, point)
                if success:
                    layout.manual_move(role)
                    surface.begin_move(device, 1, window_point.x,
                                       window_point.y, event.get_time())

            gesture.connect("drag-begin", begin_monitor_move)
            handle.add_controller(gesture)
            panel.append(header)

        def add_resize_grip(dialog, panel, role):
            grip = Gtk.Button(label=tr("◢"))
            grip.add_css_class("monitor-control")
            grip.set_halign(Gtk.Align.END)
            grip.set_cursor_from_name("se-resize")
            grip.set_tooltip_text(tr("Podrž levé tlačítko a táhni pro změnu velikosti okna"))
            gesture = Gtk.GestureClick()
            gesture.set_button(1)
            gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

            def begin_resize(controller, n_press, start_x, start_y):
                event = controller.get_current_event()
                surface = dialog.get_surface()
                device = controller.get_device()
                if event is None or surface is None or device is None:
                    return
                point = Graphene.Point().init(start_x, start_y)
                success, window_point = grip.compute_point(dialog, point)
                if success:
                    layout.manual_move(role, resize=True)
                    surface.begin_resize(Gdk.SurfaceEdge.SOUTH_EAST, device, 1,
                                         window_point.x, window_point.y, event.get_time())

            gesture.connect("pressed", begin_resize)
            grip.add_controller(gesture)
            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            copy_all = Gtk.Button(label=tr("Kopírovat vše"))
            copy_all.add_css_class("monitor-control")
            copy_all.set_hexpand(True)
            copy_all.set_tooltip_text(tr("Zkopírovat všechny údaje tohoto okna, kromě chráněného sériového čísla"))
            def restore_caption():
                copy_all.set_label(tr("Kopírovat vše"))
                return False
            def on_copy_all(_button):
                success = clipboard_text(panel, copy_document(panel))
                copy_all.set_label(tr("Zkopírováno" if success else "Kopírování selhalo"))
                GLib.timeout_add(1600, restore_caption)
            copy_all.connect("clicked", on_copy_all)
            footer.append(copy_all)
            footer.append(grip)
            panel.append(footer)

        def configure_natural_scroll(scroll):
            # Leave room for the desktop panel, the title and the window border.
            # GDK monitor geometry is in logical pixels, like GTK measurements.
            content_limit = 560
            surface = window.get_surface()
            if surface is not None:
                monitor = window.get_display().get_monitor_at_surface(surface)
                if monitor is not None:
                    geometry = monitor.get_geometry()
                    content_limit = max(120, int(geometry.height * 0.88) - 100)
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.set_propagate_natural_height(True)
            scroll.set_max_content_height(content_limit)
            scroll.set_vexpand(True)

        def wrap_monitor_body(panel):
            # Keep move handle and close button in a fixed header.
            header = panel.get_first_child()
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                              spacing=panel.get_spacing())
            child = header.get_next_sibling()
            while child is not None:
                next_child = child.get_next_sibling()
                panel.remove(child)
                content.append(child)
                child = next_child
            scroll = Gtk.ScrolledWindow()
            scroll.set_child(content)
            configure_natural_scroll(scroll)
            panel.append(scroll)
            return scroll

        def dmi_value(filename):
            return read_text(os.path.join("/sys/class/dmi/id", filename)) or "Nedostupné"

        # Tlačítko G15 otevře samostatné okno s informacemi o počítači a systému.
        detected_model = dmi_value("product_name")
        model_caption = detected_model.removeprefix("Dell ")
        brand = tool_tile(model_caption if detected_model != "Nedostupné" else "Systém",
                          "computer-symbolic", "Informace o počítači a systému")
        app_rows[0].append(brand)

        info_window = Gtk.Window(application=self)
        info_window.add_css_class("g15-temperature-window")
        info_window.set_title(tr("DCC – Informace o systému"))
        info_window.set_default_size(560, -1)
        info_window.set_resizable(True)
        info_window.set_hide_on_close(True)

        info_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        info_panel.add_css_class("temperature-panel")
        for setter in (info_panel.set_margin_top, info_panel.set_margin_bottom,
                       info_panel.set_margin_start, info_panel.set_margin_end):
            setter(0)
        info_title = Gtk.Label(label=tr("INFORMACE O SYSTÉMU"))
        info_title.add_css_class("temperature-heading")
        monitoring_header(info_window, info_panel, info_title, "info")

        info_scroll = Gtk.ScrolledWindow()
        configure_natural_scroll(info_scroll)
        info_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        info_content.set_margin_end(8)
        info_scroll.set_child(info_content)
        info_panel.append(info_scroll)
        add_resize_grip(info_window, info_panel, "info")
        info_window.set_child(info_panel)

        info_values = {}
        serial_button = Gtk.Button(label=tr("Zobrazit"))
        serial_button.add_css_class("monitor-control")
        serial_button.set_tooltip_text(tr("Zobrazit sériové číslo po systémovém ověření"))
        serial_epoch = 0
        serial_reading = False
        serial_visible = False

        def info_section(title):
            heading = make_copyable(Gtk.Label(label=tr(title)))
            heading.set_xalign(0)
            heading.set_margin_top(5)
            heading.add_css_class("temperature-heading")
            info_content.append(heading)

        def info_row(key, caption):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            name_label = make_copyable(Gtk.Label(label=tr(caption)))
            name_label.set_xalign(0)
            name_label.set_hexpand(True)
            name_label.set_wrap(True)
            name_label.set_max_width_chars(24)
            value_label = make_copyable(Gtk.Label(label=tr("Načítám…")))
            value_label.set_xalign(1)
            value_label.set_wrap(True)
            value_label.set_max_width_chars(36)
            value_label.add_css_class("temperature-value")
            row.append(name_label)
            if key == "serial":
                controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                value_label._g15_serial = True
                value_label.set_text(tr("Skryto"))
                controls.append(value_label)
                controls.append(serial_button)
                row.append(controls)
            else:
                row.append(value_label)
            info_content.append(row)
            info_values[key] = value_label

        def cpu_model():
            data = read_text("/proc/cpuinfo") or ""
            for line in data.splitlines():
                if line.lower().startswith(("model name", "hardware")) and ":" in line:
                    return line.split(":", 1)[1].strip()
            return "Nedostupné"

        def format_uptime():
            raw = read_text("/proc/uptime")
            if not raw:
                return "Nedostupné"
            seconds = int(float(raw.split()[0]))
            days, remainder = divmod(seconds, 86400)
            hours, remainder = divmod(remainder, 3600)
            minutes = remainder // 60
            parts = []
            if days:
                parts.append(f"{days} d")
            parts.extend((f"{hours} h", f"{minutes} min"))
            return " ".join(parts)

        def memory_values():
            values = {}
            for line in (read_text("/proc/meminfo") or "").splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    try:
                        values[key] = int(value.strip().split()[0])
                    except (ValueError, IndexError):
                        pass
            total = values.get("MemTotal")
            available = values.get("MemAvailable")
            if not total or available is None:
                return "Nedostupné"
            used = total - available
            return f"{used / 1024:.0f} MB / {total / 1024:.0f} MB ({used * 100 / total:.1f} %)"

        def cpu_usage():
            line = (read_text("/proc/stat") or "").splitlines()
            if not line or not line[0].startswith("cpu "):
                return None
            try:
                values = [int(value) for value in line[0].split()[1:]]
                idle = values[3] + (values[4] if len(values) > 4 else 0)
                total = sum(values[:8])
                previous = getattr(self, "_info_cpu_previous", None)
                self._info_cpu_previous = (total, idle)
                if previous is None:
                    return None
                total_delta = total - previous[0]
                idle_delta = idle - previous[1]
                if total_delta <= 0:
                    return None
                return max(0.0, min(100.0, 100.0 * (total_delta - idle_delta) / total_delta))
            except (ValueError, IndexError):
                return None

        # Inventář hardwaru se načítá na pozadí pouze při otevření okna.
        inventory_busy = False
        inventory_last = 0.0
        smart_cache = {}  # pouze v RAM, s identitou diskseq
        physical_records = []

        def update_system_disks(records=None):
            nonlocal physical_records
            prune_smart_cache(smart_cache)
            if records is not None:
                physical_records = records
            physical_records = [disk for disk in physical_records if disk_record_current(disk)]
            set_live_text(info_values["physical_disks"], "\n\n".join(
                format_disk_record(disk, smart_cache.get(disk.get("cache_key"), ((), ""))[0], language)
                for disk in physical_records) or tr("Nedostupné"), translated=True)

        def refresh_hardware_inventory(force=False):
            nonlocal inventory_busy, inventory_last
            if inventory_busy or (not force and time.monotonic() - inventory_last < 30):
                return
            inventory_busy = True

            def worker():
                readings = {}
                def collect(key, callback):
                    try:
                        value = callback()
                        readings[key] = str(value) if value else "Nedostupné"
                    except (OSError, ValueError, TypeError, AttributeError):
                        readings[key] = "Nedostupné"
                try:
                    names = pci_names()
                    collect("physical_cores", detect_cpu_cores)
                    collect("gpu", lambda: "\n\n".join(detect_graphics(names)))
                    try:
                        readings["physical_disks"] = detect_disk_records()
                    except (OSError, ValueError, TypeError, AttributeError):
                        readings["physical_disks"] = []
                    collect("network", lambda: "\n\n".join(detect_network(names)))
                    collect("sensors", lambda: f"{len(read_temperature_sensors())} dostupných měření")
                    collect("fan_count", lambda: f"{len(detect_fan_sensors(model=detected_model))} snímačů otáček")
                    collect("battery_count", lambda: "\n".join(battery_name(path) for path in detect_power()[0])
                            or "Žádná dostupná baterie")
                finally:
                    GLib.idle_add(finished, readings)

            def finished(readings):
                nonlocal inventory_busy, inventory_last
                inventory_busy = False
                inventory_last = time.monotonic()
                for key, value in readings.items():
                    if key == "physical_disks":
                        update_system_disks(value)
                    else:
                        set_live_text(info_values[key], value)
                return False

            threading.Thread(target=worker, daemon=True).start()

        info_section("POČÍTAČ")
        info_row("manufacturer", "Výrobce")
        info_row("product", "Model notebooku")
        info_row("serial", "Sériové číslo (Service Tag)")
        info_row("board", "Základní deska")
        info_row("bios", "Verze BIOSu")
        info_row("bios_date", "Datum BIOSu")
        info_section("PROCESOR A GRAFIKA")
        info_row("cpu", "Procesor")
        info_row("physical_cores", "Fyzická jádra CPU")
        info_row("cores", "Logická CPU vlákna")
        info_row("gpu", "Grafické adaptéry")
        info_row("cpu_load", "Aktuální vytížení CPU")
        info_section("PAMĚŤ A ÚLOŽIŠTĚ")
        info_row("ram", "Využití RAM")
        info_row("disk", "Systémový souborový systém – volné místo")
        info_row("physical_disks", "Rozpoznané fyzické disky")
        info_section("SÍŤOVÝ HARDWARE")
        info_row("network", "Wi-Fi a fyzické síťové adaptéry")
        info_section("NAPÁJENÍ A SNÍMAČE")
        info_row("battery_count", "Rozpoznané baterie")
        info_row("power_sources", "Napájecí zdroje")
        info_row("sensors", "Teplotní senzory")
        info_row("fan_count", "Ventilátory")
        info_section("OPERAČNÍ SYSTÉM")
        info_row("os", "Distribuce")
        info_row("kernel", "Kernel Linux")
        info_row("arch", "Architektura")
        info_row("host", "Název počítače")
        info_row("uptime", "Doba běhu systému")

        def hide_serial(*_args):
            nonlocal serial_epoch, serial_visible
            serial_epoch += 1
            serial_visible = False
            info_values["serial"].set_text(tr("Skryto"))
            info_values["serial"].set_tooltip_text(tr(None))
            serial_button.set_label(tr("Zobrazit"))
            serial_button.set_sensitive(not serial_reading)

        def serial_window_visibility(*_args):
            if not info_window.get_visible():
                hide_serial()

        def show_serial(_button):
            nonlocal serial_reading, serial_visible, serial_epoch
            if serial_visible:
                hide_serial()
                return
            if serial_reading:
                return
            serial_reading = True
            serial_epoch += 1
            token = serial_epoch
            serial_button.set_sensitive(False)
            info_values["serial"].set_text(tr("Čekám na ověření…"))

            def worker():
                value, error = read_protected_serial()
                GLib.idle_add(finished, value, error)

            def finished(value, error):
                nonlocal serial_reading, serial_visible
                serial_reading = False
                serial_button.set_sensitive(True)
                if token != serial_epoch or not info_window.get_visible():
                    return False
                if value is not None:
                    serial_visible = True
                    info_values["serial"].set_text(value)
                    serial_button.set_label(tr("Skrýt"))
                else:
                    info_values["serial"].set_text(tr(error or "Nedostupné"))
                    serial_button.set_label(tr("Zkusit znovu"))
                return False

            threading.Thread(target=worker, daemon=True).start()

        serial_button.connect("clicked", show_serial)
        info_window.connect("notify::visible", serial_window_visibility)
        def clear_serial_on_exit(*_args):
            hide_serial()
            return False
        window.connect("close-request", clear_serial_on_exit)

        def refresh_system_info():
            try:
                os_info = platform.freedesktop_os_release()
                os_name = os_info.get("PRETTY_NAME", "Neznámý systém")
            except (AttributeError, OSError):
                os_name = "Neznámý systém"
            set_live_text(info_values["manufacturer"], dmi_value("sys_vendor"))
            set_live_text(info_values["product"], dmi_value("product_name"))
            set_live_text(info_values["board"], dmi_value("board_name"))
            bios = dmi_value("bios_version")
            bios_date = dmi_value("bios_date")
            set_live_text(info_values["bios"], bios or "Nedostupné")
            set_live_text(info_values["bios_date"], bios_date or "Nedostupné")
            set_live_text(info_values["cpu"], cpu_model())
            set_live_text(info_values["cores"], str(os.cpu_count() or "Nedostupné"))
            set_live_text(info_values["power_sources"], "\n".join(detect_power()[1]) or "Nedostupné")
            load = cpu_usage()
            set_live_text(info_values["cpu_load"], f"{load:.1f} %" if load is not None else "Měřím…")
            set_live_text(info_values["ram"], memory_values())
            try:
                disk = shutil.disk_usage("/")
                set_live_text(info_values["disk"], f"{disk.free / (1024 ** 3):.1f} GiB volných z {disk.total / (1024 ** 3):.1f} GiB")
            except OSError:
                set_live_text(info_values["disk"], "Nedostupné")
            set_live_text(info_values["os"], os_name)
            set_live_text(info_values["kernel"], platform.release())
            set_live_text(info_values["arch"], platform.machine())
            set_live_text(info_values["host"], platform.node())
            set_live_text(info_values["uptime"], format_uptime())
            return True

        display_interval = load_display_interval(display_settings_path())
        display_timers = []

        def display_seconds(default):
            return display_interval or default

        def register_display_timer(default, callback):
            display_timers.append([default, callback,
                                   GLib.timeout_add_seconds(display_seconds(default), callback)])

        def update_visible_system_info():
            if info_window.get_visible():
                refresh_system_info()
                refresh_hardware_inventory()
            return True

        register_display_timer(5, update_visible_system_info)

        def open_system_info(button):
            refresh_system_info()
            layout.open("info")
            refresh_hardware_inventory(force=True)

        brand.connect("clicked", open_system_info)

        def show_notice(title, message, error=False):
            if self.tray_visibility and not window.get_visible():
                self.tray_visibility.show()
            dialog = Gtk.MessageDialog(
                transient_for=window, modal=False, destroy_with_parent=True,
                message_type=Gtk.MessageType.ERROR if error else Gtk.MessageType.INFO,
                buttons=Gtk.ButtonsType.OK, text=tr(title),
                secondary_text=tr(message),
            )
            dialog.connect("response", lambda dlg, response: dlg.destroy())
            dialog.present()
            return False

        def downloads_directory():
            try:
                result = subprocess.run(["xdg-user-dir", "DOWNLOAD"],
                    capture_output=True, text=True, timeout=2, check=False)
                folder = result.stdout.strip()
                if result.returncode == 0 and os.path.isabs(folder) and os.path.isdir(folder):
                    return folder
            except (OSError, subprocess.TimeoutExpired):
                pass
            for folder in ("Downloads", "Stažené"):
                path = os.path.join(os.path.expanduser("~"), folder)
                if os.path.isdir(path):
                    return path
            return os.path.expanduser("~")

        # Stav aplikací se načítá na pozadí, bez blokování teplotní ochrany.
        app_states = {}
        app_buttons = {}
        app_scan_running = False
        app_scan_callbacks = []
        pending_tool_clicks = set()
        last_app_scan = 0.0
        app_details = {}
        app_actions = {}
        dependency_values = {}
        tool_names = {tool[0]: tool[2] for tool in APP_TOOLS}
        tool_names.update(downloads="Skripty", svg="Převod SVG")

        def app_state(key):
            return app_states.get("inkscape" if key == "svg" else key)

        def state_message(state):
            if state is None:
                return "Načítám…"
            if state["commands"]:
                return "Připraveno · " + ("Flatpak" if len(state["commands"][0]) > 1 else "nativní aplikace")
            if state["uncertain"]:
                return "Flatpak se nepodařilo ověřit"
            return "Chybí · APT: " + state["package"] if state["candidate"] else "Chybí · balíček nyní nelze ověřit"

        def update_app_buttons():
            for key, (button, caption, tooltip) in app_buttons.items():
                state = app_state(key)
                missing = state is not None and not state["commands"]
                if missing:
                    button.add_css_class("missing-tool")
                else:
                    button.remove_css_class("missing-tool")
                button.set_tooltip_text(tr(tooltip + "\n" + state_message(state)
                    + ("\nKliknutím zobrazíte možnost instalace." if missing else "")))
                if key in app_details:
                    set_live_text(app_details[key], state_message(state))
                    app_actions[key].set_label(tr("Spustit" if state and state["commands"]
                                               else "Instalovat" if state and state["candidate"]
                                               else "Zjistit"))

        def refresh_app_tools(callback=None):
            nonlocal app_scan_running
            if callback is not None:
                app_scan_callbacks.append(callback)
            if app_scan_running:
                return
            app_scan_running = True
            def worker():
                try:
                    result = scan_app_tools()
                except Exception:
                    result = None
                try:
                    dependencies = scan_dependencies()
                except Exception:
                    dependencies = None
                GLib.idle_add(finished, result, dependencies)
            def finished(result, dependencies):
                nonlocal app_scan_running, last_app_scan
                app_scan_running = False
                last_app_scan = time.monotonic()
                if result is not None:
                    app_states.clear()
                    app_states.update(result)
                update_app_buttons()
                if result is None:
                    set_live_text(app_scan_status, "Kontrolu se nepodařilo dokončit. Zkuste znovu.")
                else:
                    n = sum(bool(app_state(key)["commands"]) for key in app_buttons if app_state(key))
                    set_live_text(app_scan_status, f"Dostupné nástroje: {n} / {len(app_buttons)}")
                for label in dependency_values.values():
                    set_live_text(label, "Kontrola se nezdařila.")
                if dependencies is not None:
                    for _, items in dependencies:
                        for caption, status in items:
                            if caption in dependency_values:
                                set_live_text(dependency_values[caption], status)
                callbacks = app_scan_callbacks[:]
                app_scan_callbacks.clear()
                for callback in callbacks:
                    callback()
                return False
            set_live_text(app_scan_status, "Zjišťuji nainstalované aplikace…")
            threading.Thread(target=worker, daemon=True).start()

        def run_commands(commands):
            for command in commands:
                try:
                    subprocess.Popen(list(command), start_new_session=True, env=child_environment())
                    return True
                except OSError:
                    continue
            return False

        def offer_install(key):
            state = app_state(key)
            caption = tool_names[key]
            if state is None:
                show_notice("Kontrola nedokončena", "Zkuste znovu načíst dostupnost aplikací.", True)
                return
            pkg = state["package"]
            if not state["candidate"]:
                show_notice("Aplikace není dostupná", f"{caption} nebyla nalezena. Balíček {pkg} se v místní nabídce APT nepodařilo ověřit. Lze použít správce softwaru distribuce a poté znovu načíst stav.", True)
                return
            command = terminal_install_command([pkg])
            apt_command = "sudo apt-get install " + pkg
            dialog = Gtk.MessageDialog(transient_for=window, modal=True,
                destroy_with_parent=True, message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.NONE, text=tr(f"Chybí aplikace: {caption}"),
                secondary_text=tr(f"Balíček: {pkg}\nDostupná verze: {state['candidate']}\n{apt_command}\n\nInstalace proběhne z nastavených repozitářů. APT zobrazí změny a vyžádá potvrzení."))
            dialog.add_button(tr("Zrušit"), Gtk.ResponseType.CANCEL)
            dialog.add_button(tr("Kopírovat příkaz"), Gtk.ResponseType.APPLY)
            if command:
                dialog.add_button(tr("Instalovat v terminálu"), Gtk.ResponseType.OK)
            dialog.set_default_response(Gtk.ResponseType.CANCEL)
            def respond(dlg, response):
                dlg.destroy()
                if response == Gtk.ResponseType.APPLY:
                    clipboard_text(window, apt_command)
                elif response == Gtk.ResponseType.OK and command:
                    if not run_commands([command]):
                        show_notice("Terminál nelze spustit", apt_command, True)
            dialog.connect("response", respond)
            dialog.present()

        def activate_tool(key, button=None):
            if key in pending_tool_clicks:
                return
            pending_tool_clicks.add(key)
            def ready():
                pending_tool_clicks.discard(key)
                state = app_state(key)
                if state and state["commands"]:
                    if key == "svg":
                        convert_svg(button or app_buttons[key][0])
                        return
                    commands = state["commands"]
                    if key == "downloads":
                        commands = [(*cmd, downloads_directory()) for cmd in commands]
                    if run_commands(commands):
                        return
                    show_notice("Program nelze spustit", "Zjištěná aplikace se nespustila. Zkontrolujte instalaci.", True)
                    return
                offer_install(key)
            if not app_state(key) or not app_state(key)["commands"]:
                refresh_app_tools(ready)
            else:
                ready()

        def add_tool(key, row, label, icon, tooltip):
            btn = tool_tile(label, icon, tooltip)
            app_buttons[key] = (btn, label, tooltip)
            app_rows[row].append(btn)
            btn.connect("clicked", lambda button: activate_tool(key, button))
            return btn

        for key, row, label, icon, desc, *_ in APP_TOOLS[:4]:
            add_tool(key, row, label, icon, desc)
        add_tool("downloads", 1, "Skripty", "folder-symbolic", "Otevřít složku pro stahování")
        for key, row, label, icon, desc, *_ in APP_TOOLS[4:8]:
            add_tool(key, row, label, icon, desc)

        def create_file_dialog(title, action, accept_label):
            # Běžný GTK dialog, bez portálového nativního dialogu.
            # Panel zůstává ovladatelný; dialog se zavře spolu s panelem.
            dialog = Gtk.FileChooserDialog(
                title=tr(title), transient_for=window, action=action,
                modal=False, destroy_with_parent=True
            )
            dialog.add_button(tr("Zrušit"), Gtk.ResponseType.CANCEL)
            dialog.add_button(tr(accept_label), Gtk.ResponseType.ACCEPT)
            dialog.set_default_response(Gtk.ResponseType.ACCEPT)
            return dialog

        def convert_svg(button):
            # Po dobu výběru je vypnuté pouze tlačítko převodu.
            converter = tuple(app_state("inkscape")["commands"][0])
            chooser = create_file_dialog("Vyber SVG", Gtk.FileChooserAction.OPEN, "Otevřít")
            button.set_sensitive(False)
            svg_filter = Gtk.FileFilter()
            svg_filter.set_name(tr("SVG obrázky"))
            svg_filter.add_pattern("*.svg")
            svg_filter.add_pattern("*.SVG")
            chooser.add_filter(svg_filter)

            def source_selected(dialog, response):
                selected = dialog.get_file() if response == Gtk.ResponseType.ACCEPT else None
                dialog.destroy()
                if selected is None or selected.get_path() is None:
                    button.set_sensitive(True)
                    return
                source = selected.get_path()
                save = create_file_dialog(
                    "Uložit jako PNG nebo PDF (podle přípony)",
                    Gtk.FileChooserAction.SAVE, "Převést"
                )
                try:
                    save.set_current_folder(selected.get_parent())
                except GLib.Error:
                    pass
                save.set_current_name(os.path.splitext(os.path.basename(source))[0] + ".png")

                def destination_selected(dialog, response):
                    result = dialog.get_file() if response == Gtk.ResponseType.ACCEPT else None
                    dialog.destroy()
                    if result is None or result.get_path() is None:
                        button.set_sensitive(True)
                        return
                    target = result.get_path()
                    extension = os.path.splitext(target)[1].lower()
                    if extension not in (".png", ".pdf"):
                        button.set_sensitive(True)
                        show_notice("Neplatný formát", "Zadej název s příponou .png nebo .pdf.", True)
                        return
                    if os.path.realpath(source) == os.path.realpath(target):
                        button.set_sensitive(True)
                        show_notice("Neplatný cíl", "Zdrojový soubor nelze přepsat.", True)
                        return

                    def finished(title, message, error):
                        button.set_sensitive(True)
                        return show_notice(title, message, error)

                    def worker():
                        temporary = None
                        try:
                            fd, temporary = tempfile.mkstemp(
                                prefix=".g15-svg-", suffix=extension,
                                dir=os.path.dirname(target)
                            )
                            os.close(fd)
                            process = subprocess.run(
                                [*converter, source,
                                 "--export-type=" + extension[1:],
                                 "--export-filename=" + temporary],
                                capture_output=True, text=True, timeout=120, env=child_environment()
                            )
                            if process.returncode != 0 or os.path.getsize(temporary) == 0:
                                raise RuntimeError(process.stderr.strip() or "Převod se nezdařil.")
                            os.replace(temporary, target)
                            temporary = None
                            GLib.idle_add(finished, "Převod dokončen", target, False)
                        except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
                            GLib.idle_add(finished, "Převod se nepodařil", str(exc), True)
                        finally:
                            if temporary is not None:
                                try:
                                    os.unlink(temporary)
                                except OSError:
                                    pass

                    threading.Thread(target=worker, daemon=True).start()

                save.connect("response", destination_selected)
                save.present()

            chooser.connect("response", source_selected)
            chooser.present()

        svg_button = add_tool("svg", 2, "Převod SVG", "document-save-as-symbolic", "Převod SVG na PNG nebo PDF")
        for key, row, label, icon, desc, *_ in APP_TOOLS[8:]:
            add_tool(key, row, label, icon, desc)

        def apply_panel_visibility():
            tiles = {"system": brand, **{key: button[0] for key, button in app_buttons.items()}}
            for row in app_rows:
                while (child := row.get_first_child()) is not None:
                    row.remove(child)
            rows = panel_tool_rows(preferences["visible_tools"])
            for index, row in enumerate(app_rows):
                row.set_visible(index < len(rows))
                if index < len(rows):
                    for key in rows[index]:
                        row.append(tiles[key])

        apply_panel_visibility()

        apps_window = Gtk.Window(application=self)
        apps_window.add_css_class("g15-temperature-window")
        apps_window.set_title(tr("DCC – Dostupnost aplikací"))
        apps_window.set_resizable(True)
        apps_window.set_hide_on_close(True)
        apps_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        apps_panel.add_css_class("temperature-panel")
        title = Gtk.Label(label=tr("DOSTUPNOST APLIKACÍ"))
        title.add_css_class("temperature-heading")
        monitoring_header(apps_window, apps_panel, title, "apps")
        app_scan_status = make_copyable(Gtk.Label(label=tr("Načítám…")))
        app_scan_status.set_xalign(0)
        app_scan_status.set_wrap(True)
        apps_panel.append(app_scan_status)
        dependency_note = Gtk.Label(label=tr("Kontrola pouze čte stav, nic automaticky neinstaluje."))
        dependency_note.set_wrap(True)
        dependency_note.set_xalign(0)
        apps_panel.append(dependency_note)
        dependency_expander = Gtk.Expander(label=tr("Kontrola systému a závislostí"))
        dependency_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        dependency_expander.set_child(dependency_body)
        apps_panel.append(dependency_expander)
        for group, captions in (
            ("ZÁKLADNÍ SOUČÁSTI", ("Python 3", "GTK 4", "Graphene / PyGObject", "Rozšířené informace o PCI · lspci",
             "Přehled disků · lsblk", "Otevírání složek · xdg-open",
             "Uživatelské složky · xdg-user-dir", "Dostupné snímače hwmon")),
            ("VOLITELNÉ SOUČÁSTI A OVLADAČE", ("Rozmístění oken X11 · wmctrl",
             "Systémové ověřování · pkexec", "Instalace aplikací z APT", "Podpora Flatpak",
             "Čtení SMART · smartctl", "Pomocník SMART", "Pomocníci ručního řízení G15")),
        ):
            heading = Gtk.Label(label=tr(group))
            heading.add_css_class("temperature-heading")
            heading.set_xalign(0)
            dependency_body.append(heading)
            for caption in captions:
                box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                name = make_copyable(Gtk.Label(label=tr(caption)))
                name.set_wrap(True)
                name.set_xalign(0)
                name.set_hexpand(True)
                value = make_copyable(Gtk.Label(label=tr("Načítám…")))
                value.set_wrap(True)
                value.set_max_width_chars(32)
                value.set_xalign(1)
                value.add_css_class("temperature-value")
                dependency_values[caption] = value
                box.append(name)
                box.append(value)
                dependency_body.append(box)
        for key, (_, caption, _) in app_buttons.items():
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            description = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            description.set_hexpand(True)
            name = make_copyable(Gtk.Label(label=tr(caption)))
            name.set_xalign(0)
            status = make_copyable(Gtk.Label(label=tr("Načítám…")))
            status.set_xalign(0)
            status.set_wrap(True)
            status.add_css_class("temperature-source")
            description.append(name)
            description.append(status)
            app_details[key] = status
            row.append(description)
            action = Gtk.Button(label=tr("Zjistit"))
            app_actions[key] = action
            action.add_css_class("monitor-control")
            action.connect("clicked", lambda _, ident=key: activate_tool(ident))
            row.append(action)
            apps_panel.append(row)
        apps_scroll = wrap_monitor_body(apps_panel)
        refresh_button = Gtk.Button(label=tr("Znovu načíst"))
        refresh_button.add_css_class("monitor-control")
        refresh_button.connect("clicked", lambda _: refresh_app_tools())
        apps_panel.append(refresh_button)
        add_resize_grip(apps_window, apps_panel, "apps")
        apps_window.set_child(apps_panel)

        def refresh_tools_on_focus(win, *_):
            if win.is_active() and time.monotonic() - last_app_scan > 10:
                refresh_app_tools()
        window.connect("notify::is-active", refresh_tools_on_focus)
        apps_window.connect("notify::is-active", refresh_tools_on_focus)

        packaged = os.path.realpath(__file__) == "/usr/lib/dell-control-center/control_center.py"
        helper_base = "/usr/lib/dell-control-center" if packaged else "/usr/local/bin"
        fan_set_helper = os.path.join(helper_base, "g15-fan-set")
        fan_mode_helper = os.path.join(helper_base, "g15-fan-mode")
        fan_chips = {read_text(os.path.join(base, "name"))
                     for base in glob.glob("/sys/class/hwmon/hwmon*")}
        fan_driver = ("alienware_wmi" if "alienware_wmi" in fan_chips
                      else "dell_smm" if "dell_smm" in fan_chips else None)
        manual_supported = (
            model_caption.lower() == "g15 5530"
            and "dell" in dmi_value("sys_vendor").lower()
            and fan_driver == "alienware_wmi"
            and any(
                read_text(os.path.join(base, "name")) == "alienware_wmi"
                and all(os.path.isfile(os.path.join(base, name))
                        for name in ("fan1_boost", "fan2_boost"))
                for base in glob.glob("/sys/class/hwmon/hwmon*")
            )
            and all(os.access(path, os.X_OK) for path in
                    (fan_set_helper, fan_mode_helper))
        )

        # Testovací .deb nemění oprávnění a záměrně neaktivuje zápisy do hwmon.
        # Ruční řízení v rozbalené/uživatelské V49 zůstává stejné jako ve V46.
        if packaged:
            manual_supported = False
        fans_button = Gtk.Button(label=tr("✿ Ventilátory"))

        # Samostatné okno s detekovanými snímači ventilátorů.
        fans_window = Gtk.Window(application=self)
        fans_window.add_css_class("g15-temperature-window")
        fans_window.set_title(tr("DCC – Ventilátory"))
        fans_window.set_default_size(420, -1)
        fans_window.set_resizable(True)
        fans_window.set_hide_on_close(True)

        fans_panel = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=10
        )
        fans_panel.add_css_class("temperature-panel")
        fans_panel.set_margin_top(0)
        fans_panel.set_margin_bottom(0)
        fans_panel.set_margin_start(0)
        fans_panel.set_margin_end(0)

        fans_title = Gtk.Label(label=tr("OTÁČKY VENTILÁTORŮ"))
        fans_title.set_xalign(0)
        fans_title.add_css_class("temperature-heading")
        monitoring_header(fans_window, fans_panel, fans_title, "fans")

        fans_status = make_copyable(Gtk.Label(label=tr("Načítám otáčky…")))
        fans_status.set_xalign(0)
        fans_status.set_wrap(True)
        fans_panel.append(fans_status)

        fan_value_labels = {}

        def sensor_temperature_limit(path, component):
            limits = []
            if path and path.endswith("_input"):
                stem = path[:-6]
                for suffix, margin in (("_max", 5), ("_crit", 10)):
                    try:
                        value = float(read_text(stem + suffix)) / 1000.0
                        if math.isfinite(value) and 20 <= value <= 150:
                            limits.append(value - margin)
                    except (TypeError, ValueError):
                        pass
            if limits:
                return min(limits), "mez ovladače s bezpečnostní rezervou"
            fallback = {"cpu": 90.0, "gpu": 85.0}.get(component)
            return fallback, "výchozí ochranná hranice programu" if fallback is not None else "mez není dostupná"

        def set_temperature_color(label, degrees, component, path=None):
            for css_class in ("temperature-white", "temperature-green",
                              "temperature-blue", "temperature-red"):
                label.remove_css_class(css_class)
            limit, reason = sensor_temperature_limit(path, component)
            if limit is not None:
                label.set_tooltip_text(tr(f"Červená od {limit:.0f} °C – {reason}"))
            else:
                label.set_tooltip_text(tr("Ovladač neposkytuje teplotní mez."))
            if degrees is None or limit is None:
                color = "temperature-white"
            elif degrees >= limit:
                color = "temperature-red"
            elif degrees >= limit - 10:
                color = "temperature-blue"
            elif degrees >= 40:
                color = "temperature-green"
            else:
                color = "temperature-white"
            label.add_css_class(color)

        def monitoring_heading(panel, caption):
            heading = make_copyable(Gtk.Label(label=tr(caption)))
            heading.set_xalign(0)
            heading.set_margin_top(5)
            heading.add_css_class("temperature-heading")
            panel.append(heading)
            return heading

        def monitoring_row(panel, caption, source):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            names.set_hexpand(True)
            for message, style in ((caption, None), (source, "temperature-source")):
                label = make_copyable(Gtk.Label(label=tr(message)))
                label.set_xalign(0)
                label.set_wrap(True)
                if style:
                    label.add_css_class(style)
                names.append(label)
            value_label = make_copyable(Gtk.Label(label=tr("—")))
            value_label.set_xalign(1)
            value_label.add_css_class("temperature-value")
            row.append(names)
            row.append(value_label)
            panel.append(row)
            return value_label

        fan_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        fans_panel.append(fan_content)
        fan_signature = None

        def refresh_fans():
            nonlocal fan_signature
            sensors = detect_fan_sensors(model=detected_model)
            temperatures = read_temperature_sensors()
            # Zobrazíme všechny skutečně dostupné otáčky a nejvyšší hlášenou
            # teplotu dané komponenty, bez odvozování role neoznačeného ventilátoru.
            hottest = {}
            for reading in temperatures:
                component = reading[6]
                if component in ("cpu", "gpu") and (
                        component not in hottest or reading[-1] > hottest[component][-1]):
                    hottest[component] = reading
            temperature_sources = tuple(sorted(hottest))
            signature = (tuple(sensors), temperature_sources)
            if signature != fan_signature:
                fan_signature = signature
                while (child := fan_content.get_first_child()) is not None:
                    fan_content.remove(child)
                fan_value_labels.clear()
                for group, component in (("Procesor (CPU)", "cpu"),
                                         ("Grafická karta (GPU)", "gpu"),
                                         ("Ostatní ventilátory", None)):
                    group_sensors = [item for item in sensors if item[0] == group]
                    if not group_sensors and component not in hottest:
                        continue
                    monitoring_heading(fan_content, group)
                    for _, caption, source, path in group_sensors:
                        fan_value_labels[path] = monitoring_row(fan_content, caption, source)
                    if component in hottest:
                        reading = hottest[component]
                        caption = ("Nejvyšší hlášená teplota procesoru" if component == "cpu"
                                   else "Nejvyšší hlášená teplota grafiky")
                        fan_value_labels[component] = monitoring_row(fan_content, caption, "Nejvyšší z dostupných teplotních snímačů")
            readable = 0
            for _, _, _, path in sensors:
                rpm = read_number(path)
                label = fan_value_labels[path]
                if rpm is not None and rpm >= 0:
                    readable += 1
                    set_live_text(label, f"{rpm:.0f} RPM")
                else:
                    set_live_text(label, "Nedostupné")
            for component, reading in hottest.items():
                label = fan_value_labels[component]
                set_live_text(label, f"{reading[-1]:.1f} °C")
                set_temperature_color(label, reading[-1], component, reading[5])
                label.set_tooltip_text(tr(reading[4] + "\n" + (label.get_tooltip_text() or "")))
            set_live_text(fans_status,
                f"Čitelné snímače otáček: {readable} / {len(sensors)} · aktualizace každé {display_seconds(2)} s"
                if sensors else "Ovladače neposkytují snímače otáček ventilátorů.")
            return True

        def update_visible_fans():
            if fans_window.get_visible():
                refresh_fans()
            return True

        register_display_timer(2, update_visible_fans)
        fans_scroll = wrap_monitor_body(fans_panel)
        add_resize_grip(fans_window, fans_panel, "fans")
        fans_window.set_child(fans_panel)

        def open_fans(button):
            refresh_fans()
            layout.open("fans")

        fans_button.connect("clicked", open_fans)
        row_fans.append(fans_button)

        fan_mode_label = Gtk.Label(label=tr("Řízení BIOS"))
        fan_mode_label.add_css_class("fan-mode-label")
        fan_mode_label.set_tooltip_text(
            tr("Ventilátory řídí automaticky BIOS počítače.")
        )
        row_fans.append(fan_mode_label)

        fan_switch = Gtk.Switch()
        fan_switch.add_css_class("fan-mode")
        def actual_manual_mode():
            for profile_dir in glob.glob("/sys/class/platform-profile/platform-profile-*"):
                if read_text(os.path.join(profile_dir, "name")) == "alienware-wmi":
                    profile = read_text(os.path.join(profile_dir, "profile"))
                    return profile == "custom" if profile else None
            return None

        initial_mode = actual_manual_mode() if manual_supported else None
        current_manual = initial_mode is True
        fan_switch.set_active(current_manual)
        fan_switch.set_sensitive(manual_supported and initial_mode is not None)
        fan_switch.set_tooltip_text(
            tr("Vypnuto: řízení BIOS. Zapnuto: ruční řízení.")
        )
        fan_switch.set_valign(Gtk.Align.CENTER)
        row_fans.append(fan_switch)

        fan_levels = (5, 10, 15, 25, 50, 75, 100)
        fan_buttons = []
        applied_percent = None

        def percent_to_boost(percent):
            return (int(percent) * 255 + 50) // 100

        def show_fan_feedback(message, success=False):
            fan_feedback.set_text(tr(message))
            if success:
                fan_feedback.add_css_class("success")
            else:
                fan_feedback.remove_css_class("success")
            fan_feedback.set_visible(bool(message))

        def set_preset_highlight(percent):
            for preset, btn in zip(fan_levels, fan_buttons):
                if preset == percent:
                    btn.add_css_class("selected")
                else:
                    btn.remove_css_class("selected")

        def read_current_boost():
            for base in glob.glob("/sys/class/hwmon/hwmon*"):
                try:
                    with open(os.path.join(base, "name"), encoding="utf-8") as file:
                        if file.read().strip() != "alienware_wmi":
                            continue
                    values = []
                    for index in (1, 2):
                        with open(os.path.join(base, f"fan{index}_boost"), encoding="ascii") as file:
                            values.append(int(file.read().strip()))
                    if values[0] == values[1] and 13 <= values[0] <= 255:
                        return round(values[0] * 100 / 255)
                except (OSError, ValueError):
                    continue
            return None

        for percent in fan_levels:
            btn = Gtk.Button(label=tr(f"{percent} %"))
            btn.set_tooltip_text(
                tr(f"Požadavek {percent} % pro oba ventilátory (boost {percent_to_boost(percent)}; nikoliv přesné RPM).")
            )
            btn.add_css_class("compact")
            btn.set_hexpand(True)
            row_presets.append(btn)
            fan_buttons.append(btn)

        minus = Gtk.Button(label=tr("−"))
        plus = Gtk.Button(label=tr("+"))
        fan_slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 100, 1)
        fan_slider.set_draw_value(False)
        fan_slider.set_hexpand(True)
        fan_slider.set_valign(Gtk.Align.CENTER)
        fan_slider.set_tooltip_text(tr("Jemná regulace požadavku po 1 %. Potvrďte tlačítkem Použít."))
        fan_request = Gtk.Label(label=tr("15 %"))
        fan_request.add_css_class("fan-request")
        fan_request.set_width_chars(5)
        apply_button = Gtk.Button(label=tr("Použít"))
        apply_button.set_tooltip_text(tr("Nastavit zvolený požadavek na oba ventilátory"))
        for control in (minus, fan_slider, plus, fan_request, apply_button):
            row_fine.append(control)
        for control in (minus, plus, apply_button):
            control.add_css_class("compact")

        manual_controls = [*fan_buttons, minus, fan_slider, plus, apply_button]

        def sync_fan_controls(manual):
            nonlocal applied_percent
            for control in manual_controls:
                control.set_sensitive(manual)
            applied_percent = read_current_boost() if manual else None
            if applied_percent is not None:
                fan_slider.set_value(applied_percent)
            set_preset_highlight(applied_percent)
            show_fan_feedback("")

        def request_changed(slider):
            percent = int(round(slider.get_value()))
            fan_request.set_text(tr(f"{percent} %"))
            set_preset_highlight(applied_percent if percent == applied_percent else None)
            if fan_switch.get_active() and percent != applied_percent:
                show_fan_feedback("Zvolená hodnota čeká na potvrzení tlačítkem Použít.", True)
            elif percent == applied_percent:
                show_fan_feedback("")

        fan_job_running = False
        syncing_mode = False
        last_guard_attempt = 0.0
        guard_warning = None

        def update_mode_display(manual):
            nonlocal syncing_mode
            syncing_mode = True
            try:
                fan_switch.set_active(manual is True)
            finally:
                syncing_mode = False
            if manual_supported:
                fan_mode_label.set_text(tr("Ruční řízení" if manual is True
                    else "Řízení BIOS" if manual is False else "Režim neověřen"))
                if manual is True:
                    fan_mode_label.add_css_class("manual")
                else:
                    fan_mode_label.remove_css_class("manual")
            sync_fan_controls(manual is True)

        def execute_helper(script, argument):
            try:
                result = subprocess.run(["/usr/bin/sudo", "-n", script, str(argument)],
                    capture_output=True, text=True, timeout=5)
                return result.returncode == 0, (result.stderr.strip() or result.stdout.strip())
            except (OSError, subprocess.TimeoutExpired) as exc:
                return False, str(exc)

        def start_fan_job(kind, value=None, reason=""):
            nonlocal fan_job_running
            if fan_job_running or not manual_supported:
                return
            fan_job_running = True
            fan_switch.set_sensitive(False)
            for btn in manual_controls:
                btn.set_sensitive(False)
            show_fan_feedback("Nastavuji chlazení…" if kind != "guard" else
                              f"Ochrana chlazení: {reason}. Přepínám na BIOS.")

            def worker():
                fallback = False
                try:
                    if kind == "percent":
                        ok, message = execute_helper(fan_set_helper, percent_to_boost(value))
                    else:
                        requested = "manual" if kind == "mode" and value else "bios"
                        ok, message = execute_helper(fan_mode_helper, requested)
                    actual = actual_manual_mode()
                    if kind == "guard" and actual is not False:
                        # The privileged helper itself verifies that manual mode is active.
                        max_ok, max_msg = execute_helper(fan_set_helper, 255)
                        fallback = max_ok and read_current_boost() == 100
                        if not fallback:
                            message += " · " + (max_msg or "Maximální požadavek neověřen.")
                        actual = actual_manual_mode()
                    verified_percent = read_current_boost() if actual is True else None
                except Exception as exc:
                    ok, message, actual, verified_percent = False, str(exc), None, None
                GLib.idle_add(finished, ok, message, actual, fallback, verified_percent)

            def finished(ok, message, actual, fallback, verified_percent):
                nonlocal fan_job_running, applied_percent
                fan_job_running = False
                update_mode_display(actual)
                fan_switch.set_sensitive(manual_supported and actual is not None)
                if kind == "guard":
                    if actual is False:
                        show_fan_feedback(f"Ochrana chlazení: {reason}. BIOS převzal řízení.")
                    elif fallback:
                        show_fan_feedback(f"Ochrana chlazení: {reason}. BIOS nepotvrzen, nastaven požadavek 100 %. Pozastavte zátěž.")
                    else:
                        show_fan_feedback(f"OCHRANA SELHALA: {reason}. Pozastavte zátěž! {message}")
                elif kind == "percent":
                    if ok and actual is True and verified_percent == value:
                        applied_percent = value
                        set_preset_highlight(value)
                        show_fan_feedback(f"Nastaven požadavek {value} % · boost {percent_to_boost(value)} pro oba ventilátory.", True)
                    else:
                        show_fan_feedback("Požadavek nelze ověřit nebo nastavení selhalo: " + (message or "Hodnota se neshoduje."))
                elif ok and actual is value:
                    show_fan_feedback("Ruční řízení aktivní." if value else "Automatické řízení BIOS aktivní.", True)
                else:
                    show_fan_feedback("Změnu režimu nelze ověřit: " + (message or "Profil se neshoduje."))
                if fans_window.get_visible():
                    refresh_fans()
                return False

            threading.Thread(target=worker, daemon=True).start()

        def apply_fan(percent):
            if fan_job_running or not manual_supported or actual_manual_mode() is not True:
                return
            danger = thermal_hazard()
            if danger:
                request_guard(danger)
                return
            start_fan_job("percent", value=percent)

        fan_slider.set_value(15)
        fan_slider.connect("value-changed", request_changed)
        minus.connect("clicked", lambda _: fan_slider.set_value(fan_slider.get_value() - 1))
        plus.connect("clicked", lambda _: fan_slider.set_value(fan_slider.get_value() + 1))
        apply_button.connect("clicked", lambda _: apply_fan(int(round(fan_slider.get_value()))))
        for percent, btn in zip(fan_levels, fan_buttons):
            btn.connect("clicked", lambda _, value=percent: apply_fan(value))

        if current_manual:
            fan_mode_label.set_text(tr("Ruční řízení"))
            fan_mode_label.add_css_class("manual")
            fan_mode_label.set_tooltip_text(tr("Ruční režim custom je aktivní."))
        else:
            fan_mode_label.set_text(tr("Řízení BIOS"))
        sync_fan_controls(current_manual)
        if manual_supported and initial_mode is None:
            fan_mode_label.set_text(tr("Režim neověřen"))
        if not manual_supported:
            fan_mode_label.set_text(tr("Pouze měření"))
            reason = ("Testovací instalační balíček: pouze měření. Ruční regulaci aktivujeme až po ověření oprávnění."
                      if packaged else "Ruční řízení na tomto modelu není ověřené.")
            fan_mode_label.set_tooltip_text(tr(reason))
            fan_switch.set_tooltip_text(tr(reason))
        def toggle_fans(switch, _pspec):
            if syncing_mode or fan_job_running or not manual_supported:
                return
            manual = switch.get_active()
            if manual:
                danger = thermal_hazard()
                if danger:
                    update_mode_display(actual_manual_mode())
                    show_fan_feedback("Ruční režim nyní nelze zapnout: " + danger)
                    return
            start_fan_job("mode", value=manual)

        fan_switch.connect("notify::active", toggle_fans)

        # Samostatné okno s aktuálními teplotami – spolehlivější než Popover
        # u bezrámečkové hlavní lišty.
        temperatures_button = Gtk.Button(label=tr("♨ Teploty"))

        temperatures_window = Gtk.Window(application=self)
        temperatures_window.add_css_class("g15-temperature-window")
        temperatures_window.set_title(tr("DCC – Teploty"))
        temperatures_window.set_default_size(540, 620)
        temperatures_window.set_resizable(True)
        temperatures_window.set_hide_on_close(True)

        temperatures_panel = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=8
        )
        temperatures_panel.add_css_class("temperature-panel")
        for setter in (temperatures_panel.set_margin_top,
                       temperatures_panel.set_margin_bottom,
                       temperatures_panel.set_margin_start,
                       temperatures_panel.set_margin_end):
            setter(0)

        temperatures_title = Gtk.Label(label=tr("TEPLOTNÍ SENZORY"))
        temperatures_title.set_xalign(0)
        temperatures_title.add_css_class("temperature-heading")
        monitoring_header(temperatures_window, temperatures_panel, temperatures_title, "temperatures")

        temperatures_status = make_copyable(Gtk.Label(label=tr("Načítám senzory…")))
        temperatures_status.set_xalign(0)
        temperatures_status.set_wrap(True)
        temperatures_panel.append(temperatures_status)

        temperature_scroll = Gtk.ScrolledWindow()
        temperature_scroll.set_policy(
            Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC
        )
        temperature_scroll.set_vexpand(True)
        temperature_content = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=5
        )
        temperature_content.set_margin_end(8)
        temperature_scroll.set_child(temperature_content)
        temperatures_panel.append(temperature_scroll)

        add_resize_grip(temperatures_window, temperatures_panel, "temperatures")

        temperature_rows = {}
        temperature_signature = None

        def temperature_description(chip, sensor, sensor_id, device):
            c, s = chip.lower(), sensor.lower()
            number = int(sensor_id[4:]) if sensor_id[4:].isdigit() else 0
            if c in ("coretemp", "k10temp"):
                if s.startswith("package"):
                    return 0, "Procesor (CPU)", 0, "Procesor – celý čip", "cpu"
                match = re.fullmatch(r"core\s+(\d+)", s)
                if match:
                    n = int(match.group(1))
                    return 0, "Procesor (CPU)", 100+n, f"Jádro procesoru {n}", "cpu"
                return 0, "Procesor (CPU)", 200+number, f"Procesor – {sensor}", "cpu"
            if c in ("dell_ddv", "dell_smm", "alienware_wmi"):
                if s == "cpu" or s == "processor":
                    return 0, "Procesor (CPU)", 10, "Procesor – snímač Dell", "cpu"
                if s in ("gpu", "video"):
                    return 1, "Grafická karta (GPU)", 0, "Grafická karta – snímač Dell", "gpu"
                if s.startswith("sodimm"):
                    suffix = sensor[6:].strip()
                    return 2, "Operační paměť (RAM)", number, (
                        f"Paměť RAM – SODIMM {suffix}".rstrip()), None
                if s == "charger":
                    return 6, "Napájení a ostatní", 0, "Nabíjecí obvod", None
                return 7, "Neidentifikované snímače Dell", number, (
                    f"Snímač Dell {number} – umístění neověřeno"), None
            if c == "nvme":
                group = f"SSD – {device}"
                if s == "composite":
                    return 3, group, 0, "Souhrnná teplota SSD", None
                return 3, group, number+1, (
                    f"Doplňkový snímač SSD – {sensor}"), None
            if c == "drivetemp":
                return 3, f"Disk – {device}", number, f"Teplota disku – {sensor}", None
            if c.startswith("bat") or c == "battery":
                return 4, "Baterie", number, f"Teplota baterie – {chip}", None
            if c.startswith(("iwlwifi", "ath10k", "ath11k", "ath12k", "mt76", "mt79", "rtw88", "rtw89", "brcmfmac")):
                return 5, "Wi-Fi", number, "Teplota Wi-Fi modulu", None
            if any(driver in c for driver in ("nvidia", "amdgpu", "nouveau")):
                return 1, "Grafická karta (GPU)", number, f"Grafická karta – {sensor}", "gpu"
            if c in ("i915", "xe", "radeon"):
                # Nejsou zástupcem diskrétního GPU pro ochranu G15.
                return 1, "Grafická karta (GPU)", number, f"Grafický snímač – {sensor}", None
            return 8, "Ostatní snímače", number, f"Snímač – {sensor}", None

        def read_temperature_sensors(include_thermal_zones=True):
            found = []
            for hwmon_dir in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
                try:
                    with open(os.path.join(hwmon_dir, "name"), encoding="utf-8") as file:
                        chip_name = file.read().strip()
                except OSError:
                    chip_name = os.path.basename(hwmon_dir)
                device = os.path.basename(hwmon_dir)
                if chip_name.lower() == "nvme":
                    match = re.search(r"/(nvme\d+)(?:/|$)", os.path.realpath(hwmon_dir))
                    if match:
                        device = match.group(1)
                        try:
                            with open(f"/sys/class/nvme/{device}/model", encoding="utf-8") as file:
                                model = file.read().strip()
                            if model:
                                device += f" · {model}"
                        except OSError:
                            pass

                if chip_name.lower() == "drivetemp":
                    # U drivetemp může být odkaz na blokové zařízení v device/block.
                    block_paths = glob.glob(os.path.join(hwmon_dir, "device", "block", "*"))
                    if block_paths:
                        block = os.path.basename(block_paths[0])
                        model = read_text(f"/sys/class/block/{block}/device/model")
                        device = block + (f" · {model}" if model else "")
                for input_path in sorted(glob.glob(os.path.join(hwmon_dir, "temp*_input"))):
                    stem = input_path[:-6]
                    sensor_id = os.path.basename(stem)
                    try:
                        with open(input_path, encoding="utf-8") as file:
                            raw = int(file.read().strip())
                        if include_thermal_zones and not -273_150 <= raw <= 250_000:
                            continue
                        label = ""
                        try:
                            with open(stem + "_label", encoding="utf-8") as file:
                                label = file.read().strip()
                        except OSError:
                            pass
                        sensor = label or sensor_id
                        group_order, group, order, caption, component = temperature_description(
                            chip_name, sensor, sensor_id, device
                        )
                        if raw <= 0 and (component in ("cpu", "gpu") or not include_thermal_zones
                                         or chip_name.lower() in ("dell_ddv", "dell_smm", "alienware_wmi")):
                            continue  # záporná hodnota CPU/GPU neověří dostupnost ochrany
                        source = f"{chip_name} · {sensor} · {os.path.basename(hwmon_dir)}/{sensor_id}"
                        found.append((group_order, group, order, caption, source,
                                      os.path.realpath(input_path), component, raw/1000.0))
                    except (OSError, ValueError):
                        continue
            if include_thermal_zones:
                # Thermal zones mohou existovat i bez odpovídajícího hwmon.
                # Jasně uvádíme původ, vynecháme zřejmou duplicitu CPU.
                existing_components = {reading[6] for reading in found}
                for zone in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
                    name = read_text(os.path.join(zone, "type"))
                    path = os.path.join(zone, "temp")
                    raw = read_number(path)
                    if not name or raw is None or not -273_150 <= raw <= 250_000:
                        continue
                    lower = name.lower()
                    component = ("cpu" if lower.startswith(("cpu", "x86_pkg"))
                                 else "gpu" if lower.startswith("gpu") else None)
                    if component in ("cpu", "gpu") and component in existing_components:
                        continue
                    if component and raw <= 0:
                        continue
                    group = ("Procesor (CPU)" if component == "cpu" else
                             "Grafická karta (GPU)" if component == "gpu" else "Další teplotní zóny")
                    order = 0 if component == "cpu" else 1 if component == "gpu" else 9
                    found.append((order, group, 900, f"Teplotní zóna – {name}",
                                  f"{os.path.basename(zone)} · {name}", os.path.realpath(path),
                                  component, raw/1000))
            return sorted(found, key=lambda reading: reading[:6])

        def thermal_hazard():
            # Ochrana G15 se stále opírá jen o dosavadní ověřené hwmon snímače.
            readings = read_temperature_sensors(include_thermal_zones=False)
            seen = set()
            for _, _, _, caption, _, key, component, degrees in readings:
                if component not in ("cpu", "gpu"):
                    continue
                seen.add(component)
                limit, _ = sensor_temperature_limit(key, component)
                if limit is not None and degrees >= limit:
                    return f"{caption}: {degrees:.1f} °C (ochranná mez {limit:.0f} °C)"
            if not {"cpu", "gpu"}.issubset(seen):
                return "měření CPU nebo GPU není dostupné"
            return None

        def request_guard(reason):
            nonlocal last_guard_attempt, guard_warning
            if fan_job_running:
                return
            now = time.monotonic()
            if now - last_guard_attempt < 10:
                return
            last_guard_attempt = now
            guard_warning = reason
            if self.tray_visibility and not window.get_visible():
                self.tray_visibility.show()
            start_fan_job("guard", reason=reason)

        def monitor_thermal_protection():
            nonlocal guard_warning
            if not manual_supported or fan_job_running:
                return True
            mode = actual_manual_mode()
            if mode is None:
                if fan_switch.get_active() or guard_warning:
                    request_guard("nelze ověřit profil ventilátorů")
                return True
            if mode != fan_switch.get_active() or not fan_switch.get_sensitive():
                update_mode_display(mode)
            fan_switch.set_sensitive(True)
            if mode:
                danger = thermal_hazard()
                if danger:
                    request_guard(danger)
            else:
                guard_warning = None
            return True

        if manual_supported:
            GLib.timeout_add_seconds(2, monitor_thermal_protection)

        def refresh_temperatures():
            nonlocal temperature_signature
            readings = read_temperature_sensors()
            signature = tuple(reading[:-1] for reading in readings)
            if signature != temperature_signature:
                temperature_signature = signature
                while (child := temperature_content.get_first_child()) is not None:
                    temperature_content.remove(child)
                temperature_rows.clear()
                last_group = None
                for _, group, _, caption, source, key, component, _ in readings:
                    if group != last_group:
                        if last_group is not None:
                            temperature_content.append(Gtk.Separator(
                                orientation=Gtk.Orientation.HORIZONTAL))
                        heading = make_copyable(Gtk.Label(label=tr(group)))
                        heading.set_xalign(0)
                        heading.set_wrap(True)
                        heading.set_margin_top(7)
                        heading.add_css_class("temperature-heading")
                        temperature_content.append(heading)
                        last_group = group
                    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                    row.set_tooltip_text(tr(key))
                    names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
                    names.set_hexpand(True)
                    for text, css_class in ((caption, None), (source, "temperature-source")):
                        label = make_copyable(Gtk.Label(label=tr(text)))
                        label.set_xalign(0)
                        label.set_wrap(True)
                        if css_class:
                            label.add_css_class(css_class)
                        names.append(label)
                    value_label = make_copyable(Gtk.Label(label=tr("—")))
                    value_label.set_xalign(1)
                    value_label.add_css_class("temperature-value")
                    row.append(names)
                    row.append(value_label)
                    temperature_content.append(row)
                    temperature_rows[key] = value_label
            for _, _, _, _, _, key, component, degrees in readings:
                value_label = temperature_rows[key]
                set_live_text(value_label, f"{degrees:.1f} °C")
                set_temperature_color(value_label, degrees, component, key)
            set_live_text(temperatures_status,
                f"Nalezeno senzorů: {len(readings)} · aktualizace každé {display_seconds(2)} s"
                if readings else "Žádné dostupné teplotní senzory v systému."
            )
            return True

        def update_visible_temperatures():
            if temperatures_window.get_visible():
                refresh_temperatures()
            return True

        register_display_timer(2, update_visible_temperatures)
        temperatures_window.set_child(temperatures_panel)

        def open_temperatures(button):
            refresh_temperatures()
            layout.open("temperatures")

        temperatures_button.connect("clicked", open_temperatures)
        temperatures_button.set_hexpand(True)
        row_tools.append(temperatures_button)

        # Samostatné okno s informacemi o baterii.
        battery_button = Gtk.Button(label=tr("▣ Baterie"))
        battery_window = Gtk.Window(application=self)
        battery_window.add_css_class("g15-temperature-window")
        battery_window.set_title(tr("DCC – Baterie"))
        battery_window.set_default_size(420, -1)
        battery_window.set_resizable(True)
        battery_window.set_hide_on_close(True)

        battery_panel = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=9
        )
        battery_panel.add_css_class("temperature-panel")
        battery_panel.set_margin_top(0)
        battery_panel.set_margin_bottom(0)
        battery_panel.set_margin_start(0)
        battery_panel.set_margin_end(0)

        battery_title = Gtk.Label(label=tr("STAV BATERIE"))
        battery_title.set_xalign(0)
        battery_title.add_css_class("temperature-heading")
        monitoring_header(battery_window, battery_panel, battery_title, "battery")

        battery_status = make_copyable(Gtk.Label(label=tr("Načítám údaje…")))
        battery_status.set_xalign(0)
        battery_status.set_wrap(True)
        battery_panel.append(battery_status)

        battery_rows = {}
        battery_signature = None
        battery_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        battery_panel.append(battery_content)

        def refresh_battery():
            nonlocal battery_signature
            paths, supplies = detect_power()
            signature = tuple((path, battery_name(path)) for path in paths)
            if signature != battery_signature:
                battery_signature = signature
                while (child := battery_content.get_first_child()) is not None:
                    battery_content.remove(child)
                battery_rows.clear()
                for path, name in signature:
                    if battery_rows:
                        battery_content.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
                    monitoring_heading(battery_content, name)
                    status = make_copyable(Gtk.Label(label=tr("Načítám…")))
                    status.set_xalign(0)
                    status.set_wrap(True)
                    battery_content.append(status)
                    rows = {"status": status}
                    ident = os.path.basename(path)
                    for group, items in [
                        ("Kapacita a životnost", [
                            ("capacity", "Aktuální nabití", "capacity"),
                            ("health", "Zdraví baterie", "plná / původní kapacita"),
                            ("cycles", "Počet nabíjecích cyklů", "cycle_count"),
                        ]),
                        ("Provozní údaje", [
                            ("temperature", "Teplota baterie", "temp"),
                            ("power", "Aktuální odběr / výkon", "power_now nebo proud × napětí"),
                            ("voltage", "Napětí baterie", "voltage_now"),
                        ]),
                    ]:
                        monitoring_heading(battery_content, group)
                        for key, caption, source in items:
                            rows[key] = monitoring_row(battery_content, caption, f"{ident} · {source}")
                    battery_rows[path] = rows

            summary = [f"Nalezeno baterií: {len(paths)}" if paths else "Žádná dostupná baterie."]
            summary.extend(supplies)
            set_live_text(battery_status, "\n".join(summary) + f"\nAktualizace každé {display_seconds(5)} s")

            for path, rows in battery_rows.items():
                def number(filename):
                    return read_number(os.path.join(path, filename))

                status = read_text(os.path.join(path, "status")) or "Unknown"
                status_names = {"Charging": "Nabíjí se", "Discharging": "Vybíjí se",
                                "Full": "Plně nabitá", "Not charging": "Nenabíjí se",
                                "Unknown": "Neznámý stav"}
                set_live_text(rows["status"], status_names.get(status, status))
                capacity = number("capacity")
                set_live_text(rows["capacity"], f"{capacity:g} %" if capacity is not None else "Nedostupné")
                color = ("temperature-green" if status in ("Charging", "Full")
                         else "temperature-red" if capacity is not None and capacity < 50
                         else "temperature-white")
                for label in (rows["status"], rows["capacity"]):
                    for style in ("temperature-white", "temperature-green", "temperature-red"):
                        label.remove_css_class(style)
                    label.add_css_class(color)
                full, design = number("energy_full"), number("energy_full_design")
                if full is None or design is None or design <= 0:
                    full, design = number("charge_full"), number("charge_full_design")
                if full is not None and design is not None and design > 0 and full >= 0:
                    set_live_text(rows["health"], f"{100 * full / design:.1f} %")
                else:
                    set_live_text(rows["health"], "Nedostupné")
                cycles = number("cycle_count")
                set_live_text(rows["cycles"], f"{cycles:g}" if cycles is not None and cycles >= 0 else "Nedostupné")
                temperature = number("temp")
                set_live_text(rows["temperature"], f"{temperature / 10:.1f} °C" if temperature is not None else "Nedostupné")
                power = number("power_now")
                voltage = number("voltage_now")
                if power is None:
                    current = number("current_now")
                    if current is not None and voltage is not None:
                        power = abs(current * voltage) / 1_000_000  # mikroW
                set_live_text(rows["power"], f"{abs(power) / 1_000_000:.2f} W" if power is not None else "Nedostupné")
                set_live_text(rows["voltage"], f"{voltage / 1_000_000:.2f} V" if voltage is not None else "Nedostupné")
            return True

        def update_visible_battery():
            if battery_window.get_visible():
                refresh_battery()
            return True

        register_display_timer(5, update_visible_battery)
        battery_scroll = wrap_monitor_body(battery_panel)
        add_resize_grip(battery_window, battery_panel, "battery")
        battery_window.set_child(battery_panel)

        def open_battery(button):
            refresh_battery()
            layout.open("battery")

        battery_button.connect("clicked", open_battery)
        battery_button.set_hexpand(True)
        row_tools.append(battery_button)

        # V49: oddělená diagnostika disků. Inventář i SMART běží mimo GTK.
        disks_window = Gtk.Window(application=self)
        disks_window.add_css_class("g15-temperature-window")
        disks_window.set_title(tr("DCC – Disky a SMART"))
        disks_window.set_default_size(600, 580)
        disks_window.set_resizable(True)
        disks_window.set_hide_on_close(True)
        disks_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        disks_panel.add_css_class("temperature-panel")
        disks_title = Gtk.Label(label=tr("DISKY A SMART"))
        disks_title.add_css_class("temperature-heading")
        monitoring_header(disks_window, disks_panel, disks_title, "disks")
        disk_summary = make_copyable(Gtk.Label(label=tr("Načítám disky…")))
        disk_summary.set_xalign(0)
        disk_summary.set_wrap(True)
        disks_panel.append(disk_summary)
        disk_note = make_copyable(Gtk.Label(label=tr("SMART je jednorázové omezené čtení; může probudit disk. Bez opakovaného hesla po instalaci pomocníka; jinak systémové ověření. Neprovádí test ani opravu.")))
        disk_note.add_css_class("temperature-source")
        disk_note.set_xalign(0)
        disk_note.set_wrap(True)
        disks_panel.append(disk_note)
        disk_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        disks_panel.append(disk_content)
        disk_refresh = Gtk.Button(label=tr("Znovu načíst disky"))
        disk_refresh.add_css_class("monitor-control")
        # Ovládací prvky jsou mimo rolovací část.
        disks_scroll = wrap_monitor_body(disks_panel)
        disks_panel.append(disk_refresh)
        add_resize_grip(disks_window, disks_panel, "disks")
        disks_window.set_child(disks_panel)
        disk_busy = False
        smart_buttons = []
        disk_views = []

        def disk_label(parent, message, subtle=False, translated=False):
            label = make_copyable(Gtk.Label(label=message if translated else tr(message)))
            label.set_xalign(0)
            label.set_wrap(True)
            if subtle:
                label.add_css_class("temperature-source")
            parent.append(label)
            return label

        def update_disk_buttons():
            disk_refresh.set_sensitive(not disk_busy)
            for button in smart_buttons:
                button.set_sensitive(not disk_busy)

        def offer_smart_install(_button):
            cmd = terminal_install_command(["smartmontools"])
            dialog = Gtk.MessageDialog(transient_for=disks_window, modal=True,
                destroy_with_parent=True, message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.NONE, text=tr("Chybí smartmontools"),
                secondary_text=tr("Volitelný nástroj pro čtení SMART. Instalaci potvrdíte v terminálu.\nsudo apt-get install smartmontools"))
            dialog.add_button(tr("Zrušit"), Gtk.ResponseType.CANCEL)
            dialog.add_button(tr("Kopírovat příkaz"), Gtk.ResponseType.APPLY)
            if cmd:
                dialog.add_button(tr("Instalovat v terminálu"), Gtk.ResponseType.OK)
            dialog.set_default_response(Gtk.ResponseType.CANCEL)
            def respond(dlg, response):
                dlg.destroy()
                if response == Gtk.ResponseType.OK and cmd:
                    if not run_commands([cmd]):
                        show_notice("Terminál nelze spustit", "sudo apt-get install smartmontools", True)
                elif response == Gtk.ResponseType.APPLY:
                    clipboard_text(disks_window, "sudo apt-get install smartmontools")
            dialog.connect("response", respond)
            dialog.present()

        def show_smart_rows(details, rows):
            while (child := details.get_first_child()) is not None:
                details.remove(child)
            for caption, value in rows:
                disk_label(details, format_smart_row(caption, value, language), translated=True)

        def request_smart(_button, disk, status_label, details, heading, model_label):
            nonlocal disk_busy
            if disk_busy:
                return
            name, key = disk["name"], disk["cache_key"]
            if not disk_record_current(disk):
                check_disk_changes()
                return
            if not smartctl_path():
                offer_smart_install(_button)
                return
            disk_busy = True
            update_disk_buttons()
            set_live_text(status_label, "Čtu SMART… případně potvrďte systémové ověření.")
            def finished(rows, error):
                nonlocal disk_busy
                disk_busy = False
                # Druhá kontrola v GTK vlákně: odpojení může nastat i po
                # skončení workeru, před vykreslením výsledku.
                if not disk_record_current(disk):
                    check_disk_changes()
                    update_disk_buttons()
                    return False
                prune_smart_cache(smart_cache)
                update_disk_buttons()
                if rows is None:
                    previous = smart_cache.get(key)
                    set_live_text(status_label, error + (f" · Ponecháno měření z {previous[1]}" if previous else ""))
                else:
                    timestamp = time.strftime("%H:%M:%S")
                    if key is not None:
                        smart_cache[key] = (rows, timestamp)
                    set_live_text(status_label, "Načteno SMART · " + timestamp)
                    show_smart_rows(details, rows)
                    kind, model = disk_identity(disk, rows)
                    set_live_text(heading, f"/dev/{name} · {kind}")
                    set_live_text(model_label, model, translated=True)
                    update_system_disks()
                return False
            def worker():
                try:
                    if not disk_record_current(disk):
                        rows, error = None, "Disk se změnil. Znovu načtěte seznam disků."
                    else:
                        rows, error = read_disk_smart(name)
                        if not disk_record_current(disk):
                            rows, error = None, "Disk se během měření změnil. Znovu načtěte seznam disků."
                except (OSError, ValueError, TypeError, AttributeError):
                    rows, error = None, "SMART se nepodařilo zpracovat."
                GLib.idle_add(finished, rows, error)
            threading.Thread(target=worker, daemon=True).start()

        def refresh_disks(*_args):
            nonlocal disk_busy
            if disk_busy:
                return
            disk_busy = True
            update_disk_buttons()
            set_live_text(disk_summary, "Načítám fyzické disky a připojené souborové systémy…")
            def finished(disks):
                nonlocal disk_busy
                disk_busy = False
                if disks is None:
                    set_live_text(disk_summary, "Inventář lsblk není dostupný. Předchozí výpis zůstává; nemusí být aktuální.")
                    update_disk_buttons()
                    return False
                while (child := disk_content.get_first_child()) is not None:
                    disk_content.remove(child)
                smart_buttons.clear()
                disk_views.clear()
                prune_smart_cache(smart_cache)
                disks = [disk for disk in disks if disk_record_current(disk)]
                update_system_disks(disks)
                if disks is not None:
                    set_live_text(disk_summary, f"Nalezeno disků: {len(disks)} · načteno {time.strftime('%H:%M:%S')}")
                    for disk in disks:
                        name = disk["name"]
                        group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                        disk_content.append(group)
                        key = disk["cache_key"]
                        cached = smart_cache.get(key)
                        kind, model = disk_identity(disk, cached[0] if cached else ())
                        heading = monitoring_heading(group, f"/dev/{name} · {kind}")
                        model_label = disk_label(group, model, translated=True)
                        role = ("Systémový disk (obsahuje zjištěný /)" if disk["root"] is True
                                else "Další disk (dle lsblk)" if disk["root"] is False
                                else "Systémový disk nelze určit")
                        size = disk["size"]
                        disk_label(group, role + " · " +
                                   (f"{size/1e9:.1f} GB ({size/2**30:.1f} GiB)" if size is not None else "Kapacita nedostupná"))
                        disk_label(group, "Teploty ze senzorů: " +
                                   (" · ".join(disk["temperatures"]) or "Nedostupné"))
                        if disk["kind"] == "NVMe":
                            warning, critical = disk["limits"]
                            warn_text = f"{warning:g} °C" if warning is not None else "Nedostupná"
                            crit_text = f"{critical:g} °C" if critical is not None else "Nedostupná"
                            disk_label(group, f"Composite · varovná mez: {warn_text} · kritická mez: {crit_text} (hwmon)", True)
                        if not disk["filesystems"]:
                            disk_label(group, "Žádný zjištěný připojený souborový systém; obsazenost neznámá.", True)
                        for fs in disk["filesystems"]:
                            disk_label(group, f"/dev/{fs['device']} · {fs['fstype'] or 'souborový systém'} · " +
                                       ", ".join(fs["mounts"]))
                            if fs["usage"] and fs["usage"][0] > 0:
                                total, used, free = fs["usage"]
                                disk_label(group, f"Využito {used/2**30:.1f} / {total/2**30:.1f} GiB ({100*used/total:.1f} %) · dostupné {free/2**30:.1f} GiB", True)
                            else:
                                disk_label(group, "Obsazenost nedostupná.", True)
                        status = disk_label(group, "SMART zatím nenačten.", True)
                        details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
                        group.append(details)
                        button = Gtk.Button(label=tr("Načíst SMART" if smartctl_path() else "Nabídnout instalaci smartmontools"))
                        button.add_css_class("monitor-control")
                        if cached:
                            rows, timestamp = cached
                            set_live_text(status, "Uloženo v paměti · SMART z " + timestamp)
                            show_smart_rows(details, rows)
                        button.connect("clicked", request_smart, disk, status, details, heading, model_label)
                        disk_views.append((disk, group, button))
                        group.append(button)
                        smart_buttons.append(button)
                        group.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
                    disk_label(disk_content, "Obsazenost patří souborovým systémům, nikoli celému fyzickému disku. U sdílených svazků se údaje mohou opakovat; RAID, Btrfs a podobné konfigurace nemusí být úplně přiřazeny.", True)
                update_disk_buttons()
                return False
            def worker():
                try:
                    disks = scan_disk_inventory()
                except (OSError, ValueError, TypeError, AttributeError):
                    disks = None
                GLib.idle_add(finished, disks)
            threading.Thread(target=worker, daemon=True).start()

        def check_disk_changes():
            # Pouze sysfs: žádný smartctl, žádné zápisy, žádné probouzení disků.
            stale = prune_smart_cache(smart_cache)
            removed = False
            for view in list(disk_views):
                disk, group, button = view
                if not disk_record_current(disk):
                    disk_content.remove(group)
                    disk_views.remove(view)
                    smart_buttons.remove(button)
                    removed = True
            if removed:
                set_live_text(disk_summary, "Disk odpojen nebo změněn. Obnovte seznam disků.")
            if removed or stale or any(not disk_record_current(disk) for disk in physical_records):
                update_system_disks()
            return True

        GLib.timeout_add_seconds(5, check_disk_changes)
        disk_refresh.connect("clicked", refresh_disks)

        def open_disks(*_args):
            was_visible = disks_window.get_visible()
            layout.open("disks")
            if not was_visible:
                refresh_disks()

        info_disk_button = Gtk.Button(label=tr("Podrobná diagnostika disků"))
        info_disk_button.add_css_class("monitor-control")
        info_disk_button.connect("clicked", open_disks)
        info_content.insert_child_after(info_disk_button, info_values["physical_disks"].get_parent())

        about_window = Gtk.Window(application=self)
        about_window.add_css_class("g15-temperature-window")
        about_window.set_title(tr("DCC – O programu"))
        about_window.set_default_size(450, -1)
        about_window.set_resizable(True)
        about_window.set_hide_on_close(True)
        about_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        about_panel.add_css_class("temperature-panel")
        for setter in (about_panel.set_margin_top, about_panel.set_margin_bottom,
                       about_panel.set_margin_start, about_panel.set_margin_end):
            setter(0)
        about_title = Gtk.Label(label=tr("O PROGRAMU"))
        about_title.add_css_class("temperature-heading")
        monitoring_header(about_window, about_panel, about_title, "about")
        for group, body in [
            ("Dejmon Control Center – V57", "Monitorování počítače, chlazení a rychlý přístup k nástrojům v Linuxu."),
            ("Autor projektu", "Miroslav Fotyi (Dejmon) – návrh, požadavky a testování. © 2026 Miroslav Fotyi (Dejmon)."),
            ("Autorské označení", "Svobodný software GNU GPL v3.0. Použití, úpravy a šíření podle GPL v3, včetně komerčního použití. Úplná licence: COPYING."),
            ("Společný vývoj", "Vývoj ve spolupráci s ChatGPT – návrh, programování a úpravy. Vývoj zahájen v roce 2026."),
            ("Kontakt na autora", "dcc.dejmon@gmail.com"),
            ("Nezávislý projekt", "Dejmon Control Center (DCC) není vytvořen, podporován ani schválen společností Dell. Označení Dell slouží pouze k identifikaci kompatibilního hardwaru."),
            ("Kompatibilita", "Neoficiální nástroj. Automaticky rozpoznává hardware poskytovaný ovladači Linuxu. Ruční regulace je ověřována pro Dell G15 5530; na dalších modelech pouze dostupné měření. Ochrana teplot funguje jen při běhu hlavního programu. Zavřením se nastavení nemění."),
        ]:
            monitoring_heading(about_panel, group)
            label = make_copyable(Gtk.Label(label=tr(body)))
            label.set_xalign(0)
            label.set_wrap(True)
            about_panel.append(label)
        about_scroll = wrap_monitor_body(about_panel)
        add_resize_grip(about_window, about_panel, "about")
        about_window.set_child(about_panel)

        preferences_window = Gtk.Window(application=self)
        preferences_window.add_css_class("g15-temperature-window")
        preferences_window.set_title(tr("DCC – Přizpůsobení panelu"))
        preferences_window.set_resizable(True)
        preferences_window.set_hide_on_close(True)
        preferences_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        preferences_panel.add_css_class("temperature-panel")
        heading = Gtk.Label(label=tr("PŘIZPŮSOBENÍ PANELU"))
        heading.add_css_class("temperature-heading")
        monitoring_header(preferences_window, preferences_panel, heading, "preferences")

        monitoring_heading(preferences_panel, "Jazyk rozhraní")
        languages = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        czech = Gtk.CheckButton(label="Čeština")
        english = Gtk.CheckButton(label="English")
        english.set_group(czech)
        languages.append(czech)
        languages.append(english)
        preferences_panel.append(languages)
        monitoring_heading(preferences_panel, "Zobrazované pracovní nástroje")
        note = Gtk.Label(label=tr("Systém, chlazení, teploty, baterie a nastavení zůstávají vždy dostupné."))
        note.set_wrap(True)
        note.set_xalign(0)
        preferences_panel.append(note)
        checks = {}
        for index in range(0, len(PANEL_TOOL_ORDER), 2):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.set_homogeneous(True)
            for key in PANEL_TOOL_ORDER[index:index+2]:
                choice = Gtk.CheckButton(label=tr(tool_names[key]))
                choice.set_hexpand(True)
                checks[key] = choice
                row.append(choice)
            preferences_panel.append(row)
        preferences_scroll = wrap_monitor_body(preferences_panel)
        status = Gtk.Label()
        status.set_xalign(0)
        status.set_wrap(True)
        preferences_panel.append(status)
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        restore = Gtk.Button(label=tr("Obnovit výchozí"))
        save = Gtk.Button(label=tr("Uložit nastavení"))
        restore.add_css_class("monitor-control")
        save.add_css_class("monitor-control")
        restore.set_hexpand(True)
        save.set_hexpand(True)
        actions.append(restore)
        actions.append(save)
        preferences_panel.append(actions)

        def fill_preferences(value):
            (english if value["language"] == "en" else czech).set_active(True)
            for key, check in checks.items():
                check.set_active(key in value["visible_tools"])
            status.set_text("")

        restore.connect("clicked", lambda _: fill_preferences(validate_panel_preferences({})))
        def save_preferences(_button):
            updated = {"language": "en" if english.get_active() else "cs",
                       "visible_tools": [key for key, check in checks.items() if check.get_active()]}
            if not save_panel_preferences(preferences_path, updated):
                status.set_text(tr("Nastavení se nepodařilo uložit."))
                return
            preferences.update(updated)
            apply_panel_visibility()
            status.set_text(tr("Jazyk se změní po příštím spuštění programu."
                               if updated["language"] != language else "Nastavení uloženo."))
        save.connect("clicked", save_preferences)
        add_resize_grip(preferences_window, preferences_panel, "preferences")
        preferences_window.set_child(preferences_panel)
        fill_preferences(preferences)

        settings = Gtk.MenuButton(label=tr("⚙ Nastavení"))
        popover = Gtk.Popover()
        popover.add_css_class("g15-popup")
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        panel.set_margin_top(12)
        panel.set_margin_bottom(12)
        panel.set_margin_start(12)
        panel.set_margin_end(12)

        panel.append(Gtk.Label(label=tr("PRŮHLEDNOST LIŠTY")))

        opacity_value = Gtk.Label(label=tr("88 %"))
        panel.append(opacity_value)

        scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 20, 100, 5
        )
        scale.set_value(88)
        scale.set_draw_value(False)
        panel.append(scale)

        def change_opacity(slider):
            self.opacity = slider.get_value() / 100
            opacity_value.set_text(tr(f"{slider.get_value():.0f} %"))
            self.update_style()

        scale.connect("value-changed", change_opacity)
        panel.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
        panel.append(Gtk.Label(label=tr("INTERVAL ZOBRAZENÍ")))
        interval_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        interval_buttons = {}
        for value, caption in zip(DISPLAY_INTERVALS, ("Výchozí", "2 s", "5 s", "10 s")):
            choice = Gtk.ToggleButton(label=tr(caption))
            choice.add_css_class("interval-option")
            if interval_buttons:
                choice.set_group(next(iter(interval_buttons.values())))
            choice.set_hexpand(True)
            interval_buttons[value] = choice
            interval_box.append(choice)
        interval_buttons[display_interval].set_active(True)
        interval_box.set_tooltip_text(tr("Výchozí: teploty a ventilátory 2 s, baterie a systém 5 s."))
        panel.append(interval_box)
        interval_note = Gtk.Label(label=tr("Ochranná kontrola: stále 2 s"))
        interval_note.set_tooltip_text(tr("Inventář hardwaru má vlastní interval. SMART se čte jen na vyžádání."))
        panel.append(interval_note)

        def change_interval(choice, value):
            nonlocal display_interval
            if not choice.get_active() or value == display_interval:
                return
            if not save_display_interval(display_settings_path(), value):
                interval_buttons[display_interval].set_active(True)
                show_notice("Interval měření", "Nastavení se nepodařilo uložit.", True)
                return
            display_interval = value
            for timer in display_timers:
                default, callback, source_id = timer
                GLib.source_remove(source_id)
                callback()
                timer[2] = GLib.timeout_add_seconds(display_seconds(default), callback)

        for value, choice in interval_buttons.items():
            choice.connect("toggled", change_interval, value)
        disk_menu = Gtk.Button(label=tr("Disky a SMART"))
        def open_disk_menu(_button):
            popover.popdown()
            open_disks()
        disk_menu.connect("clicked", open_disk_menu)
        panel.append(disk_menu)
        panel.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
        reset_layout_button = Gtk.Button(label=tr("Obnovit výchozí rozmístění"))
        reset_layout_button.set_tooltip_text(tr("Zapomenout ručně nastavené rozměry a polohy oken"))
        reset_layout_button.set_sensitive(layout.enabled)
        def reset_layout(_button):
            popover.popdown()
            if not layout.reset():
                show_notice("Nastavení oken", "Uložené rozmístění se nepodařilo přepsat.", True)
        reset_layout_button.connect("clicked", reset_layout)
        panel.append(reset_layout_button)
        apps_button = Gtk.Button(label=tr("Dostupnost aplikací"))
        def open_apps(_button):
            popover.popdown()
            layout.open("apps")
            refresh_app_tools()
        apps_button.connect("clicked", open_apps)
        panel.append(apps_button)
        preferences_button = Gtk.Button(label=tr("Přizpůsobení panelu"))
        def open_preferences(_button):
            popover.popdown()
            fill_preferences(preferences)
            layout.open("preferences")
        preferences_button.connect("clicked", open_preferences)
        panel.append(preferences_button)
        about_button = Gtk.Button(label=tr("ⓘ O programu"))
        def open_about(_button):
            popover.popdown()
            layout.open("about")
        about_button.connect("clicked", open_about)
        panel.append(about_button)

        popover.set_child(panel)
        settings.set_popover(popover)
        settings.set_hexpand(True)
        row_tools.append(settings)

        for control in [fans_button, *fan_buttons, temperatures_button, battery_button, settings]:
            control.add_css_class("compact")

        window.set_child(bar)

        layout.register("main", window, bar)
        layout.register("info", info_window, info_panel, info_scroll)
        layout.register("temperatures", temperatures_window, temperatures_panel, temperature_scroll)
        layout.register("fans", fans_window, fans_panel, fans_scroll)
        layout.register("battery", battery_window, battery_panel, battery_scroll)
        layout.register("about", about_window, about_panel, about_scroll)
        layout.register("apps", apps_window, apps_panel, apps_scroll)
        layout.register("disks", disks_window, disks_panel, disks_scroll)
        layout.register("preferences", preferences_window, preferences_panel, preferences_scroll)
        main_started = False

        def show_main():
            nonlocal main_started
            if layout.closing:
                return
            if not main_started:
                main_started = True
                layout.start_main(False)
            else:
                window.unminimize()
                window.present()

        def hide_windows():
            if layout.closing:
                return False
            own_windows = {entry["win"] for entry in layout.entries.values()}
            # Za dialog nepovažujeme pomocné GTK okno ani tooltip tlačítka −.
            # Skutečné dialogy (výběr souboru, potvrzení instalace aj.) ponecháme viditelné.
            top = blocking_tray_dialog(Gtk.Window.get_toplevels(), own_windows, self)
            if top is not None:
                print("DCC systray: " + tr("Nejdříve zavřete otevřený dialog."), flush=True)
                show_main()
                top.present()
                return False
            layout.pending.clear()
            layout.capture(tuple(role for role in layout.entries if role != "main"))
            for role, entry in layout.entries.items():
                entry["track"] += 1
                layout.finish(role)
                if role != "main":
                    entry["win"].set_visible(False)
            window.set_visible(False)
            hidden = not window.get_visible()
            print("DCC systray: " + tr("Panel skryt do oznamovací oblasti." if hidden else
                                     "Schování panelu nebylo potvrzeno."), flush=True)
            return hidden

        def update_tray_button(ready):
            tray_button.set_sensitive(ready)
            tray_button.set_tooltip_text(tr("Skrýt do oznamovací oblasti" if ready
                                           else "Oznamovací oblast není dostupná"))

        def quit_from_tray():
            if layout.closing:
                return
            if window.get_visible():
                window.close()
            else:
                # Funguje i před prvním zobrazením okna po automatickém startu.
                layout.close_main()
                finish_application()
                window.destroy()

        self.tray_visibility = TrayVisibility(show_main, hide_windows, update_tray_button)
        self.tray = DccTray(tr, self.tray_visibility.show, self.tray_visibility.hide,
                            quit_from_tray, self.tray_visibility.changed)
        tray_button.connect("clicked", lambda *_: self.tray_visibility.hide())
        # Skryté okno musí udržet aplikaci a její teplotní ochranu naživu.
        self.hold()

        def finish_application(*_args):
            self.tray_visibility.stop()
            self.tray.stop()
            self.main_window = None
            self.release()
            self.quit()
            return False
        window.connect("close-request", finish_application)
        self.tray_visibility.start(self.start_minimized)
        self.tray.start()
        refresh_app_tools()

if __name__ == "__main__":
    if os.geteuid() == 0:
        raise SystemExit("Grafický panel nespouštějte jako root.")
    start_minimized = "--minimized" in sys.argv
    if start_minimized:
        sys.argv.remove("--minimized")
    GLib.set_application_name("Dejmon Control Center")
    app = G15Control(start_minimized=start_minimized)
    app.run()
