# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Opt-in diagnostic snapshot. Local random ID; no network, root or raw logs."""
import json
import os
import platform
import re
import subprocess
import tempfile
import uuid
import socket
import stat
import shutil
from datetime import datetime
import zipfile
from collections import deque
from pathlib import Path

VERSION = "1.0.3"
EMAIL_ADDRESS = "dcc.dejmon@gmail.com"
NOTE_LIMIT = 4000
EVENT_CODES = frozenset({
    "tray_ready", "tray_unavailable", "tray_grace_started", "tray_grace_recovered",
    "tray_grace_expired", "tray_show_requested", "tray_hidden", "fan_guard_warning", "fan_request_failed",
    "fan_mode_failed", "smart_read_failed", "smart_read_ok", "smart_disk_changed",
    "tray_show_startup", "tray_show_activation", "tray_show_icon", "tray_show_notice",
    "tray_show_guard", "tray_show_manual", "tray_fallback_minimized", "tray_fallback_failed",
    "mail_draft_requested", "mail_draft_launch_ok", "mail_draft_launch_failed", "mail_draft_process_running", "mail_zip_save_failed",
})
PROFILE_NAMES = frozenset({"low-power", "quiet", "balanced", "balanced-performance",
                           "performance", "custom", "cool", "turbo"})

class Events:
    """Small in-memory log; only predeclared codes can enter it."""
    def __init__(self):
        self._codes = deque(maxlen=50)
        self._timeline = deque(maxlen=50)
    def add(self, code):
        if code in EVENT_CODES:
            self._codes.append(code)
            self._timeline.append({"event": code, "at": datetime.now().astimezone().isoformat(timespec="seconds")})
    def snapshot(self):
        return list(self._codes)
    def timeline(self):
        return [dict(entry) for entry in self._timeline]

def read(path, limit=4096):
    try:
        with path.open("rb") as f:
            data = f.read(limit + 1)
        if len(data) > limit:
            return None
        return data.decode("utf-8").strip()
    except (OSError, UnicodeError):
        return None

def public_text(value):
    # Only public model/OS naming fields are read. Reject unexpected
    # characters and common identifier formats; users still review the result.
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9 ._()+/&,:@-]{1,160}", value):
        return None
    if re.search(r"(?i)(?:\b[0-9a-f]{12,}\b|\b[0-9a-f]{2}(?::[0-9a-f]{2}){5}\b|\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b|\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b|\b(?:serial|service tag|password|token)\b)", value):
        return None
    if "@" in value and not re.search(r"@\s*[0-9.]+\s*[GM]Hz", value):
        return None
    return value

def identifier(value):
    return value if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", value) else None

def number(path, lo, hi):
    val = read(path, 64)
    if val is None or not re.fullmatch(r"-?\d{1,15}", val):
        return None
    n = int(val)
    return n if lo <= n <= hi else None

def dirs(path, pattern, maximum):
    try:
        return sorted(p for p in path.iterdir() if re.fullmatch(pattern, p.name))[:maximum]
    except OSError:
        return []

def driver_name(path):
    try:
        return identifier(path.readlink().name)
    except OSError:
        return None

def unit_status(unit):
    if unit not in ("dcc-fan-guard.service", "dcc-fan-guard.socket"):
        return "unknown"
    try:
        result = subprocess.run(["/usr/bin/systemctl", "is-active", unit],
            capture_output=True, text=True, timeout=1.5, check=False)
        status = result.stdout.strip()
        return status if status in {"active", "inactive", "failed", "activating", "deactivating", "reloading"} else "unknown"
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return "unknown"

def installation_id(directory=None):
    """Stable random ID per user profile; no hardware fingerprint or machine ID."""
    if directory is None:
        root = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        if not root.is_absolute():
            root = Path.home() / ".config"
        directory = root / "dejmon-control-center-test"
    directory = Path(directory)
    path = directory / "diagnostic-installation-id"
    def existing():
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            info = os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                raise OSError("Invalid installation ID file")
            value = f.read(65).strip().decode("ascii")
        if not re.fullmatch(r"[A-F0-9]{32}", value):
            raise ValueError("Invalid installation ID")
        return value
    try:
        try:
            return existing()
        except FileNotFoundError:
            pass
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        value = uuid.uuid4().hex.upper()
        # Publish only a complete file; concurrent first exports share one ID.
        fd, tmp = tempfile.mkstemp(prefix=".diagnostic-id-", dir=directory)
        try:
            with os.fdopen(fd, "wb") as file:
                file.write((value + "\n").encode("ascii"))
                file.flush()
                os.fsync(file.fileno())
            try:
                os.link(tmp, path)
            except FileExistsError:
                return existing()
            return value
        finally:
            os.unlink(tmp)
    except (OSError, ValueError, UnicodeError):
        # Do not silently substitute an unstable ID / fingerprint.
        return None

