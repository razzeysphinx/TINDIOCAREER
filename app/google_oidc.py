"""Google OIDC authorization-code adapter with server-side PKCE and one-time state.

Uses only fixed Google endpoints and verified issuer/subject mapping. No userinfo
or offline access requested; provider tokens are never retained. Not a public
deployment entry point. Real provider configuration is an operator gate.
"""
import base64,hashlib,hmac,json,re,time
from dataclasses import dataclass
from urllib.parse import urlencode,urlsplit
import jwt
from .auth_preview import Auth,Denied,token,digest,CHALLENGE_SECONDS,ABSOLUTE_SECONDS,IDLE_SECONDS
from .integration_http import request_json,IntegrationError

ISSUER="https://accounts.google.com"
AUTHORIZE=ISSUER+"/o/oauth2/v2/auth"
TOKEN="https://oauth2.googleapis.com/token"
JWKS="https://www.googleapis.com/oauth2/v3/certs"

@dataclass(frozen=True)
class GoogleConfig:
    origin:str
    client_id:str
    client_secret:str
    def __post_init__(self):
        u=urlsplit(self.origin)
        if u.scheme!="https" or not u.hostname or u.username or u.password or u.path or u.query or u.fragment:
            raise ValueError("Configure an exact HTTPS origin without a trailing slash.")
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,250}\.apps\.googleusercontent\.com",self.client_id):
            raise ValueError("Configure a Google OAuth web client ID.")
        if not 8<=len(self.client_secret)<=512 or any(c.isspace() for c in self.client_secret):
            raise ValueError("Configure Google OAuth client secret.")
    @property
    def redirect_uri(self): return self.origin+"/auth/google/callback"

class GoogleAuth(Auth):
    def __init__(self,conn,config,request=request_json):
        if not conn.autocommit or conn.info.user!="career_auth":
            raise ValueError("Restricted authentication role required.")
        self.conn=conn; self.config=config; self.request=request

    def begin(self):
        cookie,state,nonce,verifier=token(),token(),token(),token()
        challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode().rstrip("=")
        with self.conn.transaction():
            # Bound outstanding challenges; global pending cap is not a full abuse limiter.
            self.conn.execute("SELECT pg_advisory_xact_lock(70126005)")
            self.conn.execute("DELETE FROM career.oidc_challenges WHERE expires_at<=now()")
            if self.conn.execute("SELECT count(*) FROM career.oidc_challenges").fetchone()[0]>=100:
                raise Denied("Login capacity reached")
            self.conn.execute("""INSERT INTO career.oidc_challenges(digest,state_digest,nonce,verifier,expires_at)
              VALUES(%s,%s,%s,%s,now()+%s*interval '1 second')""",
              (digest(cookie),digest(state),nonce,verifier,CHALLENGE_SECONDS))
        return cookie,AUTHORIZE+"?"+urlencode({"client_id":self.config.client_id,"redirect_uri":self.config.redirect_uri,
            "response_type":"code","scope":"openid","state":state,"nonce":nonce,"code_challenge":challenge,
            "code_challenge_method":"S256","access_type":"online"})

    def verify(self,id_token,nonce):
        if not isinstance(id_token,str) or len(id_token)>16384: raise Denied("Invalid ID token")
        try:
            header=jwt.get_unverified_header(id_token)
            kid=header.get("kid")
            if header.get("alg")!="RS256" or not isinstance(kid,str) or not 1<=len(kid)<=200:
                raise Denied("Unexpected token header")
            keys=self.request(JWKS).get("keys")
            if not isinstance(keys,list) or len(keys)>50: raise Denied("Invalid signing keys")
            matched=[k for k in keys if isinstance(k,dict) and k.get("kid")==kid and k.get("kty")=="RSA"
                     and k.get("alg","RS256")=="RS256" and k.get("use","sig")=="sig"]
            if len(matched)!=1: raise Denied("Signing key not available")
            key=jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(matched[0]))
            if key.key_size<2048: raise Denied("Weak signing key")
            claims=jwt.decode(id_token,key,algorithms=["RS256"],issuer=[ISSUER,"accounts.google.com"],audience=self.config.client_id,
              options={"require":["iss","sub","aud","exp","iat","nonce"],"strict_aud":True},leeway=10)
            now=time.time()
            sub=claims["sub"]
            if (not isinstance(sub,str) or not sub.isascii() or not 1<=len(sub)<=255
                or type(claims["iat"]) is not int or type(claims["exp"]) is not int
                or claims["iat"]<now-CHALLENGE_SECONDS or claims["exp"]<=now
                or not 0<claims["exp"]-claims["iat"]<=7200
                or claims.get("azp",self.config.client_id)!=self.config.client_id
                or not isinstance(claims["nonce"],str) or not hmac.compare_digest(claims["nonce"].encode(),nonce.encode())):
                raise Denied("Invalid identity claims")
            return sub
        except (jwt.PyJWTError,IntegrationError,ValueError,TypeError,UnicodeError,AttributeError) as exc:
            raise Denied("Identity validation failed") from None

    def finish(self,cookie,state,code,previous=None):
        # Only the verified browser's challenge can be consumed. Never retry an exchanged code.
        if not isinstance(code,str) or not 1<=len(code)<=4096 or any(ord(c)<33 or ord(c)>126 for c in code):
            raise Denied("Invalid authorization code")
        row=self.conn.execute("""DELETE FROM career.oidc_challenges WHERE digest=%s AND state_digest=%s
            AND expires_at>now() RETURNING nonce,verifier""",(digest(cookie),digest(state))).fetchone()
        if not row: raise Denied("Invalid or expired login challenge")
        try:
            response=self.request(TOKEN,data=urlencode({"code":code,"client_id":self.config.client_id,
              "client_secret":self.config.client_secret,"redirect_uri":self.config.redirect_uri,
              "grant_type":"authorization_code","code_verifier":row[1]}).encode(),
              headers={"Content-Type":"application/x-www-form-urlencoded"})
            sub=self.verify(response.get("id_token"),row[0])
        except (IntegrationError,AttributeError): raise Denied("Authorization exchange failed") from None
        raw,csrf=token(),token()
        with self.conn.transaction():
            account=self.conn.execute("SELECT user_id FROM career.auth_identities WHERE issuer=%s AND subject=%s",(ISSUER,sub)).fetchone()
            if not account: raise Denied("Account not provisioned")
            if previous:
                try: old=digest(previous)
                except Denied: old=None
                if old: self.conn.execute("DELETE FROM career.auth_sessions WHERE digest=%s",(old,))
            self.conn.execute("DELETE FROM career.auth_sessions WHERE expires_at<=now() OR last_seen<=now()-%s*interval '1 second'",(IDLE_SECONDS,))
            self.conn.execute("""INSERT INTO career.auth_sessions(digest,user_id,csrf_digest,expires_at)
                VALUES(%s,%s,%s,now()+%s*interval '1 second')""",(digest(raw),account[0],digest(csrf),ABSOLUTE_SECONDS))
        return raw,csrf
