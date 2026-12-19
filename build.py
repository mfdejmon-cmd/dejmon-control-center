#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Build DCC 1.0.3 release with local diagnostics."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import gzip

ROOT=Path(__file__).resolve().parent
VERSION="1.0.3"

def preview_source():
    s=(ROOT/"main_upraveny_v57_panel.py").read_text(encoding="utf-8")
    def replace(old,new,count=1):
        nonlocal s
        assert s.count(old)==count, (old,s.count(old))
        s=s.replace(old,new)
    # A test copy with a fixed monitoring policy, even if copied elsewhere.
    replace('packaged = os.path.realpath(__file__) == "/usr/lib/dell-control-center/control_center.py"',
            'packaged = True  # Package paths only.',2)
    replace('"/usr/lib/dell-control-center" if packaged else "/usr/local/bin"',
            '"/usr/lib/dejmon-control-center" if packaged else "/usr/local/bin"',2)
    replace('return os.path.join(root, "g15-control-center", "window-layout.json")',
            'return os.path.join(root, "dejmon-control-center-test", "window-layout.json")')
    start=s.index('        manual_supported = (')
    end=s.index('        fans_button = ',start)
    s=s[:start]+'''        import secrets
        fan_token = secrets.token_hex(16)
        fan_owned = False
        manual_supported = False
        try:
            from dcc_fan_backend import Hardware
            Hardware()
            endpoint = "/usr/lib/dejmon-control-center/dcc-fan-control"
            st = os.stat(endpoint, follow_symlinks=False)
            manual_supported = (stat.S_ISREG(st.st_mode) and st.st_uid == 0
                and not st.st_mode & 0o022 and os.access(endpoint, os.X_OK)
                and os.path.isdir("/run/systemd/system")
                and os.access("/usr/bin/pkexec", os.X_OK))
        except (OSError, ValueError, RuntimeError, ImportError):
            pass
'''+s[end:]
    start=s.index('        def execute_helper(script, argument):')
    end=s.index('        def apply_fan',start)
    s=s[:start]+(ROOT/"packaging/ui_fan_job.txt").read_text()+"\n"+s[end:]
    start=s.index('        def monitor_thermal_protection():')
    end=s.index('        if manual_supported:',start)
    s=s[:start]+(ROOT/"packaging/ui_fan_monitor.txt").read_text()+"\n"+s[end:]
    replace('                control.set_sensitive(manual)', '                control.set_sensitive(manual and fan_owned)')
    replace('if fan_job_running or not manual_supported or actual_manual_mode() is not True:', 'if fan_job_running or not manual_supported or not fan_owned or actual_manual_mode() is not True:')
    replace('            reason = ("Testovací instalační balíček: pouze měření. Ruční regulaci aktivujeme až po ověření oprávnění."\n                      if packaged else "Ruční řízení na tomto modelu není ověřené.")', '            reason = "Ruční řízení na tomto modelu nebo systému není dostupné."')
    replace('        def finish_application(*_args):\n            self.tray_visibility.stop()', '        def finish_application(*_args):\n            if fan_owned and not fan_job_running:\n                execute_helper("bios")\n            self.tray_visibility.stop()')
    replace('        sync_fan_controls(current_manual)', '        sync_fan_controls(current_manual)\n        if current_manual:\n            show_fan_feedback("Nejdříve obnovte automatické řízení BIOS.")')
    # Only the package-owned helper can obtain privileged SMART access.
    replace('SMART_HELPER_V52 = "/usr/local/bin/g15-smart-read-v52"',
            'SMART_HELPER_V52 = "/usr/lib/dejmon-control-center/dcc-smart-read"')
    start=s.index('def smart_helper_available(name, path=None):')
    end=s.index('\n\ndef smart_read_command',start)
    s=s[:start]+'''def smart_helper_available(name, path=None):
    if not isinstance(name, str) or not re.fullmatch(r"(?:nvme[0-9]+n[0-9]+|sd[a-z]+)", name):
        return False
    if path is not None and path != SMART_HELPER_V52:
        return False
    try:
        info = os.stat(SMART_HELPER_V52, follow_symlinks=False)
        return (stat.S_ISREG(info.st_mode) and info.st_uid == 0
                and not info.st_mode & 0o022 and os.access(SMART_HELPER_V52, os.X_OK)
                and os.access("/usr/bin/pkexec", os.X_OK) and smartctl_path() is not None)
    except OSError:
        return False
'''+s[end:]
    start=s.index('    args = [program, "-j", "-H", "-A", device]')
    end=s.index('\n\ndef parse_smart_json',start)
    s=s[:start]+'''    if not smart_helper_available(name):
        return None
    return ["/usr/bin/pkexec", "--disable-internal-agent", SMART_HELPER_V52]
'''+s[end:]
    replace('{} snímačů otáček', '{} snímačů otáček') # retained plural translation
    replace('collect("fan_count", lambda: f"{len(detect_fan_sensors(model=detected_model))} snímačů otáček")',
            'collect("fan_count", lambda: str(len(detect_fan_sensors(model=detected_model))))')
    replace('Bez opakovaného hesla po instalaci pomocníka; jinak systémové ověření.',
            'Místní aktivní správce (skupina sudo) může číst bez hesla; ostatní potřebují systémové ověření.',2)
    replace('No repeated password after helper installation; otherwise system authorization.',
            'An active local administrator (sudo group) can read without a password; others require system authorization.')
    replace('DEJMON CONTROL CENTER – V57','DEJMON CONTROL CENTER – 1.0.1')
    replace('Dejmon Control Center – V57','Dejmon Control Center – 1.0.1',2)
    old='Neoficiální nástroj. Automaticky rozpoznává hardware poskytovaný ovladači Linuxu. Ruční regulace je ověřována pro Dell G15 5530; na dalších modelech pouze dostupné měření. Ochrana teplot funguje jen při běhu hlavního programu. Zavřením se nastavení nemění.'
    new='1.0.1: ruční požadavky pouze pro Dell G15 5530 s podporovaným ovladačem a aktivním místním správcem. Nezávislá služba sleduje teploty a při ztrátě spojení se pokouší obnovit automatické chlazení. Jiné modely pouze měří. Nejde o změnu nastavení firmware.'
    replace(old,new,2)
    replace('Unofficial tool. Automatically detects hardware exposed by Linux drivers. Manual control is being verified for Dell G15 5530; other models support available monitoring only. Thermal protection works only while the main program is running. Closing does not change settings.',
            '1.0.1: manual fan requests only on Dell G15 5530 with supported drivers and an active local administrator. An independent service monitors temperatures and attempts to restore automatic cooling on connection loss. Other models monitor only. No firmware settings are modified.')
    for cs,en in {
        "Ruční řízení na tomto modelu nebo systému není dostupné.":"Manual cooling is unavailable on this model or system.",
        "Nejdříve obnovte automatické řízení BIOS.":"Restore automatic BIOS cooling first.",
        "Ruční řízení ukončila ochrana chlazení nebo změna profilu.":"Manual cooling ended due to the safety guard or a profile change.",
    }.items():
        s=s.replace("        '"+cs+"':", "        '"+cs+"':") # preserve dictionary if already present
        # The existing Czech-to-English dictionary is located by a stable entry.
        key="'Ruční řízení aktivní.': 'Manual control active.',"
        s=s.replace(key,key+"\n    "+repr(cs)+": "+repr(en)+",",1)
    # New code is isolated from hardware write paths.
    replace('        preferences_path = panel_preferences_path()', '''        from dcc_diagnostics import Events
        diagnostic_events = Events()
        preferences_path = panel_preferences_path()''')
    replace('        def show_fan_feedback(message, success=False):\n            fan_feedback.set_text(tr(message))',
        '''        def show_fan_feedback(message, success=False):
            if message.startswith("Ochrana chlazení:") or message.startswith("Ruční řízení ukončila ochrana"):
                diagnostic_events.add("fan_guard_warning")
            elif message.startswith("Požadavek nelze ověřit"):
                diagnostic_events.add("fan_request_failed")
            elif message.startswith("Změnu režimu nelze ověřit"):
                diagnostic_events.add("fan_mode_failed")
            fan_feedback.set_text(tr(message))''')
    replace('smart_cache[key] = (rows, timestamp)',
            'smart_cache[key] = (rows, timestamp, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))')
    replace('                if rows is None:\n                    previous = smart_cache.get(key)',
        '''                diagnostic_events.add("smart_read_failed" if rows is None else "smart_read_ok")
                if rows is None:
                    previous = smart_cache.get(key)''')
    replace('        panel.append(about_button)\n',
        '''        panel.append(about_button)
        diagnostics_button = Gtk.Button(label="Zpětná vazba a diagnostika" if language == "cs" else "Feedback and diagnostics")
        def open_diagnostics(_button):
            popover.popdown()
            from dcc_diagnostics_ui import show
            show(window, language, {
                "manual_supported": manual_supported,
                "manual_owned": fan_owned,
                "fan_job_running": fan_job_running,
                "requested_pct": applied_percent,
                "tray_ready": self.tray_visibility.ready,
                "tray_hidden": self.tray_visibility.hidden,
            }, diagnostic_events.snapshot(), smart_cache=dict(smart_cache),
               event_timeline=diagnostic_events.timeline(), record=diagnostic_events.add)
        diagnostics_button.connect("clicked", open_diagnostics)
        panel.append(diagnostics_button)
''')
    start = s.index('class TrayVisibility:')
    end = s.index('class G15Control', start)
    s = s[:start] + (ROOT/"packaging/ui_tray_visibility.txt").read_text() + "\n\n" + s[end:]
    replace('self.tray_visibility = TrayVisibility(show_main, hide_windows, update_tray_button)',
            'self.tray_visibility = TrayVisibility(show_main, hide_windows, update_tray_button, diagnostic_events.add, restore_main_minimized)')
    replace('        def hide_windows():', """        def restore_main_minimized():
            nonlocal main_started
            if layout.closing:
                return False
            if not main_started:
                main_started = True
                layout.start_main(True)
            else:
                window.minimize()
                window.set_visible(True)
                window.minimize()
            return window.get_visible()

        def hide_windows():""")
    replace('DccTray(tr, self.tray_visibility.show, self.tray_visibility.hide,',
            'DccTray(tr, lambda: self.tray_visibility.show("icon"), self.tray_visibility.hide,')
    replace('if self.tray_visibility:\n                self.tray_visibility.show()',
            'if self.tray_visibility:\n                self.tray_visibility.show("activation")')
    replace('self.tray_visibility.show()\n            dialog = Gtk.MessageDialog(',
            'self.tray_visibility.show("notice")\n            dialog = Gtk.MessageDialog(')
    replace('self.tray_visibility.show()\n            start_fan_job("guard",',
            'self.tray_visibility.show("guard")\n            start_fan_job("guard",')
    s = s.replace("1.0.1", "1.0.3")
    compile(s,"control_center.py","exec")
    return s

