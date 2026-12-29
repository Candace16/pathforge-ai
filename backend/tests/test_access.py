from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.api.deps import get_current_learner_id


def test_learner_access_boundaries():
    client = TestClient(app)
    other = str(uuid4())
    routes = [
        ("GET", f"/api/v1/learners/{other}", None),
        ("GET", f"/api/v1/learners/{other}/paths/current", None),
        ("GET", f"/api/v1/assessments?learner_id={other}", None),
        ("POST", "/api/v1/assistant/chat", {"message": "Hello", "learner_id": other}),
    ]
    for method, url, body in routes:
        assert client.request(method, url, json=body).status_code in (401, 403)
    app.dependency_overrides[get_current_learner_id] = uuid4
    try:
        for method, url, body in routes:
            assert client.request(method, url, json=body).status_code == 403
    finally:
        app.dependency_overrides.pop(get_current_learner_id)
