# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Simulace Linuxových disků, SMART a uložení intervalu bez GTK a root."""
import ast
import json
import glob
import math
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

SRC = Path(__file__).resolve().parents[1] / "main_upraveny_v57_panel.py"
wanted = {"parse_disk_tree", "classify_disk", "disk_transport", "disk_temperatures", "scan_disk_inventory", "smartctl_path",
          "smart_read_command", "parse_smart_json", "read_disk_smart", "read_text",
          "smart_helper_available", "disk_cache_key", "disk_temperature_limits",
          "read_number", "sys_entries", "display_settings_path", "load_display_interval",
          "save_display_interval", "layout_file_path"}
nodes = [node for node in ast.parse(SRC.read_text()).body if
         (isinstance(node, ast.FunctionDef) and node.name in wanted) or
         (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in {"DISPLAY_INTERVALS", "SMART_HELPER", "SMART_HELPER_V51", "SMART_HELPER_V52"} for t in node.targets))]
ns = {key: globals()[key] for key in ("json","glob","math","os","re","shutil","stat","subprocess","tempfile")}
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SRC), "exec"), ns)

class TestDiskInventory(unittest.TestCase):
    def test_two_disks_with_encrypted_root_and_bind_mount(self):
        raw = {"blockdevices":[
            {"name":"nvme0n1","type":"disk","size":1000204886016,"model":"KINGSTON A","tran":"nvme","children":[
                {"name":"nvme0n1p1","type":"part","fstype":"vfat","mountpoints":["/boot/efi"]},
                {"name":"nvme0n1p2","type":"part","children":[
                    {"name":"cryptroot","kname":"dm-0","type":"crypt","fstype":"ext4","mountpoints":["/","/mnt/bind"],"maj:min":"253:0"}]}]},
            {"name":"nvme1n1","type":"disk","size":1000204886016,"model":"KINGSTON B","tran":"nvme","children":[
                {"name":"nvme1n1p1","type":"part","fstype":"ext4","mountpoints":[None]}]},
            {"name":"loop1","type":"loop"},{"name":"mmcblk0boot0","type":"disk"}]}
        seen=[]
        def usage(path):
            seen.append(path)
            return SimpleNamespace(total=100,used=40,free=55)
        d=ns["parse_disk_tree"](json.dumps(raw), usage)
        self.assertEqual(len(d),2)
        self.assertTrue(d[0]["root"])
        self.assertFalse(d[1]["root"])
        self.assertEqual(d[0]["kind"],"NVMe")
        self.assertEqual(d[0]["size"],1000204886016)
        root=next(fs for fs in d[0]["filesystems"] if "/" in fs["mounts"])
        self.assertEqual(root["usage"],(100,40,55))
        self.assertEqual(seen.count("/"),1)
        self.assertNotIn("/mnt/bind",seen)
        self.assertEqual(d[1]["filesystems"],[])
    def test_multi_parent_and_failure(self):
        raw={"blockdevices":[{"name":"sda","type":"disk","rota":1,"children":[
            {"name":"md0","type":"raid1","mountpoints":["/"],"maj:min":"9:0"}]},
            {"name":"sdb","type":"disk","rota":1,"children":[
            {"name":"md0","type":"raid1","mountpoints":["/"],"maj:min":"9:0"}]}]}
        def failed(_): raise PermissionError()
        d=ns["parse_disk_tree"](json.dumps(raw),failed)
        self.assertTrue(all(x["root"] for x in d))
        self.assertTrue(all(x["filesystems"][0]["usage"] is None for x in d))
        self.assertEqual(d[0]["kind"],"HDD")
    def test_unknown_root_and_bad_json(self):
        d=ns["parse_disk_tree"]('{"blockdevices":[{"name":"sda","type":"disk"}]}')
        self.assertIsNone(d[0]["root"])
        self.assertIsNone(d[0]["size"])
        for value in (None,"bad","{}","[]","{\"blockdevices\":{}}"):
            self.assertIsNone(ns["parse_disk_tree"](value))
    def test_temperature_does_not_mix_nvme_controllers(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            h=root/"class/hwmon"; h.mkdir(parents=True)
            for i,temp in [(0,27900),(1,73800)]:
                target=root/f"devices/nvme{i}/hwmon/hwmon{i}"
                target.mkdir(parents=True)
                (target/"name").write_text("nvme")
                (target/"temp1_input").write_text(str(temp))
                (target/"temp1_label").write_text("Composite")
                (h/f"hwmon{i}").symlink_to(target)
            self.assertEqual(ns["disk_temperatures"]("nvme0n1",d),["Composite: 27.9 °C"])
            self.assertEqual(ns["disk_temperatures"]("nvme1n1",d),["Composite: 73.8 °C"])
            self.assertEqual(ns["disk_temperatures"]("sda",d),[])

class TestSmart(unittest.TestCase):
    def test_nvme_wear_health_hours_privacy(self):
        doc={"serial_number":"PRIVATE123","smart_status":{"passed":True},
             "smartctl":{"exit_status":0},
             "nvme_smart_health_information_log":{"percentage_used":12,"available_spare":100,
                    "media_errors":0,"critical_warning":0,"power_on_hours":4321,"power_cycles":76,"temperature":35}}
        rows=dict(ns["parse_smart_json"](json.dumps(doc)))
        self.assertEqual(rows["Odhad zbývající životnosti NVMe"],"88 %")
        self.assertEqual(rows["Provozní hodiny"],"4 321 h")
        self.assertEqual(rows["Teplota SMART"],"35 °C")
        self.assertNotIn("PRIVATE123",str(rows))
        doc["nvme_smart_health_information_log"]["percentage_used"]=113
        rows=dict(ns["parse_smart_json"](json.dumps(doc)))
        self.assertEqual(rows["Odhad využité životnosti NVMe"],"113 %")
        self.assertEqual(rows["Odhad zbývající životnosti NVMe"],"0 %")
    def test_ata_warning_no_unverified_percent(self):
        doc={"smart_status":{"passed":False},"power_on_time":{"hours":101},
             "ata_smart_attributes":{"table":[{"id":5,"name":"Reallocated_Sector_Ct","raw":{"value":3}},{"id":231,"value":95}]},
             "smartctl":{"exit_status":8}}
        rows=dict(ns["parse_smart_json"](json.dumps(doc),8))
        self.assertEqual(rows["Stav SMART"],"SMART hlásí selhání")
        self.assertIn("Nedostupné",rows["Zbývající životnost"])
        self.assertNotIn("95 %",str(rows))
        self.assertEqual(rows["ATA 5 – Přemapované sektory (raw)"],"3")
        self.assertIn("8",rows["Upozornění smartctl"])
    def test_missing_data(self):
        for raw in ("", "{}", "[]", "not json", '{"serial_number":"PRIVATE"}'):
            self.assertIsNone(ns["parse_smart_json"](raw))
        rows=dict(ns["parse_smart_json"]('{"smart_status":{"passed":true}}'))
        self.assertEqual(rows["Provozní hodiny"],"Nedostupné")
    def test_fixed_command_and_untrusted_arguments(self):
        for name in ("--help","../../dev/sda","sda;id","/dev/sda","loop0","mmcblk0boot0"):
            self.assertIsNone(ns["smart_read_command"](name))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"class/block/nvme0n1/device";path.mkdir(parents=True)
            # Ověření blokového typu je mockované, žádný reálný přístup k /dev.
            with patch.dict(ns,{"smartctl_path":lambda:"/usr/sbin/smartctl"}), \
                 patch("os.stat",return_value=SimpleNamespace(st_mode=stat.S_IFBLK)), \
                 patch("os.path.exists",side_effect=lambda p:not p.endswith("partition")), \
                 patch("os.access",side_effect=lambda p,m:p=="/usr/bin/pkexec"):
                self.assertEqual(ns["smart_read_command"]("nvme0n1",d),
                                 ["/usr/bin/pkexec","/usr/sbin/smartctl","-j","-H","-A","/dev/nvme0n1"])
            with patch("os.path.exists",return_value=False):
                self.assertIsNone(ns["smart_read_command"]("nvme0n1",d))
    def test_auth_failure_does_not_invent_health(self):
        with patch.dict(ns,{"smart_read_command":lambda n:["/usr/bin/pkexec","/usr/sbin/smartctl","-j","-H","-A","/dev/sda"]}), patch("subprocess.run",return_value=SimpleNamespace(stdout="",returncode=126)):
            rows,error=ns["read_disk_smart"]("sda")
            self.assertIsNone(rows)
            self.assertIn("ověření",error)

class TestDisplaySettings(unittest.TestCase):
    def test_roundtrip_no_redundant_write_and_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            file=Path(d)/"config/display.json"
            self.assertEqual(ns["load_display_interval"](file),0)
            for value in (2,5,10,0):
                self.assertTrue(ns["save_display_interval"](file,value))
                self.assertEqual(ns["load_display_interval"](file),value)
            original=file.stat().st_mtime_ns
            self.assertTrue(ns["save_display_interval"](file,0))
            self.assertEqual(file.stat().st_mtime_ns,original)
            for value in (1,3,True,"5",100):
                self.assertFalse(ns["save_display_interval"](file,value))
            file.write_text('{"interval":99}')
            self.assertEqual(ns["load_display_interval"](file),0)
            file.write_text('[]')
            self.assertEqual(ns["load_display_interval"](file),0)

if __name__=="__main__":
    unittest.main()
