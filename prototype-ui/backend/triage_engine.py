"""Hybrid Triage Orchestration & Grounded Synthesis Engine.

Implements the four modular layers:
1. Diagnostic Signal Extraction (symptom, version, component, error codes, env/changes)
2. Parallel Multi-Source Retrieval across 4 repositories
3. Hybrid Relevance, Version-Alignment & Verification Ranking
4. Strictly Grounded Synthesis & Novel-Issue Guardrail (with optional LLM enhancement)
"""

from __future__ import annotations

import math
import os
import re
import time
from collections import Counter
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field

from knowledge_base import HELPFUL_CONFIRMATIONS, KNOWLEDGE_REPOSITORIES


# --- Structured Output Schemas ---

class ExtractedSignalSpan(BaseModel):
    label: str
    value: str
    source_quote: str
    confidence: int = Field(ge=0, le=100)


class ExtractedSignals(BaseModel):
    component: str = Field(description="Affected product component")
    version: str = Field(description="Primary target product version")
    referenced_versions: List[str] = Field(default_factory=list)
    symptoms: List[str] = Field(default_factory=list)
    error_signatures: List[str] = Field(default_factory=list)
    resource_state: str = Field(default="Not specified")
    recent_changes: str = Field(default="None detected")
    environment_context: str = Field(default="Standard deployment")
    signal_spans: List[ExtractedSignalSpan] = Field(default_factory=list)


class ConfidenceBreakdown(BaseModel):
    semantic_relevance: int = Field(ge=0, le=100)
    entity_error_overlap: int = Field(ge=0, le=100)
    version_alignment: int = Field(ge=0, le=100)
    resolution_validity: int = Field(ge=0, le=100)


class PrecedentMatch(BaseModel):
    record_id: str
    category: Literal[
        "Active Current Case",
        "Known Bug",
        "Recommended Playbook",
        "Past Resolved Case",
    ]
    title: str
    confidence_score: int = Field(ge=0, le=100)
    confidence_breakdown: ConfidenceBreakdown
    version_compatibility: Literal[
        "Exact Match",
        "Compatible",
        "Version Mismatch / Outdated",
        "General",
    ]
    version_direction: Optional[Literal["older", "newer", "unknown"]] = None
    verification_badge: str
    why_it_matched: str
    watch_outs: Optional[str] = None
    extracted_steps: List[str] = Field(default_factory=list)
    source_url: str
    raw_record: Dict[str, Any] = Field(default_factory=dict)


class TriagePipelineMetrics(BaseModel):
    latency_ms: int
    records_scanned: int
    sources_queried: int
    engine_mode: str


class TriageBriefing(BaseModel):
    ticket_id: str
    severity: str
    signals: ExtractedSignals
    is_novel_or_low_confidence: bool
    has_active_peer_incident: bool
    has_version_drift_warning: bool
    executive_triage_summary: str
    matches: List[PrecedentMatch]
    recommended_action_plan: List[str]
    draft_customer_response: str
    metrics: TriagePipelineMetrics


# --- Domain Concept Clusters (Bridging Customer Symptoms <-> Engineering Root Causes) ---

CONCEPT_CLUSTERS: Dict[str, Dict[str, List[str]]] = {
    "batch_stall_80": {
        "customer_terms": [
            "stall", "stalls", "stalling", "freeze", "freezes", "hang", "hanging",
            "80%", "timeout", "batch", "nightly", "sync", "syncs", "cpu", "memory",
            "normal", "low cpu", "under 35%",
        ],
        "engineering_terms": [
            "connection pool", "pool exhaustion", "async batch worker", "thread starvation",
            "max_pool_connections", "payload flush", "gatewaytimeoutexception", "active_conns",
            "gw-batch-worker", "pb-109", "bug-3312",
        ],
    },
    "legacy_jvm_g1gc": {
        "customer_terms": [
            "slow", "slowness", "batch export", "batch exports", "jvm", "g1gc",
            "colleague", "old", "v4.0", "garbage collection", "gc",
        ],
        "engineering_terms": [
            "useg1gc", "jvm.options", "gc pause", "stop-the-world", "legacy v4.0",
            "go runtime", "obsolete", "pb-084", "bug-2811",
        ],
    },
    "reporting_export_hang": {
        "customer_terms": [
            "report", "reports", "export", "exports", "csv", "pdf", "hang",
            "hanging", "yesterday", "update", "large dataset", "500k", "compliance",
        ],
        "engineering_terms": [
            "serializer", "unbounded", "memory buffer", "thread-pool starvation",
            "streaming_chunk_rows", "reporting-engine", "pb-092", "bug-2904",
        ],
    },
    "auth_oauth_401": {
        "customer_terms": [
            "sso", "login", "logins", "401", "http 401", "unauthorized", "oauth",
            "token", "refresh", "identity provider", "intermittent",
        ],
        "engineering_terms": [
            "jwks", "cache", "eviction", "oidc", "key rotation", "auth-service",
            "pb-115", "bug-3340",
        ],
    },
    "novel_fips_tls_kem": {
        "customer_terms": [
            "fips", "fips-140", "ubuntu", "24.04", "kem", "err_kem_hybrid_unsupported",
            "webhook", "handshake", "handshakes", "drop", "v4.3", "v4.3-beta",
        ],
        "engineering_terms": [
            "kernel mode", "hybrid kem", "post-quantum", "diagnostic bundle",
            "pb-001", "novel",
        ],
    },
    "cache_failover_spin": {
        "customer_terms": [
            "dashboard", "dashboards", "spin", "spinning", "forever", "charts",
            "failover", "database failover", "cache-layer",
        ],
        "engineering_terms": [
            "stale read-replica", "replica pointer", "pool reset", "pb-140", "bug-3180",
        ],
    },
    "queue_silent_drop": {
        "customer_terms": [
            "invoice", "invoices", "pdf", "vanish", "disappear", "200 ok",
            "peak", "queue-broker", "billing",
        ],
        "engineering_terms": [
            "dead-letter", "ring-buffer", "wal_sync", "overflow", "pb-144", "bug-3095",
        ],
    },
    "mobile_logout_15m": {
        "customer_terms": [
            "mobile", "kicked", "login screen", "15 minutes", "remember me", "logged out",
        ],
        "engineering_terms": [
            "refresh-token", "sliding", "session_ttl", "900s", "pb-148", "bug-3210",
        ],
    },
    "webhook_delay_40m": {
        "customer_terms": [
            "webhook", "webhooks", "fraud", "40 minutes", "35 to 45", "late",
            "partner endpoints", "webhook-dispatcher",
        ],
        "engineering_terms": [
            "head-of-line", "fifo", "shard isolation", "pb-152", "bug-3260",
        ],
    },
    "gateway_dns_autoscale": {
        "customer_terms": [
            "eai_again", "dns", "autoscaling", "autoscale", "eu-west", "pods",
        ],
        "engineering_terms": [
            "coredns", "conntrack", "udp", "tcp_pooled", "pb-121", "bug-3355",
        ],
    },
    "search_stale_bulk": {
        "customer_terms": [
            "search-indexer", "stale", "bulk", "skus", "catalog", "hours",
        ],
        "engineering_terms": [
            "segment", "lucene", "auto_refresh_interval_ms", "pb-130", "bug-3408",
        ],
    },
    "legacy_saml_sha1": {
        "customer_terms": [
            "saml", "sha1", "allow_sha1_fallback", "xml", "v3.9", "wiki",
        ],
        "engineering_terms": [
            "deprecated", "sha-256", "pb-061",
        ],
    },
    "legacy_cache_v32": {
        "customer_terms": [
            "evicting", "eviction", "volatile-ttl", "maxmemory-policy", "v3.2", "case-6105",
        ],
        "engineering_terms": [
            "segmented keyspace", "redis", "outdated",
        ],
    },
    "unverified_tls_bypass": {
        "customer_terms": [
            "sluggish", "syncs", "maintenance", "tls inspection", "disabling tls",
        ],
        "engineering_terms": [
            "speculative", "unconfirmed", "case-8102",
        ],
    },
}

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "even", "for", "from",
    "has", "have", "in", "into", "is", "it", "its", "last", "look", "looks", "night",
    "of", "on", "or", "our", "should", "since", "that", "the", "their", "this", "to",
    "we", "with", "after", "though", "experiencing", "mentioned", "apply", "can",
}


