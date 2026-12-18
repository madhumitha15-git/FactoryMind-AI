from tests.test_auth_factories_machines import register_and_login


def test_websocket_maintenance_and_insufficient_rag_evidence(client):
    headers, _ = register_and_login(client, "maint@factorymind.ai")
    f = client.post(
        "/api/v1/factories",
        json={"name": "Seattle Aerospace", "code": "SEA-01"},
        headers=headers,
    ).json()
    m = client.post(
        "/api/v1/machines",
        json={"machine_code": "M-505", "name": "Mill Omega", "factory_id": f["id"], "machine_type": "H"},
        headers=headers,
    ).json()

    # Log a maintenance record
    rec = client.post(
        "/api/v1/maintenance/records",
        json={
            "machine_id": m["id"],
            "maintenance_type": "preventive",
            "title": "Quarterly coolant & spindle check",
            "description": "Verified coolant concentration and cleaned heat exchanger fins.",
            "actions_taken": "Replaced cabinet intake mesh filter",
            "outcome": "completed",
            "downtime_hours": 1.5,
        },
        headers=headers,
    )
    assert rec.status_code == 201, rec.text
    assert rec.json()["title"] == "Quarterly coolant & spindle check"

    # Search empty knowledge base -> must report insufficient evidence clearly
    search = client.post(
        "/api/v1/knowledge/search",
        json={"query": "quantum turbine calibration", "factory_id": f["id"]},
        headers=headers,
    )
    assert search.status_code == 200
    assert search.json()["evidence_sufficient"] is False
    assert "insufficient evidence" in search.json()["answer"].lower()

    # WebSocket ping/pong health check
    with client.websocket_connect("/ws") as ws:
        ws.send_text("ping")
        reply = ws.receive_text()
        assert "pong" in reply
