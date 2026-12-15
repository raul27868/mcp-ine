"""OpenRouter Explorer: read-only metadata or explicit offline simulation."""
import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from backend.config import read_key
from backend.llm.openrouter import get_json, key_summary, models_summary, ProviderError, MODEL_ID
from experiments.openrouter_catalog import estimate, view_rows, export_catalog
from backend.llm.openrouter_endpoints import endpoint_summary
from experiments.terminal_editor import CommandHistory, TerminalEditor, MAX_LINE
from experiments import openrouter_session

VERSION = "0.4.0"
DEFAULT_KEY = "/opt/mcp-ine/private/openrouter.key"
COMMANDS = ("info","balance","models","refresh","search","candidates","model","select",
            "next","prev","page","sort","filter","compare","estimate","export",
            "providers","provider","pricing","credit","dry-run","help","exit")
HELP = """info | balance | models | refresh | search TEXT | candidates
model ID | select ID | compare ID1 ID2 ...
sort cost|context|catalog | filter free|paid|unknown|all
filter stable|aliases-all | page N | page size N | next | prev
estimate INPUT OUTPUT [CALLS] | export csv|json | help | exit
providers [MODEL_ID] | provider TAG | pricing | credit | dry-run
Provider commands use selected model by default; fresh metadata, no routing or dispatch.
models resets filters/order; search and candidates combine with current filters.
estimate uses selected model (if any), and sets token assumptions for cost sorting.
Export: all accepted catalog rows, private directory, no key/account information.
Free = advertised zero input/output prices, not guaranteed free.
Read-only: no ask, no inference, no budget reservations.
Use --simulate for offline ask, dry-run, stats and save (no key or network).
Catalog prices are indicative, not a quote or spending authorization."""

def emit(value):
    print(json.dumps(value, ensure_ascii=True, indent=2))

def per_million(value):
    return str(Decimal(value)*Decimal(1000000)) if value is not None else "?"

def complete(line,cursor,models):
    if cursor!=len(line):
        return []
    if not any(c.isspace() for c in line):
        return [c for c in COMMANDS if c.startswith(line)]
    cmd,_,tail=line.partition(" ")
    if cmd in ("model","select","compare","providers"):
        head,sep,last=tail.rpartition(" ")
        prefix=cmd+" "+(head+sep if sep else "")
        return [prefix+m for m in sorted(models) if MODEL_ID.fullmatch(m) and m.startswith(last)]
    options={"sort":["cost","context","catalog"],"filter":["free","paid","unknown","all","stable","aliases-all"],
             "export":["csv","json"],"page":["size"]}
    return [cmd+" "+x for x in options.get(cmd,[]) if x.startswith(tail)]