def _tokenize(text: str) -> List[str]:
    return [
        tok for tok in re.findall(r"[a-z0-9_.\-%]+", text.lower())
        if tok not in STOPWORDS and len(tok) > 1
    ]


def _extract_concepts(text: str) -> set[str]:
    lower = text.lower()
    matched = set()
    anchor_terms = {
        "batch_stall_80": ("80%", "gatewaytimeoutexception", "max_pool_connections", "bug-3312", "pb-109"),
        "legacy_jvm_g1gc": ("g1gc", "useg1gc", "jvm.options", "bug-2811", "pb-084"),
        "reporting_export_hang": ("csv", "reporting-engine", "streaming_chunk_rows", "bug-2904", "pb-092"),
        "auth_oauth_401": ("401", "jwks", "oauth", "sso", "bug-3340", "pb-115"),
        "novel_fips_tls_kem": ("err_kem_hybrid_unsupported", "fips-140", "hybrid kem"),
        "cache_failover_spin": ("spin forever", "db failover", "database failover", "bug-3180", "pb-140"),
        "queue_silent_drop": ("queue-broker", "200 ok", "vanish", "bug-3095", "pb-144"),
        "mobile_logout_15m": ("15 minutes", "remember me", "bug-3210", "pb-148"),
        "webhook_delay_40m": ("webhook-dispatcher", "45 minutes late", "40 minutes late", "bug-3260", "pb-152"),
        "gateway_dns_autoscale": ("eai_again", "coredns", "bug-3355", "pb-121"),
        "search_stale_bulk": ("search-indexer", "skus", "bug-3408", "pb-130"),
        "legacy_saml_sha1": ("allow_sha1_fallback", "saml", "pb-061"),
        "legacy_cache_v32": ("volatile-ttl", "case-6105", "v3.2"),
        "unverified_tls_bypass": ("tls inspection", "maintenance", "case-8102"),
    }
    for cluster_name, groups in CONCEPT_CLUSTERS.items():
        all_terms = groups["customer_terms"] + groups["engineering_terms"]
        hits = sum(1 for term in all_terms if term in lower)
        anchors = anchor_terms.get(cluster_name, ())
        if hits >= 2 or any(anchor in lower for anchor in anchors):
            matched.add(cluster_name)
    return matched


def _cosine_similarity(text_a: str, text_b: str) -> float:
    tokens_a = Counter(_tokenize(text_a))
    tokens_b = Counter(_tokenize(text_b))
    if not tokens_a or not tokens_b:
        return 0.0
    common = set(tokens_a.keys()) & set(tokens_b.keys())
    dot = sum(tokens_a[t] * tokens_b[t] for t in common)
    mag_a = math.sqrt(sum(v * v for v in tokens_a.values()))
    mag_b = math.sqrt(sum(v * v for v in tokens_b.values()))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


# --- Stage 1: Signal Extraction ---

