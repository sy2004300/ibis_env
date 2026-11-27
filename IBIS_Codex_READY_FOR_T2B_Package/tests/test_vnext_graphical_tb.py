from __future__ import annotations

import os
import tempfile
import tkinter as tk
import unittest
from pathlib import Path

from ibis_ui.vnext.model import empty, role_pins
from ibis_ui.vnext.excel import read, write
from ibis_ui.vnext.scan import precheck
from ibis_ui.vnext.adapter import core_config
from ibis_ui.vnext.tb_graphics import GraphicalTBEditor
from vnext_fixture import fixture, TEMPLATES


class FakePanel:
    def __init__(self):
        self.data = {
            "modules": [{
                "name": "graph_demo",
                "generate_type": "BOTH",
                "topology": "PSEUDO_DIFF",
                "drv_topology": "PSEUDO_DIFF",
                "rcv_topology": "DIFF",
            }],
            "tb_designs": {},
        }
        self.selected_module = "graph_demo"
        self.selected_direction = "DRV"
        self.changed_count = 0

    def select_module(self, module, direction=None):
        self.selected_module = module
        self.selected_direction = direction or "DRV"

    def changed(self):
        self.changed_count += 1


class GraphicalTBModelTests(unittest.TestCase):
    def test_role_pin_definitions_match_five_standard_templates(self):
        self.assertEqual(5, len(role_pins("DRV", "SE")))
        self.assertEqual(6, len(role_pins("DRV", "DIFF")))
        self.assertEqual(6, len(role_pins("DRV", "PSEUDO_DIFF")))
        self.assertEqual(3, len(role_pins("RCV", "SE")))
        self.assertEqual(4, len(role_pins("RCV", "DIFF")))
        pseudo = dict(role_pins("DRV", "PSEUDO_DIFF"))
        self.assertEqual("使能", pseudo["enable"])
        self.assertEqual("输入", pseudo["input"])
        self.assertEqual("输出P", pseudo["output_p"])
        self.assertEqual("输出N", pseudo["output_n"])

    def test_config_excel_roundtrip_keeps_independent_topologies_and_graph_design(self):
        data = empty()
        data["modules"] = [{
            "name": "graph_demo",
            "generate_type": "BOTH",
            "topology": "PSEUDO_DIFF",
            "drv_topology": "PSEUDO_DIFF",
            "rcv_topology": "DIFF",
            "io_domain": "VDDQ",
            "vih_domain": "VDD",
            "ron": "30,34",
        }]
        data["tb_designs"] = {
            "graph_demo|DRV": {
                "pin_mapping": {"enable": "txoe", "input": "txdata", "power": "vddio"},
                "loading": [{"attach_to": "output_p", "component": "R", "value": "50Ω", "connection": "对地"}],
            }
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = write(data, Path(temporary) / "graph_config.xlsx")
            loaded = read(path)
        self.assertEqual("PSEUDO_DIFF", loaded["modules"][0]["drv_topology"])
        self.assertEqual("DIFF", loaded["modules"][0]["rcv_topology"])
        self.assertEqual("txoe", loaded["tb_designs"]["graph_demo|DRV"]["pin_mapping"]["enable"])
        self.assertEqual("50Ω", loaded["tb_designs"]["graph_demo|DRV"]["loading"][0]["value"])
        self.assertEqual("compatibility", loaded["tb_generation_mode"])

    def test_drv_and_rcv_can_resolve_different_topologies(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = fixture(Path(temporary), se=True)
            module_name = data["modules"][0]["name"]
            data["modules"][0]["drv_topology"] = "SE"
            data["modules"][0]["rcv_topology"] = "DIFF"
            checked = precheck(data, TEMPLATES)
        self.assertEqual("drv_se.t2b", Path(checked["resolved"]["templates"][module_name + "|DRV"]["path"]).name)
        self.assertEqual("rcv_diff.t2b", Path(checked["resolved"]["templates"][module_name + "|RCV"]["path"]).name)
        config = core_config(checked)
        self.assertEqual("drv_se", config.templates[(module_name, "DRV")])
        self.assertEqual("rcv_diff", config.templates[(module_name, "RCV")])

    def test_pseudo_differential_is_not_silently_sent_to_compatibility_template(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = fixture(Path(temporary))
            data["modules"][0]["drv_topology"] = "PSEUDO_DIFF"
            data["modules"][0]["rcv_topology"] = "DIFF"
            checked = precheck(data, TEMPLATES)
        blockers = [row for row in checked["issues"] if row["code"] == "NATIVE_TEMPLATE_REQUIRED"]
        self.assertEqual(1, len(blockers))
        self.assertEqual("DRV", blockers[0]["direction"])


@unittest.skipUnless(os.name == "nt" or os.environ.get("DISPLAY"), "requires a desktop display")
class GraphicalTBWidgetTests(unittest.TestCase):
    def test_topology_switch_changes_canvas_and_pin_count(self):
        root = tk.Tk()
        root.withdraw()
        try:
            panel = FakePanel()
            editor = GraphicalTBEditor(root, panel)
            editor.pack(fill="both", expand=True)
            root.update_idletasks()
            self.assertEqual(6, len(editor.pin_tree.get_children()))
            self.assertEqual(("单端", "真差分", "假差分"), tuple(editor.topology_combo.cget("values")))
            self.assertGreater(len(editor.canvas.find_all()), 0)

            panel.selected_direction = "RCV"
            editor.refresh()
            self.assertEqual(4, len(editor.pin_tree.get_children()))
            self.assertEqual(("单端", "差分"), tuple(editor.topology_combo.cget("values")))
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
