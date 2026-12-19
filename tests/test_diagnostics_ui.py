# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Headless tests of the response flow; not a substitute for live GTK/mail."""
import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import zipfile
import json

ROOT = Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("dcc_diagnostics",ROOT/"packaging/dcc_diagnostics.py")
diag=importlib.util.module_from_spec(spec); spec.loader.exec_module(diag)

class Widget:
    def __init__(self, **kw):
        self.text=kw.get("label","")
        self.sensitive=True
        self.active=False
        self.callbacks={}
        self.buttons={}
        self.children=[]
        self.destroyed=False
        self.filename=None
        self.path=None
        self.classes=[]
    def __getattr__(self,name):
        if name.startswith("set_"):
            return lambda *v: setattr(self,name[4:],v[0] if len(v)==1 else v)
        raise AttributeError(name)
    def add_css_class(self,name): self.classes.append(name)
    def get_display(self): return None
    def get_content_area(self): return self
    def append(self,w): self.children.append(w)
    def get_buffer(self): return self
    def get_start_iter(self): return 0
    def get_end_iter(self): return len(self.text)
    def get_text(self,*a): return self.text
    def get_active(self): return self.active
    def connect(self,key,fn): self.callbacks[key]=fn
    def emit(self,key,*args): return self.callbacks[key](self,*args)
    def add_button(self,label,response):
        self.buttons[response]=Widget(label=label)
        return self.buttons[response]
    def get_file(self): return types.SimpleNamespace(get_path=lambda:self.path)
    def present(self): pass
    def destroy(self): self.destroyed=True

class Flow(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.dialogs=[]
        def dialog(**kw):
            w=Widget(**kw); self.dialogs.append(w); return w
        Gtk=types.SimpleNamespace(Dialog=dialog,FileChooserDialog=dialog,
            Label=Widget,CheckButton=Widget,TextView=Widget,ScrolledWindow=Widget,
            CssProvider=lambda:Mock(),StyleContext=Mock(),STYLE_PROVIDER_PRIORITY_APPLICATION=600,
            ResponseType=types.SimpleNamespace(CLOSE=-7,ACCEPT=-3,APPLY=-10,CANCEL=-6),
            WrapMode=types.SimpleNamespace(WORD_CHAR=1),FileChooserAction=types.SimpleNamespace(SAVE=1))
        GLib=types.SimpleNamespace(idle_add=lambda fn,*a:fn(*a),Error=RuntimeError)
        fake=types.SimpleNamespace(Gtk=Gtk,GLib=GLib,Gio=types.SimpleNamespace(AppInfo=types.SimpleNamespace(get_default_for_uri_scheme=lambda _:None)))
        spec=importlib.util.spec_from_file_location("test_ui",ROOT/"packaging/dcc_diagnostics_ui.py")
        self.ui=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{"gi":types.ModuleType("gi"),"gi.repository":fake,"dcc_diagnostics":diag}):
            spec.loader.exec_module(self.ui)
        self.report=diag.snapshot(self.root/"sys",self.root/"proc",os_info={},
                  status_reader=lambda _: "unknown",identity_dir=self.root/"id")
        self.launch=Mock(return_value=Mock(wait=Mock(return_value=0)))
        self.events=[]
        patches=[patch.object(diag,"snapshot",return_value=self.report),
                 patch.object(diag,"local_hostname",return_value="test-host"),
                 patch.object(self.ui.threading,"Thread",side_effect=lambda **kw:types.SimpleNamespace(start=kw["target"])),
                 patch.object(self.ui.subprocess,"Popen",self.launch)]
        for p in patches:
            p.start(); self.addCleanup(p.stop)
        self.win=self.ui.show(None,"cs",{},[],record=self.events.append)
    def pick(self,response,accept=True):
        self.win.emit("response",response)
        chooser=self.dialogs[-1]
        self.assertIsNot(chooser,self.win)
        chooser.path=str(self.root/chooser.current_name)
        chooser.emit("response",-3 if accept else -6)
        return Path(chooser.path)
    def test_preview_matches_saved_bytes(self):
        # The preview lives in a scrolling child, not directly in the dialog.
        preview=next(w.child for w in self.win.children if getattr(getattr(w,"child",None),"classes",[])==["dcc-diagnostic-preview"])
        self.assertIn('"dcc_version": "1.0.3"',preview.text)
        target=self.pick(-3)
        with zipfile.ZipFile(target) as z:
            self.assertEqual(preview.text.encode(),z.read("diagnostics.json"))
    def test_mail_reuses_saved_unchanged_zip(self):
        target=self.pick(-3)
        count=len(self.dialogs)
        self.win.emit("response",-10)
        self.assertEqual(len(self.dialogs),count)
        self.launch.assert_called_once()
        self.assertIn(str(target),self.launch.call_args.args[0])
        self.assertEqual(self.events,["mail_draft_requested","mail_draft_launch_ok"])
    def test_modified_zip_not_reused(self):
        target=self.pick(-3)
        target.write_bytes(b"modified")
        self.win.emit("response",-10)
        chooser=self.dialogs[-1]
        self.assertIsNot(chooser,self.win)
        chooser.path=str(target)
        chooser.emit("response",-3)
        self.launch.assert_not_called()
        self.assertEqual(target.read_bytes(),b"modified")
        self.assertIn("mail_zip_save_failed",self.events)
    def test_save_does_not_open_email(self):
        target=self.pick(-3)
        self.assertTrue(target.is_file())
        self.launch.assert_not_called()
        with zipfile.ZipFile(target) as z:
            self.assertIsNone(json.loads(z.read("diagnostics.json"))["identity"]["hostname"])
    def test_cancel_does_not_write_or_open_email(self):
        target=self.pick(-10,accept=False)
        self.assertFalse(target.exists())
        self.launch.assert_not_called()
    def test_mail_uses_same_zip_and_opt_in_hostname(self):
        check=next(w for w in self.win.children if "Přidat název počítače" in w.text)
        check.active=True; check.emit("toggled")
        target=self.pick(-10)
        self.launch.assert_called_once()
        with zipfile.ZipFile(target) as z:
            exported=json.loads(z.read("diagnostics.json"))
        self.assertEqual(exported["identity"]["hostname"],"test-host")
        command=self.launch.call_args.args[0]
        self.assertEqual(command,diag.email_command(exported,target,"cs"))
        self.assertIn("test-host",target.name)
    def test_mail_failure_keeps_file_and_reports_manual_fallback(self):
        self.launch.return_value.wait.return_value=1
        target=self.pick(-10)
        self.assertTrue(target.is_file())
        self.assertTrue(any("Poštu se nepodařilo otevřít" in w.text for w in self.win.children))
        self.assertTrue(any(str(target) in w.text for w in self.win.children))
        self.assertIn("mail_draft_launch_failed",self.events)

if __name__=="__main__": unittest.main()
