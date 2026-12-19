# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
import importlib.machinery
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
loader=importlib.machinery.SourceFileLoader("rc1",str(Path(__file__).resolve().parents[1]/"packaging/dcc-smart-read"))
spec=importlib.util.spec_from_loader(loader.name,loader)
h=importlib.util.module_from_spec(spec)
loader.exec_module(h)
class Helper(unittest.TestCase):
    def test_names(self):
        for name in ("sda","sdaa","nvme0n1"):
            self.assertTrue(h.valid_name(name))
        for name in ("sda1","nvme0n1p1","../sda","--scan","/dev/sda","loop0","sda\n",""):
            self.assertFalse(h.valid_name(name))
    def test_no_diskseq(self):
        with patch.object(h,"disk_sequence",return_value=None),patch.object(h,"read_once") as read:
            doc,code=h.read_payload("/usr/sbin/smartctl","/dev/sda")
            self.assertEqual(code,2)
            read.assert_not_called()
    def test_sata_filtered(self):
        d={"smart_status":{"passed":True},"serial_number":"PRIVATE","temperature":{"current":37},"power_on_time":{"hours":28346},"ata_smart_attributes":{"table":[{"id":5,"raw":{"value":0}}]}}
        with patch.object(h,"disk_sequence",return_value="12"),patch.object(h,"device_path",return_value="/dev/sda"),patch.object(h,"usb_bridge_id",return_value=None),patch.object(h,"read_once",return_value=(d,0,False,False)):
            doc,code=h.read_payload("/usr/sbin/smartctl","/dev/sda")
            self.assertEqual(code,0)
            self.assertEqual(doc["temperature"]["current"],37)
            self.assertNotIn("PRIVATE",str(doc))
    def test_replug(self):
        with patch.object(h,"disk_sequence",side_effect=["12","13"]),patch.object(h,"device_path",return_value="/dev/sda"),patch.object(h,"usb_bridge_id",return_value=None),patch.object(h,"read_once",return_value=({"smart_status":{"passed":True}},0,False,False)):
            doc,code=h.read_payload("/usr/sbin/smartctl","/dev/sda")
            self.assertEqual(doc["g15_smart"]["error"],"device_changed")
    def test_args(self):
        with patch.object(h.subprocess,"run",return_value=SimpleNamespace(stdout="{}",stderr="",returncode=0)) as run:
            h.read_once("/usr/sbin/smartctl","/dev/sda","sntjmicron")
            self.assertEqual(run.call_args.args[0],["/usr/sbin/smartctl","-j","-i","-H","-A","-d","sntjmicron","/dev/sda"])
