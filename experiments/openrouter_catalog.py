"""Local catalog analysis and private exports. No network or credentials."""
import csv
import json
import os
from datetime import datetime, timezone
from fractions import Fraction
from decimal import Decimal
from pathlib import Path
from uuid import uuid4
from backend.config import private_directory
from backend.security.pricing import dollars
from backend.security.budget import BudgetDenied

def token_cost(model, input_tokens, output_tokens):
    try:
        p = model["pricing"]
        return input_tokens*dollars(p["prompt"])+output_tokens*dollars(p["completion"])
    except (BudgetDenied, KeyError):
        return None

def exact_text(value):
    if value is None:
        return None
    # Finite decimal fractions only, constructed from decimal prices and integers.
    n,d = value.numerator,value.denominator
    a=b=0
    while d%2==0:
        d//=2
        a+=1
    while d%5==0:
        d//=5
        b+=1
    if d!=1:
        raise ValueError("Nondecimal price")
    places=max(a,b)
    digits=str(n*2**(places-a)*5**(places-b)).zfill(places+1)
    return digits if not places else digits[:-places]+"."+digits[-places:]

def price_class(model):
    p=model["pricing"]
    try:
        i,o=dollars(p["prompt"]),dollars(p["completion"])
    except (BudgetDenied,KeyError):
        return "unknown"
    return "free" if i==o==0 else "paid"

def alias(model):
    identifier=model["id"]
    return identifier.startswith("~") or identifier.split(":")[0].endswith("-latest")

def estimate(model,i,o,calls=1):
    if any(type(x) is not int for x in (i,o,calls)) or not (1<=i<=16000 and 1<=o<=1500 and 1<=calls<=10):
        raise ValueError("Bounds: input 1..16000, output 1..1500, calls 1..10")
    cost=token_cost(model,i,o)
    return {"id":model["id"],"input_tokens":i,"output_tokens":o,"calls":calls,
            "token_cost_usd":exact_text(cost),
            "total_token_cost_usd":exact_text(cost*calls if cost is not None else None),
            "alias":alias(model),"price_class":price_class(model),
            "context_fits":None if model["context_length"] is None else i+o<=model["context_length"],
            "extra_charges_included":False,"spending_authorized":False}

def view_rows(rows, *, query="", candidates=False, price="all", stable=False,
              order="catalog", i=12000,o=1500):
    result=[m for m in rows if query.casefold() in m["id"].casefold()
            and (not candidates or m["catalog_candidate"])
            and (price=="all" or price_class(m)==price)
            and (not stable or not alias(m))]
    if order=="cost":
        def key(m):
            c=token_cost(m,i,o)
            return (c is None,c if c is not None else 0,m["id"])
        result.sort(key=key)
    elif order=="context":
        result.sort(key=lambda m:(m["context_length"] is None,-(m["context_length"] or 0),m["id"]))
    return result

def export_catalog(directory, rows, fetched_at, diagnostics, fmt, i, o):
    if fmt not in ("csv","json"):
        raise ValueError("Unknown format")
    directory=private_directory(directory)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path=directory / ("openrouter-catalog-"+stamp+"-"+uuid4().hex[:8]+"."+fmt)
    records=[{**m,**estimate(m,i,o)} for m in rows]
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"w",encoding="utf-8",newline="") as stream:
        if fmt=="json":
            json.dump({"catalog_fetched_at":fetched_at,"catalog_diagnostics":diagnostics,
                       "scope":"all accepted models","models":records},stream,ensure_ascii=True,indent=2)
        else:
            fields=["id","context_length","text","tools","structured_outputs","response_format",
                    "catalog_candidate","alias","price_class","input_tokens","output_tokens",
                    "prompt_usd_per_token","completion_usd_per_token","token_cost_usd",
                    "catalog_fetched_at","catalog_partial"]
            writer=csv.DictWriter(stream,fieldnames=fields)
            writer.writeheader()
            for row in records:
                item={k:row.get(k) for k in fields}
                # Protect spreadsheet applications against formula interpretation.
                if item["id"].startswith(("=","+","-","@")):
                    item["id"]="'"+item["id"]
                item.update(prompt_usd_per_token=row["pricing"]["prompt"],
                            completion_usd_per_token=row["pricing"]["completion"],
                            catalog_fetched_at=fetched_at,
                            catalog_partial=diagnostics["partial"])
                writer.writerow(item)
    return path
