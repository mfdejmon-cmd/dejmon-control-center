# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Simulace aktualizací V49 a omezeného pomocníka, bez root a fyzických disků."""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from test_disks import ns

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("helper49", str(ROOT/"smart-helper/g15-smart-read-v49"))
spec = importlib.util.spec_from_loader(loader.name, loader)
helper = importlib.util.module_from_spec(spec)
loader.exec_module(helper)

class TestV49Smart(unittest.TestCase):
    def test_nvme_real_values_from_user(self):
        for hours, read, written, unsafe, errors, expected_read, expected_write, duration in (
            (2621,1854622,4731035,166,12941,"949.57 GB","2.42 TB","109 d · 5 h"),
            (129,875660,1392198,7,0,"448.34 GB","712.81 GB","5 d · 9 h")):
            data={"smart_status":{"passed":True},"serial_number":"SECRET",
                  "nvme_smart_health_information_log":{"power_on_hours":hours,"data_units_read":read,
                   "data_units_written":written,"unsafe_shutdowns":unsafe,"num_err_log_entries":errors,
                   "media_errors":0,"temperature_sensors":[None,74],"warning_temp_time":0,"critical_comp_time":0}}
            rows=dict(ns["parse_smart_json"](json.dumps(data)))
            self.assertEqual(rows["Celková doba provozu"],duration)
            self.assertEqual(rows["Celkem přečteno"],expected_read)
            self.assertEqual(rows["Celkem zapsáno"],expected_write)
            self.assertEqual(rows["Nekorektní vypnutí"],str(unsafe))
            self.assertEqual(rows["Záznamy v protokolu chyb"],f"{errors:,}".replace(","," "))
            self.assertEqual(rows["Chyby integrity dat"],"0")
            self.assertEqual(rows["Teplotní snímač 2 (SMART)"],"74 °C")
            self.assertNotIn("SECRET",str(rows))
    def test_return_bits_and_missing(self):
        d={"smart_status":{"passed":True},"smartctl":{"exit_status":4},"nvme_smart_health_information_log":{"percentage_used":0}}
        rows=dict(ns["parse_smart_json"](json.dumps(d)))
        self.assertIn("selhal",rows["Upozornění smartctl"])
        self.assertEqual(rows["Celkem zapsáno"],"Nedostupné")
        self.assertEqual(rows["Stav SMART"],"SMART bez hlášeného selhání")
    def test_identity_change_and_limits(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)/"class/block/nvme0n1";base.mkdir(parents=True)
            self.assertIsNone(ns["disk_cache_key"]("nvme0n1",d))
            (base/"diskseq").write_text("12")
            first=ns["disk_cache_key"]("nvme0n1",d)
            (base/"diskseq").write_text("13")
            self.assertNotEqual(first,ns["disk_cache_key"]("nvme0n1",d))
            root=Path(d)/"class/hwmon";root.mkdir(parents=True)
            for i,limit in [(0,84000),(1,75000)]:
                target=Path(d)/f"devices/nvme{i}/hwmon/hwmon{i}"
                target.mkdir(parents=True)
                (target/"name").write_text("nvme")
                (target/"temp1_max").write_text(str(limit))
                (target/"temp1_crit").write_text(str(limit+5000))
                (root/f"hwmon{i}").symlink_to(target)
            self.assertEqual(ns["disk_temperature_limits"]("nvme0n1",d),(84,89))
            self.assertEqual(ns["disk_temperature_limits"]("nvme1n1",d),(75,80))
            self.assertEqual(ns["disk_temperature_limits"]("sda",d),(None,None))
    def test_gui_noninteractive_helper(self):
        with patch.dict(ns,{"smart_read_command":lambda n:["/usr/bin/sudo","-n","--",ns["SMART_HELPER"]]}), \
             patch("subprocess.run",return_value=SimpleNamespace(stdout='{"smart_status":{"passed":true}}',returncode=0)) as run:
            rows,err=ns["read_disk_smart"]("nvme0n1")
            self.assertIsNone(err)
            self.assertEqual(run.call_args.kwargs["input"],"nvme0n1\n")
            self.assertEqual(run.call_args.args[0][-1],ns["SMART_HELPER"])
            self.assertEqual(run.call_args.args[0][-2],"--")
            self.assertTrue(rows)

class TestRootHelper(unittest.TestCase):
    def test_names(self):
        for name in ("nvme0n1","nvme12n2","sda","sdaa"):
            self.assertTrue(helper.valid_name(name))
        for name in ("nvme0n1p2","sda1","--help","../../dev/sda","sda;id","/dev/sda","loop0","sda\n","sd","nvme0"):
            self.assertFalse(helper.valid_name(name))
    def test_major_minor_and_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)/"class/block/nvme0n1"
            (base/"device").mkdir(parents=True)
            (base/"dev").write_text("259:0")
            with patch.object(helper.os,"stat",return_value=SimpleNamespace(st_mode=stat.S_IFBLK,st_rdev=os.makedev(259,0))) as mock_stat, \
                 patch.object(helper.os.path,"exists",side_effect=lambda p:not p.endswith("partition")):
                self.assertEqual(helper.device_path("nvme0n1",d),"/dev/nvme0n1")
                self.assertFalse(mock_stat.call_args.kwargs["follow_symlinks"])
            with patch.object(helper.os,"stat",return_value=SimpleNamespace(st_mode=stat.S_IFBLK,st_rdev=os.makedev(259,1))), \
                 patch.object(helper.os.path,"exists",side_effect=lambda p:not p.endswith("partition")):
                self.assertIsNone(helper.device_path("nvme0n1",d))
            with patch.object(helper.os,"stat",return_value=SimpleNamespace(st_mode=stat.S_IFLNK,st_rdev=0)), \
                 patch.object(helper.os.path,"exists",side_effect=lambda p:not p.endswith("partition")):
                self.assertIsNone(helper.device_path("nvme0n1",d))
    def test_only_read_command_and_no_serial(self):
        doc={"smart_status":{"passed":True},"serial_number":"SECRET","smartctl":{"argv":["secret"]},"messages":[{"string":"SECRET"}]}
        with patch.object(helper.subprocess,"run",return_value=SimpleNamespace(stdout=json.dumps(doc),returncode=4)) as run:
            payload,code=helper.read_payload("/usr/sbin/smartctl","/dev/nvme0n1")
        self.assertEqual(run.call_args.args[0],["/usr/sbin/smartctl","-j","-H","-A","/dev/nvme0n1"])
        self.assertFalse("shell" in run.call_args.kwargs)
        self.assertEqual(code,4)
        self.assertNotIn("SECRET",str(payload))
        self.assertNotIn("secret",str(payload))
    def test_installer_contains_exact_helper_and_restricted_rule(self):
        install=(ROOT/"install_g15_smart_v49.sh").read_text()
        source=(ROOT/"smart-helper/g15-smart-read-v49").read_text()
        self.assertEqual(install.split("<<'PYTHON_HELPER'\n",1)[1].split("\nPYTHON_HELPER\n",1)[0]+"\n",source)
        self.assertIn('NOPASSWD: NOSETENV: %s ""',install)
        self.assertIn('visudo -cf "$temp_rule"',install)

if __name__=="__main__":
    unittest.main()