def computer_model(hardware):
    product = hardware.get("product_name")
    board = hardware.get("board_name")
    vendor = hardware.get("sys_vendor")
    # Lenovo often reports a numeric machine type rather than a model name.
    model = board if product and product.isdigit() and board else (product or board)
    if not model:
        return vendor or "Unknown"
    if vendor and not model.casefold().startswith(vendor.casefold().split()[0]):
        model = vendor + " " + model
    return model

def local_hostname():
    """Only included when explicitly enabled in the preview."""
    try:
        value = socket.gethostname()
        return value if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,62}", value) else None
    except OSError:
        return None

def slug(value, limit=48):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", value or "").strip("-_")[:limit] or "Unknown"

def report_labels(report):
    ident = report["identity"]
    # Full random record IDs are in the JSON; 64 bits in the readable labels.
    model = slug(ident["computer_model"])
    host = slug(ident["hostname"]) if ident.get("hostname") else None
    name = model + ("_" + host if host else "")
    install = ident.get("installation_id")
    install = install[:16] if install else "UNKNOWN"
    record = ident["report_id"][:16]
    stamp = datetime.fromisoformat(ident["created_at"]).strftime("%Y%m%d-%H%M%S")
    return (f"DCC_{name}_{install}_{stamp}_{record}.zip",
            f"DCC {report['dcc_version']} | {name} | {install} | {stamp} | {record}")

def email_command(report, path, language):
    """Prepare a draft only; never send or access mail credentials."""
    path = str(Path(path).resolve(strict=True))
    # Legacy xdg-email clients parse attachment lists and can misread these.
    if any(ch in path for ch in ("'", '"', ',', "\n", "\r")):
        raise ValueError("Unsupported attachment path")
    _, subject = report_labels(report)
    body = ("Dobrý den, v příloze posílám diagnostiku DCC. Děkuji."
            if language == "cs" else
            "Hello, please find the DCC diagnostic report attached. Thank you.")
    return ["/usr/bin/xdg-email", "--utf8", "--subject", subject, "--body", body,
            "--attach", path, EMAIL_ADDRESS]

def mail_launch_command(report, path, language, app_id="", executable=""):
    """Use the registered Mozilla-family client directly when identifiable.
    For other clients retain xdg-email. Neither route sends a message.
    """
    default = (app_id or "").casefold()
    known = {
        "betterbird.desktop": "betterbird", "eu.betterbird.betterbird.desktop": "betterbird",
        "thunderbird.desktop": "thunderbird", "org.mozilla.thunderbird.desktop": "thunderbird",
        "mozilla-thunderbird.desktop": "thunderbird",
    }
    name = known.get(default)
    if name:
        command = None
        if executable and Path(executable).name == name:
            resolved = shutil.which(executable)
            if resolved:
                command = [resolved]
        if command is None and (exe := shutil.which(name)):
            command = [exe]
        if command is None and default in {"eu.betterbird.betterbird.desktop", "org.mozilla.thunderbird.desktop"}:
            if flatpak := shutil.which("flatpak"):
                command = [flatpak, "run", "eu.betterbird.Betterbird" if name == "betterbird" else "org.mozilla.Thunderbird"]
        if command:
            path = Path(path).resolve(strict=True)
            _, subject = report_labels(report)
            body = ("Dobrý den, v příloze posílám diagnostiku DCC. Děkuji."
                    if language == "cs" else
                    "Hello, please find the DCC diagnostic report attached. Thank you.")
            # URI encoding prevents attachment paths from introducing compose fields.
            args = f"to='{EMAIL_ADDRESS}',subject='{subject}',body='{body}',attachment='{path.as_uri()}'"
            return command + ["-compose", args]
    return email_command(report, path, language)

def zip_matches(path, shown_text):
    """Reuse an unchanged local ZIP, not an unrelated or modified attachment."""
    expected = shown_text.encode("utf-8")
    try:
        p = Path(path)
        if p.is_symlink() or not p.is_file() or p.stat().st_size > len(expected) + 4096:
            return False
        with zipfile.ZipFile(p) as archive:
            members = archive.infolist()
            return (len(members) == 1 and members[0].filename == "diagnostics.json"
                    and members[0].file_size == len(expected)
                    and archive.read(members[0]) == expected)
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile):
        return False

def time_text(value):
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.isoformat(timespec="seconds") if dt.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None

