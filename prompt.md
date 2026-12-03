# Case Intelligence & Precedent Finder: AI-Assisted Support Triage & Resolution

**PROBLEM STATEMENT | Customer Support Operations & Knowledge Retrieval**

Designing an intelligent triage assistant that analyzes incoming customer problem statements and surfaces relevant historical cases, active incidents, bugs, and troubleshooting playbooks

# **1. Challenge Overview**

| **Item**                 | **Detail**                                                                                                                                                                                                                                                                                                              |
|--------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Theme**                | AI-assisted case triage, cross-repository precedent discovery, and guided resolution for technical support teams                                                                                                                                                                                                        |
| **Challenge**            | Build an intelligent **Case & Precedent Finder Assistant** that parses newly arrived customer problem descriptions, retrieves and ranks related past cases, active peer cases, known product bugs, and troubleshooting playbooks, and presents actionable resolution steps to Technical Support Representatives (TSRs). |
| **Target Users**         | Technical Support Representatives (TSRs), Escalation Engineers, and Support Operations Leads                                                                                                                                                                                                                            |
| **Platform Baseline**    | Interactive web or support-console prototype backed by a multi-source context retrieval and reasoning engine operating on representative support cases, bug records, and playbooks                                                                                                                                      |
| **Core Risk**            | Fragmented knowledge repositories and rigid keyword search cause TSRs to miss existing bugs, concurrent outages, or proven playbooks—leading to duplicate investigations, inconsistent fixes, and prolonged resolution times.                                                                                           |
| **Event dates / format** | 3-Dec-2027                                                                                                                                                                                                                                                                                                              |

# **2. Background and Context**

When a new customer support ticket arrives, a Technical Support Representative (TSR) must quickly answer three critical questions before troubleshooting from scratch: *Have we solved this before? Is someone else dealing with this right now? Is there an existing bug or official playbook for it?*

In practice, answering those questions requires manually searching across disconnected tools—historical ticket archives, active incident queues, engineering bug trackers, and internal knowledge bases. This creates **The Precedent Discovery Bottleneck**:

- **Symptom vs. Root-Cause Vocabulary Gap:** Customers describe surface-level symptoms in plain language (e.g., *"Reports hang on export after yesterday's update"*), whereas bug reports and playbooks use internal technical terminology (e.g., *"Thread-pool starvation in CSV serializer"*). Traditional keyword search misses the connection.

- **Blindness to Active & Emerging Issues:** When a new regression hits multiple customers simultaneously, several TSRs often investigate the exact same issue in parallel because standard search tools focus only on closed historical tickets rather than *current* open cases.

- **Noisy & Unverified Matches:** Broad searches return dozens of loosely related tickets from outdated product versions or abandoned threads, forcing TSRs to waste valuable triage minutes reading dead ends.

The opportunity is to build an intelligent triage companion that understands the technical intent behind a customer's problem statement and delivers ranked, version-aware, evidence-backed precedents the moment a case is opened.

## **3. The Core Challenge**

Design and build a working prototype of the **Case & Precedent Finder Assistant**. Given a newly received customer problem statement and case metadata, the assistant must extract key technical signals, search across **closed cases, open/current cases, known bugs, and troubleshooting playbooks**, and present a unified, ranked view explaining *why* each item is relevant and *what action* the TSR should take next.

## **Example Scenario**

**New Ticket \#CASE-9104 (Severity 2):** A customer submits a ticket: *"Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs stall at 80% with a timeout warning, even though CPU and memory look normal."*

- **Signal Extraction & Multi-Source Retrieval:** The assistant extracts key signals (Component: Gateway, Version: v4.2, Symptom: Batch sync stall at 80% / timeout, Resource state: Normal CPU/memory) and searches across all support repositories.