class Explorer:
    def __init__(self,key,export_dir=None):
        self._key = key
        self.export_dir = Path(export_dir) if export_dir is not None else Path(DEFAULT_KEY).parent
        self.catalog = None
        self.fetched_at = None
        self.catalog_diagnostics = None
        self.selection = None
        self.view = []
        self.page = 0
        self.page_size = 20
        self.query=""
        self.candidates_only=False
        self.price="all"
        self.stable=False
        self.order="catalog"
        self.i,self.o=12000,1500

    def load(self, refresh=False):
        if self.catalog is None or refresh:
            report = {}
            rows = models_summary(get_json("models", self._key), diagnostics=report)
            self.catalog = rows
            self.catalog_diagnostics = report
            self.fetched_at = datetime.now(timezone.utc).isoformat()
            self.selection = None
        return self.catalog

    def update_view(self):
        self.view=view_rows(self.load(),query=self.query,candidates=self.candidates_only,
                            price=self.price,stable=self.stable,order=self.order,i=self.i,o=self.o)
        self.page=0

    def show(self):
        start = self.page*self.page_size
        if self.catalog_diagnostics and self.catalog_diagnostics["partial"]:
            print("WARNING: partial catalog")
            emit(self.catalog_diagnostics)
        pages=max(1,(len(self.view)+self.page_size-1)//self.page_size)
        print(f"Catalog entries: {len(self.view)} | page {self.page+1}/{pages} | size {self.page_size}")
        print(f"Filter: {self.price}, candidates={self.candidates_only}, non-alias={self.stable}, sort={self.order}")
        print(f"Token estimate: {self.i}+{self.o}; USD, excludes additional charges")
        print("ID | context | tools | structured | USD/M input | USD/M output | USD estimate | alias")
        for model in self.view[start:start+self.page_size]:
            p = model["pricing"]
            e=estimate(model,self.i,self.o)
            print(model["id"],model["context_length"],model["tools"],
                  model["structured_outputs"],per_million(p["prompt"]),
                  per_million(p["completion"]),e["token_cost_usd"] if e["token_cost_usd"] is not None else "?",
                  e["alias"],sep=" | ")

    def find(self,identifier):
        row=next((m for m in self.load() if m["id"]==identifier),None)
        if row is None:
            raise ValueError("Model not found")
        return row

    def routes(self, identifier=None):
        identifier = identifier or self.selection
        if not identifier:
            raise ValueError("Select a model first")
        self.find(identifier)
        return endpoint_summary(get_json("endpoints", self._key, model_id=identifier), identifier)

    def route_prices(self, report):
        # Only prompt/completion, no implied maximum or zero additional charges.
        return [{**route, "estimate": estimate(
                    {"id": report["model_id"], "pricing": route["pricing"],
                     "context_length": route["context_length"]}, self.i, self.o)}
                for route in report["endpoints"]]

    def credit(self):
        return {"fetched_at": datetime.now(timezone.utc).isoformat(),
                **key_summary(get_json("key", self._key)),
                "account_credit_verified": False, "spending_authorized": False}

    def command(self,line):
        if len(line)>MAX_LINE:
            raise ValueError("Command too long")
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
                  "catalog_diagnostics":self.catalog_diagnostics,"view_count":len(self.view),
                  "page_size":self.page_size,"sort":self.order,"price_filter":self.price,
                  "non_alias_only":self.stable,"candidates_only":self.candidates_only})
        elif cmd == "balance" and not arg:
            emit(key_summary(get_json("key", self._key)))
        elif cmd=="credit" and not arg:
            emit(self.credit())
        elif cmd=="providers":
            emit(self.routes(arg or None))
        elif cmd=="provider" and arg:
            report=self.routes()
            route=next((r for r in report["endpoints"] if r["tag"]==arg),None)
            if route is None:
                raise ValueError("Provider tag not found or ambiguous")
            emit({**report, "displayed":1, "endpoints":[route]})
        elif cmd=="pricing" and not arg:
            report=self.routes()
            emit({**report,"endpoints":self.route_prices(report)})
        elif cmd=="dry-run" and not arg:
            report=self.routes()
            emit({"mode":"read-only metadata preview","model_id":report["model_id"],
                  "routes":{**report,"endpoints":self.route_prices(report)},
                  "credit":self.credit(),"inference_enabled":False,
                  "spending_authorized":False,"reservation_created":False,
                  "blocked_reasons":["account_credit_unverified","maximum_cost_unverified",
                                     "inference_disabled"]})
        elif cmd in ("models","refresh","search","candidates"):
            if (cmd=="search" and not arg) or (cmd!="search" and arg):
                print("Invalid arguments")
                return True
            self.load(refresh=cmd=="refresh")
            if cmd=="models":
                self.query,self.candidates_only,self.price,self.stable,self.order="",False,"all",False,"catalog"
            elif cmd=="search":
                self.query=arg
            elif cmd=="candidates":
                self.candidates_only=True
            self.update_view()
            self.show()
        elif cmd=="sort" and arg in ("cost","context","catalog"):
            self.order=arg
            self.update_view()
            self.show()
        elif cmd=="filter" and arg in ("free","paid","unknown","all","stable","aliases-all"):
            if arg in ("stable","aliases-all"):
                self.stable=arg=="stable"
            else:
                self.price=arg
            self.update_view()
            self.show()
        elif cmd in ("next","prev") and not arg:
            self.page = max(0,min(max(0,(len(self.view)-1)//self.page_size),
                                  self.page+(1 if cmd=="next" else -1)))
            self.show()
        elif cmd=="page":
            parts=arg.split()
            if len(parts)==2 and parts[0]=="size":
                size=int(parts[1])
                if not 1<=size<=100:
                    raise ValueError("Page size: 1..100")
                self.page_size,self.page=size,0
            elif len(parts)==1:
                page=int(parts[0])
                if not 1<=page<=max(1,(len(self.view)+self.page_size-1)//self.page_size):
                    raise ValueError("Page outside range")
                self.page=page-1
            else:
                raise ValueError("Use page N or page size N")
            self.show()
        elif cmd in ("model","select") and arg:
            row=self.find(arg)
            if cmd=="select":
                self.selection=row["id"]
            emit({"catalog_fetched_at":self.fetched_at,"selected_model":self.selection,
                  "model":row,"estimate":estimate(row,self.i,self.o),
                  "pricing_unit":"USD per token for prompt/completion",
                  "inference_enabled":False})
        elif cmd=="compare":
            ids=arg.split()
            if not 2<=len(ids)<=10 or len(set(ids))!=len(ids):
                raise ValueError("Compare 2..10 distinct model IDs")
            emit({"catalog_fetched_at":self.fetched_at,"models":[
                {"model":m,"estimate":estimate(m,self.i,self.o)} for m in map(self.find,ids)]})
        elif cmd=="estimate":
            parts=arg.split()
            if len(parts) not in (2,3):
                raise ValueError("Use estimate INPUT OUTPUT [CALLS]")
            i,o=map(int,parts[:2])
            calls=int(parts[2]) if len(parts)==3 else 1
            if not (1<=i<=16000 and 1<=o<=1500 and 1<=calls<=10):
                raise ValueError("Bounds: input 1..16000, output 1..1500, calls 1..10")
            self.i,self.o=i,o
            self.update_view()
            if self.selection:
                emit(estimate(self.find(self.selection),i,o,calls))
            else:
                emit({"input_tokens":i,"output_tokens":o,"calls":calls,
                      "models":[estimate(m,i,o,calls) for m in self.view[:self.page_size]],
                      "displayed":min(len(self.view),self.page_size),"total":len(self.view)})
        elif cmd=="export" and arg in ("csv","json"):
            rows=self.load()
            path=export_catalog(self.export_dir,rows,self.fetched_at,self.catalog_diagnostics,arg,self.i,self.o)
            print("Exported "+str(len(rows))+" accepted models: "+path.name)
        else:
            print("Unknown or unavailable command. Use help.")
        return True

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    parser.add_argument("--key-file",default=DEFAULT_KEY,type=Path)
    parser.add_argument("--export-dir",type=Path)
    parser.add_argument("--basic-input",action="store_true")
    parser.add_argument("--simulate", action="store_true", help="Offline simulation; never reads a key or accesses the network")
    args = parser.parse_args()
    if args.simulate:
        try:
            explorer = openrouter_session.SimulationConsole(
                args.export_dir or Path(DEFAULT_KEY).parent, VERSION)
        except (OSError,ValueError):
            print("ERROR: simulation cannot be initialized")
            return 1
        help_text = openrouter_session.HELP
        prompt, mode, completion = "mock> ", "OFFLINE SIMULATION", openrouter_session.complete
        models = lambda: []
    else:
        try:
            explorer = Explorer(read_key(args.key_file),args.export_dir or args.key_file.parent)
        except (OSError,ValueError):
            print("ERROR: private key cannot be read")
            return 1
        help_text = HELP
        prompt, mode, completion = "openrouter> ", "READ ONLY", complete
        models = lambda:[m["id"] for m in explorer.catalog or []]
    try:
        print("OpenRouter Explorer "+VERSION+" | "+mode)
        print(help_text)
        interactive=sys.stdin.isatty() and sys.stdout.isatty() and not args.basic_input
        history = openrouter_session.SimulationHistory() if args.simulate else CommandHistory()
        editor=TerminalEditor(history,models,complete=completion) if interactive else None
        while True:
            try:
                line=asyncio.run(editor.read(prompt)) if interactive else input(prompt)
                if not explorer.command(line):
                    break
            except (EOFError,KeyboardInterrupt):
                print()
                break
            except ProviderError as exc:
                print("ERROR: "+str(exc))
            except (ValueError,OSError):
                print("ERROR: invalid arguments or private export unavailable")
    finally:
        if args.simulate:
            explorer.close()
    return 0

if __name__=="__main__":
    raise SystemExit(main())