def build(dest):
    with tempfile.TemporaryDirectory(prefix="dcc-deb-") as directory:
        stage=Path(directory)
        stage.chmod(0o755)
        def put(rel,data,mode=0o644):
            p=stage/rel
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(data)
            p.chmod(mode)
        def copy(rel,src,mode=0o644):
            put(rel,src.read_bytes(),mode)
        for name in ("dcc-fan-control","dcc-fan-guard","dcc_fan_backend.py"):
            copy("usr/lib/dejmon-control-center/"+name,ROOT/"packaging"/name,0o644 if name.endswith(".py") else 0o755)
        for name in ("dcc-fan-guard.socket","dcc-fan-guard.service"):
            copy("usr/lib/systemd/system/"+name,ROOT/"packaging/systemd"/name)
        copy("usr/share/polkit-1/actions/cz.dejmon.controlcenter.fan-control.policy",ROOT/"packaging/polkit/fan-control.policy")
        copy("usr/share/polkit-1/rules.d/49-dejmon-fan.rules",ROOT/"packaging/polkit/49-dejmon-fan.rules")
        for name in ("postinst","prerm","postrm"):
            copy("DEBIAN/"+name,ROOT/"packaging"/name,0o755)
        copy("usr/lib/dejmon-control-center/dcc-smart-read",ROOT/"packaging/dcc-smart-read",0o755)
        copy("usr/share/polkit-1/actions/cz.dejmon.controlcenter.smart-read.policy",ROOT/"packaging/polkit/smart-read.policy")
        copy("usr/share/polkit-1/rules.d/49-dejmon-smart.rules",ROOT/"packaging/polkit/49-dejmon-smart.rules")
        copy("usr/bin/dejmon-control-center",ROOT/"packaging/dejmon-control-center",0o755)
        put("usr/lib/dejmon-control-center/control_center.py",preview_source().encode())
        for name in ("dcc_diagnostics.py", "dcc_diagnostics_ui.py"):
            copy("usr/lib/dejmon-control-center/"+name,ROOT/"packaging"/name)
        copy("usr/share/applications/dejmon-control-center.desktop",ROOT/"packaging/dejmon-control-center.desktop")
        copy("usr/share/pixmaps/dejmon-control-center.png",ROOT/"dejmon-control-center.png")
        copy("usr/share/doc/dejmon-control-center/copyright",ROOT/"packaging/copyright")
        for name in ("COPYING","LICENSE.md","THIRD_PARTY_NOTICES.md","LGPL-2.1.txt"):
            copy("usr/share/doc/dejmon-control-center/"+name,ROOT/name)
        for p in (ROOT/"documentation").glob("README.*.md"):
            copy("usr/share/doc/dejmon-control-center/"+p.name,p)
        put("usr/share/doc/dejmon-control-center/changelog.gz",gzip.compress(
            b"dejmon-control-center (1.0.3) unstable; urgency=medium\n\n"
            b"  * Diagnostic IDs, timestamp, optional hostname and email draft.\n"
            b"  * More compact tool tiles; hardware controls unchanged.\n"
            b"  * Detailed battery, disk, cached SMART, graphics and event timestamps.\n"
            b"  * Tray host loss requests minimized recovery rather than foreground display.\n"
            b"  * Repair preview rendering and local email draft workflow.\n"
            b"  * Relicense DCC under GNU GPL version 3 only.\n\n"
            b" -- Miroslav Fotyi (Dejmon) <dcc.dejmon@gmail.com>  Sat, 19 Dec 2026 19:30:00 +0100\n",mtime=0))
        size=sum((p.stat().st_size+1023)//1024 for p in stage.rglob("*") if p.is_file())
        put("DEBIAN/control",((ROOT/"packaging/control").read_text().rstrip()+f"\nInstalled-Size: {size}\n").encode())
        import hashlib
        paths=sorted(p for p in stage.rglob("*") if p.is_file() and "DEBIAN" not in p.relative_to(stage).parts)
        put("DEBIAN/md5sums","".join(f"{hashlib.md5(p.read_bytes()).hexdigest()}  {p.relative_to(stage)}\n" for p in paths).encode())
        subprocess.run(["dpkg-deb","--root-owner-group","--build",str(stage),str(dest)],check=True)

if __name__=="__main__":
    import sys
    build(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT.parent/f"dejmon-control-center_{VERSION}_all.deb")
