"""Small allowlisted projection of untrusted provider metadata; no raw text."""
import re

VERSION="0.1.0"


def label(value, *, model=False):
    pattern=(r"[A-Za-z0-9][A-Za-z0-9._-]{0,100}/[A-Za-z0-9][A-Za-z0-9._:+@-]{0,180}"
             if model else r"[A-Za-z0-9][A-Za-z0-9 ._/-]{0,100}")
    if type(value) is str and not value.lower().startswith(("sk-","bearer ")) and re.fullmatch(pattern,value):
        return value
    return None


def counter(data,key):
    if key not in data:
        return {"state":"absent","value":None}
    value=data[key]
    if value is None:
        return {"state":"null","value":None}
    if type(value) is int and 0<=value<=10**9:
        return {"state":"zero" if value==0 else "positive","value":value}
    return {"state":"invalid","value":None}


def completion_summary(body):
    """No ID, messages, credentials, raw body, cost or tool calls."""
    data=body if type(body) is dict else {}
    usage=data.get("usage")
    usage=usage if type(usage) is dict else {}
    return {"model":label(data.get("model"),model=True),"provider":label(data.get("provider")),
            "usage":{k:counter(usage,k) for k in ("prompt_tokens","completion_tokens","total_tokens")}}
