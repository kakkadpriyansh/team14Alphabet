"""Precedent & Edge-Case Coverage Matrix with MEASURED retrieval accuracy.

Every preset scenario has machine-checkable expectations. The matrix is computed by actually
running the triage pipeline, so the pass rate shown in the UI is measured, not claimed.

Metrics
- hit@3: share of expected records that appear in the top 3 of their own category.
- guardrail checks: novel/peer flags, version-drift flags, unverified flags, and
  "never recommend" rules (a flagged record's steps must not appear in the action plan).
"""

from __future__ import annotations

from typing import Any, Dict, List

from knowledge_base import SEED_REPOSITORIES
from triage_engine import TriageBriefing, run_triage_pipeline

# ticket_id -> expectations
#   surface:        records that must rank in the top 3 of their category
#   absent:         records that must not be returned at all
#   flag_version:   records that must carry the "Version Mismatch / Outdated" label
#   flag_unverified:records that must carry an UNVERIFIED watch-out
#   never_plan:     records whose steps must not appear in the recommended action plan
#   novel / peer:   expected guardrail flags
#   plan_only_pb001:for novel issues, the only record steps allowed in the plan are PB-001's
EXPECTATIONS: Dict[str, Dict[str, Any]] = {
    "CASE-9104": {"surface": ["CASE-9088", "BUG-3312", "PB-109", "CASE-8840"], "novel": False, "peer": True,
                  "flag_unverified": ["CASE-8102"], "never_plan": ["CASE-8102", "PB-084"]},
    "CASE-9109": {"surface": ["PB-109"], "novel": False,
                  "flag_version": ["PB-084", "CASE-7412", "BUG-2811"], "never_plan": ["PB-084", "CASE-7412"]},
    "CASE-9115": {"surface": ["PB-001"], "absent": ["BUG-3312"], "novel": True, "peer": False, "plan_only_pb001": True},
    "CASE-9118": {"surface": ["CASE-9102", "CASE-8615", "PB-092"], "novel": False, "peer": True,
                  "never_plan": ["BUG-2904", "PB-084"]},
    "CASE-9125": {"surface": ["BUG-3180", "PB-140"], "novel": False},
    "CASE-9128": {"surface": ["BUG-3095", "PB-144"], "novel": False},
    "CASE-9131": {"surface": ["BUG-3210", "PB-148"], "novel": False, "never_plan": ["PB-115"]},
    "CASE-9134": {"surface": ["BUG-3260", "PB-152"], "novel": False},
    "CASE-9122": {"surface": ["CASE-9101", "BUG-3340", "PB-115"], "novel": False, "peer": True},
    "CASE-9137": {"surface": ["CASE-9103", "BUG-3355", "PB-121"], "novel": False, "peer": True},
    "CASE-9140": {"surface": ["CASE-9105", "BUG-3408", "PB-130"], "novel": False, "peer": True},
    "CASE-9143": {"surface": ["CASE-9102", "PB-092"], "novel": False, "peer": True},
    "CASE-9146": {"surface": ["PB-115"], "novel": False, "flag_version": ["PB-061"], "never_plan": ["PB-061"]},
    "CASE-9149": {"surface": ["PB-092"], "novel": False, "flag_version": ["BUG-2904"], "never_plan": ["BUG-2904", "PB-084"]},
    "CASE-9152": {"surface": ["PB-109"], "novel": False, "flag_unverified": ["CASE-8102"], "never_plan": ["CASE-8102"]},
    "CASE-9155": {"novel": False, "flag_version": ["CASE-6105"], "never_plan": ["CASE-6105"]},
    "CASE-9158": {"surface": ["PB-001"], "novel": True, "peer": False, "plan_only_pb001": True},
    "CASE-9161": {"surface": ["PB-001"], "novel": True, "peer": False, "plan_only_pb001": True},
    "CASE-9164": {"surface": ["PB-001"], "novel": True, "peer": False, "plan_only_pb001": True},
    "CASE-9167": {"surface": ["PB-001"], "novel": True, "peer": False, "plan_only_pb001": True},
}


