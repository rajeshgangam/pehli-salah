"""LLM stages 1 and 3 (Claude via the official Anthropic SDK). Both degrade to offline mode."""
from __future__ import annotations

import logging
import os
from typing import Optional

from pydantic import BaseModel

from .catalog import line
from .engine import Profile, Symptom, SYMPTOM_IDS

log = logging.getLogger("pehlisalah")
MODEL = os.environ.get("PEHLISALAH_MODEL", "claude-opus-5-5")

LANG_NAMES = {"en": "English", "hi": "Hindi", "te": "Telugu"}
SUPPORTED = tuple(LANG_NAMES)

_client = None


def enabled() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def client():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic(timeout=30.0, max_retries=1)
    return _client


EXTRACT_SYSTEM = f"""You are the listening step of a health triage tool for people in India.
The user spoke (speech-to-text, so expect errors, code-mixing and Hinglish/Tenglish) about their own
or a family member's health problem. The speaker uses English, Hindi or Telugu (script or Roman letters, often mixed). Convert it into the structured profile. Rules:
- Use ONLY these symptom ids: {', '.join(SYMPTOM_IDS)}. Skip anything that does not map to one.
- Do NOT diagnose, do NOT judge urgency, do NOT give advice. Only record what the speaker said.
- severity: "severe" only if the speaker stresses it (very bad, unbearable, too much); "mild" if they play it down; else "unknown".
- duration_days: number of days the symptom has lasted if stated (a week = 7, yesterday = 1, since this morning = 0.5), else null.
- age_years: the patient's age in years (months/12 for babies) if stated; null if not stated. If the speaker talks about themself and gives no age, null.
- temperature_f: the measured body temperature converted to Fahrenheit if a number is stated (39 C = 102.2), else null.
- pregnant: true only if stated, else null. conditions: only long-term illnesses that are stated.
- chest_burning = burning or gas-like chest discomfort, or chest pain after food relieved by burping. arm_jaw_pain = pain spreading to arm, shoulder, jaw or back. exertional_pain = chest pain brought on by walking or effort. Record these only if the speaker says them; chest_pain may be present together with them.
- Use heavy_bleeding only for a lot of bleeding; blood_stool/blood_cough/vomiting_blood for blood in those.
"""


class _Extraction(BaseModel):
    symptoms: list[Symptom]
    age_years: Optional[float] = None
    pregnant: Optional[bool] = None
    conditions: list[str] = []
    temperature_f: Optional[float] = None


def extract(text: str, lang: str, prior_question: str | None) -> Profile:
    ctx = f"(The assistant just asked: {prior_question!r})\n" if prior_question else ""
    resp = client().messages.parse(
        model=MODEL,
        max_tokens=4000,
        system=EXTRACT_SYSTEM,
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": f"{ctx}Language hint: {lang}\nSpeaker said:\n{text}"}],
        output_format=_Extraction,
    )
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise RuntimeError(f"extraction unavailable (stop_reason={resp.stop_reason})")
    e = resp.parsed_output
    valid = {"diabetes", "hypertension", "heart_disease", "asthma", "kidney_disease"}
    return Profile(symptoms=e.symptoms, age_years=e.age_years, pregnant=e.pregnant,
                   conditions=[c for c in e.conditions if c in valid],
                   temperature_f=e.temperature_f)  # type: ignore[misc]


TRANSLATE_SYSTEM = """You translate vetted medical advice for a voice assistant used in India.
Rewrite the numbered English lines as ONE short spoken message in the target language, in simple
everyday words a person with little schooling understands, as if speaking to a neighbour.
Hard rules: keep every instruction and its order; do not add, remove or soften any medical advice;
keep the numbers 104 and 108 exactly as digits; no lists, no markdown, no emojis. Output only the message."""


def translate(lines_en: list[str], lang: str) -> str:
    name = LANG_NAMES.get(lang, lang)
    body = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(lines_en))
    resp = client().messages.create(
        model=MODEL,
        max_tokens=4000,
        system=TRANSLATE_SYSTEM,
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": f"Target language: {name}\n\n{body}"}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("translation refused")
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    if not text:
        raise RuntimeError("empty translation")
    return text


def offline_lines(keys: list[str], lang: str) -> list[str]:
    return [line(k, lang) for k in keys]
