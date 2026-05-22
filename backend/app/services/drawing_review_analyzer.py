"""Phase B — voice annotation ↔ AI compliance findings cross-validation.

Per the PDF spec for project_33 (DrawMark AI):
    "Architects record verbal review comments during site walks; the system
     cross-references those comments against IBC / ADA / NFPA / ASHRAE
     compliance findings already attached to the drawing set; flags
     contradictions, missing-flag cases, and produces a review brief for the
     permit submission."

This service:
- Reads the latest voice annotation transcript for a drawing
- Extracts the code domains mentioned (IBC / ADA / NFPA / ASHRAE / OSHA)
- Cross-checks against compliance items already on the review
- Flags:
    voice_only_findings   — issues the voice raised that no compliance item covers
    ai_only_findings      — failed compliance items not echoed in the voice review
    severity_drift        — voice escalates urgency vs AI severity label
- Generates talking points keyed by code section.

Falls back to a deterministic rule-based analyzer when MOCK_FRAUD_GPT=true
or when openai_api_key is empty (offline-safe tests).
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional

import openai

from app.config import settings


_CODE_DOMAIN_PATTERNS: Dict[str, List[str]] = {
    "IBC": [r"\bibc\b", r"\binternational\s+building\s+code\b", r"\bibc\s*\d{4}\b"],
    "ADA": [r"\bada\b", r"\baccessibilit\w+\b", r"\bwheelchair\b", r"\bturning\s+radius\b"],
    "NFPA": [r"\bnfpa\s*\d*\b", r"\bfire\s+(alarm|sprinkler|exit|egress)\b", r"\blife\s+safety\b"],
    "ASHRAE": [r"\bashrae\b", r"\benergy\s+code\b", r"\bvav\b", r"\bhvac\s+(efficiency|sizing)\b"],
    "OSHA": [r"\bosha\b", r"\bguardrail\b", r"\bfall\s+protection\b"],
}

# Severity keywords (voice-side escalation cues)
_SEVERITY_KEYWORDS: Dict[str, List[str]] = {
    "critical": [r"\b(immediate(ly)?|life[-\s]?safety|critical|red[-\s]?flag|stop\s+work)\b"],
    "major": [r"\b(major|significant|substantial|key\s+issue|blocker)\b"],
    "minor": [r"\b(minor|small|nit|cosmetic|stylistic)\b"],
}


def _find(text: str, patterns: List[str]) -> List[str]:
    if not text:
        return []
    out: list[str] = []
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            start = max(0, m.start() - 20)
            end = min(len(text), m.end() + 50)
            span = text[start:end].strip()
            if span and span not in out:
                out.append(span)
    return out[:3]


def detect_code_domains(transcript: str) -> Dict[str, List[str]]:
    return {k: ev for k, p in _CODE_DOMAIN_PATTERNS.items() if (ev := _find(transcript, p))}


def detect_voice_severity(transcript: str) -> str:
    if not transcript:
        return "unspecified"
    for sev in ("critical", "major", "minor"):
        if any(re.search(pat, transcript, flags=re.IGNORECASE) for pat in _SEVERITY_KEYWORDS[sev]):
            return sev
    return "unspecified"


# Topical keywords commonly tied to specific compliance items.
_ITEM_TOPIC_KEYWORDS: Dict[str, List[str]] = {
    "egress": ["egress", "exit", "evacuation", "door swing", "occupant load"],
    "accessibility": ["accessibility", "ada", "ramp", "wheelchair", "grab bar", "clearance"],
    "fire_safety": ["sprinkler", "fire alarm", "smoke detector", "fire rating", "fire wall", "occupancy"],
    "energy": ["insulation", "u-value", "r-value", "envelope", "lighting power", "vav"],
    "structural": ["load bearing", "column", "beam", "lateral", "seismic"],
    "plumbing": ["water heater", "pipe", "fixture count", "flush"],
}


def _item_topic(item: Dict[str, Any]) -> str | None:
    """Crude classification of a compliance item into one of our topical buckets."""
    txt = " ".join([
        str(item.get("requirement") or ""),
        str(item.get("finding") or ""),
        str(item.get("correction_required") or ""),
    ]).lower()
    for topic, kws in _ITEM_TOPIC_KEYWORDS.items():
        if any(kw in txt for kw in kws):
            return topic
    return None


def _topic_in_transcript(topic: str, transcript: str) -> bool:
    tlow = transcript.lower()
    return any(kw in tlow for kw in _ITEM_TOPIC_KEYWORDS.get(topic, []))


def detect_voice_only_findings(
    transcript: str, compliance_items: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Topics raised in voice but with no matching compliance item on file."""
    if not transcript:
        return []
    item_topics = {t for t in (_item_topic(it) for it in compliance_items) if t}
    out: list[dict] = []
    for topic in _ITEM_TOPIC_KEYWORDS:
        if _topic_in_transcript(topic, transcript) and topic not in item_topics:
            out.append({
                "topic": topic,
                "note": (
                    f"Voice review raised a {topic.replace('_',' ')} issue but no compliance "
                    "item is on the review; AI may have missed it — verify before permit submission."
                ),
            })
    return out