- **Unified Precedent Briefing:** Within seconds, the TSR workspace surfaces three high-confidence matches:

  1.  **Active Case (#CASE-9088 – Opened 2 hours ago):** Another customer on v4.2 reporting the exact same 80% batch stall—alerting the TSR to a live, emerging pattern.

  2.  **Known Engineering Bug (BUG-3312 – Status: Fix in Progress):** *"Connection pool exhaustion in v4.2 async batch worker under high latency."*

  3.  **Official Playbook (PB-109):** *"Mitigating v4.2 Batch Worker Pool Exhaustion"*—highlighting the verified configuration workaround and log-verification commands.

## **Three-Stage Triage Lifecycle**

- 

<table style="width:100%;">
<colgroup>
<col style="width: 26%" />
<col style="width: 36%" />
<col style="width: 36%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Triage Stage</strong></th>
<th><strong>Required Capability</strong></th>
<th><strong>Expected User Experience</strong></th>
</tr>
<tr class="odd">
<th><strong>STAGE 1: SIGNAL EXTRACTION</strong><br />
<em>(Problem Statement Parsing)</em></th>
<th>Deconstruct unstructured customer descriptions into structured diagnostic attributes: symptoms, error signatures, product version, environment, and recent changes.</th>
<th>TSR sees an automatically extracted summary of key technical signals alongside the raw ticket, with the ability to refine or add missing environment details.</th>
</tr>
<tr class="header">
<th><strong>STAGE 2: MULTI-SOURCE RETRIEVAL</strong><br />
<em>(Cross-Repository Matching)</em></th>
<th>Search simultaneously across four distinct knowledge sources: <strong>historical resolved cases</strong>, <strong>current open cases</strong>, <strong>known product bugs</strong>, and <strong>troubleshooting playbooks</strong>.</th>
<th>Assistant retrieves relevant items across all four categories without requiring the TSR to run separate queries in separate tools.</th>
</tr>
<tr class="odd">
<th><strong>STAGE 3: SYNTHESIS &amp; GUIDANCE</strong><br />
<em>(Ranked &amp; Actionable Output)</em></th>
<th>Rank matches by technical relevance, version compatibility, and resolution validity; summarize root causes and extract step-by-step troubleshooting actions.</th>
<th>TSR views clean, categorized match cards showing confidence scores, <em>"Why this matched"</em> explanations, verified fixes/workarounds, and direct source citations.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **Key Problem Situations & Edge Cases to Handle**

- 

| **Problem Situation**                | **Technical / Operational Risk**                                                                                                                  | **Required Demonstration**                                                                                                                   |
|--------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------|
| **Symptom-to-Root-Cause Mismatch**   | Customers describe user-facing behavior while engineering bugs describe internal code modules, causing lexical searches to fail.                  | Semantic matching that maps customer-reported symptoms to underlying technical failure modes in bugs and playbooks.                          |
| **Concurrent / Emerging Incidents**  | Multiple customers report a brand-new outage before a formal bug or playbook exists; TSRs duplicate investigation effort.                         | Real-time matching against **current open cases** that flags active peer tickets and links investigating TSRs.                               |
| **Version & Environment Drift**      | A high-similarity historical case comes from an older software version whose workaround is obsolete or harmful on the customer's current version. | **Metadata- and version-aware filtering** that prioritizes matching versions and explicitly flags version mismatches on older precedents.    |
| **Unverified vs. Confirmed Fixes**   | Historical tickets closed as "no response" or containing speculative comments get surfaced alongside verified resolutions.                        | Resolution-quality weighting that distinguishes **confirmed fixes and approved playbooks** from unverified workarounds.                      |
| **Novel Issues with No Exact Match** | A brand-new edge case has no matching bug or identical ticket, risking fabricated recommendations.                                                | Transparent low-confidence indicators that surface the closest diagnostic playbooks for data collection without inventing false root causes. |

# **4. Expected Solution and Deliverables**

## **Core Functional Pillars**

1.  **Unified Multi-Source Indexing:** Ingest and structure four distinct data types—historical resolved cases, active open cases, engineering bug records, and troubleshooting playbooks—preserving metadata such as product version, component, status, and resolution outcome.

2.  **Diagnostic Signal Extraction:** Parse incoming customer problem statements to separate core technical symptoms and environment constraints from conversational noise.

3.  **Hybrid Relevance & Validity Ranking:** Score candidate matches using a combination of semantic similarity, exact error/entity overlap, product version alignment, and resolution verification status.

4.  **Explainable Precedent Cards:** Present every surfaced case, bug, or playbook with a concise explanation of *why* it matches the new ticket, key differences to watch for, and extracted next steps.

5.  **TSR Feedback & Escalation Loop:** Allow TSRs to mark a precedent as *Helpful / Confirmed Fix*, link duplicate active cases, or flag a gap when no bug/playbook exists for a recurring issue.

## **Reference Architecture & Capabilities**

Solutions should be organized into four modular layers:

- **TSR Triage Interface (Web UI)**

  - New-case intake panel displaying the customer problem statement and extracted diagnostic signals.

  - Categorized results workspace grouping matches into **Known Bugs**, **Recommended Playbooks**, **Past Resolved Cases**, and **Active Current Cases** with expandable resolution summaries and citations.

- **Triage Orchestration Service (Backend API)**

  - Service layer coordinating signal extraction, parallel multi-source search, ranking rules, and user feedback logging.

- **Unified Knowledge & Context Layer**

  - Structured and semantic index spanning ticket archives, live case queues, bug trackers, and runbook repositories with metadata filtering (version, component, status).

- **Synthesis & Grounding Engine**

  - Structured reasoning layer that generates concise match rationales and step-by-step action summaries strictly grounded in retrieved records.

## **Expected Deliverables**

- 

| **Deliverable**                           | **Description**                                                                                                                                                                        |
|-------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Working Prototype**                     | End-to-end interactive application where a TSR inputs or selects a new customer ticket and receives ranked, explainable matches across past cases, current cases, bugs, and playbooks. |
| **Architecture & Triage Flow Diagram**    | One-page technical diagram illustrating: *Multi-Source Ingestion → Customer Signal Extraction → Parallel Retrieval & Version Filtering → Relevance Ranking → Grounded TSR Synthesis*.  |
| **Precedent & Edge-Case Coverage Matrix** | Structured table documenting tested triage scenarios (symptom-to-bug mapping, concurrent incident clustering, version mismatch handling, novel issue fallback) and retrieval accuracy. |
| **End-to-End Solution Walkthrough**       | Live walkthrough demonstrating triage of multiple incoming customer cases across historical, active, bug, and playbook knowledge sources.                                              |

## **Minimum Acceptance Criteria**

Solutions must demonstrate three scenarios end-to-end:

1.  **Historical Case + Playbook Resolution:** Submit a customer problem statement written in non-technical language; demonstrate the assistant matching the underlying technical bug, surfacing the corresponding playbook, and extracting the exact resolution steps.

2.  **Active Incident & Concurrent Case Detection:** Submit a newly reported issue that matches an *open, unresolved* case from another customer; demonstrate the assistant alerting the TSR to the active peer case and linked bug status.

3.  **Version-Mismatch & Novel-Issue Guardrail:** Submit a case involving a newer product version or novel symptom; demonstrate the assistant flagging outdated version precedents and recommending diagnostic playbooks without fabricating a fix.

# **5. Evaluation Criteria**

- 

| **Criterion**                                   | **Weight** | **Assessment Focus**                                                                                                                                                 |
|-------------------------------------------------|------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Retrieval Precision & Cross-Source Coverage** | **25%**    | Accuracy in surfacing relevant matches across all four sources (past cases, current cases, bugs, playbooks) despite vocabulary gaps between customers and engineers. |
| **Synthesis Quality & Explainability**          | **25%**    | Clarity of *"Why this matched"* rationales, accurate extraction of actionable troubleshooting steps, and strict grounding in source records.                         |
| **Version & Edge-Case Guardrails**              | **20%**    | Handling of version mismatches, unverified ticket threads, concurrent active incidents, and low-confidence/novel issues without hallucination.                       |
| **TSR Workflow UX & Actionability**             | **15%**    | Clean, scannable layout that reduces triage time and cognitive load rather than forcing TSRs to read long raw documents.                                             |
| **Demo Quality & Operational Impact**           | **15%**    | Clear end-to-end execution across all three minimum acceptance scenarios with realistic support datasets and measurable triage efficiency gains.                     |

# **6. Out of Scope (Non-Goals)**

- **Autonomous Customer Responses Without TSR Approval:** The assistant is a decision-support tool for TSRs and must **never** automatically send troubleshooting instructions or replies directly to customers without human review.

- **Training Custom Foundation Models from Scratch:** Solutions must use existing foundation models paired with context retrieval and structured ranking rather than training custom models from scratch.

- **Replacing Enterprise CRM, Ticketing, or Bug-Tracking Systems:** Participants do not need to build a full ticketing or bug-management platform; an intelligent triage layer operating over representative datasets is sufficient.

- **Automated Engineering Code Fixes or Bug Closure:** The assistant may link cases to existing bugs or flag recurring issues for escalation, but must not automatically modify source code or change engineering bug statuses.

# **7. Rules and Logistics**

<table>
<colgroup>
<col style="width: 31%" />
<col style="width: 68%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Item</strong></th>
<th><strong>Detail</strong></th>
</tr>
<tr class="odd">
<th><strong>Registration deadline</strong></th>
<th>3-Nov-2027, 12 Noon</th>
</tr>
<tr class="header">
<th><strong>Hackathon duration</strong></th>
<th>4-7 hrs</th>
</tr>
<tr class="odd">
<th><strong>Team size and composition</strong></th>
<th>Individual or Group, up to 5 TMs.</th>
</tr>
<tr class="header">
<th><strong>Data and tools allowed</strong></th>
<th>Approved enterprise AI tools only; no confidential or client data in test material</th>
</tr>
<tr class="odd">
<th><strong>Submission format</strong></th>
<th>Prototype, framework document, trap coverage matrix and pitch</th>
</tr>
<tr class="header">
<th><strong>Judging panel</strong></th>
<th>Jury panel available at location</th>
</tr>
<tr class="odd">
<th><strong>Contact / Organiser</strong></th>
<th><p>Sonam Upadhyay (237636)</p>
<p>Nijil Chandran (239997)</p>
<p>Shruthi Bathi (2367694)</p>
<p>Sayantan Laha (1007716)</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>