def extract_diagnostic_signals(
    problem_statement: str,
    override_component: Optional[str] = None,
    override_version: Optional[str] = None,
    override_resource_state: Optional[str] = None,
    override_environment: Optional[str] = None,
) -> ExtractedSignals:
    text = problem_statement.strip()
    lower = text.lower()
    spans: List[ExtractedSignalSpan] = []

    # 1. Component Detection
    detected_component = "Unknown"
    comp_confidence = 40
    comp_quote = "Inferred from problem context"
    component_rules = [
        ("Cache-Layer", [r"\bcache-layer\b", r"\bcache\b", r"\bvolatile-ttl\b"]),
        ("Queue-Broker", [r"\bqueue-broker\b", r"\bpkcs11\b"]),
        ("Webhook-Dispatcher", [r"\bwebhook-dispatcher\b"]),
        ("Search-Indexer", [r"\bsearch-indexer\b", r"\bskus\b"]),
        ("Audit-Vault", [r"\baudit-vault\b", r"\bmerkle\b"]),
        ("Gateway", [r"\bgateway\b", r"\bbatch sync", r"\bgw-", r"\bwebhook\b"]),
        ("Auth-Service", [r"\boauth\b", r"\bsso\b", r"\bauth-service\b", r"\b401\b", r"\btoken refresh\b", r"\bsaml\b", r"\blogin screen\b"]),
        ("Reporting-Engine", [r"\breport(?:s|ing)?\b", r"\bcsv\b", r"\bpdf\b", r"\bexport\b"]),
    ]
    for comp_name, patterns in component_rules:
        for pat in patterns:
            m = re.search(pat, lower)
            if m:
                detected_component = comp_name
                comp_confidence = 94
                comp_quote = text[max(0, m.start() - 12):min(len(text), m.end() + 18)].strip()
                break
        if detected_component != "Unknown":
            break

    if override_component and override_component.lower() != "auto":
        detected_component = override_component
        spans.append(ExtractedSignalSpan(
            label="Component (TSR Refined)",
            value=detected_component,
            source_quote="Manual TSR refinement override",
            confidence=100,
        ))
    else:
        spans.append(ExtractedSignalSpan(
            label="Component",
            value=detected_component,
            source_quote=comp_quote,
            confidence=comp_confidence,
        ))

    # 2. Version Detection (handle multiple versions like "on v4.2 ... fix from v4.0")
    version_matches = list(re.finditer(r"\bv\d+\.\d+(?:\.\d+)?(?:-[a-z0-9]+)?\b", lower))
    referenced_versions = []
    for vm in version_matches:
        ver_str = text[vm.start():vm.end()]
        if ver_str not in referenced_versions:
            referenced_versions.append(ver_str)

    primary_version = referenced_versions[0] if referenced_versions else "Unspecified"
    if override_version and override_version.lower() != "auto":
        primary_version = override_version
        spans.append(ExtractedSignalSpan(
            label="Version (TSR Refined)",
            value=primary_version,
            source_quote="Manual TSR refinement override",
            confidence=100,
        ))
    elif version_matches:
        vm0 = version_matches[0]
        spans.append(ExtractedSignalSpan(
            label="Target Version",
            value=primary_version,
            source_quote=text[max(0, vm0.start() - 15):min(len(text), vm0.end() + 15)].strip(),
            confidence=96,
        ))

    # 3. Error Signatures
    error_signatures: List[str] = []
    for pat in [
        r"\bERR_[A-Z0-9_]+\b",
        r"\bPKCS11_[A-Z0-9_]+\b",
        r"\bEAI_AGAIN\b",
        r"\b[A-Z][A-Za-z]+Exception\b",
        r"\bHTTP\s*\d{3}\b",
        r"\b401\b",
        r"\btimeout warning\b",
        r"\btls handshake(?:s)? drop\b",
    ]:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            sig = m.group(0).strip()
            if sig not in error_signatures:
                error_signatures.append(sig)
                spans.append(ExtractedSignalSpan(
                    label="Error Signature",
                    value=sig,
                    source_quote=text[max(0, m.start() - 10):min(len(text), m.end() + 10)].strip(),
                    confidence=95,
                ))

    # 4. Symptom Phrases
    symptoms: List[str] = []
    symptom_patterns = [
        (r"stall(?:s|ing)? at 80%|freeze(?:s)? at 80%", "Batch sync stalls at 80% completion"),
        (r"timeout warning|timing out|gatewaytimeout", "Timeout warning during execution"),
        (r"slow batch exports?", "Slow batch export performance"),
        (r"reports? hang on export|export(?:s)? hang", "Reports hang during export"),
        (r"tls handshakes? drop|handshake failure", "Webhook TLS handshakes dropping"),
        (r"sso logins? fail|oauth token refresh", "Intermittent OAuth/SSO login failure"),
        (r"jvm\s*g1gc|g1gc flag", "Legacy JVM G1GC flag inquiry"),
    ]
    for pat, label in symptom_patterns:
        m = re.search(pat, lower)
        if m:
            symptoms.append(label)
            spans.append(ExtractedSignalSpan(
                label="Symptom",
                value=label,
                source_quote=text[max(0, m.start() - 10):min(len(text), m.end() + 15)].strip(),
                confidence=92,
            ))
    if not symptoms:
        symptoms.append("Unclassified functional degradation")

    # 5. Resource State
    resource_state = override_resource_state or "Not specified"
    if not override_resource_state:
        if re.search(r"cpu and memory look normal|cpu/ram.*normal|normal cpu", lower):
            resource_state = "Normal CPU & Memory utilization"
            spans.append(ExtractedSignalSpan(
                label="Resource State",
                value=resource_state,
                source_quote="CPU and memory look normal",
                confidence=95,
            ))

    # 6. Recent Changes & Environment Context
    recent_changes = "None explicitly stated"
    change_patterns = [
        (r"upgrading[^,.]*", "Recent upgrade"),
        (r"enabling\s+fips-140[^,.]*", "Enabled FIPS-140 kernel mode"),
        (r"after yesterday'?s update", "Post-update regression (yesterday)"),
    ]
    for pat, prefix in change_patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            recent_changes = f"{prefix}: {m.group(0).strip()}"
            spans.append(ExtractedSignalSpan(
                label="Recent Change",
                value=recent_changes,
                source_quote=m.group(0).strip(),
                confidence=93,
            ))
            break

    env_parts = []
    if override_environment:
        env_parts.append(override_environment)
    if "ubuntu 24.04" in lower:
        env_parts.append("Ubuntu 24.04")
    if "fips-140" in lower:
        env_parts.append("FIPS-140 kernel mode")
    if "gateway nodes" in lower:
        env_parts.append("Gateway cluster nodes")
    if resource_state != "Not specified":
        env_parts.append(resource_state)
    environment_context = " | ".join(env_parts) if env_parts else "Standard enterprise environment"

    return ExtractedSignals(
        component=detected_component,
        version=primary_version,
        referenced_versions=referenced_versions,
        symptoms=symptoms,
        error_signatures=error_signatures,
        resource_state=resource_state,
        recent_changes=recent_changes,
        environment_context=environment_context,
        signal_spans=spans,
    )


