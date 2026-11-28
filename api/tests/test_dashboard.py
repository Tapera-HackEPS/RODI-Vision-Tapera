from datetime import date


def _seed(client):
    a = client.post("/api/inspections", json={"plate": "AAA"}).json()["id"]
    client.put(f"/api/inspections/{a}/tyres/RL", json={"depth_inner": 1.2, "depth_centre": 1.5, "depth_outer": 1.4})
    client.put(f"/api/inspections/{a}/tyres/RR", json={"depth_inner": 3.5, "depth_centre": 3.6, "depth_outer": 3.4})
    client.put(f"/api/inspections/{a}/tyres/FL", json={"depth_inner": 7, "depth_centre": 7, "depth_outer": 7})
    client.post(f"/api/inspections/{a}/damages", json={"zone": "hood", "type": "dent"})
    b = client.post("/api/inspections", json={"plate": "BBB"}).json()["id"]
    client.put(f"/api/inspections/{b}/tyres/FR", json={"depth_inner": 2.5, "depth_centre": 2.5, "depth_outer": 2.5})
    client.post(f"/api/inspections/{b}/damages", json={"zone": "hood", "type": "scratch", "status": "pending"})
    client.post(f"/api/inspections/{b}/damages", json={"zone": "rear_bumper", "type": "chip"})
    return a, b


def test_dashboard_today(client):
    a, b = _seed(client)
    d = client.get("/api/dashboard/today").json()
    assert d["kpis"] == {"inspections": 2, "tyres_replace_or_illegal": 2, "tyres_plan": 1,
                         "damages": 3, "pending_damages": 1}
    assert [(l["plate"], l["position"], l["light"]) for l in d["leads"]] == [
        ("AAA", "RL", "ILLEGAL"), ("BBB", "FR", "REPLACE"), ("AAA", "RR", "PLAN")]
    assert d["heatmap"] == {"hood": 2, "rear_bumper": 1}
    rows = {r["plate"]: r for r in d["inspections"]}
    assert rows["AAA"]["worst_light"] == "ILLEGAL" and rows["BBB"]["damage_count"] == 2
    assert d["inspections"][0]["plate"] == "BBB"  # newest first


def test_dashboard_other_day_is_empty(client):
    _seed(client)
    d = client.get("/api/dashboard/today", params={"date": "2020-01-01"}).json()
    assert d["kpis"]["inspections"] == 0 and d["leads"] == [] and d["heatmap"] == {}
    assert d["date"] == "2020-01-01"


def test_dashboard_default_date_is_today(client):
    assert client.get("/api/dashboard/today").json()["date"] == date.today().isoformat()
