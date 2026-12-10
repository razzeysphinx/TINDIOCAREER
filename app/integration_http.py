"""Bounded JSON HTTPS requests for fixed operator-selected integration endpoints."""
import json
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,ProxyHandler,HTTPRedirectHandler
from urllib.error import URLError,HTTPError

class IntegrationError(ValueError):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def request_json(url,*,data=None,headers=None,timeout=15,limit=1024*1024):
    u=urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.username or u.password or u.fragment or u.port not in (None,443):
        raise IntegrationError("Invalid integration endpoint")
    req=Request(url,data=data,headers={"Accept":"application/json",**(headers or {})},method="POST" if data is not None else "GET")
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=timeout) as response:
            if response.status!=200: raise IntegrationError("Integration returned a non-success status")
            raw=response.read(limit+1)
            if len(raw)>limit: raise IntegrationError("Integration response too large")
            obj=json.loads(raw)
            if not isinstance(obj,dict): raise IntegrationError("Invalid integration response")
            return obj
    except (HTTPError,URLError,OSError,ValueError) as exc:
        if isinstance(exc,HTTPError): exc.close()
        # Do not include endpoint, body, credentials or provider errors in logs.
        raise IntegrationError("Integration request failed; no automatic retry") from None
