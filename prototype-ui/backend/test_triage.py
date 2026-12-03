"""Automated acceptance tests for Case Intelligence & Precedent Finder."""

from fastapi.testclient import TestClient

from main import app


client = TestClient(app)


def test_health_and_repositories():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert len(data["repositories"]) == 4
    assert data["total_records"] >= 12


def test_scenario_1_historical_bug_playbook_and_active_peer():
    """Acceptance Scenarios 1 & 2: 80% batch stall on v4.2 -> CASE-9088, BUG-3312, PB-109, CASE-8840."""
    res = client.post(
        "/api/triage",
        json={
            "ticket_id": "CASE-9104",
            "severity": "Severity 2 (High)",
            "problem_statement": (
                "Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs "
                "stall at 80% with a timeout warning, even though CPU and memory look normal."
            ),
        },
    )
    assert res.status_code == 200
    b = res.json()
    assert b["signals"]["component"] == "Gateway"
    assert b["signals"]["version"] == "v4.2"
    assert b["is_novel_or_low_confidence"] is False
    assert b["has_active_peer_incident"] is True

    ids = [m["record_id"] for m in b["matches"]]
    assert "CASE-9088" in ids
    assert "BUG-3312" in ids
    assert "PB-109" in ids
    assert "CASE-8840" in ids

    # Verify top matches have high confidence and PB-109 steps are grounded
    pb109 = next(m for m in b["matches"] if m["record_id"] == "PB-109")
    assert pb109["confidence_score"] >= 80
    assert any("gw-admin metrics" in step for step in pb109["extracted_steps"])

    # Verify unverified CASE-8102 if returned is down-ranked below confirmed fixes
    case8840 = next(m for m in b["matches"] if m["record_id"] == "CASE-8840")
    if "CASE-8102" in ids:
        case8102 = next(m for m in b["matches"] if m["record_id"] == "CASE-8102")
        assert case8102["confidence_score"] < case8840["confidence_score"]


def test_scenario_2_version_drift_guardrail():
    """Acceptance Scenario 3a: v4.2 customer asking about v4.0 JVM G1GC flag."""
    res = client.post(
        "/api/triage",
        json={
            "ticket_id": "CASE-9109",
            "severity": "Severity 3 (Medium)",
            "problem_statement": (
                "Our gateway nodes on v4.2 are experiencing slow batch exports. A colleague "
                "mentioned an old JVM G1GC flag fix from v4.0—should we apply that?"
            ),
        },
    )
    assert res.status_code == 200
    b = res.json()
    assert b["signals"]["component"] == "Gateway"
    assert b["signals"]["version"] == "v4.2"
    assert b["has_version_drift_warning"] is True

    outdated = [m for m in b["matches"] if m["version_compatibility"] == "Version Mismatch / Outdated"]
    assert len(outdated) >= 1
    assert any(m["record_id"] in ("PB-084", "CASE-7412", "BUG-2811") for m in outdated)
    assert any("DO NOT" in step or "REJECT" in step for step in b["recommended_action_plan"])


def test_scenario_3_novel_issue_guardrail():
    """Acceptance Scenario 3b: v4.3-beta FIPS-140 ERR_KEM_HYBRID_UNSUPPORTED -> Novel fallback PB-001."""
    res = client.post(
        "/api/triage",
        json={
            "ticket_id": "CASE-9115",
            "severity": "Severity 2 (High)",
            "problem_statement": (
                "After enabling FIPS-140 kernel mode on Ubuntu 24.04 with Gateway v4.3-beta, "
                "webhook TLS handshakes drop with 'ERR_KEM_HYBRID_UNSUPPORTED'."
            ),
        },
    )
    assert res.status_code == 200
    b = res.json()
    assert b["signals"]["component"] == "Gateway"
    assert b["signals"]["version"] == "v4.3-beta"
    assert "ERR_KEM_HYBRID_UNSUPPORTED" in b["signals"]["error_signatures"]
    assert b["is_novel_or_low_confidence"] is True

    ids = [m["record_id"] for m in b["matches"]]
    assert "PB-001" in ids
    assert "BUG-3312" not in ids  # Must NOT falsely match v4.2 batch stall bug


