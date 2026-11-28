"""Auth0 access tokens: verified only when AUTH0_DOMAIN and AUTH0_AUDIENCE are set."""
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app import auth
from app.main import create_app
from app.settings import ApiSettings

DOMAIN, AUD = "rodi-test.eu.auth0.com", "https://api.rodi.vision"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeJWKS:
    def get_signing_key_from_jwt(self, token):
        return type("K", (), {"key": KEY.public_key()})()


def token(key=KEY, alg="RS256", **over):
    claims = {"sub": "google-oauth2|123", "iss": f"https://{DOMAIN}/", "aud": AUD,
              "exp": int(time.time()) + 600, "iat": int(time.time()), "permissions": [],
              "https://rodi.vision/name": "Laia Recepción"}
    claims.update(over)
    return jwt.encode(claims, key if alg == "RS256" else "x" * 32, algorithm=alg)


@pytest.fixture
def secured(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "jwks_client", lambda domain: FakeJWKS())
    s = ApiSettings(_env_file=None, db_path=tmp_path / "r.db", media_dir=tmp_path / "m", auth0_domain=DOMAIN, auth0_audience=AUD)
    with TestClient(create_app(s)) as c:
        yield c


def h(t):
    return {"Authorization": f"Bearer {t}"}


def test_no_token_is_401(secured):
    r = secured.get("/api/inspections")
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"


def test_valid_token_passes(secured):
    assert secured.post("/api/inspections", json={"plate": "1"}, headers=h(token())).status_code == 200


@pytest.mark.parametrize("bad", [
    {"aud": "https://other"}, {"iss": "https://evil.auth0.com/"}, {"exp": int(time.time()) - 10},
])
def test_wrong_claims_are_401(secured, bad):
    assert secured.get("/api/inspections", headers=h(token(**bad))).status_code == 401


def test_wrong_signature_and_hs256_are_401(secured):
    assert secured.get("/api/inspections", headers=h(token(key=OTHER))).status_code == 401
    assert secured.get("/api/inspections", headers=h(token(alg="HS256"))).status_code == 401


def test_customer_report_and_media_stay_public(secured, jpeg_bytes):
    i = secured.post("/api/inspections", json={"plate": "1"}, headers=h(token())).json()["id"]
    d = secured.post(f"/api/inspections/{i}/damages", json={"zone": "hood", "type": "dent"}, headers=h(token())).json()
    m = secured.post(f"/api/damages/{d['id']}/photo", files={"file": ("d.jpg", jpeg_bytes, "image/jpeg")},
                     headers=h(token())).json()["overview_media_id"]
    assert secured.get(f"/api/inspections/{i}/report").status_code == 200
    assert secured.get(f"/api/media/{m}").status_code == 200
    assert secured.get(f"/api/inspections/{i}/intake").status_code == 401  # workshop sheet: staff only
    assert secured.get(f"/api/inspections/{i}/intake", headers=h(token())).status_code == 200


def test_dashboard_needs_the_manager_permission(secured):
    assert secured.get("/api/dashboard/today", headers=h(token())).status_code == 403
    ok = token(permissions=["read:dashboard"])
    assert secured.get("/api/dashboard/today", headers=h(ok)).status_code == 200


def test_health_is_public(secured):
    assert secured.get("/api/health").status_code == 200


def test_auth_off_without_settings(client):
    assert client.get("/api/inspections").status_code == 200
    assert client.get("/api/dashboard/today").status_code == 200


def test_inspection_records_who_did_it(secured):
    t = token(permissions=["read:dashboard"])
    i = secured.post("/api/inspections", json={"plate": "1"}, headers=h(t)).json()
    assert i["created_by_name"] == "Laia Recepción"
    assert "Recepción: Laia Recepción" in secured.get(f"/api/inspections/{i['id']}/intake", headers=h(t)).text
    row = secured.get("/api/dashboard/today", headers=h(t)).json()["inspections"][0]
    assert row["created_by_name"] == "Laia Recepción"


def test_name_falls_back_to_email(secured):
    t = token(**{"https://rodi.vision/name": None, "email": "laia@taller.es"})
    assert secured.post("/api/inspections", json={"plate": "1"}, headers=h(t)).json()["created_by_name"] == "laia@taller.es"


def test_without_auth_nobody_is_recorded(client):
    assert client.post("/api/inspections", json={"plate": "1"}).json()["created_by_name"] is None


def test_old_database_gets_the_new_columns(tmp_path):
    import sqlite3

    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE inspection (id VARCHAR PRIMARY KEY, plate VARCHAR, phase VARCHAR, parent_id VARCHAR, "
                "created_at DATETIME, status VARCHAR, make_model VARCHAR, colour VARCHAR, km INTEGER, "
                "order_no VARCHAR, customer VARCHAR, centre VARCHAR)")
    con.commit()
    con.close()
    with TestClient(create_app(ApiSettings(_env_file=None, db_path=db, media_dir=tmp_path / "m"))) as c:
        assert c.post("/api/inspections", json={"plate": "1"}).status_code == 200
    cols = {r[1] for r in sqlite3.connect(db).execute("PRAGMA table_info(inspection)")}
    assert {"created_by", "created_by_name"} <= cols


def test_rejection_reason_is_logged_without_the_token(secured, caplog):
    bad = token(aud="https://other")
    secured.get("/api/inspections", headers=h(bad))
    assert "audience" in caplog.text.lower() and "https://other" in caplog.text and bad not in caplog.text
