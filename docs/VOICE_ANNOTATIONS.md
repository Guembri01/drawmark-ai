# Voice annotations

Architects and inspectors record verbal observations during site walks. DrawMark transcribes those recordings with Whisper Large v3 and cross-references the transcripts against the AI-generated compliance findings already attached to a drawing.

---

## Pipeline

```
Browser MediaRecorder           Backend                            Whisper Large v3
─────────────────────           ───────                            ──────────────────
[user holds-to-talk]
     ↓
audio/webm; opus blob
     ↓
POST /api/v1/voice-annotations/drawing/{id}/upload   (multipart)
                                ─►  validate ext ∈ {wav,mp3,m4a,mp4,webm,ogg,flac}
                                ─►  spool to NamedTemporaryFile
                                ─►  WhisperService.transcribe_audio()
                                                                   ─►  openai/whisper-large-v3
                                                                       (DeepInfra base_url)
                                ◄─  { transcript, language, status }
                                ─►  INSERT INTO annotations (
                                       annotation_type="voice",
                                       voice_transcript=transcript,
                                       transcript_status="completed",
                                       content=transcript)
     ◄─  serialized annotation row
```

Code paths:
- Router: `backend/app/routers/voice_annotations.py`
- Service: `backend/app/services/whisper_service.py`
- Cross-validator: `backend/app/services/drawing_review_analyzer.py`
- Frontend: `frontend/src/components/VoiceAnnotation.tsx` (recorder) + `frontend/src/components/VoiceReviewActions.tsx` (trigger cross-validation)

---

## Browser recording

The frontend uses the native [`MediaRecorder` API](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder).

```ts
const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
const mr = new MediaRecorder(stream, { mimeType: 'audio/webm;codecs=opus' })
const chunks: BlobPart[] = []
mr.ondataavailable = (e) => chunks.push(e.data)
mr.onstop = async () => {
  const blob = new Blob(chunks, { type: 'audio/webm' })
  const fd = new FormData()
  fd.append('file', blob, 'walkthrough.webm')
  await api.post(`/voice-annotations/drawing/${drawingId}/upload`, fd)
}
mr.start()
```

Notes:
- The default Chrome / Edge / Firefox encoding is `audio/webm; codecs=opus`. Safari emits `audio/mp4` — both are in the allow-list.
- `Permissions-Policy: microphone=()` is set globally by the security-headers middleware; the frontend explicitly requests microphone access via the standard browser prompt. No iframe embedding is needed.
- There is no client-side chunking yet. Files larger than DeepInfra's 25 MB limit will reject — keep recordings under ~10 minutes at 64 kbps.

---

## Upload format

Multipart `POST /api/v1/voice-annotations/drawing/{drawing_id}/upload`:

| Field | Type | Required | Notes |
|---|---|---|---|
| `file` | binary | yes | Extension must be in `{.wav .mp3 .m4a .mp4 .webm .ogg .flac}` |
| `x_position` | float | no, default `0.0` | Pin x-coordinate on the drawing (`0.0–1.0` normalized; future spatial OCR will override) |
| `y_position` | float | no, default `0.0` | Pin y-coordinate |
| `color` | string | no, default `#FF5722` | Hex color for the marker |

Rejects:
- `400` empty file or missing filename
- `415` unsupported audio extension
- `404` drawing not found
- `502` Whisper call returned an error (the dict from the service contains the underlying `e`)

---

## Transcript lifecycle — `Annotation.transcript_status`

| Value | When |
|---|---|
| `not_applicable` | Text annotations (annotation_type ≠ "voice"). Default. |
| `pending` | *Reserved* — for the planned async worker path. Today the upload route is synchronous so we never write this value. |
| `completed` | Whisper returned a transcript (even an empty string falls into `failed`). |
| `failed` | Whisper returned no transcript (empty `text`). The row is still persisted with `content = "(voice annotation — transcription pending)"` so the pin survives. |

The transcript itself lives in `Annotation.voice_transcript` (`TEXT`). `Annotation.content` is also populated so legacy clients that read only `content` still see the words.

---

## Cross-validation algorithm

`POST /api/v1/drawings/{drawing_id}/voice-cross-validate` runs `drawing_review_analyzer.analyze_drawing(...)`. High-level:

1. **Fetch latest voice transcript** for the drawing. If none, returns an empty report — voice annotations are optional.
2. **Detect code domains** via regex (`_CODE_DOMAIN_PATTERNS` in `drawing_review_analyzer.py`):
   `IBC`, `ADA`, `NFPA`, `ASHRAE`, `OSHA`. Returns up to 3 evidence spans per domain.
3. **Detect voice-side severity** via keyword regex (`_SEVERITY_KEYWORDS`):
   - `critical`: *immediate*, *life-safety*, *red-flag*, *stop work*
   - `major`: *major*, *significant*, *blocker*, *key issue*
   - `minor`: *minor*, *nit*, *cosmetic*
4. **Match topics to compliance items** via `_ITEM_TOPIC_KEYWORDS` (egress, accessibility, sprinkler, energy, structural, ...).
5. **Emit four buckets:**
   - `voice_only_findings` — topics the transcript raised that no compliance item covers.
   - `ai_only_findings` — failed / needs_info compliance items the transcript doesn't mention.
   - `severity_drift` — voice escalates urgency vs the AI severity label (e.g. voice says "critical" but the item is `severity: major`).
   - `talking_points` — keyed by `code_section`, suitable for the PDF review brief.

The analyzer falls back to a deterministic rule-based path when `openai_api_key` is unset or `MOCK_FRAUD_GPT=true` is set in the env. The fallback uses the same regex stages — no LLM call is required.

Outputs feed two consumers:
- The drawing-viewer UI (`VoiceReviewActions.tsx`) — shows a side panel of agreement / disagreement counts.
- The PDF review brief (`review_brief_pdf_service.py`) — talking points get a section in the per-drawing brief, with each item linked back to the source transcript span.
