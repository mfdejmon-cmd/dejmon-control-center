# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("backend",ROOT/"packaging/dcc_fan_backend.py")
b=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

class Cooling(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.put("class/dmi/id/sys_vendor","Dell Inc.")
        self.put("class/dmi/id/product_name","G15 5530")
        self.profile="class/platform-profile/platform-profile-0/"
        for name,value in (("name","alienware-wmi"),("choices","balanced custom performance"),("profile","balanced")):
            self.put(self.profile+name,value)
        self.chip="class/hwmon/hwmon0/"
        for name,value in (("name","alienware_wmi"),("fan1_boost","0"),("fan2_boost","0"),("fan1_input","1500"),("fan2_input","1500"),
                           ("temp1_label","CPU"),("temp1_input","55000"),("temp2_label","GPU"),("temp2_input","45000")):
            self.put(self.chip+name,value)
        self.marker=self.root/"manual"
        self.now=0
        self.guard=b.Guard(lambda:b.Hardware(self.root),self.marker,lambda:self.now,recovery=lambda:b.Hardware(self.root,recovery=True))
        self.token="a"*32
    def put(self,path,value):
        p=self.root/path
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(value)
    def get(self,path):
        return (self.root/path).read_text()
    def apply(self,op,*args):
        return self.guard.apply(1000,[op,self.token,*args])
    def test_enable_set_restore(self):
        self.apply("manual")
        self.assertEqual(self.get(self.profile+"profile"),"custom")
        self.assertEqual(self.get(self.chip+"fan1_boost"),"255")
        self.apply("set","128")
        self.assertEqual(self.get(self.chip+"fan2_boost"),"128")
        self.apply("bios")
        self.assertEqual(self.get(self.profile+"profile"),"balanced")
        self.assertFalse(self.marker.exists())
    def test_timeout(self):
        self.apply("manual")
        self.now=9
        self.apply("heartbeat")
        self.now=18
        self.guard.tick()
        self.assertTrue(self.marker.exists())
        self.now=19
        self.guard.tick()
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.get(self.profile+"profile"),"balanced")
    def test_restart_recovery(self):
        self.apply("manual")
        new=b.Guard(lambda:b.Hardware(self.root),self.marker)
        new.tick()
        self.assertEqual(self.get(self.profile+"profile"),"balanced")
    def test_invalid_args(self):
        for args in (["set",self.token,"0"],["set",self.token,"256"],["set",self.token,"1;sh"],["--recover",self.token],["manual","bad"],["manual",self.token,"extra"]):
            with self.assertRaises(ValueError): b.request(args)
    def test_unsupported(self):
        self.put("class/dmi/id/product_name","Latitude E6410")
        with self.assertRaises(RuntimeError): self.apply("manual")
        self.assertEqual(self.get(self.profile+"profile"),"balanced")
    def test_require_lease(self):
        with self.assertRaises(RuntimeError): self.apply("set","38")
        self.apply("manual")
        with self.assertRaises(RuntimeError): self.guard.apply(1001,["set",self.token,"38"])
        with self.assertRaises(RuntimeError): self.guard.apply(1000,["set","b"*32,"38"])
        with self.assertRaises(RuntimeError): self.guard.apply(1001,["bios","b"*32])
    def test_overheat(self):
        self.apply("manual")
        self.put(self.chip+"temp2_input","85000")
        self.guard.tick()
        self.assertEqual(self.get(self.profile+"profile"),"balanced")
        self.assertFalse(self.marker.exists())
    def test_missing_gpu(self):
        (self.root/(self.chip+"temp2_input")).unlink()
        with self.assertRaises(RuntimeError): self.apply("manual")
        self.assertFalse(self.marker.exists())
    def test_lost_rpm_after_manual(self):
        self.apply("manual")
        (self.root/(self.chip+"fan1_input")).unlink()
        self.guard.tick()
        self.assertEqual(self.get(self.profile+"profile"),"balanced")
    def test_lower_driver_limit(self):
        self.put(self.chip+"temp2_max","50000")
        with self.assertRaises(RuntimeError): self.apply("manual")
    def test_partial_write(self):
        self.apply("manual")
        real=b.write
        def fail(path,value):
            if path.name=="fan2_boost" and value==38: raise OSError("fake failure")
            real(path,value)
        with patch.object(b,"write",fail):
            with self.assertRaises(OSError): self.apply("set","38")
        self.assertEqual(self.get(self.profile+"profile"),"balanced")
        self.assertFalse(self.marker.exists())
    def test_failed_restore_retains_marker_and_max(self):
        self.apply("manual")
        self.apply("set","38")
        real=b.write
        def fail(path,value):
            if path.name=="profile" and value=="balanced": raise OSError("fake failure")
            real(path,value)
        with patch.object(b,"write",fail):
            with self.assertRaises(OSError): self.apply("bios")
        self.assertTrue(self.marker.exists())
        self.assertEqual(self.get(self.chip+"fan1_boost"),"255")
        self.guard.tick()
        self.assertFalse(self.marker.exists())
    def test_preexisting_custom(self):
        self.put(self.profile+"profile","custom")
        with self.assertRaises(RuntimeError): self.apply("manual")
        self.apply("bios")
        self.assertEqual(self.get(self.profile+"profile"),"balanced")
    def test_duplicate_profile(self):
        self.put("class/platform-profile/platform-profile-1/name","alienware-wmi")
        with self.assertRaises(RuntimeError): self.apply("manual")
if __name__=="__main__": unittest.main()
