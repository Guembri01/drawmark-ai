# AI pipeline

DrawMark uses three external AI services. Each one has a deterministic mock fallback so the entire app — including the demo — runs without any API keys.

---

## Model selection

| Use case | Model | Provider | SDK |
|---|---|---|---|
| Chat completions: compliance summaries, permit conditions, drawing analysis, complexity classification | `gpt-4.1-mini-2025-04-14` | OpenAI | `openai>=1.51` (`AsyncOpenAI`) |
| Audio transcription: voice annotations | `openai/whisper-large-v3` | DeepInfra (OpenAI-compatible) | `openai` SDK with `base_url=https://api.deepinfra.com/v1/openai` |
| OCR (optional, drawings only): scanned-page text extraction | Document Intelligence | Azure | Direct REST or `azure-ai-documentintelligence` (opt-in) |

Selection rationale:
- **`gpt-4.1-mini`** — building-code prose is structured and repetitive; the mini tier hits acceptable quality at ~5–10× the cost-per-call savings vs the full 4.1 model. Temperature is held low (0.2–0.4) per call to keep outputs deterministic enough for plan-examiner review.
- **Whisper Large v3 via DeepInfra** — the audit pipeline this code is adapted from (project_13_claimiq_ai) standardised on DeepInfra for cost. OpenAI's hosted Whisper works as a fallback (`whisper-1`) if only `openai_api_key` is set.
- **Azure Document Intelligence (optional)** — when drawings arrive as scanned PDFs (rare from registered architects, common from contractors), Azure DI extracts sheet titles, schedules, and stamps. Wiring is config-only (`azure_di_endpoint` + `azure_di_key`); the OCR consumer isn't merged yet.

---

## Prompt design

All prompts live in `backend/app/services/ai_service.py`. Five conventions:

1. **Role priming**: every prompt opens with "You are a licensed building plan examiner …" or "You are a building official …". Domain priming dramatically improves first-pass output.
2. **Structured context**: project attributes are spelled out as a key-value preamble (`Building Type:`, `Occupancy:`, `Stories:`, `Sprinklered:`). No prose hand-waving.
3. **Explicit output schema** for machine-parsed prompts:
   `Return JSON with keys: "complexity" (simple/standard/complex/high_complexity), "risk_score" (0-100 integer), "review_priority" (low/normal/high/urgent). Only return raw JSON.`
4. **Bounded length** — `max_tokens` is set per call (200–800) so a runaway completion can't blow the API bill. The summary endpoint uses 600.
5. **Low temperature** — 0.2 for classification, 0.3 for analysis / conditions, 0.4 for summary prose. Never above 0.4.

---

## Mock vs real — the `ai_source` field

Every AI-produced payload carries an explicit provenance:

```json
{
  "summary": "COMPLIANCE REVIEW SUMMARY — Downtown Office Tower …",
  "ai_source": "openai",            // or "mock"
  "ai_model": "gpt-4.1-mini-2025-04-14"   // or null
}
```

- `ai_source: "openai"` — call succeeded. `ai_model` carries the resolved model id.
- `ai_source: "mock"` — `openai_api_key` was unset, the call threw, or the JSON parse failed. Output is the deterministic fallback in `ai_service.py` (`_mock_compliance_summary`, `_mock_classify_complexity`, etc.).

The UI surfaces this via the `AIGenerated` design-system primitive (`frontend/src/components/ui/AIGenerated.tsx`), which renders a small gradient badge + tooltip showing the model id or "Mocked output (no API key configured)". This is non-negotiable: examiners need to know whether they're reading an LLM output or canned text.

Whisper mirrors the same pattern via `WhisperService.provider ∈ {deepinfra, openai, mock}`.

---

## Cost budget assumptions

Per **completed compliance review** (mid-sized commercial building, ~30 compliance items):

| Call | Tokens (in/out) | Model | Approx. cost |
|---|---|---|---|
| `classify_project_complexity` | 200 / 200 | gpt-4.1-mini | < $0.001 |
| `analyze_drawing` × ~6 sheets | 400 / 800 each | gpt-4.1-mini | ~$0.02 total |
| `generate_compliance_summary` | 800 / 600 | gpt-4.1-mini | < $0.005 |
| `generate_permit_conditions` | 400 / 600 | gpt-4.1-mini | < $0.004 |
| Voice transcription (5-min recording) | n/a | whisper-large-v3 @ DeepInfra | ~$0.006 |
| **Total per review** | | | **~$0.04** |

Numbers above are order-of-magnitude estimates against published list prices, before any volume discount. The mock fallback means a CI run costs $0.

Budget the LLM line at **$50/month for 1,000 reviews**. Set a hard cap via OpenAI's usage limits — there's no internal cost governor yet.

---

## Retry / timeout strategy

Current state (verifiable in `ai_service.py` / `whisper_service.py`):

- Every call is wrapped in a `try/except` that **falls back to the mock implementation** on any failure (network, auth, rate limit, JSON parse). Failures are logged via `logger.error(…)` with the exception text, so the request returns successfully — examiners get *something* even if the API is down.
- No explicit timeout is set; the OpenAI SDK default (60s) applies. Whisper uploads on long recordings will hit this — track in v1.2.0 backlog.
- No retry. A single failure → straight to mock.

Planned (v1.2.0):
- Move LLM calls to an `arq` worker queue. Job-level retry with exponential backoff (3 attempts, 1s/4s/16s).
- Per-call timeout: 30s for chat, 120s for Whisper.
- Circuit breaker: after 5 consecutive failures within 60s, pin to mock for the next 5 minutes and emit a `Sentry`-level alert.
- Token usage logged per request (`response.usage.total_tokens`) into a `ai_call_log` table for monthly cost rollup.

Until then, treat the AI path as best-effort and rely on the mock fallback to keep the UX intact.