def test_scenario_4_vocabulary_gap_reporting_export():
    """Vocabulary gap: plain-language 'Reports hang on export' maps to Reporting-Engine."""
    res = client.post(
        "/api/triage",
        json={
            "ticket_id": "CASE-9118",
            "severity": "Severity 3 (Medium)",
            "problem_statement": "Reports hang on export after yesterday's update on Reporting-Engine v4.1.",
        },
    )
    assert res.status_code == 200
    b = res.json()
    assert b["signals"]["component"] == "Reporting-Engine"
    ids = [m["record_id"] for m in b["matches"]]
    assert "PB-092" in ids
    assert "CASE-8615" in ids


def test_feedback_loop_and_ui_serving():
    fb_res = client.post(
        "/api/feedback",
        json={
            "ticket_id": "CASE-9104",
            "record_id": "PB-109",
            "action": "helpful",
        },
    )
    assert fb_res.status_code == 200
    assert fb_res.json()["record_id"] == "PB-109"

    logs = client.get("/api/feedback").json()
    assert len(logs) >= 1

    ui_res = client.get("/")
    assert ui_res.status_code == 200
    assert "Case Precedent Finder" in ui_res.text

    for asset in ("/styles.css", "/app.js", "/local_engine.js", "/brand.js"):
        assert client.get(asset).status_code == 200
    # Only static assets from the frontend folder are served.
    assert client.get("/main.py").status_code == 404
    assert client.get("/index.htm").status_code == 404


def test_live_knowledge_addition_and_retrieval():
    add_res = client.post(
        "/api/knowledge",
        json={
            "repo": "known_bugs",
            "id": "BUG-9901",
            "title": "Hybrid KEM TLS handshake drop under FIPS-140 on v4.3-beta",
            "component": "Gateway",
            "version": "v4.3-beta",
            "status": "Confirmed Engineering Bug",
            "summary": "ERR_KEM_HYBRID_UNSUPPORTED triggered when Ubuntu 24.04 FIPS-140 kernel rejects hybrid X25519MLKEM768.",
            "steps": ["Set tls.kem_mode: classic in /etc/gateway/tls.yaml"],
        },
    )
    assert add_res.status_code == 200
    triage_res = client.post(
        "/api/triage",
        json={
            "ticket_id": "CASE-9115",
            "severity": "Severity 2 (High)",
            "problem_statement": (
                "After enabling FIPS-140 kernel mode on Ubuntu 24.04 with Gateway v4.3-beta, "
                "webhook TLS handshakes drop with 'ERR_KEM_HYBRID_UNSUPPORTED'."
            ),
        },
    )
    assert triage_res.status_code == 200
    ids = [m["record_id"] for m in triage_res.json()["matches"]]
    assert "BUG-9901" in ids


def _triage(ticket_id: str, text: str) -> dict:
    res = client.post("/api/triage", json={"ticket_id": ticket_id, "problem_statement": text, "use_llm": False})
    assert res.status_code == 200
    return res.json()


def test_drift_synthesis_is_grounded_for_non_gateway_components():
    """Regression: drift text used to be hardcoded to 'v4.0 JVM / Go runtime' for every component."""
    b = _triage("CASE-9155", "Cache-Layer v3.8 is evicting session keys early; an engineer suggested copying "
                "v3.2 maxmemory-policy volatile-ttl from CASE-6105.")
    text = " ".join([b["executive_triage_summary"], b["draft_customer_response"], *b["recommended_action_plan"]])
    for fabricated in ("g1gc", "jvm.options", "go runtime", "legacy v4.0"):
        assert fabricated not in text.lower(), fabricated
    assert "CASE-6105" in b["executive_triage_summary"]
    # A weak, unrelated failover bug must not be presented as the root cause.
    assert "BUG-3180" not in b["executive_triage_summary"]