def detect_ai_only_findings(
    transcript: str, compliance_items: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Failed compliance items that the voice review did NOT echo."""
    out: list[dict] = []
    for it in compliance_items:
        status = (it.get("status") or "").lower()
        if status not in {"failed", "non_compliant", "violation"}:
            continue
        topic = _item_topic(it)
        if topic and not _topic_in_transcript(topic, transcript):
            out.append({
                "item_id": it.get("id"),
                "code_standard": it.get("code_standard"),
                "code_section": it.get("code_section"),
                "topic": topic,
                "severity": it.get("severity"),
                "note": (
                    f"AI flagged a {it.get('code_standard')} {it.get('code_section')} "
                    "violation that the reviewer did not mention — confirm reviewer agrees "
                    "before closing the review."
                ),
            })
    return out


_SEVERITY_RANK = {"critical": 3, "major": 2, "minor": 1, "unspecified": 0, None: 0, "": 0}


def detect_severity_drift(
    voice_severity: str, compliance_items: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Voice escalates beyond AI's labeled severity (or vice versa)."""
    if voice_severity == "unspecified" or not compliance_items:
        return []
    voice_rank = _SEVERITY_RANK.get(voice_severity, 0)
    max_ai_rank = max(
        (_SEVERITY_RANK.get((it.get("severity") or "").lower(), 0) for it in compliance_items),
        default=0,
    )
    out: list[dict] = []
    if voice_rank > max_ai_rank and voice_severity == "critical":
        out.append({
            "type": "voice_escalates_severity",
            "voice_severity": voice_severity,
            "max_ai_severity": max(
                (it.get("severity") for it in compliance_items if it.get("severity")),
                default=None,
                key=lambda x: _SEVERITY_RANK.get((x or "").lower(), 0),
            ),
            "note": (
                "Voice reviewer flagged a critical / life-safety concern but no compliance "
                "item is labeled critical — escalate before permit submission."
            ),
        })
    return out


class DrawingReviewAnalyzer:
    """Cross-validate voice annotations against the drawing's compliance findings."""

    def __init__(self) -> None:
        self.mock_mode = (
            os.environ.get("MOCK_FRAUD_GPT", "").lower() in {"1", "true", "yes"}
            or not getattr(settings, "openai_api_key", None)
        )
        self.client = openai.AsyncOpenAI(api_key=getattr(settings, "openai_api_key", None) or "sk-mock")
        self.model = settings.openai_model

    async def analyze(
        self,
        transcript: str,
        drawing: Dict[str, Any],
        compliance_items: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        if not (transcript or "").strip():
            return {
                "mode": "no_transcript",
                "code_domains": {},
                "voice_severity": "unspecified",
                "voice_only_findings": [],
                "ai_only_findings": [],
                "severity_drift": [],
                "talking_points": [],
            }

        domains = detect_code_domains(transcript)
        voice_sev = detect_voice_severity(transcript)
        voice_only = detect_voice_only_findings(transcript, compliance_items)
        ai_only = detect_ai_only_findings(transcript, compliance_items)
        drift = detect_severity_drift(voice_sev, compliance_items)

        talking_points: list[dict] = []
        for v in voice_only:
            talking_points.append({
                "topic": f"voice_only:{v['topic']}",
                "severity": "high",
                "point": v["note"],
            })
        for a in ai_only:
            talking_points.append({
                "topic": f"ai_only:{a.get('topic','unknown')}",
                "severity": a.get("severity", "major"),
                "point": a["note"],
            })
        for d in drift:
            talking_points.append({
                "topic": d["type"],
                "severity": "critical",
                "point": d["note"],
            })
        if not voice_only and not ai_only and not drift:
            talking_points.append({
                "topic": "summary",
                "severity": "info",
                "point": (
                    "Voice review is consistent with the AI compliance findings; "
                    "permit submission package can proceed."
                ),
            })

        result: Dict[str, Any] = {
            "mode": "deterministic" if self.mock_mode else "gpt_attempted",
            "code_domains": domains,
            "voice_severity": voice_sev,
            "voice_only_findings": voice_only,
            "ai_only_findings": ai_only,
            "severity_drift": drift,
            "talking_points": talking_points,
        }

        if self.mock_mode:
            return result

        try:
            import json
            prompt = (
                "You are a senior code reviewer. Given the reviewer's voice annotation + "
                "the AI compliance findings on this drawing, produce: (a) a 4-6 sentence "
                "permit-ready narrative, (b) 3-5 talking points the architect can use to "
                "answer the city. Return ONLY valid JSON: "
                "{\"narrative\": str, \"talking_points\":[str]}.\n\n"
                f"DRAWING:\n{json.dumps(drawing, default=str)[:800]}\n\n"
                f"COMPLIANCE ITEMS:\n{json.dumps(compliance_items, default=str)[:1500]}\n\n"
                f"VOICE ANNOTATION:\n{transcript[:1500]}\n"
            )
            resp = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                timeout=20,
                response_format={"type": "json_object"},
            )
            payload = json.loads(resp.choices[0].message.content or "{}")
            if payload.get("narrative"):
                result["narrative"] = payload["narrative"]
            for p in payload.get("talking_points", []) or []:
                if isinstance(p, str) and p.strip():
                    result["talking_points"].append({
                        "topic": "gpt", "severity": "info", "point": p.strip(),
                    })
            result["mode"] = "gpt"
        except Exception as e:
            result["error"] = str(e)[:200]
            result["mode"] = "fallback"
        return result
