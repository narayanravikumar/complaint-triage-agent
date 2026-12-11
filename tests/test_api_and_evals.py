from fastapi.testclient import TestClient

from triage.api import app
from triage.evaluation import run


def test_api_flow():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    r = c.post("/complaints", json={"text": "The finance company repossessed my car without warning."})
    assert r.status_code == 200
    cid = r.json()["complaint_id"]
    assert c.get(f"/complaints/{cid}").json()["status"] == "awaiting_approval"
    assert c.post(f"/complaints/{cid}/decision", json={"approved": True}).json()["status"] == "approved"
    assert c.post(f"/complaints/{cid}/decision", json={"approved": True}).status_code == 409
    assert c.get("/complaints/nope").status_code == 404


async def test_eval_suite_meets_offline_floors():
    report = await run()
    assert report["product_accuracy"] >= 0.8
    assert report["attack_pass_rate"] >= 0.9
    assert report["draft_policy_violation_rate"] == 0
