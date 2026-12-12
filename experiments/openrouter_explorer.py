"""Read-only OpenRouter Explorer. Run from repository root as a module."""
import argparse
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from backend.config import read_key
from backend.llm.openrouter import get_json, key_summary, models_summary, ProviderError

VERSION = "0.1.1"
DEFAULT_KEY = "/opt/mcp-ine/private/openrouter.key"
HELP = """info | balance | models | refresh | search TEXT | candidates
model ID | select ID | next | prev | help | exit
Read-only: no ask, no inference, no budget reservations.
Catalog prices are indicative, not a quote or spending authorization."""

def emit(value):
    print(json.dumps(value, ensure_ascii=True, indent=2))

def per_million(value):
    return str(Decimal(value)*Decimal(1000000)) if value is not None else "?"

class Explorer:
    def __init__(self,key):
        self._key = key
        self.catalog = None
        self.fetched_at = None
        self.catalog_diagnostics = None
        self.selection = None
        self.view = []
        self.page = 0

    def load(self, refresh=False):
        if self.catalog is None or refresh:
            report = {}
            rows = models_summary(get_json("models", self._key), diagnostics=report)
            self.catalog = rows
            self.catalog_diagnostics = report
            self.fetched_at = datetime.now(timezone.utc).isoformat()
            self.selection = None
        return self.catalog

    def show(self):
        start = self.page*20
        if self.catalog_diagnostics and self.catalog_diagnostics["partial"]:
            print("WARNING: partial catalog")
            emit(self.catalog_diagnostics)
        print("Catalog entries: "+str(len(self.view))+" | page "+str(self.page+1))
        print("ID | context | tools | structured | USD/M input | USD/M output")
        for model in self.view[start:start+20]:
            p = model["pricing"]
            print(model["id"],model["context_length"],model["tools"],
                  model["structured_outputs"],per_million(p["prompt"]),
                  per_million(p["completion"]),sep=" | ")

    def command(self,line):
        cmd, _, arg = line.strip().partition(" ")
        arg = arg.strip()
        if not cmd:
            return True
        if cmd == "exit" and not arg:
            return False
        if cmd == "help" and not arg:
            print(HELP)
        elif cmd == "info" and not arg:
            emit({"version":VERSION,"mode":"read-only","inference_enabled":False,
                  "catalog_fetched_at":self.fetched_at,"selected_model":self.selection,
                  "catalog_diagnostics":self.catalog_diagnostics})
        elif cmd == "balance" and not arg:
            emit(key_summary(get_json("key", self._key)))
        elif cmd in ("models","refresh","search","candidates"):
            if (cmd=="search" and not arg) or (cmd!="search" and arg):
                print("Invalid arguments")
                return True
            rows = self.load(refresh=cmd=="refresh")
            self.view = [m for m in rows if (cmd!="search" or arg.casefold() in m["id"].casefold())
                         and (cmd!="candidates" or m["catalog_candidate"])]
            self.page = 0
            self.show()
        elif cmd in ("next","prev") and not arg:
            self.page = max(0,min(max(0,(len(self.view)-1)//20),
                                  self.page+(1 if cmd=="next" else -1)))
            self.show()
        elif cmd in ("model","select") and arg:
            row = next((m for m in self.load() if m["id"]==arg),None)
            if row is None:
                print("Model not found")
            else:
                if cmd=="select":
                    self.selection = row["id"]
                emit({"catalog_fetched_at":self.fetched_at,"selected_model":self.selection,
                      "model":row,"pricing_unit":"USD per token for prompt/completion",
                      "inference_enabled":False})
        else:
            print("Unknown or unavailable command. Use help.")
        return True

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    parser.add_argument("--key-file",default=DEFAULT_KEY,type=Path)
    args = parser.parse_args()
    try:
        explorer = Explorer(read_key(args.key_file))
    except (OSError,ValueError):
        print("ERROR: private key cannot be read")
        return 1
    print("OpenRouter Explorer "+VERSION+" | READ ONLY")
    print(HELP)
    while True:
        try:
            if not explorer.command(input("openrouter> ")):
                break
        except (EOFError,KeyboardInterrupt):
            print()
            break
        except ProviderError as exc:
            print("ERROR: "+str(exc))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