def pci_names():
    """Only public device descriptions; addresses stay internal."""
    try:
        proc = subprocess.run(["/usr/bin/lspci", "-Dnn"], capture_output=True,
                              text=True, errors="replace", timeout=3, check=False,
                              env={**os.environ, "LC_ALL": "C"})
        if proc.returncode != 0:
            return {}
    except (OSError, subprocess.SubprocessError):
        return {}
    result = {}
    for line in proc.stdout[:131072].splitlines()[:256]:
        match = re.match(r"^(\S+)\s+.*?\s+\[[0-9a-fA-F]{4}\]:\s+(.*)$", line)
        if match:
            name = re.sub(r"\s*\[[0-9a-fA-F]{4}:[0-9a-fA-F]{4}\]", "", match[2])
            name = name.replace("[", "(").replace("]", ")").strip()
            result[match[1].lower()] = public_text(name)
    return result

def battery_record(p):
    def scaled(field, lo, hi, divisor):
        v = number(p / field, lo, hi)
        return round(v / divisor, 4) if v is not None else None
    energy_full = scaled("energy_full", 0, 10**12, 10**6)
    energy_design = scaled("energy_full_design", 1, 10**12, 10**6)
    charge_full = scaled("charge_full", 0, 10**12, 1000)
    charge_design = scaled("charge_full_design", 1, 10**12, 1000)
    if energy_full is not None and energy_design:
        full, design, basis = energy_full, energy_design, "energy"
    elif charge_full is not None and charge_design:
        full, design, basis = charge_full, charge_design, "charge"
    else:
        full, design, basis = None, None, None
    status = read(p / "status", 64)
    voltage = scaled("voltage_now", 0, 1000000000, 10**6)
    current = scaled("current_now", -1000000000, 1000000000, 10**6)
    power = scaled("power_now", -10**12, 10**12, 10**6)
    if power is None and current is not None and voltage is not None:
        power = round(abs(current * voltage), 4)
    return {"name": identifier(p.name),
            "manufacturer": public_text(read(p / "manufacturer", 512)),
            "model": public_text(read(p / "model_name", 512)),
            "status": status if status in {"Charging", "Discharging", "Full", "Not charging", "Unknown"} else None,
            "capacity_pct": number(p / "capacity", 0, 100),
            "cycle_count": number(p / "cycle_count", 0, 100000),
            "energy_now_wh": scaled("energy_now", 0, 10**12, 10**6),
            "energy_full_wh": energy_full, "energy_design_wh": energy_design,
            "charge_now_mah": scaled("charge_now", 0, 10**12, 1000),
            "charge_full_mah": charge_full, "charge_design_mah": charge_design,
            "health_pct_estimate": round(100 * full / design, 1) if basis else None,
            "health_basis": basis,
            "voltage_v": voltage, "power_w": abs(power) if power is not None else None,
            "temperature_c": scaled("temp", -500, 1500, 10)}

def cached_smart(name, sequence, cache):
    # Reuse only a matching, previously requested result; never invoke smartctl here.
    base = {"state": "not_read_in_session" if sequence else "identity_unavailable",
            "read_at": None, "health": None}
    cached = cache.get((name, str(sequence))) if sequence else None
    if not isinstance(cached, (tuple, list)) or len(cached) < 3 or not isinstance(cached[0], (tuple, list)):
        return base
    stamp = time_text(cached[2])
    if not stamp:
        return base
    fields = {r[0]:r[1] for r in cached[0] if isinstance(r, (list, tuple)) and len(r) == 2
              and isinstance(r[0], str) and isinstance(r[1], str)}
    health = {"SMART bez hlášeného selhání": "no_failure_reported",
              "SMART bez hlášeného selhání – pouze kontrola atributů": "attribute_check_only",
              "SMART hlásí selhání": "failure_reported"}.get(fields.get("Stav SMART"))
    def numeric(key, suffix=""):
        raw = fields.get(key, "").replace(" ", "")
        if suffix and raw.endswith(suffix):
            raw = raw[:-len(suffix)]
        elif suffix:
            return None
        return int(raw) if re.fullmatch(r"[0-9]{1,39}", raw) else None
    temp = fields.get("Teplota SMART","")
    m = re.fullmatch(r"(-?\d{1,3}(?:\.\d+)?) °C", temp)
    degrees = float(m[1]) if m and -273 <= float(m[1]) <= 250 else None
    return {"state":"cached", "read_at":stamp, "health":health, "temperature_c":degrees,
            "power_on_hours":numeric("Provozní hodiny","h"),
            "power_cycles":numeric("Počet zapnutí"),
            "nvme_wear_pct":numeric("Odhad využité životnosti NVMe","%"),
            "nvme_remaining_pct_estimate":numeric("Odhad zbývající životnosti NVMe","%"),
            "nvme_media_errors":numeric("Chyby integrity dat"),
            "nvme_unsafe_shutdowns":numeric("Nekorektní vypnutí"),
            "nvme_critical_warning":numeric("Kritické varování NVMe"),
            "model": public_text(fields.get("Model disku podle SMART")),
            "media_type": fields.get("Typ média podle SMART") if fields.get("Typ média podle SMART") in {"SSD","HDD","NVMe"} else None,
            "ata_reallocated_sectors_raw":numeric("ATA 5 – Přemapované sektory (raw)"),
            "ata_pending_sectors_raw":numeric("ATA 197 – Čekající sektory (raw)"),
            "ata_reported_uncorrectable_raw":numeric("ATA 187 – Nahlášené neopravitelné chyby (raw)")}

