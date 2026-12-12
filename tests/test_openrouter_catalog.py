import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from experiments.openrouter_catalog import estimate,view_rows,export_catalog,alias
from experiments.openrouter_explorer import Explorer,complete
from experiments.terminal_editor import Line,CommandHistory,TerminalEditor,candidates

def row(identifier="mock/model",p="0.0000003",o="0.0000012",context=32000):
    return {"id":identifier,"context_length":context,"text":True,"tools":True,
            "structured_outputs":True,"response_format":True,"catalog_candidate":True,
            "pricing":{"prompt":p,"completion":o}}

class CatalogTests(unittest.TestCase):
    def test_estimate(self):
        e=estimate(row(),12000,1500,5)
        self.assertEqual(e["token_cost_usd"],"0.0054")
        self.assertEqual(e["total_token_cost_usd"],"0.027")
        self.assertFalse(e["spending_authorized"])

    def test_unknown(self):
        self.assertIsNone(estimate(row(p=None),12000,1500)["token_cost_usd"])

    def test_bounds(self):
        with self.assertRaises(ValueError):
            estimate(row(),16001,1500)

    def test_sort_cost(self):
        rows=[row("unknown",None),row("paid"),row("free","0","0")]
        self.assertEqual([m["id"] for m in view_rows(rows,order="cost")],["free","paid","unknown"])

    def test_sort_context(self):
        self.assertEqual([m["id"] for m in view_rows([row("a",context=None),row("b",context=10)],order="context")],["b","a"])

    def test_filter(self):
        rows=[row("a","0","0"),row("b"),row("c",None)]
        for kind,name in [("free","a"),("paid","b"),("unknown","c")]:
            self.assertEqual([m["id"] for m in view_rows(rows,price=kind)],[name])

    def test_alias(self):
        self.assertTrue(alias(row("~mock/model")))
        self.assertTrue(alias(row("mock/model-latest:free")))
        self.assertFalse(alias(row()))
        self.assertEqual(len(view_rows([row(),row("~mock/model")],stable=True)),1)

    def test_combined(self):
        a,b=row("mock/a","0","0"),row("mock/b","0","0")
        b["catalog_candidate"]=False
        self.assertEqual(view_rows([a,b,row("other/a")],query="mock",candidates=True,price="free"),[a])

    def test_json_export(self):
        with TemporaryDirectory() as d:
            p=export_catalog(Path(d),[row()],"time",{"partial":False},"json",12000,1500)
            self.assertEqual(p.stat().st_mode&0o777,0o600)
            data=json.loads(p.read_text())
            self.assertEqual(data["models"][0]["id"],"mock/model")
            self.assertEqual(data["scope"],"all accepted models")

    def test_csv_export(self):
        with TemporaryDirectory() as d:
            p=export_catalog(Path(d),[row("@mock/model")],"time",{"partial":True},"csv",12000,1500)
            with p.open() as f:
                data=list(csv.DictReader(f))
            self.assertEqual(data[0]["id"],"'@mock/model")
            self.assertEqual(data[0]["catalog_partial"],"True")

    def test_completion(self):
        self.assertEqual(complete("sel",3,[]),["select"])
        self.assertEqual(complete("model ~m",8,["~mock/model"]),["model ~mock/model"])
        self.assertEqual(complete("compare a b",11,["beta"]),["compare a beta"])

    def test_editor_callback(self):
        line=Line(CommandHistory(),lambda:[],complete)
        line.text="sel"
        line.cursor=3
        line.key("\t")
        self.assertEqual(line.text,"select ")

    @patch("builtins.print")
    def test_commands_local(self,printer):
        e=Explorer("fake")
        e.catalog=[row("mock/"+str(i)) for i in range(25)]
        e.catalog_diagnostics={"partial":False}
        e.command("models")
        e.command("page 2")
        self.assertEqual(e.page,1)
        e.command("page size 10")
        self.assertEqual(e.page_size,10)
        e.command("select mock/1")
        e.command("estimate 1000 100 2")
        self.assertEqual(e.i,1000)
        e.command("compare mock/1 mock/2")
        e.command("sort cost")
        self.assertEqual(e.order,"cost")

    @patch("builtins.print")
    def test_export_full_catalog(self,printer):
        with TemporaryDirectory() as d:
            e=Explorer("fake",d)
            e.catalog=[row("mock/a"),row("other/b")]
            e.catalog_diagnostics={"partial":False}
            e.command("search mock")
            e.command("export json")
            p=next(Path(d).glob("*.json"))
            self.assertEqual(len(json.loads(p.read_text())["models"]),2)

    def test_terminal_editor_constructor(self):
        default=TerminalEditor(CommandHistory(),lambda:[])
        self.assertIs(default.complete,candidates)
        custom=TerminalEditor(CommandHistory(),lambda:[],complete=complete)
        self.assertIs(custom.complete,complete)

    @patch("experiments.openrouter_explorer.read_key",return_value="fake")
    @patch("experiments.openrouter_explorer.get_json")
    @patch("builtins.input",return_value="exit")
    @patch("builtins.print")
    def test_main_basic_startup(self,printer,read,get,key):
        from experiments.openrouter_explorer import main
        with patch("sys.argv",["explorer","--basic-input"]):
            self.assertEqual(main(),0)
        get.assert_not_called()

    @patch("experiments.openrouter_explorer.read_key",return_value="fake")
    @patch("experiments.openrouter_explorer.get_json")
    @patch("experiments.openrouter_explorer.sys.stdin.isatty",return_value=True)
    @patch("experiments.openrouter_explorer.sys.stdout.isatty",return_value=True)
    @patch("experiments.terminal_editor.TerminalEditor.read",return_value="exit")
    @patch("builtins.print")
    def test_main_interactive_startup(self,printer,read,out,stdin,get,key):
        from experiments.openrouter_explorer import main
        with patch("sys.argv",["explorer"]):
            self.assertEqual(main(),0)
        read.assert_awaited_once()
        get.assert_not_called()