# --- Stage 2 & 3: Version Alignment, Multi-Source Scoring & Synthesis ---

VersionLabel = Literal["Exact Match", "Compatible", "Version Mismatch / Outdated", "General"]


def _parse_major_minor(version: str) -> Optional[Tuple[int, int]]:
    m = re.match(r"v?(\d+)\.(\d+)", (version or "").lower().strip())
    return (int(m.group(1)), int(m.group(2))) if m else None


def _evaluate_version_compatibility(
    target_version: str,
    record_versions: List[str],
    referenced_versions: List[str],
) -> Tuple[VersionLabel, int, Optional[str]]:
    """Compare the customer's version against EVERY version a record covers.

    Returns (label, score, direction) where direction says whether a mismatched
    record targets an "older" or "newer" release than the customer, or "unknown"
    when the customer's version was not stated.
    """
    if "All" in record_versions:
        return "General", 80, None
    if target_version == "Unspecified":
        return "Compatible", 60, "unknown"

    t_norm = target_version.lower().strip()
    r_norms = [v.lower().strip() for v in record_versions if v]

    if t_norm in r_norms:
        return "Exact Match", 100, None

    t_num = _parse_major_minor(t_norm)
    r_nums = [n for n in (_parse_major_minor(rv) for rv in r_norms) if n]
    if t_num and r_nums:
        if t_num in r_nums:
            return "Compatible", 85, None
        if all(r < t_num for r in r_nums):
            return "Version Mismatch / Outdated", 20, "older"
        if all(r > t_num for r in r_nums):
            return "Version Mismatch / Outdated", 30, "newer"
        # Record spans versions on both sides of the customer's but not theirs.
        return "Version Mismatch / Outdated", 35, "older"

    return "Version Mismatch / Outdated", 25, None


_CAVEAT_PATTERN = re.compile(r"[^.;()]*\b(?:DO NOT|OBSOLETE|WARNING|INSECURE|REMOVED|NOT recommended)\b[^.;()]*", re.IGNORECASE)


def _record_caveat(record: Dict[str, Any]) -> Optional[str]:
    """Quote the record's own warning sentence (grounded, never invented)."""
    for field in ("summary", "resolution", "root_cause"):
        m = _CAVEAT_PATTERN.search(str(record.get(field, "")))
        if m:
            return m.group(0).strip()
    for step in record.get("steps", []):
        m = _CAVEAT_PATTERN.search(step)
        if m:
            return m.group(0).strip()
    return None


def _status_text(record: Dict[str, Any]) -> str:
    return str(
        record.get("status")
        or record.get("approval_status")
        or record.get("resolution_status")
        or ""
    )


def _is_retired_record(record: Dict[str, Any]) -> bool:
    status = _status_text(record).lower()
    return any(word in status for word in ("obsolete", "deprecated"))


def _record_text_blob(record: Dict[str, Any]) -> str:
    parts = [
        str(record.get("id", "")),
        str(record.get("title", "")),
        str(record.get("component", "")),
        str(record.get("description", "")),
        str(record.get("root_cause", "")),
        str(record.get("summary", "")),
        str(record.get("resolution", "")),
        " ".join(record.get("symptoms", [])),
        " ".join(record.get("steps", [])),
    ]
    return " ".join(parts)


