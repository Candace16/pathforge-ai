"""Exercise two independent browser cookie jars on a disposable database."""
import base64, json
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app
from app.api.devices import ORIGIN, COOKIE
from app.api.deps import verify_supabase
from app.db.session import engine

@pytest.mark.skipif(engine.url.port != 55447,reason="Needs disposable local auth fixture")
@pytest.mark.parametrize("originator,approver,choice",[
    ("Laptop","Phone","allow"),("Phone","Laptop","allow"),
    ("Phone","Laptop","deny"),("Laptop","Phone","expire")])
def test_pairing(originator,approver,choice):
    uid,sid=uuid4(),uuid4()
    email=f"{uid}@example.invalid"
    prefix="/api/v1/devices/"
    def browser(label):
        return TestClient(app,base_url=ORIGIN,headers={"Origin":ORIGIN,"X-PathForge":"1","User-Agent":label})
    a,b=browser(originator),browser(approver)
    r=a.post(prefix+"start",json={"email":email})
    assert r.status_code==200,r.text
    assert "HttpOnly" in r.headers["set-cookie"] and "Secure" in r.headers["set-cookie"]
    code=r.json()["code"]
    assert a.post(prefix+"status").json()["state"]=="waiting"
    assert b.post(prefix+"status").json()["state"]=="absent"
    assert a.get("/api/v1/learners/me").status_code==401
    assert b.post(prefix+"decide",json={"code":code,"approve":True}).status_code in (401,403)
    with engine.begin() as conn:
        conn.execute(text("insert into auth.users(id,email,email_confirmed_at) values (:u,:e,now())"),{"u":uid,"e":email})
        conn.execute(text("insert into auth.sessions(id,user_id) values (:s,:u)"),{"s":sid,"u":uid})
        conn.execute(text("insert into profiles(id,user_id,display_name) values (:p,:u,'Test')"),{"p":uuid4(),"u":uid})
    claims=base64.urlsafe_b64encode(json.dumps({"session_id":str(sid)}).encode()).decode()
    b.headers["authorization"]="Bearer mock."+claims+".fixture"
    app.dependency_overrides[verify_supabase]=lambda:uid
    try:
        assert b.post(prefix+"pending").json()["code"]==code
        if choice=="expire":
            with engine.begin() as c:
                c.execute(text("update pathforge_private.devices set expires_at=now() where code=:code"),{"code":code})
        data={"code":code,"approve":choice=="allow"}
        result=b.post(prefix+"decide",json=data)
        assert result.status_code==(409 if choice=="expire" else 200)
        assert b.post(prefix+"decide",json=data).status_code==409
        before=a.cookies.get(COOKIE)
        state=a.post(prefix+"status").json()
        if choice=="allow":
            assert state=={"state":"active","id":str(uid)}
            assert a.cookies.get(COOKIE)!=before
            assert a.get("/api/v1/learners/me").json()["profile"]["user_id"]==str(uid)
            assert a.post(prefix+"status").json()==state
            assert a.post(prefix+"logout").status_code==200
        else:
            assert state["state"]=="absent"
        assert a.get("/api/v1/learners/me").status_code==401
    finally:
        app.dependency_overrides.pop(verify_supabase)
