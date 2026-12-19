# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Preference, translation and dependency checks without a GTK display."""
import ast
import json
import glob
import os
import platform
import re
import shutil
import stat
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from test_disks import ns as disk_ns

SRC = Path(__file__).resolve().parents[1] / "main_upraveny_v57_panel.py"
wanted_functions = {"translate_ui", "format_smart_row", "panel_preferences_path", "validate_panel_preferences",
                    "load_panel_preferences", "save_panel_preferences", "panel_tool_rows",
                    "scan_dependencies", "layout_file_path", "read_text", "sys_entries",
                    "smartctl_path", "smart_helper_available"}
wanted_constants = {"UI_TRANSLATIONS", "UI_PATTERNS", "PANEL_TOOL_ORDER", "SMART_HELPER"}
tree = ast.parse(SRC.read_text())
nodes = [node for node in tree.body if
         isinstance(node, ast.FunctionDef) and node.name in wanted_functions
         or isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in wanted_constants
                                                 for t in node.targets)]
ns = dict(disk_ns)
ns.update({"__file__":str(SRC), "platform":platform})
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SRC), "exec"), ns)

class TestPreferences(unittest.TestCase):
    def test_default_and_validation(self):
        default = ns["validate_panel_preferences"]({})
        self.assertEqual(default["language"], "cs")
        self.assertEqual(len(default["visible_tools"]), 15)
        self.assertEqual(ns["validate_panel_preferences"]({"language":"en","visible_tools":["geany","geany","other","thonny"]}), 
                         {"language":"en","visible_tools":["thonny","geany"]})
        self.assertEqual(ns["validate_panel_preferences"]({"language":"bad","visible_tools":[None]}),default)
        self.assertEqual(ns["validate_panel_preferences"]({"visible_tools":[]})["visible_tools"],[])
    def test_configs_roundtrip_and_no_rewrite(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"config"/"prefs.json"
            value = {"language":"en","visible_tools":["geany","calculator"]}
            self.assertTrue(ns["save_panel_preferences"](str(path),value))
            self.assertEqual(ns["load_panel_preferences"](str(path)),value)
            first = path.stat()
            self.assertTrue(ns["save_panel_preferences"](str(path),value))
            self.assertEqual(path.stat().st_mtime_ns,first.st_mtime_ns)
            self.assertEqual(path.stat().st_ino,first.st_ino)
            path.write_text("invalid json")
            self.assertEqual(ns["load_panel_preferences"](str(path))["language"],"cs")
            self.assertEqual(len(ns["load_panel_preferences"](str(path))["visible_tools"]),15)
    def test_failed_write(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"blocked"
            path.write_text("x")
            self.assertFalse(ns["save_panel_preferences"](str(path/"prefs.json"),{"language":"en","visible_tools":[]}))
    def test_rows(self):
        tools = ns["PANEL_TOOL_ORDER"]
        self.assertEqual(ns["panel_tool_rows"](tools),[
            ["system","thonny","geany","okteta"],["terminal","downloads","calculator","bluefish"],
            ["inkscape","gimp","svg","gpick"],["kruler","meld","sqlite","gitg"]])
        self.assertEqual(ns["panel_tool_rows"]([]),[["system"]])
        self.assertEqual(ns["panel_tool_rows"](["gitg","thonny"]),[["system","thonny","gitg"]])

class TestTranslation(unittest.TestCase):
    def test_examples(self):
        tr=ns["translate_ui"]
        pairs=[
            ("⚙ Nastavení","⚙ Settings"),
            ("Jádro procesoru 12","CPU core 12"),
            ("Nalezeno senzorů: 47 · aktualizace každé 2 s","Sensors found: 47 · refresh every 2 s"),
            ("Připraveno · nativní aplikace","Ready · native application"),
            ("AC · Síťový adaptér · připojeno","AC · AC adapter · connected"),
            ("Snímač Dell 3 – umístění neověřeno","Dell sensor 3 – location unverified"),
            ("Stav SMART: SMART bez hlášeného selhání","SMART status: SMART reports no failure"),
            ("ATA 5 – Přemapované sektory (raw)","ATA 5 – Reallocated sectors (raw)"),
            ("Ochrana chlazení: Procesor – celý čip: 95.0 °C (ochranná mez 95 °C). BIOS převzal řízení.",
             "Cooling protection: Processor – package: 95.0 °C (protection limit 95 °C). BIOS has taken control."),
            ("Skryto – sériové číslo se hromadně nekopíruje","Hidden – serial number excluded from bulk copy"),
            ("Zdraví baterie","Battery health"),
            ("KINGSTON SFYRSK1000G","KINGSTON SFYRSK1000G"),
            ("/sys/class/hwmon/hwmon5/temp1_input","/sys/class/hwmon/hwmon5/temp1_input"),
        ]
        for cs,en in pairs:
            with self.subTest(cs=cs):
                self.assertEqual(tr(cs,"cs"),cs)
                self.assertEqual(tr(cs,"en"),en)
        self.assertIsNone(tr(None,"en"))
    def test_templates_match(self):
        for source,target in ns["UI_TRANSLATIONS"].items():
            self.assertEqual(source.count("{}"),target.count("{}"))

class TestDependencies(unittest.TestCase):
    def test_no_privileged_commands(self):
        with patch("shutil.which",return_value="/bin/mock"), patch("os.access",return_value=True), \
             patch.dict(ns,{"smartctl_path":lambda:"/usr/sbin/smartctl",
                            "smart_helper_available":lambda name:True,
                            "sys_entries":lambda root,category:[]}), \
             patch("subprocess.run",side_effect=AssertionError("Must not run subprocess")):
            groups=ns["scan_dependencies"]()
        result=dict(item for _,items in groups for item in items)
        self.assertEqual(result["Pomocník SMART"],"Přítomno · oprávnění neověřena")
        self.assertEqual(result["Přehled disků · lsblk"],"Dostupné")
        self.assertEqual(result["Dostupné snímače hwmon"],"Nenalezeno")

if __name__=="__main__":
    unittest.main()
