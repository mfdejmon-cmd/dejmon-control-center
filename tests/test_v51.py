# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Regrese V51 bez přístupu k diskům, sudo nebo GTK."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from test_disks import ns
from test_v50 import ns as ui

ROOT=Path(__file__).resolve().parents[1]
loader=importlib.machinery.SourceFileLoader("helper51",str(ROOT/"smart-helper/g15-smart-read-v51"))
spec=importlib.util.spec_from_loader(loader.name,loader)
helper=importlib.util.module_from_spec(spec)
loader.exec_module(helper)

class TestV51(unittest.TestCase):
    def test_usb_rotational_not_authoritative(self):
        for rota in (0,1,True,False,None):
            self.assertEqual(ns["classify_disk"]("sda","usb",rota),"USB úložiště – typ neověřen")
        self.assertEqual(ns["classify_disk"]("sda","sata",1),"HDD")
        self.assertEqual(ns["classify_disk"]("sda","sata",0),"SSD")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            target=root/"devices/pci0000/usb1/1-2/host1/block/sda"
            target.mkdir(parents=True)
            block=root/"class/block"; block.mkdir(parents=True)
            (block/"sda").symlink_to(target)
            self.assertEqual(ns["disk_transport"]("sda","sata",d),"usb")
            inv=ns["parse_disk_tree"]('{"blockdevices":[{"name":"sda","type":"disk","rota":1}]}',sys_root=d)
            self.assertEqual(inv[0]["kind"],"USB úložiště – typ neověřen")
    def test_ata_ssd_values(self):
        def attr(i,name,raw,**extra):return {"id":i,"name":name,"raw":raw,**extra}
        data={"rotation_rate":0,"smart_status":{"passed":True},
              "g15_smart":{"mode":"sat","health_attribute_only":True},
              "ata_smart_attributes":{"table":[
                  attr(5,"Retired_Block_Count",{"value":0}),
                  attr(9,"Power_On_Hours_and_Msec",{"value":123456789,"string":"18851h+17m+08.160s"}),
                  attr(12,"Power_Cycle_Count",{"value":2262}),
                  attr(194,"Temperature_Celsius",{"value":123456,"string":"23 (Min/Max 11/48)"}),
                  attr(231,"SSD_Life_Left",{"value":0},value=100),
                  attr(241,"Lifetime_Writes_GiB",{"value":20677}),
                  attr(242,"Lifetime_Reads_GiB",{"value":79199})]}}
        rows=dict(ns["parse_smart_json"](json.dumps(data)))
        self.assertEqual(rows["Provozní hodiny"],"18 851 h")
        self.assertEqual(rows["Počet zapnutí"],"2 262")
        self.assertEqual(rows["Typ média podle SMART"],"SSD")
        self.assertEqual(rows["Teplota SMART"],"23 °C")
        self.assertIn("pouze kontrola atributů",rows["Stav SMART"])
        self.assertEqual(rows["ATA 5 – Vyřazené bloky (raw)"],"0")
        self.assertEqual(rows["ATA 231 – normalizovaná hodnota výrobce"],"100")
        self.assertEqual(rows["Celkem zapsáno"],"20 677 GiB")
        self.assertEqual(rows["Celkem přečteno"],"79 199 GiB")
        self.assertNotIn("100 %",str(rows))
    def test_hdd_attributes(self):
        data={"rotation_rate":5400,"smart_status":{"passed":True},
             "ata_smart_attributes":{"table":[
                {"id":5,"name":"Reallocated_Sector_Ct","raw":{"value":0}},
                {"id":191,"name":"G-Sense_Error_Rate","raw":{"value":1862}},
                {"id":225,"name":"Load_Cycle_Count","raw":{"value":32670}},
                {"id":241,"name":"Total_LBAs_Written","raw":{"value":99}}]}}
        rows=dict(ns["parse_smart_json"](json.dumps(data)))
        self.assertEqual(rows["Typ média podle SMART"],"HDD")
        self.assertEqual(rows["Jmenovité otáčky disku"],"5400 RPM")
        self.assertEqual(rows["ATA 191 – Záznamy snímače otřesů (raw)"],"1 862")
        self.assertEqual(rows["ATA 225 – Cykly parkování hlav (raw)"],"32 670")
        self.assertNotIn("Celkem zapsáno",rows)
    def test_sat_guard(self):
        for bridge, seq, expected_calls, expected_error in [
            ("7825:a2a4","10",2,None),
            ("8564:1000","10",1,"unknown_usb_bridge"),
            ("346d:5678","10",1,"unknown_usb_bridge"),
            ("7825:a2a4",None,1,"unknown_usb_bridge")]:
            with self.subTest(bridge=bridge,seq=seq), \
                 patch.object(helper,"device_path",return_value="/dev/sda"), \
                 patch.object(helper,"disk_sequence",return_value=seq), \
                 patch.object(helper,"usb_bridge_id",return_value=bridge), \
                 patch.object(helper,"read_once",side_effect=[
                     ({},1,True,False),
                     ({"smart_status":{"passed":True},"rotation_rate":0,"serial_number":"SECRET"},0,False,True)]) as read:
                data,code=helper.read_payload("/usr/sbin/smartctl","/dev/sda")
                self.assertEqual(read.call_count,expected_calls)
                self.assertEqual(data["g15_smart"]["error"],expected_error)
                self.assertNotIn("SECRET",str(data))
                if expected_calls==2:
                    self.assertTrue(read.call_args.kwargs["sat"])
                    self.assertTrue(data["g15_smart"]["health_attribute_only"])
    def test_disk_change_blocks_fallback(self):
        with patch.object(helper,"device_path",return_value="/dev/sda"), \
             patch.object(helper,"disk_sequence",side_effect=["10","11"]), \
             patch.object(helper,"usb_bridge_id",return_value="7825:a2a4"), \
             patch.object(helper,"read_once",return_value=({},1,True,False)) as read:
            data,code=helper.read_payload("/usr/sbin/smartctl","/dev/sda")
            self.assertEqual(read.call_count,1)
            self.assertEqual(data["g15_smart"]["error"],"device_changed")
    def test_fixed_command_messages_and_installer(self):
        doc={"smartctl":{"messages":[{"string":"SMART Status not supported: Incomplete response, ATA output registers missing"}]}}
        with patch.object(helper.subprocess,"run",return_value=SimpleNamespace(stdout=json.dumps(doc),stderr="",returncode=0)) as run:
            _,_,_,attr=helper.read_once("/usr/sbin/smartctl","/dev/sda",sat=True)
            self.assertTrue(attr)
            self.assertEqual(run.call_args.args[0],["/usr/sbin/smartctl","-j","-i","-H","-A","-d","sat","/dev/sda"])
        source=(ROOT/"smart-helper/g15-smart-read-v51").read_text()
        installer=(ROOT/"install_g15_smart_v51.sh").read_text()
        self.assertEqual(installer.split("<<'PYTHON_HELPER'\n",1)[1].split("\nPYTHON_HELPER\n",1)[0]+"\n",source)
        self.assertIn('NOPASSWD: NOSETENV: %s ""',installer)
    def test_error_and_translation(self):
        with patch.dict(ns,{"smart_read_command":lambda n:["/usr/bin/sudo","-n","--",ns["SMART_HELPER_V51"]]}), \
             patch("subprocess.run",return_value=SimpleNamespace(stdout='{"g15_smart":{"error":"unknown_usb_bridge"}}',returncode=1)) as run:
            rows,err=ns["read_disk_smart"]("sda")
            self.assertIsNone(rows)
            self.assertIn("V52",err)
            self.assertEqual(run.call_args.kwargs["input"],"sda\n")
        self.assertEqual(ui["translate_ui"]("USB · odpojeno","en"),"USB · disconnected")
        self.assertEqual(ui["translate_ui"]("/dev/sda · USB úložiště – typ neověřen","en"),"/dev/sda · USB storage – media type unverified")
        self.assertEqual(ui["translate_ui"]("ATA 5 – Vyřazené bloky (raw)","en"),"ATA 5 – Retired blocks (raw)")

if __name__=="__main__":
    unittest.main()