def _score_candidate(
    category: Literal[
        "Active Current Case",
        "Known Bug",
        "Recommended Playbook",
        "Past Resolved Case",
    ],
    record: Dict[str, Any],
    problem_statement: str,
    signals: ExtractedSignals,
    confirmations: Optional[Dict[str, int]] = None,
) -> Optional[PrecedentMatch]:
    query_text = " ".join([
        problem_statement,
        signals.component,
        signals.version,
        " ".join(signals.symptoms),
        " ".join(signals.error_signatures),
        signals.environment_context,
    ])
    rec_blob = _record_text_blob(record)

    # 1. Concept cluster & lexical semantic similarity
    q_concepts = _extract_concepts(query_text)
    r_concepts = _extract_concepts(rec_blob)
    concept_overlap = len(q_concepts & r_concepts)
    cosine = _cosine_similarity(query_text, rec_blob)

    # Special case: general diagnostic playbook PB-001
    is_general_diag = record.get("id") == "PB-001"

    semantic_score = min(100, int(round(cosine * 145 + concept_overlap * 42)))
    if is_general_diag:
        semantic_score = max(semantic_score, 58)

    # 2. Entity & Error overlap
    entity_score = 0
    rec_component = record.get("component", "All")
    if rec_component == "All":
        entity_score += 35
    elif signals.component != "Unknown" and rec_component.lower() == signals.component.lower():
        entity_score += 55
    elif signals.component != "Unknown" and rec_component.lower() != signals.component.lower():
        entity_score -= 20

    # Exact error signature or critical token match
    rec_lower = rec_blob.lower()
    for sig in signals.error_signatures:
        if sig.lower() in rec_lower:
            entity_score += 40
    for kw in ["80%", "g1gc", "jvm", "oauth", "401", "csv", "export", "batch"]:
        if kw in problem_statement.lower() and kw in rec_lower:
            entity_score += 20
    entity_score = max(0, min(100, entity_score))

    # 3. Version alignment
    rec_versions = record.get("applicable_versions") or record.get("affected_versions") or [record.get("version", "Unspecified")]
    ver_compat, ver_score, ver_direction = _evaluate_version_compatibility(
        signals.version, rec_versions, signals.referenced_versions
    )

    # 4. Resolution validity / trust badge
    if category == "Active Current Case":
        verification_badge = f"Live Peer Incident ({record.get('opened_ago', 'Active')})"
        validity_score = 88
    elif category == "Known Bug":
        status = record.get("status", "Open")
        verification_badge = status
        if _is_retired_record(record) or status.lower().startswith("closed"):
            validity_score = 30
        elif "Fix in Progress" in status or "Verified Workaround" in status:
            validity_score = 92
        elif "Resolved" in status or "Confirmed" in status:
            validity_score = 72
        else:
            validity_score = 60
    elif category == "Recommended Playbook":
        status = record.get("approval_status", "Official")
        verification_badge = status
        if _is_retired_record(record):
            validity_score = 25
        elif "Legacy" in status:
            validity_score = 45
        elif "Verified" in status:
            validity_score = 98
        elif "General" in status:
            validity_score = 88
        else:
            validity_score = 65
    else:
        status = record.get("resolution_status", "Closed")
        verification_badge = status
        if "Unverified" in status or "No Customer Response" in status:
            validity_score = 22
        elif "Outdated" in status:
            validity_score = 45
        else:
            validity_score = 94

    # TSR feedback loop: precedents confirmed helpful by TSRs earn a small, capped trust boost.
    confirmations = (HELPFUL_CONFIRMATIONS if confirmations is None else confirmations).get(record.get("id", ""), 0)
    if confirmations and "Unverified" not in verification_badge and not _is_retired_record(record):
        validity_score = min(100, validity_score + min(6, 2 * confirmations))
        verification_badge = f"{verification_badge} · TSR-confirmed x{confirmations}"

    # Weighted hybrid confidence score
    raw_confidence = (
        0.44 * semantic_score
        + 0.24 * entity_score
        + 0.20 * ver_score
        + 0.12 * validity_score
    )

    # Guardrails & penalties
    if ver_compat == "Version Mismatch / Outdated":
        # Keep outdated items visible ONLY when relevant (e.g. Scenario 2 G1GC warning), capped <= 68
        raw_confidence = min(raw_confidence, 66)
    if "Unverified" in verification_badge:
        raw_confidence = min(raw_confidence * 0.72, 54)

    # Prevent unrelated component or symptom records from cluttering results
    if not is_general_diag:
        if (
            signals.component != "Unknown"
            and rec_component != "All"
            and rec_component.lower() != signals.component.lower()
            and concept_overlap == 0
        ):
            return None
        if concept_overlap == 0 and cosine < 0.14 and entity_score < 70:
            return None

    confidence_score = int(round(max(5, min(98, raw_confidence))))

    # Filter out pure noise
    if not is_general_diag and confidence_score < 32 and ver_compat != "Version Mismatch / Outdated":
        return None
    if not is_general_diag and semantic_score < 22 and entity_score < 45:
        return None

    # Build grounded "Why This Matched", "Watch Outs", and "Extracted Steps"
    why, watch_outs, steps = _synthesize_match_details(
        category=category,
        record=record,
        signals=signals,
        ver_compat=ver_compat,
        ver_direction=ver_direction,
        verification_badge=verification_badge,
    )

    return PrecedentMatch(
        record_id=record["id"],
        category=category,
        title=record["title"],
        confidence_score=confidence_score,
        confidence_breakdown=ConfidenceBreakdown(
            semantic_relevance=semantic_score,
            entity_error_overlap=entity_score,
            version_alignment=ver_score,
            resolution_validity=validity_score,
        ),
        version_compatibility=ver_compat,
        version_direction=ver_direction,
        verification_badge=verification_badge,
        why_it_matched=why,
        watch_outs=watch_outs,
        extracted_steps=steps,
        source_url=record.get("source_url", ""),
        raw_record=record,
    )


def _synthesize_match_details(
    category: str,
    record: Dict[str, Any],
    signals: ExtractedSignals,
    ver_compat: str,
    ver_direction: Optional[str],
    verification_badge: str,
) -> Tuple[str, Optional[str], List[str]]:
    """Build the card's rationale, watch-outs and steps strictly from the record's own fields."""
    rec_id = record["id"]
    rec_ver = ", ".join(
        record.get("applicable_versions")
        or record.get("affected_versions")
        or [record.get("version", "Unspecified")]
    )
    notes: List[str] = []

    if ver_compat == "Version Mismatch / Outdated":
        if ver_direction == "newer":
            notes.append(
                f"VERSION MISMATCH: {rec_id} applies to {rec_ver}, which is newer than the customer's "
                f"{signals.version}. Its fix may depend on that release; confirm the upgrade path first."
            )
        else:
            notes.append(
                f"VERSION DRIFT GUARDRAIL: {rec_id} targets {rec_ver}, but the customer is on "
                f"{signals.version}. Do not apply its configuration steps without engineering sign-off."
            )
    elif ver_direction == "unknown":
        notes.append(
            f"VERSION NOT STATED: {rec_id} applies to {rec_ver}. Confirm the customer's exact "
            "version before applying any steps."
        )
    if _is_retired_record(record):
        notes.append(f"RECORD STATUS: {_status_text(record)}. Reference only; not an active fix.")
    if "Unverified" in verification_badge or "No Customer Response" in verification_badge:
        notes.append(
            "UNVERIFIED RESOLUTION: Closed with no customer confirmation. "
            "Treat as speculative only; prefer verified playbooks."
        )
    caveat = _record_caveat(record)
    if caveat and (ver_compat == "Version Mismatch / Outdated" or _is_retired_record(record)):
        notes.append(f'Source record warns: "{caveat}"')
    watch_outs: Optional[str] = " | ".join(notes) if notes else None

    if rec_id == "PB-001":
        why = (
            "Surfaced by the Novel-Issue Guardrail: general diagnostic playbook for when no verified "
            f"bug or precedent matches {signals.component} ({signals.version}) with signals "
            f"{signals.error_signatures or signals.symptoms}. Collects evidence without assuming a root cause."
        )
        return why, watch_outs, list(record.get("steps", []))

    if category == "Active Current Case":
        why = (
            f"Concurrent live incident opened {record.get('opened_ago')}, assigned to {record.get('assigned_tsr')}, "
            f"on {record.get('component')} {rec_ver} with matching symptoms "
            f"({', '.join(record.get('symptoms', [])[:2])})."
        )
        steps = [f"Coordinate with investigating TSR {record.get('assigned_tsr')} on {rec_id}."]
        if record.get("linked_bug"):
            steps.append(f"Review linked engineering bug {record['linked_bug']}.")
        if record.get("recommended_playbook"):
            steps.append(f"Cross-check mitigation steps in playbook {record['recommended_playbook']}.")
        return why, watch_outs, steps

    if category == "Known Bug":
        why = (
            f"Maps customer symptoms ({', '.join(signals.symptoms[:2])}) to the documented engineering "
            f"root cause: {record.get('root_cause')}"
        )
        steps = [f"Bug status: {record.get('status')} (fixed in: {record.get('fixed_in_version', 'TBD')})."]
        if record.get("workaround_playbook"):
            steps.append(f"Linked playbook: {record['workaround_playbook']}.")
        return why, watch_outs, steps

    if category == "Recommended Playbook":
        why = f"{record.get('approval_status', 'Official')} {record.get('component')} playbook covering {rec_ver}: {record.get('summary')}"
        return why, watch_outs, list(record.get("steps", []))

    why = (
        f"Historical {record.get('component')} ({rec_ver}) ticket with a similar symptom profile: "
        f"{record.get('summary')}"
    )
    steps = list(record.get("steps", []))
    if not steps and record.get("resolution"):
        steps = [record["resolution"]]
    return why, watch_outs, steps


