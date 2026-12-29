"""Only opaque host cookies identify a paired browser. Never transfer Supabase tokens."""
from hashlib import sha256
from secrets import token_urlsafe, randbelow
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.db.session import get_db

COOKIE = "__Host-pathforge-device"
ORIGIN = "https://pathforge-hcl-live.vercel.app"
TTL = 86400

def digest(value):
    return sha256(value.encode()).hexdigest()

def cookie_id(request):
    return digest(request.cookies.get(COOKIE, ""))

def same_origin(request: Request, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    if request.headers.get("origin") != ORIGIN or request.headers.get("X-PathForge") != "1":
        raise HTTPException(403, "Invalid device request")

def set_cookie(response, secret, duration):
    response.set_cookie(COOKIE, secret, max_age=duration, secure=True, httponly=True, samesite="strict", path="/")

def linked_user(request, db):
    if not request.cookies.get(COOKIE) or request.headers.get("X-PathForge") != "1":
        return None
    if request.headers.get("origin", ORIGIN) != ORIGIN or request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
        return None
    return db.execute(text("""
      SELECT u.id FROM pathforge_private.devices d JOIN auth.users u ON u.id=d.user_id
      WHERE d.digest=:key AND d.code IS NULL AND d.expires_at>now()
      AND u.email_confirmed_at IS NOT NULL AND u.deleted_at IS NULL
      AND (u.banned_until IS NULL OR u.banned_until<now())

    """), {"key":cookie_id(request)}).scalar_one_or_none()

router = APIRouter(prefix="/devices", dependencies=[Depends(same_origin)])

class Pair(BaseModel):
    email: str = Field(min_length=3,max_length=254,pattern=r"^[^@\s]+@[^@\s]+$")

class Decision(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")
    approve: bool

@router.post("/start")
def start(body: Pair, request: Request, response: Response, db: Session=Depends(get_db)):
    recipient = digest(body.email.strip().lower())
    secret = token_urlsafe(32)
    code = f"{randbelow(1000000):06d}"
    db.execute(text("DELETE FROM pathforge_private.devices WHERE expires_at<=now() OR digest=:old"),{"old":cookie_id(request)})
    # Bound unauthenticated writes even for requests using different addresses.
    if db.execute(text("SELECT count(*) FROM pathforge_private.devices WHERE code IS NOT NULL")).scalar() >= 500:
        raise HTTPException(429, "Try again later")
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:recipient))"),{"recipient":recipient})
    count = db.execute(text("SELECT count(*) FROM pathforge_private.devices WHERE recipient=:recipient AND code IS NOT NULL"),{"recipient":recipient}).scalar()
    if count >= 3:
        raise HTTPException(429, "Too many pending devices")
    db.execute(text("INSERT INTO pathforge_private.devices(digest,recipient,code) VALUES (:key,:recipient,:code)"),
               {"key":digest(secret),"recipient":recipient,"code":code})
    db.commit()
    set_cookie(response,secret,300)
    return {"code":code}

@router.post("/status")
def status(request: Request,response: Response,db: Session=Depends(get_db)):
    if not request.cookies.get(COOKIE):
        return {"state":"absent"}
    key=cookie_id(request)
    row=db.execute(text("SELECT code,user_id FROM pathforge_private.devices WHERE digest=:key AND expires_at>now() FOR UPDATE"),{"key":key}).first()
    if not row:
        return {"state":"absent"}
    if row.user_id is None:
        return {"state":"waiting","code":row.code}
    if row.code is not None:
        secret=token_urlsafe(32)
        db.execute(text("UPDATE pathforge_private.devices SET digest=:new,code=NULL,expires_at=now()+interval '24 hours' WHERE digest=:key"),{"new":digest(secret),"key":key})
        db.commit()
        set_cookie(response,secret,TTL)
        uid=row.user_id
    else:
        uid=linked_user(request,db)
    return {"state":"active","id":str(uid)} if uid else {"state":"absent"}

@router.post("/logout")
def logout(request: Request,response: Response,db: Session=Depends(get_db)):
    db.execute(text("DELETE FROM pathforge_private.devices WHERE digest=:key"),{"key":cookie_id(request)})
    db.commit()
    set_cookie(response,"",0)
    return {"ok":True}

