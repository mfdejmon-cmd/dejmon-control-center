# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Regression cases for GNOME registration IDs and GTK auxiliary windows."""
from pathlib import Path
import ast
import unittest
from types import SimpleNamespace

SRC = Path(__file__).resolve().parents[1] / "main_upraveny_v57_panel.py"
TREE=ast.parse(SRC.read_text())
def find(name):
    return next(node for node in TREE.body if getattr(node,"name",None)==name)
class Window:
    def __init__(self,parent=None,visible=True,modal=False,app=None):
        self.parent,self.visible,self.modal,self.app=parent,visible,modal,app
    def get_visible(self): return self.visible
    def get_modal(self): return self.modal
    def get_transient_for(self): return self.parent
    def get_application(self): return self.app
class Dialog(Window): pass
class Tops:
    def __init__(self,windows): self.windows=windows
    def get_n_items(self): return len(self.windows)
    def get_item(self,index): return self.windows[index]
env={"Gtk":SimpleNamespace(Dialog=Dialog)}
exec(compile(ast.Module(body=[find("DccTray"),find("blocking_tray_dialog")],type_ignores=[]),str(SRC),"exec"),env)
tray=env["DccTray"]
blocking=env["blocking_tray_dialog"]

class RegistrationTests(unittest.TestCase):
    def test_exact_gnome_id(self):
        self.assertTrue(tray.registration_matches(":1.23",[":1.23@/StatusNotifierItem"]))
    def test_old_formats(self):
        self.assertTrue(tray.registration_matches(":1.23",[":1.23/StatusNotifierItem"]))
        self.assertTrue(tray.registration_matches(":1.23",[":1.23"]))
    def test_other_icons_cannot_unlock_hiding(self):
        for other in (":1.230@/StatusNotifierItem",":1.23@/Other",":1.4/StatusNotifierItem",":1.230",":1.23/StatusNotifierItemOther"):
            self.assertFalse(tray.registration_matches(":1.23",[other]))
        self.assertFalse(tray.registration_matches(None,[]))
        self.assertFalse(tray.registration_matches(":1.23",[]))

class NamedRegistrationTests(unittest.TestCase):
    def test_zorin_exact_service(self):
        own="org.kde.StatusNotifierItem-67749-1"
        items=["/StatusNotifierItem","org.kde.StatusNotifierItem-5129-7",":1.232"]
        self.assertFalse(tray.registration_matches(":1.354",items,own))
        self.assertTrue(tray.registration_matches(":1.354",items+[own],own))
    def test_named_formats(self):
        own="org.kde.StatusNotifierItem-67749-1"
        for suffix in ("","/StatusNotifierItem","@/StatusNotifierItem"):
            self.assertTrue(tray.registration_matches(":1.354",[own+suffix],own))
        for other in (own+"0", own+"/Other", "/StatusNotifierItem"):
            self.assertFalse(tray.registration_matches(":1.354",[other],own))

class DialogTests(unittest.TestCase):
    def setUp(self):
        self.app=object()
        self.main=Window(app=self.app)
        self.child=Window(app=self.app)
        self.own={self.main,self.child}
    def check(self,*windows):
        return blocking(Tops([self.main,self.child,*windows]),self.own,self.app)
    def test_tooltip_does_not_block(self):
        self.assertIsNone(self.check(Window(parent=self.main,app=self.app)))
    def test_visible_dialog_blocks(self):
        dlg=Dialog(parent=self.child)
        self.assertIs(self.check(dlg),dlg)
    def test_dialog_modal_window_blocks(self):
        dlg=Window(parent=self.main,modal=True)
        self.assertIs(self.check(dlg),dlg)
    def test_hidden_and_other_app_dialogs_do_not_block(self):
        self.assertIsNone(self.check(Dialog(parent=self.main,visible=False),Dialog(app=object())))
    def test_chained_dialog_blocks(self):
        nested=Dialog(parent=Dialog(parent=self.main,visible=False))
        self.assertIs(self.check(nested),nested)

if __name__=="__main__":
    unittest.main()