def _same_component(match: PrecedentMatch, signals: ExtractedSignals) -> bool:
    rec_comp = str(match.raw_record.get("component", "All")).lower()
    return signals.component == "Unknown" or rec_comp == "all" or rec_comp == signals.component.lower()


def run_triage_pipeline(
    ticket_id: str,
    severity: str,
    problem_statement: str,
    override_component: Optional[str] = None,
    override_version: Optional[str] = None,
    override_resource_state: Optional[str] = None,
    override_environment: Optional[str] = None,
    api_key: Optional[str] = None,
    use_llm: Optional[bool] = None,
    repositories: Optional[Dict[str, List[Dict[str, Any]]]] = None,
    confirmations: Optional[Dict[str, int]] = None,
) -> TriageBriefing:
    """Executes the full 3-stage triage pipeline across all 4 knowledge repositories.

    `repositories` / `confirmations` default to the live knowledge base and TSR feedback; the
    evaluation passes a frozen seed snapshot so measured results are reproducible.
    """
    start_ns = time.perf_counter_ns()
    repos = KNOWLEDGE_REPOSITORIES if repositories is None else repositories

    # Stage 1: Signal Extraction
    signals = extract_diagnostic_signals(
        problem_statement=problem_statement,
        override_component=override_component,
        override_version=override_version,
        override_resource_state=override_resource_state,
        override_environment=override_environment,
    )

    # Stage 2: Multi-Source Retrieval & Scoring across all four repositories
    category_map: List[Tuple[str, Literal[
        "Active Current Case",
        "Known Bug",
        "Recommended Playbook",
        "Past Resolved Case",
    ]]] = [
        ("active_cases", "Active Current Case"),
        ("known_bugs", "Known Bug"),
        ("playbooks", "Recommended Playbook"),
        ("past_cases", "Past Resolved Case"),
    ]

    matches: List[PrecedentMatch] = []
    records_scanned = 0
    for repo_key, category_label in category_map:
        records = repos.get(repo_key, [])
        records_scanned += len(records)
        for rec in records:
            scored = _score_candidate(category_label, rec, problem_statement, signals, confirmations)
            if scored is not None:
                matches.append(scored)

    matches.sort(
        key=lambda m: (
            m.confidence_score,
            1 if m.version_compatibility == "Exact Match" else 0,
            1 if "Verified" in m.verification_badge or "Confirmed" in m.verification_badge else 0,
        ),
        reverse=True,
    )

    # Stage 3: Guardrail Evaluation & Grounded Synthesis
    non_general_high = [
        m for m in matches
        if m.record_id != "PB-001"
        and m.confidence_score >= 72
        and m.version_compatibility in ("Exact Match", "Compatible")
        and not _is_retired_record(m.raw_record)
    ]
    is_novel = len(non_general_high) == 0

    # A customer explicitly asking about a fix from an OLDER release of the same component is a
    # version-drift question with a concrete answer ("don't apply it"), not a novel issue.
    primary = _parse_major_minor(signals.version)
    older_refs = [
        v for v in signals.referenced_versions
        if primary and _parse_major_minor(v) and _parse_major_minor(v) < primary
    ]
    if older_refs and any(
        m.version_compatibility == "Version Mismatch / Outdated"
        and m.version_direction == "older"
        and m.confidence_score >= 45
        and _same_component(m, signals)
        for m in matches
    ):
        is_novel = False

    if is_novel and not any(m.record_id == "PB-001" for m in matches):
        pb001 = next((p for p in repos.get("playbooks", []) if p["id"] == "PB-001"), None)
        if pb001:
            pb_match = _score_candidate("Recommended Playbook", pb001, problem_statement, signals, confirmations)
            if pb_match:
                matches.insert(0, pb_match)

    has_active_peer = any(
        m.category == "Active Current Case"
        and m.confidence_score >= 65
        and _same_component(m, signals)
        for m in matches
    )
    has_version_drift = any(
        m.version_compatibility == "Version Mismatch / Outdated" and _same_component(m, signals)
        for m in matches
    )

    executive_summary, action_plan, draft_reply = _build_grounded_synthesis(
        ticket_id=ticket_id,
        signals=signals,
        matches=matches,
        is_novel=is_novel,
    )

    engine_mode = "Hybrid Semantic + Metadata Grounding Engine (deterministic)"
    key = api_key or os.environ.get("GEMINI_API_KEY", "")
    if use_llm is None:
        use_llm = bool(key)
    if use_llm and key:
        refined, note = _gemini_refine_summary(key, ticket_id, signals, matches, executive_summary, is_novel)
        if refined:
            executive_summary = refined
            engine_mode = f"Hybrid Engine + Gemini grounded summary ({note})"
        else:
            engine_mode = f"Hybrid Engine (Gemini skipped: {note}; deterministic summary used)"

    latency_ms = max(1, int((time.perf_counter_ns() - start_ns) / 1_000_000))

    return TriageBriefing(
        ticket_id=ticket_id,
        severity=severity,
        signals=signals,
        is_novel_or_low_confidence=is_novel,
        has_active_peer_incident=has_active_peer,
        has_version_drift_warning=has_version_drift,
        executive_triage_summary=executive_summary,
        matches=matches,
        recommended_action_plan=action_plan,
        draft_customer_response=draft_reply,
        metrics=TriagePipelineMetrics(
            latency_ms=latency_ms,
            records_scanned=records_scanned,
            sources_queried=len(category_map),
            engine_mode=engine_mode,
        ),
    )


