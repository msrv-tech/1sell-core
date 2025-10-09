import yaml


def test_alerts_yaml_loads():
    with open("alerts/prometheus/alerts.yml", "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    assert data and "groups" in data
    names = {r["alert"] for g in data["groups"] for r in g.get("rules", [])}
    assert {"APIHighErrorRate", "APIP95LatencyHigh"}.issubset(names)


