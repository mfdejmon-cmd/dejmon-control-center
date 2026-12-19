#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Kandidát pomocného programu V47. Není součástí testovací instalace."""
import glob
import os
import re
import sys
from pathlib import Path


def read(path):
    return Path(path).read_text(encoding="ascii").strip()


def write(path, value):
    with open(path, "w", encoding="ascii") as stream:
        stream.write(str(value))


def parse_request(program, args):
    if len(args) != 1:
        raise ValueError("Je vyžadován právě jeden argument.")
    arg = args[0]
    if program == "g15-fan-mode" and arg in {"manual", "bios"}:
        return "mode", arg
    if program == "g15-fan-set" and re.fullmatch(r"[1-9][0-9]{1,2}", arg):
        value = int(arg)
        if 13 <= value <= 255:
            return "set", value
    raise ValueError("Povolené jsou pouze manual/bios nebo celé hodnoty boost 13–255.")


def find_hardware(sys_root="/sys"):
    root = Path(sys_root)
    vendor = read(root / "class/dmi/id/sys_vendor").lower()
    model = read(root / "class/dmi/id/product_name").lower().removeprefix("dell ")
    if not vendor.startswith("dell") or model != "g15 5530":
        raise RuntimeError("Ruční řízení je ověřováno pouze pro Dell G15 5530.")
    profiles = []
    for base in sorted(root.glob("class/platform-profile/platform-profile-*")):
        try:
            if read(base / "name") == "alienware-wmi":
                profiles.append(base / "profile")
        except OSError:
            continue
    chips = []
    for base in sorted(root.glob("class/hwmon/hwmon*")):
        try:
            if read(base / "name") == "alienware_wmi":
                chips.append(base)
        except OSError:
            continue
    if len(profiles) != 1 or len(chips) != 1:
        raise RuntimeError("Ovladač nebyl jednoznačně rozpoznán.")
    profile = profiles[0]
    paths = [chips[0] / "fan1_boost", chips[0] / "fan2_boost"]
    if not all(path.is_file() for path in [profile, *paths]):
        raise RuntimeError("Rozhraní obou ventilátorů není úplné.")
    return profile, paths


def apply_request(kind, value, sys_root="/sys"):
    # sys_root je určen pouze pro jednotkové testy; CLI ho nikdy nepřijímá.
    if not ((kind == "mode" and value in ("manual", "bios"))
            or (kind == "set" and type(value) is int and 13 <= value <= 255)):
        raise ValueError("Neplatný požadavek.")
    profile, paths = find_hardware(sys_root)
    mode = read(profile)
    if kind == "mode" and value == "manual":
        write(profile, "custom")
        if read(profile) != "custom":
            raise RuntimeError("Ruční režim nebyl potvrzen.")
        return "Ruční režim potvrzen."
    if kind == "mode" and value == "bios":
        # Pokud BIOS už řídí chlazení, nepřepisujeme aktivní systémový profil.
        if mode != "custom":
            return "Automatické řízení již aktivní."
        old = [read(path) for path in paths]
        boost_error = None
        try:
            for path in paths:
                write(path, 0)
        except OSError as exc:
            boost_error = exc
        try:
            # I při neúspěchu nulování se pokusíme vrátit řízení firmwaru.
            write(profile, "balanced")
            if read(profile) != "balanced":
                raise RuntimeError("Profil balanced nebyl potvrzen.")
        except (OSError, RuntimeError) as exc:
            try:
                if read(profile) == "custom":
                    for path, previous in zip(paths, old):
                        try:
                            write(path, previous)
                        except OSError:
                            pass
            except OSError:
                pass
            raise RuntimeError(f"Nelze vrátit automatické řízení: {exc}") from exc
        return ("Automatické řízení potvrzeno; nulování boostu nebylo úplné."
                if boost_error else "Automatické řízení potvrzeno.")
    if mode != "custom":
        raise RuntimeError("Nejdříve zapněte ruční řízení.")
    old = [read(path) for path in paths]
    try:
        for path in paths:
            write(path, value)
        if any(int(read(path)) != value for path in paths):
            raise RuntimeError("Zapsané hodnoty se neshodují.")
    except (OSError, ValueError, RuntimeError) as exc:
        for path, previous in zip(paths, old):
            try:
                write(path, previous)
            except OSError:
                pass
        raise RuntimeError(f"Nastavení selhalo, byl proveden pokus o obnovu: {exc}") from exc
    return f"Požadavek boost {value} potvrzen pro oba ventilátory."


def main():
    if os.geteuid() != 0:
        raise SystemExit("Pomocný program musí být spuštěn správcem.")
    try:
        request = parse_request(os.path.basename(sys.argv[0]), sys.argv[1:])
        print(apply_request(*request))
    except (ValueError, OSError, RuntimeError) as exc:
        raise SystemExit(str(exc))


if __name__ == "__main__":
    main()
