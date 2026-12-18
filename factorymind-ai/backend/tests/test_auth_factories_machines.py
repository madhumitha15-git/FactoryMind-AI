def register_and_login(client, email: str, password: str = "StrongPass123!", role: str = "maintenance_engineer", full_name: str = "Test Engineer"):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": password, "role": role},
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, reg.json()["user"]


def test_auth_register_login_me_and_rbac(client):
    headers, user = register_and_login(client, "eng1@factorymind.ai", role="maintenance_engineer")
    assert user["role"] == "maintenance_engineer"

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "eng1@factorymind.ai"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "eng1@factorymind.ai", "password": "StrongPass123!"},
    )
    assert login.status_code == 200
    assert "access_token" in login.json()

    # Invalid login rejected
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "eng1@factorymind.ai", "password": "WrongPassword"},
    )
    assert bad.status_code == 401

    # Viewer cannot inspect admin audit logs
    viewer_headers, _ = register_and_login(client, "viewer1@factorymind.ai", role="viewer")
    audit_resp = client.get("/api/v1/audit-logs", headers=viewer_headers)
    assert audit_resp.status_code == 403


def test_factory_and_machine_crud_and_factory_isolation(client):
    eng1_headers, _ = register_and_login(client, "owner1@factorymind.ai", role="maintenance_engineer")
    eng2_headers, _ = register_and_login(client, "owner2@factorymind.ai", role="maintenance_engineer")
    viewer_headers, _ = register_and_login(client, "viewer2@factorymind.ai", role="viewer")

    # Viewer cannot create factory
    v_create = client.post(
        "/api/v1/factories",
        json={"name": "Blocked Plant", "code": "BLK-01"},
        headers=viewer_headers,
    )
    assert v_create.status_code == 403

    # Engineer creates factory
    f_resp = client.post(
        "/api/v1/factories",
        json={
            "name": "Detroit Precision Plant",
            "code": "DET-01",
            "location": "Detroit, MI",
            "industry_type": "Automotive CNC",
            "is_shared": False,
        },
        headers=eng1_headers,
    )
    assert f_resp.status_code == 201, f_resp.text
    factory_id = f_resp.json()["id"]

    # Another engineer cannot access private factory
    denied = client.get(f"/api/v1/factories/{factory_id}", headers=eng2_headers)
    assert denied.status_code == 403

    # Register machine inside factory
    m_resp = client.post(
        "/api/v1/machines",
        json={
            "machine_code": "M-101",
            "name": "5-Axis CNC Mill Alpha",
            "factory_id": factory_id,
            "machine_type": "M",
            "description": "High-speed CNC milling center",
        },
        headers=eng1_headers,
    )
    assert m_resp.status_code == 201, m_resp.text
    machine_id = m_resp.json()["id"]

    # Update factory & machine
    upd_f = client.put(
        f"/api/v1/factories/{factory_id}",
        json={"location": "Detroit North Campus"},
        headers=eng1_headers,
    )
    assert upd_f.status_code == 200
    assert upd_f.json()["location"] == "Detroit North Campus"

    upd_m = client.put(
        f"/api/v1/machines/{machine_id}",
        json={"description": "Updated description"},
        headers=eng1_headers,
    )
    assert upd_m.status_code == 200
    assert upd_m.json()["description"] == "Updated description"

    # Factory list includes stats
    list_f = client.get("/api/v1/factories", headers=eng1_headers)
    assert list_f.status_code == 200
    assert list_f.json()["items"][0]["stats"]["total_machines"] == 1
