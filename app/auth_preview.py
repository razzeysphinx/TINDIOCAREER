"""Synthetic-only authentication experiment; NOT an OIDC authorization-code client.

A real provider integration must exchange a code server-side with PKCE and validate
discovery/JWKS. This module only verifies signed ID tokens from a pinned test key.
No provider tokens are retained. Not imported by the existing local web app.
"""
import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from uuid import UUID
import jwt

ISSUER="https://synthetic.invalid"
CLIENT="tindio-career-ci"
CHALLENGE_SECONDS=300
ABSOLUTE_SECONDS=8*3600
IDLE_SECONDS=30*60

class Denied(Exception):
    pass

def token():
    return secrets.token_urlsafe(32)

def digest(value):
    if not isinstance(value,str) or not 40<=len(value)<=128 or not value.isascii():
        raise Denied("Invalid credential")
    return hashlib.sha256(value.encode("ascii")).digest()

@dataclass(frozen=True)
class Session:
    user_id: UUID
    digest: bytes
    csrf_digest: bytes

class Auth:
    def __init__(self,conn,public_key):
        if conn.info.host!="127.0.0.1" or conn.info.port!=5432 or conn.info.dbname!="career_test" or conn.info.user!="career_auth" or not conn.autocommit:
            raise ValueError("Synthetic auth requires disposable test role and database")
        self.conn=conn
        self.key=public_key

    def begin(self):
        cookie,state,nonce=token(),token(),token()
        with self.conn.transaction():
            self.conn.execute("DELETE FROM career.login_challenges WHERE expires_at<=now()")
            self.conn.execute("INSERT INTO career.login_challenges(digest,state_digest,nonce,expires_at) VALUES(%s,%s,%s,now()+%s*interval '1 second')",
                (digest(cookie),digest(state),nonce,CHALLENGE_SECONDS))
        return cookie,state,nonce

    def verify(self,id_token,nonce):
        if not isinstance(id_token,str) or len(id_token)>16384:
            raise Denied("Invalid identity token")
        try:
            claims=jwt.decode(id_token,self.key,algorithms=["RS256"],issuer=ISSUER,audience=CLIENT,
                options={"require":["iss","sub","aud","exp","iat","nonce"],"strict_aud":True},leeway=10)
            if (not isinstance(claims["sub"],str) or not 1<=len(claims["sub"])<=255
                or not claims["sub"].isascii()
                or type(claims["exp"]) is not int or type(claims["iat"]) is not int
                or claims["exp"]<=time.time() or claims["iat"]<time.time()-CHALLENGE_SECONDS
                or claims["exp"]<=claims["iat"] or claims["exp"]-claims["iat"]>3600
                or claims.get("azp",CLIENT)!=CLIENT
                or not isinstance(claims["nonce"],str)
                or not hmac.compare_digest(claims["nonce"].encode(),nonce.encode())):
                raise Denied("Invalid identity claims")
            return claims["sub"]
        except (jwt.PyJWTError,ValueError,TypeError,UnicodeError) as exc:
            raise Denied("Invalid identity token") from exc

    def finish(self,cookie,state,id_token,previous=None):
        # Consume a matching challenge once, even if signature/identity fails.
        row=self.conn.execute("""DELETE FROM career.login_challenges
          WHERE digest=%s AND state_digest=%s AND expires_at>now() RETURNING nonce""",
          (digest(cookie),digest(state))).fetchone()
        if not row: raise Denied("Invalid or expired login challenge")
        subject=self.verify(id_token,row[0])
        raw,csrf=token(),token()
        with self.conn.transaction():
            account=self.conn.execute("SELECT user_id FROM career.auth_identities WHERE issuer=%s AND subject=%s",(ISSUER,subject)).fetchone()
            if not account: raise Denied("Account not provisioned")
            if previous:
                try: previous_digest=digest(previous)
                except Denied: previous_digest=None
                if previous_digest:
                    self.conn.execute("DELETE FROM career.auth_sessions WHERE digest=%s",(previous_digest,))
            self.conn.execute("DELETE FROM career.auth_sessions WHERE expires_at<=now() OR last_seen<=now()-%s*interval '1 second'",(IDLE_SECONDS,))
            self.conn.execute("""INSERT INTO career.auth_sessions(digest,user_id,csrf_digest,expires_at)
              VALUES(%s,%s,%s,now()+%s*interval '1 second')""",(digest(raw),account[0],digest(csrf),ABSOLUTE_SECONDS))
        return raw,csrf

    def session(self,raw):
        hashed=digest(raw)
        row=self.conn.execute("""UPDATE career.auth_sessions SET last_seen=now()
          WHERE digest=%s AND expires_at>now() AND last_seen>now()-%s*interval '1 second'
          RETURNING user_id,csrf_digest""",(hashed,IDLE_SECONDS)).fetchone()
        if not row: raise Denied("Session invalid or expired")
        return Session(row[0],hashed,bytes(row[1]))

    def require_csrf(self,session,value):
        if not hmac.compare_digest(session.csrf_digest,digest(value)):
            raise Denied("Invalid CSRF token")

    def logout(self,session):
        self.conn.execute("DELETE FROM career.auth_sessions WHERE digest=%s",(session.digest,))
