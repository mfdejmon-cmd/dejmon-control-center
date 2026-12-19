# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Simulace JMicron a překládaných řádků SMART. Bez skutečného přístupu k diskům."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from test_disks import ns
from test_v50 import ns as ui

ROOT=Path(__file__).resolve().parents[1]
loader=importlib.machinery.SourceFileLoader("helper52",str(ROOT/"smart-helper/g15-smart-read-v52"))
spec=importlib.util.spec_from_loader(loader.name,loader)
helper=importlib.util.module_from_spec(spec)
loader.exec_module(helper)

# Výsledky skutečného CLI testu uživatele, převedené do známé JSON struktury.
NVME={"smart_status":{"passed":True},
      "model_name":"KINGSTON TEST MODEL", "serial_number":"PRIVATE_SERIAL",
      "nvme_smart_health_information_log":{"critical_warning":0,"temperature":17,
       "available_spare":100,"percentage_used":9,"data_units_read":40409061,
       "data_units_written":80410793,"power_cycles":1921,"power_on_hours":7258,
       "unsafe_shutdowns":823,"media_errors":0,"num_err_log_entries":45272,
       "warning_temp_time":11,"critical_comp_time":0,"temperature_sensors":[0,85]}}

class TestV52(unittest.TestCase):
    def read_bridge(self, bridge, first, second, seq="10"):
        with patch.object(helper,"device_path",return_value="/dev/sda"), \
             patch.object(helper,"disk_sequence",return_value=seq), \
             patch.object(helper,"usb_bridge_id",return_value=bridge), \
             patch.object(helper,"read_once",side_effect=[first,second]) as read:
            doc, code=helper.read_payload("/usr/sbin/smartctl","/dev/sda")
            return doc,code,read.call_args_list
    def test_jmicron_unknown_and_generic_scsi(self):
        for first in (({},1,True,False),({"smart_status":{"passed":True}},0,False,False)):
            doc,code,calls=self.read_bridge("152d:a583",first,(NVME,0,False,False))
            self.assertEqual(len(calls),2)
            self.assertEqual(calls[1].kwargs["mode"],"sntjmicron")
            self.assertEqual(doc["g15_smart"]["mode"],"sntjmicron")
            self.assertEqual(code,0)
            self.assertNotIn("PRIVATE_SERIAL",str(doc))
            rows=dict(ns["parse_smart_json"](json.dumps(doc)))
            self.assertEqual(rows["Typ média podle SMART"],"NVMe")
            self.assertEqual(rows["Rozhraní SMART"],"USB · NVMe (JMicron)")
            self.assertEqual(rows["Model disku podle SMART"],"KINGSTON TEST MODEL")
            self.assertEqual(rows["Odhad zbývající životnosti NVMe"],"91 %")
            self.assertEqual(rows["Provozní hodiny"],"7 258 h")
            self.assertEqual(rows["Teplota SMART"],"17 °C")
            self.assertEqual(rows["Celkem přečteno"],"20.69 TB")
            self.assertEqual(rows["Celkem zapsáno"],"41.17 TB")
    def test_auto_nvme_needs_no_retry(self):
        doc,code,calls=self.read_bridge("152d:a583",(NVME,0,False,False),(NVME,0,False,False))
        self.assertEqual(len(calls),1)
        self.assertEqual(doc["g15_smart"]["mode"],"auto")
    def test_only_verified_bridges(self):
        for bridge,seq in (("8564:1000","10"),("346d:5678","10"),(None,"10"),("152d:a583",None)):
            doc,code,calls=self.read_bridge(bridge,({},1,True,False),(NVME,0,False,False),seq)
            self.assertEqual(len(calls),1)
            self.assertEqual(doc["g15_smart"]["error"],"unknown_usb_bridge")
        doc,code,calls=self.read_bridge("7825:a2a4",({},1,True,False),({"smart_status":{"passed":True},"rotation_rate":0},0,False,True))
        self.assertEqual(calls[1].kwargs["mode"],"sat")
        self.assertTrue(doc["g15_smart"]["health_attribute_only"])
    def test_failed_nvme_cannot_report_success(self):
        doc,code,calls=self.read_bridge("152d:a583",({},1,True,False),({"smart_status":{"passed":True}},0,False,False))
        self.assertEqual(doc["g15_smart"]["error"],"jmicron_failed")
        self.assertIsNone(ns["parse_smart_json"](json.dumps(doc),code))
    def test_replug_during_jmicron_retry(self):
        with patch.object(helper,"device_path",return_value="/dev/sda"), \
             patch.object(helper,"disk_sequence",side_effect=["10","10","10","11"]), \
             patch.object(helper,"usb_bridge_id",return_value="152d:a583"), \
             patch.object(helper,"read_once",side_effect=[({},1,True,False),(NVME,0,False,False)]):
            doc,code=helper.read_payload("/usr/sbin/smartctl","/dev/sda")
        self.assertEqual(doc["g15_smart"]["error"],"device_changed")
        self.assertNotIn("nvme_smart_health_information_log",doc)
    def test_read_only_commands(self):
        for mode in ("auto","sat","sntjmicron"):
            with patch.object(helper.subprocess,"run",return_value=SimpleNamespace(stdout="{}",stderr="",returncode=0)) as run:
                helper.read_once("/usr/sbin/smartctl","/dev/sda",mode=mode)
                expected=["/usr/sbin/smartctl","-j","-i","-H","-A"]
                if mode!="auto": expected+=["-d",mode]
                self.assertEqual(run.call_args.args[0],expected+["/dev/sda"])
        with patch.object(helper.subprocess,"run") as run:
            with self.assertRaises(ValueError):
                helper.read_once("/usr/sbin/smartctl","/dev/sda",mode="arbitrary")
            run.assert_not_called()
        installer=(ROOT/"install_g15_smart_v52.sh").read_text()
        self.assertEqual(installer.split("<<'PYTHON_HELPER'\n",1)[1].split("\nPYTHON_HELPER\n",1)[0]+"\n",(ROOT/"smart-helper/g15-smart-read-v52").read_text())
        self.assertIn('helper=/usr/local/bin/g15-smart-read-v52',installer)
        self.assertIn('NOPASSWD: NOSETENV: %s ""',installer)
    def test_smart_translation_actual_rows(self):
        data=dict(NVME,g15_smart={"mode":"sntjmicron"},smartctl={"exit_status":0})
        cs=ns["parse_smart_json"](json.dumps(data))
        translated=[ui["format_smart_row"](k,v,"en") for k,v in cs]
        expected=[
            "Data integrity errors: 0",
            "Time above warning temperature: 11 min",
            "Time above critical temperature: 0 min",
            "Error log meaning: Entries may include rejected commands; they are not the same as data integrity errors.",
            "smartctl exit code: 0 · no read error reported",
            "Media type reported by SMART: NVMe",
            "Drive model reported by SMART: KINGSTON TEST MODEL",
            "SMART interface: USB · NVMe (JMicron)"
        ]
        for row in expected:self.assertIn(row,translated)
        for k,v in cs:
            if k not in ("Model disku podle SMART",) and k.startswith("Temperature Sensor") is False:
                self.assertNotEqual(ui["format_smart_row"](k,v,"en").split(": ",1)[0],k)
            self.assertEqual(ui["format_smart_row"](k,v,"cs"),f"{k}: {v}")
        # I obyčejná složená řádka bez diakritiky.
        self.assertEqual(ui["translate_ui"]("Chyby integrity dat: 0","en"),"Data integrity errors: 0")
        # Popis varování je kompletní, nejen jednotlivé části.
        err=dict(NVME,smartctl={"exit_status":4})
        rows=dict(ns["parse_smart_json"](json.dumps(err)))
        self.assertEqual(ui["format_smart_row"]("Upozornění smartctl",rows["Upozornění smartctl"],"en"),
                         "smartctl warning: Exit code 4: a diagnostic command or data check failed. The code alone does not necessarily indicate drive failure.")
    def test_helper52_input_and_error(self):
        with patch.dict(ns,{"smart_read_command":lambda n:["/usr/bin/sudo","-n","--",ns["SMART_HELPER_V52"]]}), \
             patch("subprocess.run",return_value=SimpleNamespace(stdout='{"g15_smart":{"error":"jmicron_failed"}}',returncode=2)) as run:
            rows,err=ns["read_disk_smart"]("sda")
            self.assertIsNone(rows)
            self.assertIn("JMicron",err)
            self.assertEqual(run.call_args.kwargs["input"],"sda\n")

if __name__=="__main__":
    unittest.main()
