#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Ověření čistých funkcí bez GTK, sudo a reálného hardwaru."""
import ast
import os
import pathlib
import runpy
import shutil
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
src = ROOT / "main_upraveny_v57_panel.py"
tree = ast.parse(src.read_text())
names = {"parse_apt_candidates", "scan_app_tools", "terminal_install_command", "child_environment"}
functions = [node for node in tree.body if
             (isinstance(node, ast.FunctionDef) and node.name in names) or
             (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in {"APP_TOOLS","TOOLS_BY_KEY"} for t in node.targets))]
ns = {"shutil":shutil,"os":os,"_original_renderer":None}
exec(compile(ast.Module(body=functions, type_ignores=[]), str(src), "exec"), ns)
helper = runpy.run_path(str(ROOT / "fan-helper/fan_helper.py"))

class TestTools(unittest.TestCase):
    def test_candidate_parser(self):
        text = "geany:\n  Installed: (none)\n  Candidate: 2.0-1\nfoo:amd64:\n  Candidate: (none)\nbar:\n  Candidate: 1.0\n"
        self.assertEqual(ns["parse_apt_candidates"](text), {"geany":"2.0-1","bar":"1.0"})

    def test_native_flatpak_and_missing(self):
        paths={"geany":"/usr/bin/geany","flatpak":"/usr/bin/flatpak",
               "apt-cache":"/usr/bin/apt-cache","xdg-open":"/usr/bin/xdg-open"}
        def command_text(args,timeout):
            if args[0].endswith("flatpak"):
                return "org.inkscape.Inkscape\norg.gnome.meld\n"
            return "thonny:\n  Candidate: 4.1.0\n"
        ns["command_text"]=command_text
        with patch("shutil.which", side_effect=lambda name: paths.get(name)), patch("os.access",return_value=True):
            result=ns["scan_app_tools"]()
        self.assertEqual(len(result),14)
        self.assertEqual(result["geany"]["commands"],[("/usr/bin/geany",)])
        self.assertEqual(result["inkscape"]["commands"],[("/usr/bin/flatpak","run","org.inkscape.Inkscape")])
        self.assertEqual(result["meld"]["commands"],[("/usr/bin/flatpak","run","org.gnome.meld")])
        self.assertEqual(result["thonny"]["commands"],[])
        self.assertEqual(result["thonny"]["candidate"],"4.1.0")
        self.assertEqual(result["downloads"]["commands"],[("/usr/bin/xdg-open",)])
    def test_failed_flatpak_and_apt(self):
        ns["command_text"]=lambda args,timeout:None
        with patch("shutil.which",side_effect=lambda name:"/bin/"+name if name in {"flatpak","apt-cache"} else None),patch("os.access",return_value=True):
            state=ns["scan_app_tools"]()
        self.assertTrue(state["gimp"]["uncertain"])
        self.assertIsNone(state["gimp"]["candidate"])
    def test_install_allowed_list(self):
        with patch("shutil.which",side_effect=lambda name:"/usr/bin/gnome-terminal" if name=="gnome-terminal" else None), patch("os.access",return_value=True):
            self.assertEqual(ns["terminal_install_command"](["geany"]),["/usr/bin/gnome-terminal","--","/usr/bin/sudo","/usr/bin/apt-get","install","geany"])
            for values in ([],["--allow-unauthenticated"],["geany; rm -rf /"],["/tmp/a.deb"]):
                self.assertIsNone(ns["terminal_install_command"](values))
        with patch("shutil.which",return_value=None),patch("os.access",return_value=True):
            self.assertIsNone(ns["terminal_install_command"](["geany"]))
    def test_renderer_only_this_app(self):
        with patch.dict(os.environ,{"GSK_RENDERER":"cairo"}):
            self.assertNotIn("GSK_RENDERER",ns["child_environment"]())

class TestHelper(unittest.TestCase):
    def make_tree(self, d, model="Dell G15 5530"):
        root=pathlib.Path(d)
        files={"class/dmi/id/sys_vendor":"Dell Inc.","class/dmi/id/product_name":model,
               "class/platform-profile/platform-profile-42/name":"alienware-wmi",
               "class/platform-profile/platform-profile-42/profile":"balanced",
               "class/hwmon/hwmon99/name":"alienware_wmi","class/hwmon/hwmon99/fan1_boost":"38",
               "class/hwmon/hwmon99/fan2_boost":"38"}
        for path,text in files.items():
            f=root/path; f.parent.mkdir(parents=True,exist_ok=True); f.write_text(text)
        return root
    def test_parse(self):
        self.assertEqual(helper["parse_request"]("g15-fan-set",["13"]),("set",13))
        self.assertEqual(helper["parse_request"]("g15-fan-set",["255"]),("set",255))
        self.assertEqual(helper["parse_request"]("g15-fan-mode",["bios"]),("mode","bios"))
        for args in (["0"],["12"],["256"],["13","14"],["--help"],["13.0"],["013"],["13;id"]):
            with self.assertRaises(ValueError): helper["parse_request"]("g15-fan-set",args)
    def test_valid_hardware_and_modes(self):
        with tempfile.TemporaryDirectory() as d:
            root=self.make_tree(d)
            profile,paths=helper["find_hardware"](d)
            self.assertEqual(paths[0].parent.name,"hwmon99")
            with self.assertRaises(RuntimeError):helper["apply_request"]("set",64,d)
            helper["apply_request"]("mode","manual",d)
            helper["apply_request"]("set",64,d)
            self.assertEqual([p.read_text() for p in paths],["64","64"])
            helper["apply_request"]("mode","bios",d)
            self.assertEqual(profile.read_text(),"balanced")
            self.assertEqual([p.read_text() for p in paths],["0","0"])
    def test_unsupported_model(self):
        with tempfile.TemporaryDirectory() as d:
            root=self.make_tree(d,"Latitude E6410")
            with self.assertRaises(RuntimeError):helper["apply_request"]("mode","manual",d)
            self.assertEqual((root/"class/platform-profile/platform-profile-42/profile").read_text(),"balanced")
    def test_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            self.make_tree(d)
            profile,paths=helper["find_hardware"](d)
            helper["apply_request"]("mode","manual",d)
            globals_=helper["apply_request"].__globals__
            original=globals_["write"]
            def fail_second(p,v):
                if p==paths[1] and v==64:raise OSError("test I/O")
                original(p,v)
            with patch.dict(globals_,{"write":fail_second}):
                with self.assertRaises(RuntimeError):helper["apply_request"]("set",64,d)
            self.assertEqual([p.read_text() for p in paths],["38","38"])

if __name__=="__main__":
    unittest.main(verbosity=2)