def _describe(matches: List[PrecedentMatch], limit: int = 3) -> str:
    parts = []
    for m in matches[:limit]:
        rec = m.raw_record
        ver = ", ".join(rec.get("applicable_versions") or rec.get("affected_versions") or [rec.get("version", "?")])
        parts.append(f"{m.record_id} ({ver})")
    return ", ".join(parts)


def _build_grounded_synthesis(
    ticket_id: str,
    signals: ExtractedSignals,
    matches: List[PrecedentMatch],
    is_novel: bool,
) -> Tuple[str, List[str], str]:
    """Summary, action plan and draft reply built ONLY from retrieved records and extracted signals."""
    comp, ver = signals.component, signals.version
    version_known = ver != "Unspecified"
    sig_str = ", ".join(signals.error_signatures or signals.symptoms)

    def usable(m: PrecedentMatch, category: str, min_conf: int) -> bool:
        return (
            m.category == category
            and m.record_id != "PB-001"
            and m.confidence_score >= min_conf
            and m.version_compatibility != "Version Mismatch / Outdated"
            and not _is_retired_record(m.raw_record)
            and m.confidence_breakdown.resolution_validity >= 50  # excludes legacy-only / closed records
            and "Unverified" not in m.verification_badge
            and _same_component(m, signals)
        )

    active_matches = [
        m for m in matches
        if m.category == "Active Current Case" and m.confidence_score >= 65 and _same_component(m, signals)
    ]
    # Thresholds are deliberately strict: a weak match must not be presented as "the" root cause.
    bug_matches = [m for m in matches if usable(m, "Known Bug", 65)]
    pb_matches = [m for m in matches if usable(m, "Recommended Playbook", 60)]
    past_matches = [m for m in matches if usable(m, "Past Resolved Case", 65)]
    outdated_matches = [
        m for m in matches
        if (m.version_compatibility == "Version Mismatch / Outdated" or _is_retired_record(m.raw_record))
        and m.category != "Active Current Case"
        and m.confidence_score >= 40
        and _same_component(m, signals)
    ]
    pb001 = next((m for m in matches if m.record_id == "PB-001"), None)
    pb001_steps = pb001.extracted_steps if pb001 else []

    # --- Novel / low-confidence path: no fabricated fix, only diagnostics + escalation ---
    if is_novel:
        summary = (
            f"Novel / Low-Confidence: no verified bug, active peer case, or confirmed fix matches "
            f"{comp} ({ver}) with [{sig_str}]. No root cause is asserted. Collect diagnostics "
            "with PB-001 and escalate to Engineering."
        )
        plan = ["Do NOT apply workarounds from other versions or unverified tickets; no verified match exists."]
        if not version_known:
            plan.append("Confirm the customer's exact product version and build; version guardrails could not run.")
        plan.extend(f"[PB-001] {step}" for step in pb001_steps)
        nearby = [m for m in matches if m.record_id != "PB-001" and _same_component(m, signals)][:2]
        if nearby:
            plan.append(
                f"For context only (not a confirmed fix): closest {comp} records are {_describe(nearby)}."
            )
        plan.append(
            f"Escalate {ticket_id} to Engineering with the diagnostic archive and flag a knowledge gap "
            f"for {comp} {ver} / {sig_str}."
        )
        first_diag = pb001_steps[0] if pb001_steps else "a full diagnostic bundle from the affected nodes"
        draft = (
            f"[DRAFT - REQUIRES TSR REVIEW] Hi, we are investigating {ticket_id} ({sig_str}) on {comp} {ver}. "
            "We have not yet found a verified known issue or fix for this exact configuration, so we will "
            "not suggest configuration changes until the cause is confirmed. To help our engineering team, "
            f"could you please collect diagnostics: {first_diag}"
        )
        return summary, plan, draft

    # --- Matched path ---
    summary_parts: List[str] = []
    if not version_known:
        summary_parts.append("Customer version not stated; confirm it before applying any steps.")
    if outdated_matches:
        target = f"the customer's {ver}" if version_known else "current use"
        summary_parts.append(
            f"Version-Drift Guardrail: not valid as-is for {target} (other version or retired): "
            f"{_describe(outdated_matches)}."
        )
    if active_matches:
        top = active_matches[0].raw_record
        summary_parts.append(
            f"Active Peer Incident: {active_matches[0].record_id} (opened {top.get('opened_ago')}, "
            f"TSR {top.get('assigned_tsr')}) shows the same pattern on {top.get('component')} {top.get('version')}."
        )
    if bug_matches:
        summary_parts.append(f"Matching known bug: {bug_matches[0].record_id} ({bug_matches[0].verification_badge}).")
    if pb_matches:
        summary_parts.append(f"Verified remediation: playbook {pb_matches[0].record_id}.")
    elif past_matches:
        summary_parts.append(
            f"Historical precedent: {past_matches[0].record_id} ({past_matches[0].verification_badge})."
        )
    if not (bug_matches or pb_matches or past_matches or active_matches):
        summary_parts.append("Only partial matches were found; verify applicability before acting.")
    summary = " ".join(summary_parts)

    plan: List[str] = []
    if not version_known:
        plan.append("Confirm the customer's exact product version; version guardrails could not run.")
    if outdated_matches:
        plan.append(
            f"REJECT steps from {_describe(outdated_matches)}: DO NOT apply them on {ver} without engineering sign-off."
        )
    if active_matches:
        plan.append(
            f"Link {ticket_id} as a concurrent peer case to {active_matches[0].record_id} and sync with "
            f"{active_matches[0].raw_record.get('assigned_tsr', 'the assigned TSR')}."
        )
    if pb_matches:
        plan.extend(f"[{pb_matches[0].record_id}] {step}" for step in pb_matches[0].extracted_steps)
    elif past_matches and past_matches[0].extracted_steps:
        plan.extend(f"[{past_matches[0].record_id}] {step}" for step in past_matches[0].extracted_steps)
    elif bug_matches and bug_matches[0].raw_record.get("workaround_playbook"):
        plan.append(f"Consult linked playbook {bug_matches[0].raw_record['workaround_playbook']}.")
    if bug_matches:
        plan.append(
            f"Attach {bug_matches[0].record_id} ({bug_matches[0].verification_badge}) to {ticket_id} for engineering tracking."
        )
    if not (pb_matches or past_matches or bug_matches):
        plan.extend(f"[PB-001] {step}" for step in pb001_steps[:2])
        if not pb001_steps:
            plan.append("Collect a diagnostic bundle before recommending configuration changes.")

    draft_parts = [f"[DRAFT - REQUIRES TSR REVIEW] Hi, thanks for the details on {ticket_id}."]
    # Only address older guidance in the customer draft when the customer themselves referenced it.
    primary = _parse_major_minor(ver)
    customer_cited_older = [
        v for v in signals.referenced_versions
        if primary and _parse_major_minor(v) and _parse_major_minor(v) < primary
    ]
    if customer_cited_older:
        draft_parts.append(
            f"Please hold off on applying the fix you mentioned from {', '.join(customer_cited_older)}; "
            f"that guidance was written for an older release and is not validated on {comp} {ver}."
        )
    if not version_known:
        draft_parts.append(
            f"Could you confirm the exact {comp} version and build you are running? Several known issues "
            "are version-specific, so we want to be sure before suggesting any changes."
        )
        return summary, plan, " ".join(draft_parts)
    if bug_matches:
        draft_parts.append(
            f"Your {comp} {ver} symptoms match a known issue we are tracking ({bug_matches[0].record_id})."
        )
    if pb_matches and pb_matches[0].extracted_steps:
        draft_parts.append(
            f"Our verified procedure ({pb_matches[0].record_id}) starts with this check: {pb_matches[0].extracted_steps[0]}"
        )
    elif pb001_steps:
        draft_parts.append(f"To confirm the cause, could you collect diagnostics: {pb001_steps[0]}")
    draft = " ".join(draft_parts)
    return summary, plan, draft


