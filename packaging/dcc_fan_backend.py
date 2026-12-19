# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""DCC G15 hardware allowlist, fail-closed thermal checks and cooling lease."""
import re
import time
from pathlib import Path

LEASE_SECONDS = 10
TOKEN = re.compile(r"[a-f0-9]{32}\Z")

def read(path):
    return path.read_text(encoding="ascii").strip()

def write(path, value):
    path.write_text(str(value), encoding="ascii")

def request(args):
    if len(args) not in (2, 3):
        raise ValueError("Invalid request")
    op, token = args[:2]
    if op not in ("manual", "bios", "set", "heartbeat") or not TOKEN.fullmatch(token):
        raise ValueError("Invalid request")
    if op == "set":
        if len(args) != 3 or not re.fullmatch(r"[1-9][0-9]{1,2}", args[2]):
            raise ValueError("Invalid boost")
        boost = int(args[2])
        if not 13 <= boost <= 255:
            raise ValueError("Invalid boost")
        return op, token, boost
    if len(args) != 2:
        raise ValueError("Invalid request")
    return op, token, None

class Hardware:
    def __init__(self, root=Path("/sys"), recovery=False):
        self.root = Path(root)
        dmi = self.root / "class/dmi/id"
        if not read(dmi / "sys_vendor").lower().startswith("dell") or read(dmi / "product_name").lower().removeprefix("dell ") != "g15 5530":
            raise RuntimeError("Unsupported model")
        profiles = self.named("class/platform-profile/platform-profile-*", "alienware-wmi")
        chips = self.named("class/hwmon/hwmon*", "alienware_wmi")
        if len(profiles) != 1 or (not recovery and len(chips) != 1):
            raise RuntimeError("Ambiguous cooling hardware")
        self.profile_dir = profiles[0]
        self.profile = profiles[0] / "profile"
        self.boost = tuple(chips[0] / ("fan%d_boost" % i) for i in (1, 2)) if len(chips) == 1 else ()
        self.rpm = tuple(chips[0] / ("fan%d_input" % i) for i in (1, 2)) if len(chips) == 1 else ()
        if not self.profile.is_file() or (not recovery and not all(p.is_file() for p in (*self.boost, *self.rpm))):
            raise RuntimeError("Missing cooling interfaces")
        if not {"custom", "balanced"} <= set(read(self.profile_dir / "choices").split()):
            raise RuntimeError("Missing supported profiles")
        if not read(self.profile):
            raise RuntimeError("Missing profile")
    def named(self, pattern, name):
        out = []
        for p in self.root.glob(pattern):
            try:
                if read(p / "name") == name:
                    out.append(p)
            except OSError:
                continue
        return out
    def mode(self):
        return read(self.profile)
    def set_boost(self, value):
        if self.mode() != "custom":
            raise RuntimeError("Manual profile not active")
        for p in self.boost:
            write(p, value)
        if any(int(read(p)) != value for p in self.boost):
            raise RuntimeError("Boost readback mismatch")
    def begin(self):
        self.safe()
        if self.mode() != "custom":
            write(self.profile, "custom")
        if self.mode() != "custom":
            raise RuntimeError("Manual profile not confirmed")
        self.set_boost(255)
    def restore(self):
        if self.mode() != "custom":
            if self.mode() not in set(read(self.profile_dir / "choices").split()) - {"custom"}:
                raise RuntimeError("Unknown automatic profile")
            return
        # Never lower cooling before confirming that firmware has taken over.
        for p in self.boost:
            try:
                write(p, 255)
            except OSError:
                pass
        try:
            write(self.profile, "balanced")
            if self.mode() != "balanced":
                raise RuntimeError("Automatic profile not confirmed")
        except Exception:
            # Do not keep a low request if firmware restoration fails.
            for p in self.boost:
                try:
                    write(p, 255)
                except OSError:
                    pass
            raise
    def safe(self):
        for p in self.rpm:
            if not 0 <= int(read(p)) <= 30000:
                raise RuntimeError("Invalid fan RPM")
        seen = set()
        for chip in self.root.glob("class/hwmon/hwmon*"):
            try:
                name = read(chip / "name").lower()
            except OSError:
                continue
            for p in chip.glob("temp*_input"):
                stem = p.name[:-6]
                try:
                    label = read(chip / (stem + "_label")).lower()
                except OSError:
                    label = ""
                component = None
                if name == "coretemp":
                    component = "cpu"
                elif name in ("alienware_wmi", "dell_smm", "dell_ddv"):
                    if label in ("cpu", "processor"): component = "cpu"
                    elif label in ("gpu", "video"): component = "gpu"
                elif name in ("nvidia", "nouveau", "amdgpu"):
                    component = "gpu"
                if component is None:
                    continue
                try:
                    raw = int(read(p))
                except (OSError, ValueError):
                    # An unavailable optional reading is not a valid reading.
                    continue
                if not 0 < raw <= 150000:
                    continue
                seen.add(component)
                limits = [90000 if component == "cpu" else 85000]
                for suffix, margin in (("_max", 5000), ("_crit", 10000)):
                    try:
                        value = int(read(chip / (stem + suffix)))
                        if 20000 <= value <= 150000:
                            limits.append(value - margin)
                    except (OSError, ValueError):
                        pass
                if raw >= min(limits):
                    raise RuntimeError("%s temperature %.1f C, limit %.1f C" % (component.upper(), raw/1000, min(limits)/1000))
        if seen != {"cpu", "gpu"}:
            raise RuntimeError("CPU or discrete GPU temperature unavailable")

class Guard:
    def __init__(self, hardware, marker, clock=lambda: time.clock_gettime(time.CLOCK_BOOTTIME), recovery=None):
        self.hardware, self.marker, self.clock = hardware, marker, clock
        self.recovery = recovery or hardware
        self.owner = None
        self.deadline = 0
    def restore(self):
        self.owner = None
        self.deadline = 0
        self.recovery().restore()
        self.marker.unlink(missing_ok=True)
    def tick(self):
        if not self.marker.exists():
            return
        if self.owner is not None and self.clock() < self.deadline:
            try:
                hw = self.hardware()
                if hw.mode() != "custom":
                    raise RuntimeError("Manual profile changed")
                hw.safe()
                return
            except Exception:
                pass
        self.restore()
    def apply(self, uid, args):
        op, token, boost = request(args)
        owner = (uid, token)
        if op == "bios":
            if self.owner not in (None, owner):
                raise RuntimeError("Another session controls cooling")
            if self.recovery().mode() == "custom" and not self.marker.exists():
                self.marker.touch(mode=0o600, exist_ok=False)
            self.restore()
            return "Automatic cooling confirmed"
        self.tick()
        if op == "manual":
            if self.marker.exists() or self.owner is not None:
                raise RuntimeError("Cooling lease busy")
            hw = self.hardware()
            if hw.mode() == "custom":
                raise RuntimeError("Return to automatic cooling before enabling manual mode")
            hw.safe()
            self.marker.touch(mode=0o600, exist_ok=False)
            try:
                hw.begin()
                self.owner = owner
                self.deadline = self.clock() + LEASE_SECONDS
            except Exception:
                self.restore()
                raise
            return "Manual mode, boost 255 confirmed"
        if self.owner != owner or not self.marker.exists():
            raise RuntimeError("No active cooling lease")
        try:
            hw = self.hardware()
            hw.safe()
            if hw.mode() != "custom":
                raise RuntimeError("Manual profile changed")
            if op == "set":
                hw.set_boost(boost)
            self.deadline = self.clock() + LEASE_SECONDS
        except Exception:
            self.restore()
            raise
        return "Cooling lease confirmed"
