from tests.test_auth_factories_machines import register_and_login


def test_hybrid_rag_langgraph_investigation_hitl_and_copilot(client):
    headers, _ = register_and_login(client, "lead@factorymind.ai")
    f = client.post(
        "/api/v1/factories",
        json={"name": "Chicago Rotor Works", "code": "CHI-01"},
        headers=headers,
    ).json()
    m = client.post(
        "/api/v1/machines",
        json={"machine_code": "M-303", "name": "Spindle Unit 3", "factory_id": f["id"], "machine_type": "M"},
        headers=headers,
    ).json()

    # Ingest a high-risk telemetry reading via REST endpoint
    r = client.post(
        "/api/v1/ingestion/rest",
        json={
            "machine_id": m["id"],
            "product_type": "M",
            "air_temperature_k": 302.0,
            "process_temperature_k": 309.5,
            "rotational_speed_rpm": 1240.0,
            "torque_nm": 65.0,
            "tool_wear_min": 212.0,
            "is_simulated": False,
        },
        headers=headers,
    )
    assert r.status_code == 201, r.text

    # Upload technical manual to Hybrid RAG (Qdrant + BM25)
    manual_md = (
        b"# CNC Spindle Torque Manual\n\n"
        b"### Page 1\n"
        b"Excessive torque above 55 Nm combined with tool wear over 200 minutes triggers Overstrain Failure (OSF). "
        b"Required tools: calibrated torque wrench, dial indicator, replacement carbide cutting inserts.\n"
    )

    kb_up = client.post(
        "/api/v1/knowledge/upload",
        data={
            "title": "CNC Spindle Torque Manual",
            "factory_id": str(f["id"]),
            "machine_type": "M",
            "document_version": "2.1",
        },
        files={"file": ("spindle_manual.md", manual_md, "text/markdown")},
        headers=headers,
    )
    assert kb_up.status_code == 201, kb_up.text
    doc_id = kb_up.json()["id"]
    assert kb_up.json()["indexing_status"] == "indexed"
    assert kb_up.json()["chunk_count"] >= 1

    # Hybrid RAG search (Qdrant + BM25 + RRF + Reranker)
    search = client.post(
        "/api/v1/knowledge/search",
        json={"query": "torque overstrain cutting inserts", "factory_id": f["id"], "top_k": 3},
        headers=headers,
    )
    assert search.status_code == 200, search.text
    assert search.json()["evidence_sufficient"] is True
    assert len(search.json()["citations"]) >= 1

    # Start LangGraph 10-node investigation -> pauses at Human-in-the-Loop approval
    inv = client.post(
        "/api/v1/investigations",
        json={
            "machine_id": m["id"],
            "trigger_reason": "Excessive torque and tool wear alert",
            "user_notes": "Inspect spindle bearing and cutting inserts",
        },
        headers=headers,
    )
    assert inv.status_code == 201, inv.text
    inv_data = inv.json()
    assert inv_data["status"] == "awaiting_approval"
    assert inv_data["evidence_sufficient"] is True
    assert inv_data["maintenance_plan"] is not None
    assert inv_data["approval_request"]["status"] == "pending"
    assert len(inv_data["citations"]) >= 1

    # Approve with engineer comments & modifications -> resumes LangGraph finalization
    app_resp = client.post(
        f"/api/v1/investigations/{inv_data['id']}/approve",
        json={
            "comments": "Approved for immediate shift-end insert replacement.",
            "modified_urgency": "immediate",
        },
        headers=headers,
    )
    assert app_resp.status_code == 200, app_resp.text
    assert app_resp.json()["status"] == "completed"
    assert app_resp.json()["approval_request"]["status"] == "modified"
    assert app_resp.json()["maintenance_plan"]["urgency"] == "immediate"

    # AI Maintenance Copilot with tool calling & persisted conversation
    chat = client.post(
        "/api/v1/copilot/chat",
        json={
            "message": "Why is this machine high risk and what does the manual recommend for torque?",
            "machine_id": m["id"],
        },
        headers=headers,
    )
    assert chat.status_code == 200, chat.text
    assert len(chat.json()["tools_used"]) >= 2
    conv_id = chat.json()["conversation_id"]

    conv_detail = client.get(f"/api/v1/copilot/conversations/{conv_id}", headers=headers)
    assert conv_detail.status_code == 200
    assert len(conv_detail.json()["messages"]) == 2

    # Simulated telemetry endpoint explicitly marks is_simulated=True
    sim = client.post(
        "/api/v1/telemetry/simulate",
        json={"machine_id": m["id"], "mode": "high_torque_drift"},
        headers=headers,
    )
    assert sim.status_code == 200
    assert sim.json()["is_simulated"] is True

    # Delete knowledge document cleanly removes it
    del_doc = client.delete(f"/api/v1/knowledge/documents/{doc_id}", headers=headers)
    assert del_doc.status_code == 200
