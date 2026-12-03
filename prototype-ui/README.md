# Case Intelligence & Precedent Finder: Prototype UI

An interactive triage console for Technical Support Representatives (TSRs). It reads a customer problem statement, extracts diagnostic signals, and searches four sources at once: active cases, known bugs, playbooks and past resolved cases. It returns ranked, version-aware, cited precedents with a grounded action plan.

## Architecture (4 modular layers)

1. **TSR Triage Interface (`frontend/`)**: intake panel with signal refinement, categorized precedent cards (confidence breakdown, "why this matched", watch-outs, copyable steps, source citation), action checklist, draft reply (human review only), feedback log, coverage matrix and knowledge explorer. Edit `frontend/brand.js` to rebrand.
2. **Triage Orchestration Service (`backend/main.py`)**: FastAPI REST API covering triage, feedback, knowledge add/search, and measured evaluation.
3. **Unified Knowledge & Context Layer (`backend/knowledge_base.py`)**: the four repositories with version, component and status metadata, plus a frozen seed snapshot used for evaluation.
4. **Synthesis & Grounding Engine (`backend/triage_engine.py`)**: signal extraction, hybrid scoring (semantic + entity/error + version + resolution validity), guardrails and grounded synthesis.

## Guardrails

| Situation | Behaviour |
|---|---|
| Version drift | Every record version is compared with the customer's. Older records are flagged "drift" and newer ones "mismatch", their steps are excluded from the action plan, and the record's own warning text is quoted. |
| Unverified fixes | Tickets closed with no response are down-ranked, get an UNVERIFIED warning, and are never used as remediation. |
| Retired records | Obsolete or deprecated bugs and playbooks are never presented as a root cause or fix. |
| Novel issues | No root cause is asserted. The plan contains only PB-001's diagnostic steps plus an escalation. |
| Unknown version | The plan and draft ask the TSR to confirm the version before any steps are applied. |
| Human in the loop | Customer replies are drafts only. Nothing is sent automatically. |

## Quick start

From the `prototype-ui` directory:

```powershell
pip install -r requirements.txt
python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. You can also double-click `start_prototype.bat`.

### Optional: Gemini grounded summary

Set `GEMINI_API_KEY` (and optionally `GEMINI_MODEL`, default `gemini-2.5-flash`) before starting the server. Gemini then rewrites the executive summary using only the retrieved records. If its output cites a record ID that retrieval did not return, it is rejected and the deterministic summary is kept. The engine mode shown in the console tells you which path ran. With no key, the app runs fully deterministic. Never commit keys.

## Tests and measured accuracy

```powershell
python backend\test_triage.py
```

This runs 14 tests: the acceptance scenarios, a regression test for each guardrail, and an offline check that ungrounded LLM output is rejected.

`GET /api/evaluation` (shown in the **Coverage Matrix** view) runs all 20 scenarios through the pipeline against the seed dataset and reports hit@3 and guardrail pass rate. Current result: 20/20 scenarios, hit@3 100%, guardrails 100% (92/92 checks).

**Caveat:** these are in-sample numbers. The engine's concept clusters were written with these scenarios in view, so they show the guardrails work, not how well it generalizes. Held-out testing is in `../case-precedent-finder-v0/prototype/eval/`.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/triage` | Run triage (`problem_statement`, optional overrides, `use_llm`) |
| GET/POST | `/api/feedback` | TSR feedback log. "helpful" adds a small capped trust boost to that record. |
| GET/POST | `/api/knowledge` | Browse, search or add records (new records are searchable immediately) |
| GET | `/api/evaluation` | Measured coverage matrix + summary metrics |
| GET | `/api/coverage-matrix` | Matrix rows only |
| GET | `/api/presets` | The 20 demo scenarios |
