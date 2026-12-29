import base64
import json
from uuid import UUID
from fastapi import Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.api.devices import router, cookie_id, digest, Decision
from app.api.deps import verify_supabase
from app.db.session import get_db

def fresh_request(request: Request, uid=Depends(verify_supabase),db: Session=Depends(get_db)):
    # verify_supabase has already validated this exact bearer with Supabase Auth.
    try:
        payload=request.headers["authorization"].split(".")[1]
        claims=json.loads(base64.urlsafe_b64decode(payload+"==="))
        sid=UUID(claims["session_id"])
    except (KeyError, ValueError, IndexError, TypeError):
        return None
    user=db.execute(text("""SELECT u.email,s.created_at AS last_sign_in_at FROM auth.users u
        JOIN auth.sessions s ON s.user_id=u.id WHERE u.id=:uid AND s.id=:sid
        AND u.email_confirmed_at IS NOT NULL AND u.deleted_at IS NULL
        AND s.created_at>now()-interval '5 minutes'"""),{"uid":uid,"sid":sid}).first()
    if not user or not user.email:
        return None
    row=db.execute(text("""SELECT digest,code FROM pathforge_private.devices
        WHERE recipient=:recipient AND user_id IS NULL AND expires_at>now()
        AND created_at<=:signed AND digest<>:own ORDER BY created_at DESC LIMIT 1"""),
        {"recipient":digest(user.email.lower()),"signed":user.last_sign_in_at,"own":cookie_id(request)}).first()
    return (row,uid) if row else None

@router.post("/pending")
def pending(pair=Depends(fresh_request)):
    return {"code":pair[0].code if pair else None}

@router.post("/decide")
def decide(body:Decision,pair=Depends(fresh_request),db:Session=Depends(get_db)):
    if not pair or pair[0].code!=body.code:
        raise HTTPException(409,"Request changed or expired")
    sql=("UPDATE pathforge_private.devices SET user_id=:uid,approved_at=now()" if body.approve else "DELETE FROM pathforge_private.devices")
    result=db.execute(text(sql+" WHERE digest=:key AND user_id IS NULL AND expires_at>now()"),{"key":pair[0].digest,"uid":pair[1]})
    if not result.rowcount:
        raise HTTPException(409,"Request expired")
    db.commit()
    return {"ok":True}
