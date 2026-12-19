# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Simulace identity disků a sdílení údajů SMART, bez přístupu k hardwaru."""
import ast
import glob
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
from test_v50 import ns as ui
from test_v52 import NVME
from test_disks import ns as smart

SRC = Path(__file__).resolve().parents[1] / "main_upraveny_v57_panel.py"
wanted = {"detect_disk_records", "detect_disks", "snapshot_disk_keys",
          "disk_snapshot_matches", "disk_record_current", "prune_smart_cache",
          "disk_identity", "format_disk_record", "disk_cache_key",
          "disk_transport", "classify_disk", "sys_entries", "read_text", "read_number"}
nodes = [node for node in ast.parse(SRC.read_text()).body
         if isinstance(node, ast.FunctionDef) and node.name in wanted]
ns = {"os": os, "glob": glob, "json": json, "re": re, "translate_ui": ui["translate_ui"]}
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SRC), "exec"), ns)


class V53Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.device = self.root / "class/block/sda"
        self.device.mkdir(parents=True)
        (self.device / "diskseq").write_text("10")
        self.record = dict(name="sda", kind="USB úložiště – typ neověřen",
                           transport="usb", model="JMicron bridge",
                           size=1024209543168, cache_key=("sda", "10"))
        self.rows = smart["parse_smart_json"](json.dumps(NVME))

    def test_same_identity_in_both_views(self):
        self.assertEqual(ns["disk_identity"](self.record, self.rows),
                         ("NVMe · USB", "KINGSTON TEST MODEL"))
        self.assertEqual(ns["format_disk_record"](self.record, self.rows).splitlines()[:2],
                         ["/dev/sda · NVMe · USB", "KINGSTON TEST MODEL"])
        self.assertIn("USB storage – media type unverified",
                      ns["format_disk_record"](self.record, language="en"))

    def test_replug_different_sequence_removes_cache(self):
        cache = {("sda", "10"): (self.rows, "18:45")}
        self.assertTrue(ns["disk_record_current"](self.record, str(self.root)))
        self.assertEqual(ns["prune_smart_cache"](cache, str(self.root)), set())
        (self.device / "diskseq").write_text("11")
        self.assertEqual(ns["prune_smart_cache"](cache, str(self.root)), {("sda", "10")})
        self.assertFalse(ns["disk_record_current"](self.record, str(self.root)))
        self.assertEqual(cache, {})

    def test_disconnect_removes_cache(self):
        cache = {("sda", "10"): (self.rows, "18:45")}
        (self.device / "diskseq").unlink()
        self.device.rmdir()
        self.assertFalse(ns["disk_record_current"](self.record, str(self.root)))
        self.assertEqual(ns["prune_smart_cache"](cache, str(self.root)), {("sda", "10")})

    def test_replaced_during_inventory(self):
        raw = json.dumps({"blockdevices": [{"name": "sda", "type": "disk",
                                           "size": self.record["size"], "model": "Bridge",
                                           "tran": "usb", "rota": 1}]})
        def command(*args, **kwargs):
            (self.device / "diskseq").write_text("11")
            return raw
        with patch.dict(ns, {"command_text": command}):
            self.assertEqual(ns["detect_disk_records"](str(self.root)), [])

    def test_unverified_type_preserved(self):
        self.assertEqual(ns["disk_identity"](self.record, [("Model disku podle SMART", "Other")]),
                         (self.record["kind"], self.record["model"]))

    def test_ata_model_and_czech_sensor(self):
        data = {"smart_status": {"passed": True}, "rotation_rate": 5400, "model_name": "ATA TEST"}
        rows = smart["parse_smart_json"](json.dumps(data))
        self.assertEqual(ns["disk_identity"](self.record, rows), ("HDD · USB", "ATA TEST"))
        self.assertEqual(dict(self.rows)["Teplotní snímač 2 (SMART)"], "85 °C")
        self.assertEqual(ui["format_smart_row"]("Teplotní snímač 2 (SMART)", "85 °C", "en"),
                         "Temperature Sensor 2 (SMART): 85 °C")

if __name__ == "__main__":
    unittest.main()
