# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
# Dejmon Control Center (DCC) – vývoj ve spolupráci s ChatGPT.
# V54: nové označení projektu. Původní ID, konfigurace a pomocníci zůstávají kvůli kompatibilitě.
# Historický testovací základ; v tomto archivu GPL-3.0-only.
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
    from gi.repository import Gtk, Gdk, Graphene, GLib, GObject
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

class G15Control(Gtk.Application):
    def __init__(self, start_minimized=False):
        # V54: společné ID brání souběhu s V53; neměnit před řízenou migrací.
        super().__init__(application_id="cz.g15.controlcenter")
        self.start_minimized = start_minimized
        self.opacity = 0.88
        self.provider = Gtk.CssProvider()
        self.main_window = None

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
            padding: 3px 8px;
            min-height: 34px;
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
        window.set_title(tr("DEJMON CONTROL CENTER – V54"))
        window.set_default_size(750, 340)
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

        header_title = Gtk.Label(label=tr("Dejmon Control Center – V54"))
        header_title.add_css_class("panel-title")
        header_title.set_hexpand(True)
        header_title.set_xalign(0)
        header.append(header_title)

        close_button = Gtk.Button(label=tr("×"))
        close_button.add_css_class("mini-control")
        close_button.set_size_request(24, 22)
        close_button.set_tooltip_text(tr("Zavřít Dejmon Control Center"))
        header.append(close_button)

        app_rows = []
        for _ in range(4):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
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
            ("Dejmon Control Center – V54", "Monitorování počítače, chlazení a rychlý přístup k nástrojům v Linuxu."),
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
        def finish_application(*_args):
            self.main_window = None
            self.quit()
            return False
        window.connect("close-request", finish_application)
        layout.start_main(self.start_minimized)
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