# --- Optional Gemini grounded rewrite (decision support only; never sent to customers) ---

_ID_PATTERN = re.compile(r"\b(?:CASE|BUG|PB)-\d+\b")


def _gemini_refine_summary(
    api_key: str,
    ticket_id: str,
    signals: ExtractedSignals,
    matches: List[PrecedentMatch],
    deterministic_summary: str,
    is_novel: bool,
) -> Tuple[Optional[str], str]:
    """Ask Gemini to rewrite the executive summary using ONLY the retrieved records.

    The output is rejected (and the deterministic summary kept) if it cites any record ID that
    was not retrieved, or if it is empty. Uses the public REST API via the standard library so
    no extra dependency is needed. Model is configurable with GEMINI_MODEL.
    """
    import json
    import urllib.error
    import urllib.request

    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    evidence = [
        {
            "id": m.record_id,
            "category": m.category,
            "title": m.title,
            "confidence": m.confidence_score,
            "version_compatibility": m.version_compatibility,
            "status": m.verification_badge,
            "watch_outs": m.watch_outs,
            "why": m.why_it_matched,
        }
        for m in matches[:10]
    ]
    prompt = (
        "You are a support triage assistant writing for a Technical Support Representative.\n"
        "Rewrite the draft triage summary into at most 3 concise sentences.\n"
        "Rules: use ONLY facts from EVIDENCE; cite record IDs exactly as given; never invent root "
        "causes, commands, versions or IDs; keep every version-drift and unverified warning; "
        + ("state clearly that no verified fix exists and diagnostics are required. " if is_novel else "")
        + "Return plain text only.\n\n"
        f"TICKET: {ticket_id}\nSIGNALS: {signals.model_dump_json(exclude={'signal_spans'})}\n"
        f"EVIDENCE: {json.dumps(evidence)}\nDRAFT SUMMARY: {deterministic_summary}\n"
    )
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 400},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=body,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = "".join(
            p.get("text", "") for p in data["candidates"][0]["content"]["parts"]
        ).strip()
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError) as exc:
        return None, f"call failed: {type(exc).__name__}"

    if not text:
        return None, "empty response"
    allowed = {m.record_id for m in matches}
    cited = set(_ID_PATTERN.findall(text))
    if not cited <= allowed:
        return None, f"rejected ungrounded IDs {sorted(cited - allowed)}"
    return text, model
