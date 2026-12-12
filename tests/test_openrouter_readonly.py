import unittest
from unittest.mock import patch, MagicMock
from decimal import Decimal
from backend.llm.openrouter import get_json,key_summary,models_summary,ProviderError
from experiments.openrouter_explorer import Explorer

class ReadOnlyTests(unittest.TestCase):
    def row(self):
        return {"id":"mock/model","context_length":32000,
                "supported_parameters":["tools","structured_outputs"],
                "architecture":{"input_modalities":["text"],"output_modalities":["text"]},
                "pricing":{"prompt":"0.0000003","completion":"0.0000012"}}

    def test_key_projection(self):
        p = key_summary({"data":{"limit":2,"limit_remaining":Decimal("1.99"),
                                 "label":"test-secret-label","creator_user_id":"private-id"}})
        self.assertEqual(p["limit_remaining_usd"],"1.99")
        self.assertIsNone(p["account_remaining_usd"])
        self.assertNotIn("test-secret-label",str(p))
        self.assertFalse(p["inference_enabled"])

    def test_bad_key_shape(self):
        with self.assertRaises(ProviderError):
            key_summary({"data":[]})

    def test_candidate(self):
        row = models_summary({"data":[self.row()]})[0]
        self.assertTrue(row["catalog_candidate"])
        self.assertEqual(row["pricing"]["prompt"],"0.0000003")

    def test_unknown_price(self):
        row=self.row()
        del row["pricing"]["completion"]
        self.assertFalse(models_summary({"data":[row]})[0]["catalog_candidate"])

    def test_missing_structured(self):
        row=self.row()
        row["supported_parameters"]=["tools","response_format"]
        self.assertFalse(models_summary({"data":[row]})[0]["catalog_candidate"])

    def test_short_context(self):
        row=self.row()
        row["context_length"]=16000
        self.assertFalse(models_summary({"data":[row]})[0]["catalog_candidate"])

    def test_bad_id(self):
        row=self.row()
        row["id"]="bad\x1b[31m"
        with self.assertRaises(ProviderError):
            models_summary({"data":[row]})

    def test_duplicate(self):
        with self.assertRaises(ProviderError):
            models_summary({"data":[self.row(),self.row()]})

    def test_catalog_partial(self):
        bad = self.row()
        bad["id"] = "mock/bad\x1b"
        duplicate = self.row()
        duplicate["id"] = "mock/duplicate"
        report = {}
        rows = models_summary({"data":[self.row(),bad,None,duplicate,duplicate]},
                              diagnostics=report)
        self.assertEqual([r["id"] for r in rows],["mock/model"])
        self.assertEqual(report["received"],5)
        self.assertEqual(report["invalid_ids"],1)
        self.assertEqual(report["invalid_entries"],1)
        self.assertEqual(report["duplicate_entries"],2)
        self.assertTrue(report["partial"])
        self.assertNotIn("\x1b",str(report))

    def test_leading_punctuation(self):
        for prefix in ("~", "@", "-", "_", "."):
            row = self.row()
            row["id"] = prefix + "mock/model"
            report = {}
            self.assertEqual(models_summary({"data":[row]}, diagnostics=report)[0]["id"],row["id"])
            self.assertFalse(report["partial"])

    def test_id_length_and_empty(self):
        for identifier in ("", "a"*513):
            row = self.row()
            row["id"] = identifier
            with self.assertRaises(ProviderError):
                models_summary({"data":[row]})

    def test_extended_ids(self):
        for identifier in ("mock/model:free","mock/model:thinking","mock/model+variant","mock/model@revision"):
            row = self.row()
            row["id"] = identifier
            self.assertEqual(models_summary({"data":[row]})[0]["id"],identifier)

    @patch("experiments.openrouter_explorer.get_json")
    @patch("builtins.print")
    def test_partial_catalog_cached(self,printer,get):
        get.return_value={"data":[self.row(),{"id":None}]}
        e=Explorer("fake")
        e.command("models")
        e.command("candidates")
        self.assertEqual(get.call_count,1)
        self.assertTrue(e.catalog_diagnostics["partial"])
        self.assertEqual(len(e.view),1)

    @patch("backend.llm.openrouter.http.client.HTTPSConnection")
    def test_allowlist(self,conn):
        with self.assertRaises(ProviderError):
            get_json("chat/completions","fake")
        conn.assert_not_called()

    @patch("backend.llm.openrouter.http.client.HTTPSConnection")
    def test_get_only(self,conn):
        c=conn.return_value
        r=c.getresponse.return_value.__enter__.return_value
        r.status=200
        r.getheader.side_effect=lambda name, default="": "application/json" if name=="Content-Type" else default
        r.read1.side_effect=[b'{"data":[]}',b""]
        self.assertEqual(get_json("models","fake"),{"data":[]})
        self.assertEqual(c.request.call_args.args,("GET","/api/v1/models"))
        c.close.assert_called_once()

    @patch("backend.llm.openrouter.http.client.HTTPSConnection")
    def test_redirect_rejected(self,conn):
        c=conn.return_value
        r=c.getresponse.return_value.__enter__.return_value
        r.status=302
        with self.assertRaisesRegex(ProviderError,"HTTP 302"):
            get_json("key","fake")
        c.request.assert_called_once()

    @patch("backend.llm.openrouter.http.client.HTTPSConnection")
    def test_error_no_body(self,conn):
        r=conn.return_value.getresponse.return_value.__enter__.return_value
        r.status=401
        with self.assertRaisesRegex(ProviderError,"HTTP 401"):
            get_json("key","fake")
        r.read1.assert_not_called()

    @patch("experiments.openrouter_explorer.get_json")
    @patch("builtins.print")
    def test_ask_disabled(self,printer,get):
        Explorer("fake").command("ask hola")
        get.assert_not_called()

    @patch("experiments.openrouter_explorer.get_json")
    @patch("builtins.print")
    def test_cache_and_refresh(self,printer,get):
        get.return_value={"data":[self.row()]}
        e=Explorer("fake")
        e.command("models")
        e.command("select mock/model")
        e.command("candidates")
        self.assertEqual(get.call_count,1)
        self.assertEqual(e.selection,"mock/model")
        e.command("refresh")
        self.assertEqual(get.call_count,2)
        self.assertIsNone(e.selection)
