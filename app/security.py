"""Local-only defense in depth. Not production authentication or tenant isolation."""
import asyncio
import base64
import binascii
import hmac
import ipaddress
import os
import time
from urllib.parse import urlsplit
from starlette.responses import PlainTextResponse

MAX_BODY=6*1024*1024
MAX_FAILURES=8
WINDOW=60
HEADERS={
 b"cache-control":b"no-store",b"referrer-policy":b"same-origin",
 b"x-content-type-options":b"nosniff",b"x-frame-options":b"DENY",
 b"permissions-policy":b"camera=(), microphone=(), geolocation=()",
}

class LocalSecurity:
    def __init__(self,app):
        self.app=app
        self.failures=0
        self.window=time.monotonic()

    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":
            return await self.app(scope,receive,send)
        async def secure_send(message):
            if message["type"]=="http.response.start":
                headers=[(k,v) for k,v in message.get("headers",[]) if k.lower() not in HEADERS]
                message={**message,"headers":headers+list(HEADERS.items())}
            await send(message)
        async def reject(status,detail,headers=None):
            await PlainTextResponse(detail,status_code=status,headers=headers)(scope,receive,secure_send)
        headers={}
        for k,v in scope["headers"]:
            if k in (b"host",b"origin",b"authorization",b"content-length") and k in headers:
                return await reject(400,"Duplicate security-sensitive header.")
            headers[k]=v
        host=headers.get(b"host",b"").decode("latin1")
        try:
            url=urlsplit("http://"+host)
            if url.hostname not in ("localhost","127.0.0.1","testserver") or url.username or url.password or url.path or url.query or url.fragment:
                return await reject(400,"Local host required.")
            _=url.port
        except ValueError:
            return await reject(400,"Invalid host.")
        # Reject non-loopback peers, even when a remote caller spoofs Host.
        # TestClient is a synthetic in-process transport, not a network peer.
        client=(scope.get("client") or ("",0))[0]
        try: local=ipaddress.ip_address(client).is_loopback
        except ValueError: local=client=="testclient" and url.hostname=="testserver"
        if not local: return await reject(403,"Loopback access required.")
        # Protected mode explicitly fails closed without an adequate secret.
        mode=os.getenv("CAREER_MODE","development")
        if mode not in ("development","protected-local"):
            return await reject(503,"Unsupported deployment mode. Public hosting is disabled.")
        if headers.get(b"sec-fetch-site",b"").lower() in (b"cross-site",b"same-site"):
            return await reject(403,"Cross-origin request blocked.")
        origin=headers.get(b"origin")
        if origin is not None and origin.decode("latin1")!=f'{scope["scheme"]}://{host}':
            return await reject(403,"Cross-origin request blocked.")
        if mode=="protected-local":
            password=os.getenv("CAREER_LOCAL_PASSWORD","")
            if len(password)<20 or len(password)>256:
                return await reject(503,"Local access protection is not configured.")
            now=time.monotonic()
            if now-self.window>=WINDOW:
                self.window=now; self.failures=0
            if self.failures>=MAX_FAILURES:
                return await reject(429,"Too many failed authentication attempts.",{"Retry-After":str(max(1,int(WINDOW-(now-self.window))+1))})
            try:
                scheme,value=headers.get(b"authorization",b"").split(b" ",1)
                supplied=base64.b64decode(value,validate=True) if scheme.lower()==b"basic" and len(value)<=1024 else b""
            except (ValueError,binascii.Error): supplied=b""
            if not hmac.compare_digest(supplied,("owner:"+password).encode("utf-8")):
                # A normal unauthenticated browser challenge does not consume a failed-password slot.
                if b"authorization" in headers: self.failures+=1
                return await reject(401,"Local owner authentication required.",{"WWW-Authenticate":'Basic realm="Tindio Career local", charset="UTF-8"'})
        if scope["method"] in ("POST","PUT","PATCH","DELETE"):
            length=headers.get(b"content-length")
            if length is not None:
                if not length.isdigit(): return await reject(400,"Invalid content length.")
                if len(length)>9 or int(length)>MAX_BODY: return await reject(413,"Request exceeds 6 MiB.")
            # Bound the actual stream, including requests without Content-Length,
            # before FastAPI/Starlette parses multipart or URL-encoded input.
            data=bytearray()
            try:
                async with asyncio.timeout(15):
                    while True:
                        part=await receive()
                        if part["type"]=="http.disconnect": return
                        data.extend(part.get("body",b""))
                        if len(data)>MAX_BODY: return await reject(413,"Request exceeds 6 MiB.")
                        if not part.get("more_body",False): break
            except TimeoutError:
                return await reject(408,"Request body timed out.")
            if length is not None and len(data)!=int(length):
                return await reject(400,"Content length mismatch.")
            sent=False
            async def replay():
                nonlocal sent
                if not sent:
                    sent=True
                    return {"type":"http.request","body":bytes(data),"more_body":False}
                return await receive()
            return await self.app(scope,replay,secure_send)
        return await self.app(scope,receive,secure_send)
