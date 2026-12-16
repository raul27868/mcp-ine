"""D.1 wire protocol: an injected connection factory only; no live entry point."""
from contextlib import contextmanager
import hashlib
import http.client
import json
import re
import signal
from time import monotonic
from urllib.parse import quote

from backend.agent.llm_adapter import Prepared, MAX_REQUEST_BYTES, MAX_RESPONSE_BYTES, _parse
from backend.agent.contracts import ContractError
from backend.llm.openrouter import HOST, ProviderError

VERSION = "0.1.2"
MAX_TIMEOUT = 15
MAX_LOOKUPS = 3


class HTTPStatus(ProviderError):
    def __init__(self,status):
        super().__init__("http_status")
        self.status=status


def generation_id(value):
    if type(value) is not str or re.fullmatch(r"gen-[A-Za-z0-9_-]{1,200}",value) is None:
        raise ProviderError("invalid_generation_id")
    return value


@contextmanager
def wall_deadline(seconds):
    # Linux main-thread deadline in addition to connection/socket timeout.
    if signal.getitimer(signal.ITIMER_REAL)!=(0.0,0.0):
        raise ProviderError("existing_process_timer")
    previous=signal.getsignal(signal.SIGALRM)
    def expired(signum,frame):
        raise TimeoutError("deadline")
    signal.signal(signal.SIGALRM,expired)
    try:
        signal.setitimer(signal.ITIMER_REAL,seconds)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,previous)


def wire_body(prepared, route):
    """Fixed structured-mode policy; return exactly the bytes to hash and send."""
    if type(prepared) is not Prepared or prepared.mode != "structured":
        raise ProviderError("structured_required")
    body = _parse(prepared.body_json)
    expected = {"only": [route.provider_route], "order": [route.provider_route],
                "allow_fallbacks": False, "require_parameters": True}
    if (body.get("model") != route.requested_model or body.get("provider") != expected
            or body.get("stream") is not False or body.get("reasoning") != {"enabled": False}
            or type(body.get("max_tokens")) is not int or body["max_tokens"] != 1500
            or "response_format" not in body or set(body) !=
            {"model","provider","stream","reasoning","max_tokens","response_format","messages"}):
        raise ProviderError("wire_policy_mismatch")
    # Provisional historical rate ceilings USD/M tokens; not total bill limits.
    body["provider"]["max_price"] = {"prompt": 0.03, "completion": 0.20}
    raw = json.dumps(body, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")
    if len(raw) > MAX_REQUEST_BYTES:
        raise ProviderError("wire_size_limit")
    return raw


class StageHTTP:
    """One POST per instance, only GET retries on 404 for its own generation.

    Caller owns durable reservation and final dispatch guard. No real factory
    or key reader is supplied in D.1. Response bytes remain unmodified.
    """
    def __init__(self, *, factory, key, deadline, digest, pause):
        if type(key) is not str or not key or len(key)>4096 or any(not 33<=ord(c)<=126 for c in key):
            raise ProviderError("credential_format")
        self.factory, self.key, self.deadline, self.digest = factory,key,deadline,digest
        self.pause = pause
        self.attempted = False
        self.identifier = None
        self.lookups = 0

    def _time_left(self):
        left = min(MAX_TIMEOUT, self.deadline-monotonic())
        if left <= 0:
            raise ProviderError("query_deadline")
        return left

    def _exchange(self, method, path, body=None):
        headers={"Authorization":"Bearer "+self.key,"Accept":"application/json","Accept-Encoding":"identity"}
        if body is not None:
            headers["Content-Type"]="application/json"
        conn=None
        try:
            timeout=self._time_left()
            with wall_deadline(timeout):
                conn=self.factory(HOST,timeout=timeout)
                conn.request(method,path,body=body,headers=headers)
                with conn.getresponse() as response:
                    if response.status != 200:
                        raise HTTPStatus(response.status)
                    if response.getheader("Content-Encoding","identity").lower()!="identity":
                        raise ProviderError("encoding")
                    if response.getheader("Content-Type","").split(";")[0].strip().lower()!="application/json":
                        raise ProviderError("content_type")
                    data=bytearray()
                    while True:
                        self._time_left()
                        chunk=response.read1(min(65536,MAX_RESPONSE_BYTES+1-len(data)))
                        if not chunk:
                            break
                        data.extend(chunk)
                        if len(data)>MAX_RESPONSE_BYTES:
                            raise ProviderError("response_size")
                    self._time_left()
                raw=data.decode("utf-8")
                parsed=_parse(raw)
                if type(parsed) is not dict:
                    raise ProviderError("response_shape")
                return raw,parsed
        except (OSError,ValueError,TypeError,UnicodeError,ContractError,http.client.HTTPException,RecursionError):
            raise ProviderError("protocol_failure") from None
        finally:
            if conn is not None:
                try:
                    conn.close()
                except (OSError,http.client.HTTPException):
                    raise ProviderError("connection_close_failed") from None

    def post_once(self, body):
        if self.attempted:
            raise ProviderError("post_already_attempted")
        self.attempted=True
        if type(body) is not bytes or hashlib.sha256(body).hexdigest()!=self.digest:
            raise ProviderError("request_digest_mismatch")
        raw,parsed=self._exchange("POST","/api/v1/chat/completions",body)
        self.identifier=generation_id(parsed.get("id"))
        return raw,parsed

    lookup_delays=(2,2)

    def generation(self):
        identifier=generation_id(self.identifier)
        if self.lookups:
            raise ProviderError("lookup_already_attempted")
        attempts=len(self.lookup_delays)+1
        for attempt in range(attempts):
            self.lookups+=1
            try:
                return self._exchange("GET","/api/v1/generation?id="+quote(identifier,safe=""))[1]
            except HTTPStatus as exc:
                if exc.status!=404 or attempt+1==attempts:
                    raise
                # A lookup is read-only; a POST never repeats, regardless of fault.
                delay=self.lookup_delays[attempt]
                if self.deadline-monotonic()<=delay:
                    raise ProviderError("query_deadline")
                self.pause(delay)


def verified_connection(host, *, timeout):
    """D.2 production-capable TLS factory; D.2 has no POST caller wired to it."""
    import os
    import ssl
    if host != HOST or type(timeout) not in (int,float) or not 0 < timeout <= MAX_TIMEOUT:
        raise ProviderError("unsafe_connection_target")
    # Python's ssl.create_default_context may honor SSLKEYLOGFILE.
    if os.environ.get("SSLKEYLOGFILE"):
        raise ProviderError("unsafe_tls_configuration")
    context = ssl.create_default_context()
    if context.verify_mode != ssl.CERT_REQUIRED or not context.check_hostname:
        raise ProviderError("unsafe_tls_context")
    return http.client.HTTPSConnection(HOST, timeout=timeout, context=context)