def disk_record(p, cache):
    sequence = number(p / "diskseq", 1, 10**15-1)
    sectors = number(p / "size", 0, 10**15-1)
    rotational = number(p / "queue/rotational", 0, 1)
    smart = cached_smart(p.name, sequence, cache)
    model = public_text(read(p / "device/model", 512)) or smart.get("model")
    if not p.exists() or number(p / "diskseq", 1, 10**15-1) != sequence:
        return None
    return {"name":p.name, "model":model, "size_bytes":sectors*512 if sectors is not None else None,
            "type":"NVMe" if p.name.startswith("nvme") else "eMMC/SD" if p.name.startswith("mmcblk") else
                   smart.get("media_type") or ("rotational" if rotational == 1 else "nonrotational" if rotational == 0 else None),
            "rotational": bool(rotational) if rotational is not None else None,
            "smart":smart}

def snapshot(sys_root=Path("/sys"), proc_root=Path("/proc"), *,
             os_info=None, ui=None, events=(), status_reader=unit_status, identity_dir=None, smart_cache=None, event_timeline=(), pci_name_reader=pci_names):
    """Read fixed public fields and bounded readings; create a local random ID once."""
    sys_root, proc_root = Path(sys_root), Path(proc_root)
    dmi = sys_root / "class/dmi/id"
    hw = {key: public_text(read(dmi / key, 512)) for key in
          ("sys_vendor", "product_name", "board_name", "bios_version", "bios_date")}
    if os_info is None:
        try:
            os_info = platform.freedesktop_os_release()
        except OSError:
            os_info = {}
    system = {key.lower(): public_text(os_info.get(key)) for key in ("ID", "VERSION_ID", "PRETTY_NAME")}
    system.update(kernel=public_text(platform.release()), architecture=identifier(platform.machine()))
    session = os.environ.get("XDG_SESSION_TYPE", "").lower()
    system["session_type"] = session if session in {"x11", "wayland", "tty"} else None
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower().split(":")
    system["desktop"] = [part for part in desktop if part in {"gnome","zorin","cinnamon","mate","xfce","kde","lxqt","lxde","ubuntu"}]
    cpuinfo = read(proc_root / "cpuinfo", 1024 * 1024) or ""
    model = re.search(r"(?m)^model name\s*:\s*(.+)$", cpuinfo)
    logical = len(re.findall(r"(?m)^processor\s*:\s*\d+\s*$", cpuinfo))
    mem = re.search(r"(?m)^MemTotal:\s*(\d{1,15})\s+kB", read(proc_root / "meminfo", 16384) or "")
    cpu = {"model": public_text(model.group(1).strip()) if model else None,
           "logical_threads": logical or None, "ram_mib": int(mem.group(1)) // 1024 if mem else None}
    gpu = []
    names = pci_name_reader() if sys_root == Path("/sys") or pci_name_reader is not pci_names else {}
    for p in dirs(sys_root / "bus/pci/devices", r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]", 256):
        kind = read(p / "class", 32)
        if kind is None or not re.fullmatch(r"0x03[0-9a-fA-F]{4}", kind):
            continue
        def pci_id(name):
            value = read(p / name, 32)
            return value if value and re.fullmatch(r"0x[0-9a-fA-F]{4}", value) else None
        gpu.append({"vendor": pci_id("vendor"), "device": pci_id("device"),
                    "driver": driver_name(p / "driver"), "model": public_text(names.get(p.name.lower()))})
    sensors = []
    for p in dirs(sys_root / "class/hwmon", r"hwmon\d+", 64):
        chip = {"channel_group": p.name, "driver": identifier(read(p / "name", 64)),
                "temperatures_c": {}, "fans_rpm": {}, "boost_readback": {}}
        for n in range(1, 33):
            t = number(p / f"temp{n}_input", -100000, 250000)
            rpm = number(p / f"fan{n}_input", 0, 100000)
            boost = number(p / f"fan{n}_boost", 0, 255)
            if t is not None: chip["temperatures_c"][str(n)] = t / 1000
            if rpm is not None: chip["fans_rpm"][str(n)] = rpm
            if boost is not None: chip["boost_readback"][str(n)] = boost
        sensors.append(chip)
    profiles = []
    for p in dirs(sys_root / "class/platform-profile", r"platform-profile-\d+", 16):
        choice = read(p / "choices", 512) or ""
        current = read(p / "profile", 64)
        profiles.append({"driver": identifier(read(p / "name", 64)),
                         "current": current if current in PROFILE_NAMES else None,
                         "choices": [v for v in choice.split() if v in PROFILE_NAMES]})
    batteries = [battery_record(p) for p in dirs(sys_root / "class/power_supply", r"[A-Za-z0-9_-]{1,48}", 64)
                 if (read(p / "type", 64) == "Battery" or re.fullmatch(r"BAT\d+", p.name))
                 and number(p / "present", 0, 1) != 0][:16]
    disks = {"sata_scsi": 0, "nvme": 0, "mmc": 0, "rotational": 0, "nonrotational": 0, "records":[]}
    cache = smart_cache if isinstance(smart_cache, dict) else {}
    for p in dirs(sys_root / "block", r"(?:sd[a-z]+|nvme\d+n\d+|mmcblk\d+)", 64):
        record = disk_record(p, cache)
        if record is None:
            continue
        disks["nvme" if p.name.startswith("nvme") else "mmc" if p.name.startswith("mmcblk") else "sata_scsi"] += 1
        if record["rotational"] is not None:
            disks["rotational" if record["rotational"] else "nonrotational"] += 1
        disks["records"].append(record)
    timeline = []
    for entry in event_timeline[-50:] if isinstance(event_timeline, (tuple, list)) else ():
        if isinstance(entry, dict) and entry.get("event") in EVENT_CODES:
            at = time_text(entry.get("at"))
            if at:
                timeline.append({"event":entry["event"], "at":at})
    ui = ui if isinstance(ui, dict) else {}
    allowed_ui = {k: ui[k] if type(ui.get(k)) is bool else None for k in
                  ("manual_supported", "manual_owned", "fan_job_running", "tray_ready", "tray_hidden")}
    percent = ui.get("requested_pct")
    allowed_ui["requested_pct"] = percent if type(percent) is int and 5 <= percent <= 100 else None
    units = {}
    for unit in ("dcc-fan-guard.service", "dcc-fan-guard.socket"):
        state = status_reader(unit)
        units[unit] = state if state in {"active", "inactive", "failed", "activating", "deactivating", "reloading"} else "unknown"
    identity = {"computer_model": computer_model(hw), "hostname": None,
                "installation_id": installation_id(identity_dir),
                "report_id": uuid.uuid4().hex.upper(),
                "created_at": datetime.now().astimezone().isoformat(timespec="seconds")}
    return {"schema": 3, "dcc_version": VERSION, "identity": identity, "hardware": hw, "system": system,
            "cpu_memory": cpu, "graphics": gpu, "hwmon": sensors, "platform_profiles": profiles,
            "batteries": batteries, "disks": disks, "guard_units": units,
            "dcc_state": allowed_ui, "session_events": [e for e in events if e in EVENT_CODES][-50:], "session_event_timeline":timeline}

def preview(report, note=""):
    if not isinstance(note, str) or len(note) > NOTE_LIMIT:
        raise ValueError("Feedback too long")
    return json.dumps({**report, "feedback": note}, ensure_ascii=False, indent=2, allow_nan=False) + "\n"

def save_zip(path, shown_text):
    """Create one private file from identical preview bytes, never overwrite."""
    path = Path(path)
    if path.suffix.lower() != ".zip":
        raise ValueError("ZIP suffix required")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as file, zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
            # The actual creation time is also available in JSON with UTC offset.
            stamp = (1980, 1, 1, 0, 0, 0)
            try:
                dt = datetime.fromisoformat(json.loads(shown_text)["identity"]["created_at"])
                if 1980 <= dt.year <= 2107:
                    stamp = (dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)
            except (ValueError, KeyError, TypeError):
                pass
            entry = zipfile.ZipInfo("diagnostics.json", stamp)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o600 << 16
            archive.writestr(entry, shown_text.encode("utf-8"))
    except BaseException:
        path.unlink(missing_ok=True)
        raise