def test_newer_version_record_is_not_called_legacy():
    """Regression: a v4.2 record shown to a v4.1 customer used to be labelled 'legacy v4.0'."""
    b = _triage("CASE-9131", "Mobile field technicians keep getting kicked back to the login screen every "
                "15 minutes even with Remember Me enabled on Auth-Service v4.1.")
    pb115 = next(m for m in b["matches"] if m["record_id"] == "PB-115")
    assert pb115["version_direction"] == "newer"
    assert "newer" in pb115["watch_outs"]


def test_novel_plan_only_uses_pb001_record_steps():
    """Novel issues: no invented commands; plan steps come verbatim from PB-001."""
    b = _triage("CASE-9164", "Queue-Broker v3.5-preview panics on startup with 'PKCS11_SLOT_LOCK_TIMEOUT' "
                "when using Luna HSM firmware 7.9.")
    assert b["is_novel_or_low_confidence"] is True
    from knowledge_base import KNOWLEDGE_REPOSITORIES
    pb001 = next(p for p in KNOWLEDGE_REPOSITORIES["playbooks"] if p["id"] == "PB-001")
    record_steps = [s for s in b["recommended_action_plan"] if s.startswith("[")]
    assert record_steps == [f"[PB-001] {s}" for s in pb001["steps"]]


def test_unspecified_version_never_recommends_legacy_fix():
    """Regression: with no version stated, legacy PB-084 JVM steps were offered as the 'verified procedure'."""
    b = _triage("CASE-NEW", "Our nightly data sync on the gateway seems stuck near the end and then times out, "
                "started after the update yesterday.")
    plan = " ".join(b["recommended_action_plan"])
    assert "[PB-084]" not in plan and "UseG1GC" not in b["draft_customer_response"]
    assert "version" in b["draft_customer_response"].lower()
    assert b["recommended_action_plan"][0].startswith("Confirm the customer's exact product version")


def test_measured_coverage_matrix_and_evaluation():
    ev = client.get("/api/evaluation").json()
    s = ev["summary"]
    assert s["scenarios"] == 20
    failures = [(r["ticket_id"], r["failures"]) for r in ev["rows"] if r["status"] != "PASS"]
    assert not failures, failures
    rows = client.get("/api/coverage-matrix").json()
    assert len(rows) == 20 and all("checks_passed" in r for r in rows)


def test_helpful_feedback_boosts_ranking_trust():
    before = _triage("CASE-9134", "Real-time fraud alert webhooks are arriving 35 to 45 minutes late after we "
                     "added 12 new partner endpoints on Webhook-Dispatcher v3.4.")
    client.post("/api/feedback", json={"ticket_id": "CASE-9134", "record_id": "PB-152", "action": "helpful"})
    after = _triage("CASE-9134", "Real-time fraud alert webhooks are arriving 35 to 45 minutes late after we "
                    "added 12 new partner endpoints on Webhook-Dispatcher v3.4.")
    b_pb = next(m for m in before["matches"] if m["record_id"] == "PB-152")
    a_pb = next(m for m in after["matches"] if m["record_id"] == "PB-152")
    assert "TSR-confirmed" in a_pb["verification_badge"]
    assert a_pb["confidence_breakdown"]["resolution_validity"] >= b_pb["confidence_breakdown"]["resolution_validity"]


def test_gemini_output_citing_unknown_ids_is_rejected(monkeypatch=None):
    """The optional LLM layer must never surface record IDs that retrieval did not return (offline test)."""
    import io
    import json
    import urllib.request

    import triage_engine

    fake_body = json.dumps({"candidates": [{"content": {"parts": [{"text": "Apply BUG-9999 fix now."}]}}]}).encode()

    class FakeResp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    original = urllib.request.urlopen
    urllib.request.urlopen = lambda *a, **k: FakeResp(fake_body)
    try:
        b = triage_engine.run_triage_pipeline(
            ticket_id="CASE-9104", severity="S2", api_key="test-key", use_llm=True,
            problem_statement="Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs stall at 80%.",
        )
    finally:
        urllib.request.urlopen = original
    assert "BUG-9999" not in b.executive_triage_summary
    assert "rejected ungrounded IDs" in b.metrics.engine_mode


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(f"ALL {len(tests)} TESTS PASSED!")
