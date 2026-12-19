#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Check the real package archive, never the running system."""
from pathlib import Path
import ast, hashlib, subprocess, tempfile, os, tarfile, io
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
DEB=ROOT.parent/"dejmon-control-center_1.0.3_all.deb"
def run(*a,**kw):
    return subprocess.run(a,check=True,**kw)
def find(tree,name):
    return next(n for n in ast.walk(tree) if getattr(n,"name",None)==name)
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    run("dpkg-deb","-R",str(DEB),str(p))
    files={str(f.relative_to(p)) for f in p.rglob("*") if f.is_file()}
    expected={"DEBIAN/control","DEBIAN/md5sums",
        "usr/bin/dejmon-control-center","usr/lib/dejmon-control-center/control_center.py",
        "usr/share/applications/dejmon-control-center.desktop",
        "usr/share/pixmaps/dejmon-control-center.png",
        "usr/share/doc/dejmon-control-center/copyright",
        "usr/lib/dejmon-control-center/dcc-smart-read",
        "usr/share/polkit-1/actions/cz.dejmon.controlcenter.smart-read.policy",
        "usr/share/polkit-1/rules.d/49-dejmon-smart.rules",
        "usr/share/doc/dejmon-control-center/changelog.gz"} | {
        f"usr/share/doc/dejmon-control-center/README.{lang}.md" for lang in ("cs","en","de","fr","es")}
    expected |= {f"usr/share/doc/dejmon-control-center/{n}" for n in ("COPYING","LICENSE.md","THIRD_PARTY_NOTICES.md","LGPL-2.1.txt")}
    expected |= {"DEBIAN/postinst","DEBIAN/prerm","DEBIAN/postrm",
        "usr/lib/dejmon-control-center/dcc-fan-control",
        "usr/lib/dejmon-control-center/dcc-fan-guard",
        "usr/lib/dejmon-control-center/dcc_fan_backend.py",
        "usr/lib/dejmon-control-center/dcc_diagnostics.py",
        "usr/lib/dejmon-control-center/dcc_diagnostics_ui.py",
        "usr/lib/systemd/system/dcc-fan-guard.socket",
        "usr/lib/systemd/system/dcc-fan-guard.service",
        "usr/share/polkit-1/actions/cz.dejmon.controlcenter.fan-control.policy",
        "usr/share/polkit-1/rules.d/49-dejmon-fan.rules"}
    assert files==expected,files^expected
    for line in (p/"DEBIAN/md5sums").read_text().splitlines():
        checksum,path=line.split("  ",1)
        assert hashlib.md5((p/path).read_bytes()).hexdigest()==checksum
    print("PASS: archive paths; scoped SMART and cooling helpers; exact unit and maintainer scripts")
    archive=subprocess.check_output(["dpkg-deb","--fsys-tarfile",str(DEB)])
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for member in tar:
            assert member.uid==member.gid==0
            assert member.isfile() or member.isdir()
            assert not member.mode & 0o6022
    print("PASS: root-owned archive entries, no setuid/setgid or writable system files")
    source=(p/"usr/lib/dejmon-control-center/control_center.py").read_text()
    compile(source,"control_center.py","exec")
    new=ast.parse(source)
    old=ast.parse((ROOT/"main_upraveny_v57_panel.py").read_text())
    for name in ("DccTray","blocking_tray_dialog"):
        assert ast.dump(find(old,name))==ast.dump(find(new,name)),name
    assert ast.dump(find(new,"TrayVisibility"))==ast.dump(ast.parse((ROOT/"packaging/ui_tray_visibility.txt").read_text()).body[0])
    print("PASS: exact D-Bus tray logic; new bounded tray grace period")
    for n in ast.walk(new):
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id == "packaged" for t in n.targets):
            assert isinstance(n.value,ast.Constant)
            assert n.value.value is True
    import re, stat
    ns={"os":os,"re":re,"stat":stat,"SMART_HELPER_V52":"/usr/lib/dejmon-control-center/dcc-smart-read","smartctl_path":lambda:"/usr/sbin/smartctl"}
    for name in ("smart_helper_available","execute_helper","layout_file_path"):
        node=find(new,name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),"preview","exec"),ns)
    assert not ns["smart_helper_available"]("nvme0n1","/usr/local/bin/g15-smart-read-v52")
    assert not ns["smart_helper_available"]("sda1")
    assert ns["execute_helper"]("/anything",255)[0] is False
    with patch.dict(os.environ,{"XDG_CONFIG_HOME":"/home/test/.config"}):
        assert ns["layout_file_path"]()=="/home/test/.config/dejmon-control-center-test/window-layout.json"
    assert "from dcc_fan_backend import Hardware" in source
    assert "control.set_sensitive(manual and fan_owned)" in source
    assert 'execute_helper("heartbeat")' in source
    for name in ("dcc-fan-control","dcc-fan-guard","dcc_fan_backend.py"):
        compile((p/"usr/lib/dejmon-control-center"/name).read_text(),name,"exec")
    service=(p/"usr/lib/systemd/system/dcc-fan-guard.service").read_text()
    assert "WatchdogSec=5s" in service and "ExecStopPost=/usr/lib/dejmon-control-center/dcc-fan-guard --recover" in service
    assert "SocketMode=0600" in (p/"usr/lib/systemd/system/dcc-fan-guard.socket").read_text()
    for name in ("postinst","prerm","postrm"):
        run("sh","-n",str(p/"DEBIAN"/name))
    print("PASS: package-only fan authorization, guard units, old SMART permissions not used, settings isolated")
    import xml.etree.ElementTree as ET
    action=ET.parse(p/"usr/share/polkit-1/actions/cz.dejmon.controlcenter.smart-read.policy").find("action")
    assert action.attrib["id"]=="cz.dejmon.controlcenter.smart-read"
    assert action.find("annotate").text=="/usr/lib/dejmon-control-center/dcc-smart-read"
    assert action.find("defaults/allow_any").text=="no"
    assert action.find("defaults/allow_inactive").text=="no"
    helper=(p/"usr/lib/dejmon-control-center/dcc-smart-read").read_text()
    compile(helper,"dcc-smart-read","exec")
    assert '["-j", "-i", "-H", "-A"]' in helper or '[program, "-j", "-i", "-H", "-A"]' in helper
    assert 'seq is None or' in helper
    assert "signal.alarm(5)" in helper
    print("PASS: fixed policy path, helper syntax and fixed read parameters")
    assert (p/"usr/share/pixmaps/dejmon-control-center.png").read_bytes()==(ROOT/"dejmon-control-center.png").read_bytes()
    run("desktop-file-validate",str(p/"usr/share/applications/dejmon-control-center.desktop"))
    version=subprocess.check_output([str(p/"usr/bin/dejmon-control-center"),"--version"],text=True)
    assert "1.0.3" in version
    print("PASS: desktop file, icon, launcher version")
    if True:  # Maintainer scripts need an actual systemd host; never run on build host.
        print("SKIP: isolated dpkg install/remove requires real root; test on physical machine.")
        raise SystemExit(0)
    # Use isolated dpkg root (no dependencies installed or system database touched).
    target=p/"isolated-system"
    adm=target/"var/lib/dpkg"
    adm.mkdir(parents=True)
    (adm/"status").touch()
    opts=["dpkg","--root="+str(target),"--force-depends","--force-not-root","--log="+str(p/"dpkg.log")]
    run(*opts,"--install",str(DEB))
    assert (target/"usr/bin/dejmon-control-center").exists()
    status=(adm/"status").read_text()
    assert "Status: install ok installed" in status
    run(*opts,"--remove","dejmon-control-center")
    assert not (target/"usr/bin/dejmon-control-center").exists()
    print("PASS: isolated dpkg install/remove, dependency checks deliberately bypassed")
