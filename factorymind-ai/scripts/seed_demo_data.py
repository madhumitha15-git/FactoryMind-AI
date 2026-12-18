"""Seed initial demo factory, machines, AI4I sample ingestion, and knowledge manuals via REST API."""

import os
from pathlib import Path
import sys

import requests

API_BASE = os.environ.get("API_BASE_URL", "http://localhost:8000/api/v1")
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    email = os.environ.get("DEMO_EMAIL", "engineer@factorymind.ai")
    password = os.environ.get("DEMO_PASSWORD", "FactoryMind123!")

    print(f"Registering/logging in {email} at {API_BASE}...")
    resp = requests.post(
        f"{API_BASE}/auth/register",
        json={
            "email": email,
            "full_name": "Demo Reliability Engineer",
            "password": password,
            "role": "admin",
        },
        timeout=15,
    )
    if resp.status_code == 409:
        resp = requests.post(
            f"{API_BASE}/auth/login",
            json={"email": email, "password": password},
            timeout=15,
        )
    resp.raise_for_status()
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create Factory
    f_resp = requests.post(
        f"{API_BASE}/factories",
        json={
            "name": "Detroit Precision Machining Plant",
            "code": "DET-01",
            "location": "Detroit, MI",
            "industry_type": "Automotive CNC Machining",
            "description": "Primary production facility monitored by FactoryMind AI",
            "is_shared": True,
        },
        headers=headers,
        timeout=15,
    )
    if f_resp.status_code == 409:
        factory_id = requests.get(f"{API_BASE}/factories", headers=headers, timeout=15).json()["items"][0]["id"]
    else:
        f_resp.raise_for_status()
        factory_id = f_resp.json()["id"]

    # 2. Register Machines
    machine_specs = [
        ("M-101", "5-Axis CNC Spindle Alpha", "M", "Primary high-speed precision spindle"),
        ("M-102", "Heavy Alloy Lathe Beta", "H", "Heavy-duty alloy turning center"),
        ("M-103", "Automated Mill Gamma", "L", "High-throughput milling unit"),
    ]
    machine_ids = []
    for code, name, mtype, desc in machine_specs:
        m_resp = requests.post(
            f"{API_BASE}/machines",
            json={
                "machine_code": code,
                "name": name,
                "factory_id": factory_id,
                "machine_type": mtype,
                "description": desc,
            },
            headers=headers,
            timeout=15,
        )
        if m_resp.status_code == 201:
            machine_ids.append(m_resp.json()["id"])

    if not machine_ids:
        machine_ids = [
            m["id"]
            for m in requests.get(f"{API_BASE}/machines?factory_id={factory_id}", headers=headers, timeout=15).json()["items"]
        ]

    # 3. Upload sample AI4I CSV rows to the first machine
    dataset_path = PROJECT_ROOT / "ml" / "datasets" / "ai4i2020.csv"
    if dataset_path.exists() and machine_ids:
        sample_lines = dataset_path.read_text(encoding="utf-8").splitlines()[:251]
        sample_bytes = "\n".join(sample_lines).encode("utf-8")
        up = requests.post(
            f"{API_BASE}/ingestion/upload",
            data={"factory_id": str(factory_id), "machine_id": str(machine_ids[0])},
            files={"file": ("ai4i_sample_250.csv", sample_bytes, "text/csv")},
            headers=headers,
            timeout=60,
        )
        print("CSV Ingestion:", up.status_code, up.json().get("message"))

        requests.post(f"{API_BASE}/predictions/failure", json={"machine_id": machine_ids[0]}, headers=headers, timeout=30)
        requests.post(f"{API_BASE}/predictions/anomaly", json={"machine_id": machine_ids[0]}, headers=headers, timeout=30)

    # 4. Upload sample knowledge base manuals
    kb_files = [
        ("CNC Spindle & Torque Maintenance Manual", "M", PROJECT_ROOT / "knowledge_base/manuals/cnc_spindle_torque_manual.md"),
        ("Thermal & Heat Dissipation SOP", "M", PROJECT_ROOT / "knowledge_base/sops/thermal_dissipation_sop.md"),
        ("Power & Tool Wear Troubleshooting Guide", "L", PROJECT_ROOT / "knowledge_base/troubleshooting/power_and_toolwear_guide.md"),
    ]
    for title, mtype, fpath in kb_files:
        if fpath.exists():
            k_resp = requests.post(
                f"{API_BASE}/knowledge/upload",
                data={"title": title, "factory_id": str(factory_id), "machine_type": mtype, "document_version": "1.0"},
                files={"file": (fpath.name, fpath.read_bytes(), "text/markdown")},
                headers=headers,
                timeout=60,
            )
            print(f"Knowledge Upload [{title}]: {k_resp.status_code}")

    print("Demo seeding complete!")


if __name__ == "__main__":
    main()
