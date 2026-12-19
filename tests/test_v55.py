# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Regression tests for the V55 additions; real GIO session bus tests are separate."""
import ast
import base64
import zlib
import unittest
from pathlib import Path
from unittest.mock import Mock
from test_v50 import ns

SRC=Path(__file__).resolve().parents[1]/"main_upraveny_v57_panel.py"
TREE=ast.parse(SRC.read_text())
OLD=ast.parse((SRC.parent/"tests"/"baseline"/"main_upraveny_v54_panel.py").read_text())

def find(tree, name):
    return next(n for n in tree.body if getattr(n, "name", None)==name)

def load_visibility(glib):
    env={"GLib":glib}
    exec(compile(ast.Module(body=[find(TREE,"TrayVisibility")],type_ignores=[]),str(SRC),"exec"),env)
    return env["TrayVisibility"]

class VisibilityTests(unittest.TestCase):
    def setUp(self):
        self.glib=Mock()
        self.glib.timeout_add.return_value=12
        self.show=Mock()
        self.hide=Mock(return_value=True)
        self.button=Mock()
        self.v=load_visibility(self.glib)(self.show,self.hide,self.button)

    def test_normal_start(self):
        self.v.start(False)
        self.show.assert_called_once()
        self.hide.assert_not_called()

    def test_minimized_start_waits_for_confirmed_tray(self):
        self.v.start(True)
        self.show.assert_not_called()
        self.hide.assert_not_called()
        self.v.changed(True)
        self.hide.assert_called_once()
        self.assertTrue(self.v.hidden)
        self.glib.source_remove.assert_called_once_with(12)
        self.v.changed(False)
        self.show.assert_called_once()
        self.assertFalse(self.v.hidden)

    def test_no_tray_timeout_shows(self):
        self.v.start(True)
        self.assertFalse(self.v._timeout())
        self.show.assert_called_once()
        self.v.changed(True)
        self.hide.assert_not_called()

    def test_reopen_during_startup_cancels_hide(self):
        self.v.start(True)
        self.v.show()
        self.v.changed(True)
        self.show.assert_called_once()
        self.hide.assert_not_called()

    def test_hide_unavailable_and_refused(self):
        self.v.hide()
        self.show.assert_called_once()
        self.hide.assert_not_called()
        self.v.changed(True)
        self.hide.return_value=False
        self.v.hide()
        self.assertFalse(self.v.hidden)

    def test_shutdown_cancels_startup(self):
        self.v.start(True)
        self.v.stop()
        self.v.changed(True)
        self.v.show()
        self.v.hide()
        self.show.assert_not_called()
        self.hide.assert_not_called()
        self.glib.source_remove.assert_called_once_with(12)

class SourceTests(unittest.TestCase):
    def test_unchanged_core_functions(self):
        for old in OLD.body:
            if isinstance(old, ast.FunctionDef):
                self.assertEqual(ast.dump(old),ast.dump(find(TREE,old.name)),old.name)
        self.assertEqual(ast.dump(find(OLD,"WindowLayout")),ast.dump(find(TREE,"WindowLayout")))
        old_activate=find(find(OLD,"G15Control"),"do_activate")
        new_activate=find(find(TREE,"G15Control"),"do_activate")
        old_functions={n.name:n for n in ast.walk(old_activate) if isinstance(n,ast.FunctionDef)}
        new_functions={n.name:n for n in ast.walk(new_activate) if isinstance(n,ast.FunctionDef)}
        for name, old in old_functions.items():
            if name in {"do_activate","finish_application","request_guard","show_notice"}:
                continue
            self.assertEqual(ast.dump(old),ast.dump(new_functions[name]),name)
        # Ochranný zásah je identický až na zpřístupnění upozornění.
        old=old_functions["request_guard"]
        new=new_functions["request_guard"]
        self.assertEqual(ast.dump(old.body[-1]),ast.dump(new.body[-1]))
        self.assertEqual([ast.dump(n) for n in old.body[:-1]],
                         [ast.dump(n) for n in new.body[:-2]])

    def test_translations(self):
        for message in ("Zobrazit panel","Skrýt panel","Ukončit program",
                        "Skrýt do oznamovací oblasti","Oznamovací oblast není dostupná"):
            self.assertNotEqual(ns["translate_ui"](message,"en"),message)
            self.assertEqual(ns["translate_ui"](message,"cs"),message)

    def test_pixmaps(self):
        node=next(n for n in TREE.body if isinstance(n,ast.Assign)
                  and any(isinstance(t,ast.Name) and t.id=="DCC_TRAY_PIXMAPS" for t in n.targets))
        sizes=[]
        for size, data in ast.literal_eval(node.value):
            sizes.append(size)
            raw=zlib.decompress(base64.b64decode(data))
            self.assertEqual(len(raw),4*size*size)
            self.assertTrue(any(raw[::4]))
        self.assertEqual(sizes,[16,22,32,48,64])

    def test_identity(self):
        self.assertEqual([n.value.value for n in ast.walk(TREE)
            if isinstance(n,ast.keyword) and n.arg=="application_id"],["cz.g15.controlcenter"])
        self.assertIn("DEJMON CONTROL CENTER – V57",SRC.read_text())

if __name__=="__main__":
    unittest.main()