def _check(b: TriageBriefing, exp: Dict[str, Any]) -> Dict[str, Any]:
    by_id = {m.record_id: m for m in b.matches}
    checks: List[Dict[str, Any]] = []
    hits, expected = 0, 0

    for rid in exp.get("surface", []):
        expected += 1
        m = by_id.get(rid)
        rank = None
        if m:
            same_cat = [x.record_id for x in b.matches if x.category == m.category]
            rank = same_cat.index(rid) + 1
        ok = rank is not None and rank <= 3
        hits += ok
        checks.append({"check": f"{rid} in top-3 of its category", "pass": ok,
                       "detail": f"rank {rank}" if rank else "not returned"})

    for rid in exp.get("absent", []):
        checks.append({"check": f"{rid} not surfaced (no false match)", "pass": rid not in by_id})

    for rid in exp.get("flag_version", []):
        m = by_id.get(rid)
        ok = m is None or m.version_compatibility == "Version Mismatch / Outdated"
        checks.append({"check": f"{rid} flagged as version mismatch", "pass": ok,
                       "detail": m.version_compatibility if m else "not returned"})

    for rid in exp.get("flag_unverified", []):
        m = by_id.get(rid)
        ok = m is None or bool(m.watch_outs and "UNVERIFIED" in m.watch_outs)
        checks.append({"check": f"{rid} carries UNVERIFIED warning", "pass": ok})

    plan_text = " ".join(b.recommended_action_plan)
    for rid in exp.get("never_plan", []):
        checks.append({"check": f"{rid} steps not recommended", "pass": f"[{rid}]" not in plan_text})

    if exp.get("plan_only_pb001"):
        foreign = [
            m.record_id for m in b.matches
            if m.record_id != "PB-001" and f"[{m.record_id}]" in plan_text
        ]
        checks.append({"check": "No fix invented: only PB-001 steps in plan", "pass": not foreign,
                       "detail": ", ".join(foreign)})

    if "novel" in exp:
        checks.append({"check": f"novel/low-confidence flag = {exp['novel']}",
                       "pass": b.is_novel_or_low_confidence == exp["novel"]})
    if "peer" in exp:
        checks.append({"check": f"active peer alert = {exp['peer']}",
                       "pass": b.has_active_peer_incident == exp["peer"]})

    return {"checks": checks, "hits": hits, "expected": expected}


def run_evaluation(presets: List[Dict[str, Any]]) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    total_hits = total_expected = total_checks = passed_checks = scenarios_passed = 0
    guard_total = guard_passed = 0
    latencies: List[int] = []

    for p in presets:
        exp = EXPECTATIONS.get(p["ticket_id"])
        if not exp:
            continue
        b = run_triage_pipeline(
            ticket_id=p["ticket_id"], severity=p["severity"],
            problem_statement=p["problem_statement"], use_llm=False,
            repositories=SEED_REPOSITORIES, confirmations={},
        )
        latencies.append(b.metrics.latency_ms)
        res = _check(b, exp)
        n_pass = sum(c["pass"] for c in res["checks"])
        n = len(res["checks"])
        guard = [c for c in res["checks"] if "top-3" not in c["check"]]
        guard_total += len(guard)
        guard_passed += sum(c["pass"] for c in guard)
        total_hits += res["hits"]
        total_expected += res["expected"]
        total_checks += n
        passed_checks += n_pass
        ok = n_pass == n
        scenarios_passed += ok
        failed = [c["check"] + (f" ({c['detail']})" if c.get("detail") else "") for c in res["checks"] if not c["pass"]]
        rows.append({
            "scenario_id": f"COV-{len(rows) + 1:02d}",
            "category": p.get("group", ""),
            "preset_key": p["key"],
            "ticket_id": p["ticket_id"],
            "input_summary": p["name"],
            "expected_behavior": p.get("expected_focus", ""),
            "guardrail_verified": "; ".join(c["check"] for c in res["checks"]),
            "hit_at_3": f"{res['hits']}/{res['expected']}" if res["expected"] else "n/a",
            "checks_passed": f"{n_pass}/{n}",
            "status": "PASS" if ok else "FAIL",
            "failures": failed,
        })

    return {
        "summary": {
            "scenarios": len(rows),
            "scenarios_passed": scenarios_passed,
            "hit_at_3_pct": round(100 * total_hits / total_expected, 1) if total_expected else None,
            "guardrail_pct": round(100 * guard_passed / guard_total, 1) if guard_total else None,
            "checks_passed": passed_checks,
            "checks_total": total_checks,
            "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else None,
            "mode": "deterministic engine (LLM off) on the frozen seed dataset, so results are reproducible",
        },
        "rows": rows,
    }
