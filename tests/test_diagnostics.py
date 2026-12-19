# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
import ast
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("dcc_diagnostics",ROOT/"packaging/dcc_diagnostics.py")
d=importlib.util.module_from_spec(spec); spec.loader.exec_module(d)

class Diagnostics(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.put("sys/class/dmi/id/sys_vendor","Dell Inc.")
        self.put("sys/class/dmi/id/product_name","G15 5530")
        self.put("sys/class/dmi/id/product_serial","SECRET-SERVICE-TAG")
        self.put("sys/class/dmi/id/product_uuid","SECRET-UUID")
        self.put("proc/cpuinfo","processor : 0\nmodel name : Intel(R) Core(TM) CPU @ 2.67GHz\nSerial : SECRET-CPU\nprocessor : 1\n")
        self.put("proc/meminfo","MemTotal: 8192000 kB\n")
        self.put("sys/class/hwmon/hwmon5/name","alienware_wmi")
        self.put("sys/class/hwmon/hwmon5/temp1_input","55000")
        self.put("sys/class/hwmon/hwmon5/fan1_input","3200")
        self.put("sys/class/hwmon/hwmon5/fan1_boost","255")
        self.put("sys/class/hwmon/hwmon5/temp1_label","SECRET-LABEL")
        self.put("sys/class/hwmon/hwmon5/temp2_input","invalid")
        self.put("sys/bus/pci/devices/0000:01:00.0/class","0x030000")
        self.put("sys/bus/pci/devices/0000:01:00.0/vendor","0x10de")
        self.put("sys/bus/pci/devices/0000:01:00.0/device","0x1234")
        (self.root/"sys/bus/pci/devices/0000:01:00.0/driver").symlink_to("/sys/bus/pci/drivers/nouveau")
        self.put("sys/class/platform-profile/platform-profile-0/name","alienware-wmi")
        self.put("sys/class/platform-profile/platform-profile-0/profile","balanced")
        self.put("sys/class/platform-profile/platform-profile-0/choices","balanced custom SECRET")
        self.put("sys/class/power_supply/BAT0/capacity","75")
        self.put("sys/class/power_supply/BAT0/serial_number","SECRET-BAT")
        self.put("sys/block/sda/queue/rotational","0")
        self.put("sys/block/sda/device/serial","SECRET-DISK")
        self.put("sys/class/net/enp1s0/address","de:ad:be:ef:12:34")
    def put(self, path, value):
        p=self.root/path
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(value)
    def snap(self, **kw):
        return d.snapshot(self.root/"sys",self.root/"proc",
                          os_info={"ID":"zorin","VERSION_ID":"18.2","PRETTY_NAME":"Zorin OS 18.2","HOME_URL":"SECRET-URL"},
                          status_reader=lambda _: "active", identity_dir=self.root/"identity", **kw)
    def test_public_measurements(self):
        r=self.snap()
        self.assertEqual(r["hardware"]["product_name"],"G15 5530")
        self.assertEqual(r["cpu_memory"]["ram_mib"],8000)
        self.assertEqual(r["cpu_memory"]["logical_threads"],2)
        self.assertIn("Intel",r["cpu_memory"]["model"])
        self.assertEqual(r["hwmon"][0]["temperatures_c"],{"1":55.0})
        self.assertEqual(r["hwmon"][0]["fans_rpm"],{"1":3200})
        self.assertEqual(r["hwmon"][0]["boost_readback"],{"1":255})
        self.assertEqual(r["graphics"],[{"vendor":"0x10de","device":"0x1234","driver":"nouveau","model":None}])
        self.assertEqual(r["platform_profiles"][0]["choices"],["balanced","custom"])
        self.assertEqual(r["batteries"][0]["capacity_pct"],75)
        self.assertEqual(r["disks"]["nonrotational"],1)
    def test_battery_health_is_not_current_charge(self):
        for key,value in {"energy_full":"35660000","energy_full_design":"54880000",
                          "energy_now":"25000000","manufacturer":"SMP","model_name":"DELL P8P1P3A",
                          "voltage_now":"12323000","power_now":"12340000","temp":"240","status":"Discharging"}.items():
            self.put("sys/class/power_supply/BAT0/"+key,value)
        b=self.snap()["batteries"][0]
        self.assertEqual((b["capacity_pct"],b["health_pct_estimate"],b["health_basis"]),(75,65.0,"energy"))
        self.assertEqual((b["energy_full_wh"],b["voltage_v"],b["temperature_c"]),(35.66,12.323,24.0))
        self.assertEqual(b["model"],"DELL P8P1P3A")

    def test_charge_based_battery_and_missing_design(self):
        self.put("sys/class/power_supply/BAT0/charge_full","3000000")
        self.assertIsNone(self.snap()["batteries"][0]["health_pct_estimate"])
        self.put("sys/class/power_supply/BAT0/charge_full_design","4000000")
        b=self.snap()["batteries"][0]
        self.assertEqual((b["health_pct_estimate"],b["health_basis"]),(75.0,"charge"))

    def test_graphics_name_no_pci_address(self):
        r=self.snap(pci_name_reader=lambda:{"0000:01:00.0":"NVIDIA GeForce RTX 4050"})
        self.assertEqual(r["graphics"][0]["model"],"NVIDIA GeForce RTX 4050")
        self.assertNotIn("0000:01:00.0",d.preview(r))

    def test_lspci_parser(self):
        with patch.object(d.subprocess,"run",return_value=Mock(returncode=0,stdout="0000:01:00.0 VGA compatible controller [0300]: NVIDIA Corporation AD107 [GeForce RTX 4050] [10de:28a1] (rev a1)\n")):
            names=d.pci_names()
        self.assertIn("GeForce RTX 4050",names["0000:01:00.0"])
        self.assertNotIn("10de:28a1",names["0000:01:00.0"])

    def test_disk_matching_cached_smart_and_replacement(self):
        self.put("sys/block/sda/diskseq","7")
        self.put("sys/block/sda/size","1953525168")
        rows=[("Stav SMART","SMART bez hlášeného selhání"),("Provozní hodiny","1 234 h"),
              ("Teplota SMART","38 °C"),("Typ média podle SMART","SSD"),
              ("Model disku podle SMART","Example SSD"),("Seriove cislo","SECRET"),
              ("ATA 5 – Přemapované sektory (raw)","2")]
        cache={("sda","7"):(rows,"12:00:00","2026-12-19T12:00:00Z")}
        disk=self.snap(smart_cache=cache)["disks"]["records"][0]
        self.assertEqual(disk["size_bytes"],1953525168*512)
        self.assertEqual(disk["type"],"SSD")
        smart=disk["smart"]
        self.assertEqual((smart["health"],smart["power_on_hours"],smart["temperature_c"],smart["ata_reallocated_sectors_raw"]),
                         ("no_failure_reported",1234,38.0,2))
        self.assertNotIn("SECRET",json.dumps(disk))
        self.put("sys/block/sda/diskseq","8")
        self.assertEqual(self.snap(smart_cache=cache)["disks"]["records"][0]["smart"]["state"],"not_read_in_session")
        (self.root/"sys/block/sda/diskseq").unlink()
        self.assertEqual(self.snap(smart_cache=cache)["disks"]["records"][0]["smart"]["state"],"identity_unavailable")

    def test_old_smart_cache_without_timestamp_not_exported(self):
        self.put("sys/block/sda/diskseq","7")
        r=self.snap(smart_cache={("sda","7"):([],"12:00:00")})
        self.assertEqual(r["disks"]["records"][0]["smart"]["state"],"not_read_in_session")

    def test_event_timeline_validated(self):
        ev=d.Events()
        ev.add("tray_fallback_minimized")
        timeline=ev.timeline()+[{"event":"SECRET","at":"2026-12-19T12:00:00+01:00"},
                                {"event":"tray_ready","at":"SECRET"}]
        r=self.snap(events=ev.snapshot(),event_timeline=timeline)
        self.assertEqual(r["session_event_timeline"],ev.timeline())
        self.assertNotIn("SECRET",d.preview(r))

    def test_no_private_fields_or_paths(self):
        r=d.preview(self.snap(ui={"manual_supported":True,"manual_owned":"SECRET","token":"SECRET"},
                             events=["tray_ready","SECRET"]))
        for forbidden in ("SECRET","de:ad:be:ef:12:34","0000:01:00.0",str(self.root)):
            self.assertNotIn(forbidden,r)
        self.assertIn('"manual_supported": true',r)
        self.assertIn('"manual_owned": null',r)
    def test_event_log_bounded_and_only_codes(self):
        ev=d.Events()
        ev.add("password=SECRET")
        for _ in range(60): ev.add("smart_read_ok")
        self.assertEqual(ev.snapshot(),["smart_read_ok"]*50)
    def test_missing_data(self):
        r=d.snapshot(self.root/"missing", self.root/"missing", os_info={}, status_reader=lambda _: "SECRET", identity_dir=self.root/"identity")
        self.assertIsNone(r["hardware"]["product_name"])
        self.assertEqual(r["hwmon"],[])
        self.assertEqual(set(r["guard_units"].values()),{"unknown"})
    def test_reject_identifier_text(self):
        for v in ("12:34:56:78:90:ab","1.2.3.4","serial ABC","1234567890ab","user@example.com","12345678-9abc-1234-1234-123456789abc"):
            self.assertIsNone(d.public_text(v), v)
    def test_json_matches_zip_preview(self):
        note="Čeština / English — test"
        text=d.preview(self.snap(),note)
        target=self.root/"export.zip"
        d.save_zip(target,text)
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        with zipfile.ZipFile(target) as z:
            self.assertEqual(z.namelist(),["diagnostics.json"])
            self.assertEqual(z.read("diagnostics.json"),text.encode("utf-8"))
            self.assertEqual(json.loads(z.read("diagnostics.json"))["feedback"],note)
    def test_no_overwrite(self):
        target=self.root/"already.zip"
        target.write_bytes(b"old")
        with self.assertRaises(FileExistsError): d.save_zip(target,"new")
        self.assertEqual(target.read_bytes(),b"old")
    def test_note_limit_and_filename(self):
        with self.assertRaises(ValueError): d.preview({}, "a"*(d.NOTE_LIMIT+1))
        with self.assertRaises(ValueError): d.save_zip(self.root/"out.txt","{}")
    def test_unique_records_and_persistent_installation(self):
        a,b=self.snap(),self.snap()
        ia,ib=a["identity"],b["identity"]
        self.assertRegex(ia["installation_id"],r"^[A-F0-9]{32}$")
        self.assertEqual(ia["installation_id"],ib["installation_id"])
        self.assertNotEqual(ia["report_id"],ib["report_id"])
        self.assertNotEqual(ia["installation_id"],d.installation_id(self.root/"another"))
        self.assertIsNone(ia["hostname"])
        from datetime import datetime
        self.assertIsNotNone(datetime.fromisoformat(ia["created_at"]).utcoffset())
        self.assertNotEqual(d.report_labels(a)[0],d.report_labels(b)[0])
        self.assertEqual((self.root/"identity/diagnostic-installation-id").stat().st_mode & 0o777,0o600)
        self.assertEqual(a["schema"],3)

    def test_concurrent_first_id(self):
        from concurrent.futures import ThreadPoolExecutor
        path=self.root/"concurrent"
        with ThreadPoolExecutor(max_workers=8) as pool:
            values=list(pool.map(lambda _:d.installation_id(path),range(24)))
        self.assertIsNotNone(values[0])
        self.assertEqual(len(set(values)),1)

    def test_invalid_id_not_overwritten(self):
        path=self.root/"identity"
        path.mkdir()
        target=path/"diagnostic-installation-id"
        target.write_text("invalid")
        self.assertIsNone(d.installation_id(path))
        self.assertEqual(target.read_text(),"invalid")

    def test_identity_read_failure_no_fake_id(self):
        path=self.root/"not-a-directory"
        path.write_text("x")
        self.assertIsNone(d.installation_id(path))

    def test_numeric_lenovo_model_and_labels(self):
        self.put("sys/class/dmi/id/sys_vendor","LENOVO")
        self.put("sys/class/dmi/id/product_name","20255")
        self.put("sys/class/dmi/id/board_name","Lenovo G505s")
        r=self.snap()
        self.assertEqual(r["identity"]["computer_model"],"Lenovo G505s")
        filename,subject=d.report_labels(r)
        self.assertRegex(filename,r"^DCC_Lenovo-G505s_[A-F0-9]{16}_\d{8}-\d{6}_[A-F0-9]{16}\.zip$")
        self.assertIn("Lenovo-G505s",subject)
        r["identity"]["hostname"]="karel-Lenovo-G505s"
        filename,subject=d.report_labels(r)
        self.assertIn("karel-Lenovo-G505s",filename)
        self.assertIn("karel-Lenovo-G505s",subject)

    def test_mail_draft_uses_exact_saved_file_and_subject(self):
        r=self.snap()
        filename,subject=d.report_labels(r)
        text=d.preview(r,"A note, not on the command line")
        target=self.root/filename
        d.save_zip(target,text)
        for language in ("cs","en"):
            cmd=d.email_command(r,target,language)
            self.assertEqual(cmd[0],"/usr/bin/xdg-email")
            self.assertEqual(cmd[cmd.index("--subject")+1],subject)
            self.assertEqual(cmd[cmd.index("--attach")+1],str(target.resolve()))
            self.assertEqual(cmd[-1],"dcc.dejmon@gmail.com")
            self.assertNotIn("A note, not on the command line",cmd)
        with zipfile.ZipFile(target) as z:
            self.assertEqual(z.read("diagnostics.json"),text.encode("utf-8"))

    def test_betterbird_compose_with_attachment(self):
        r=self.snap()
        target=self.root/"file,name.zip"
        d.save_zip(target,d.preview(r))
        with patch.object(d.shutil,"which",return_value="/usr/bin/betterbird"):
            cmd=d.mail_launch_command(r,target,"cs","eu.betterbird.Betterbird.desktop","betterbird")
        self.assertEqual(cmd[:2],["/usr/bin/betterbird","-compose"])
        self.assertIn("attachment='file:",cmd[2])
        self.assertIn("file%2Cname.zip",cmd[2])
        self.assertIn(d.EMAIL_ADDRESS,cmd[2])
        self.assertIn(d.report_labels(r)[1],cmd[2])
    def test_generic_default_uses_xdg_email(self):
        r=self.snap()
        target=self.root/"file.zip"
        d.save_zip(target,d.preview(r))
        self.assertEqual(d.mail_launch_command(r,target,"en","org.gnome.Evolution.desktop","evolution"),d.email_command(r,target,"en"))
    def test_unsafe_attachment_path_falls_back(self):
        target=self.root/"bad,name.zip"
        d.save_zip(target,d.preview(self.snap()))
        with self.assertRaises(ValueError):
            d.email_command(self.snap(),target,"cs")

    def test_unit_query_fixed_and_timeout(self):
        with patch.object(d.subprocess,"run",return_value=Mock(stdout="active\n")) as run:
            self.assertEqual(d.unit_status("dcc-fan-guard.service"),"active")
            self.assertEqual(run.call_args.args[0],["/usr/bin/systemctl","is-active","dcc-fan-guard.service"])
            self.assertLessEqual(run.call_args.kwargs["timeout"],2)
            self.assertEqual(d.unit_status("bad.service"),"unknown")
            run.assert_called_once()

class TrayGrace(unittest.TestCase):
    def setUp(self):
        tree=ast.parse((ROOT/"packaging/ui_tray_visibility.txt").read_text())
        self.glib=Mock()
        self.glib.timeout_add.side_effect=range(1,100)
        ns={"GLib":self.glib}
        exec(compile(tree,"tray","exec"),ns)
        self.show,self.hide,self.update=Mock(),Mock(return_value=True),Mock()
        self.events=[]
        self.minimized=Mock(return_value=True)
        self.v=ns["TrayVisibility"](self.show,self.hide,self.update,self.events.append,self.minimized)
        self.v.changed(True)
        self.v.hide()
    def test_transient_loss_stays_hidden(self):
        self.v.changed(False)
        timer=self.v.loss_timer
        self.assertTrue(self.v.hidden)
        self.show.assert_not_called()
        self.v.changed(True)
        self.glib.source_remove.assert_called_with(timer)
        self.show.assert_not_called()
        self.assertIn("tray_grace_recovered", self.events)
    def test_permanent_loss_restores_panel_minimized(self):
        self.v.changed(False)
        self.v._loss_timeout()
        self.show.assert_not_called()
        self.minimized.assert_called_once()
        self.assertIn("tray_fallback_minimized",self.events)
        self.assertFalse(self.v.hidden)
        self.assertIn("tray_grace_expired",self.events)
    def test_minimized_restore_failure_keeps_access(self):
        self.minimized.return_value=False
        self.v.changed(False)
        self.v._loss_timeout()
        self.show.assert_called_once()
        self.assertIn("tray_fallback_failed",self.events)
        self.assertFalse(self.v.hidden)
    def test_show_reason(self):
        self.v.show("icon")
        self.assertIn("tray_show_icon",self.events)
        self.v.show("activation")
        self.assertIn("tray_show_activation",self.events)
    def test_repeated_loss_no_infinite_delay(self):
        self.v.changed(False)
        before=self.v.loss_timer
        self.v.changed(False)
        self.assertEqual(self.v.loss_timer,before)
        self.glib.timeout_add.assert_called_once()
    def test_explicit_show_cancels(self):
        self.v.changed(False)
        timer=self.v.loss_timer
        self.v.show()
        self.glib.source_remove.assert_called_with(timer)
        self.show.assert_called_once()
    def test_stop_cancels(self):
        self.v.changed(False)
        timer=self.v.loss_timer
        self.v.stop()
        self.glib.source_remove.assert_called_with(timer)
        self.v._loss_timeout()
        self.show.assert_not_called()

if __name__=="__main__": unittest.main()
