from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import lexicon, llm
from .catalog import line
from .engine import Profile, triage
from .samples import SAMPLES

log = logging.getLogger("pehlisalah")
app = FastAPI(title="Pehli Salah")
STATIC = Path(__file__).resolve().parent.parent / "static"


class TriageRequest(BaseModel):
    text: str
    lang: str = "en"  # ISO 639-1, from the speech recogniser the user chose
    profile: Optional[Profile] = None  # state carried between voice turns
    asked: Optional[str] = None  # catalog key of the question we asked last turn


def spoken_ok(text: str, level: int) -> bool:
    """Safety check on LLM output: an emergency message must carry the 108 number."""
    return bool(text) and (level < 3 or "108" in text)


@app.post("/api/triage")
def api_triage(req: TriageRequest):
    lang = req.lang if req.lang in llm.SUPPORTED else "en"
    mode = "online" if llm.enabled() else "offline"
    notes: list[str] = []
    text = req.text.strip()

    # ---- Stage 1: speech text -> structured profile (LLM, or keyword lexicon offline)
    new: Profile | None = None
    if llm.enabled():
        try:
            new = llm.extract(text, lang, line(req.asked, "en") if req.asked else None)
        except Exception as e:  # noqa: BLE001 - any failure must degrade, never break the user
            log.warning("LLM extract failed, using offline lexicon: %s", e)
            notes.append("extract_fallback")
            mode = "offline"
    if new is None:
        new = lexicon.extract(text, awaiting_age=req.asked == "q_age")
    profile = (req.profile or Profile()).merge(new)

    # ---- Stage 2: deterministic engine decides urgency
    result = triage(profile, allow_followup=req.asked is None)

    if result.followup:
        spoken = line(result.followup, lang)  # vetted text already exists in all 3 languages
        return {"mode": mode, "profile": profile, "result": result, "spoken": spoken,
                "asked": result.followup, "done": False, "notes": notes}

    # ---- Stage 3: vetted English advice -> user's language (LLM), with offline templates as fallback
    lines_en = llm.offline_lines(result.advice_keys, "en")
    spoken = None
    if llm.enabled() and mode == "online" and lang != "en":
        try:
            cand = llm.translate(lines_en, lang)
            if spoken_ok(cand, result.level):
                spoken = cand
            else:
                notes.append("translation_failed_safety_check")
        except Exception as e:  # noqa: BLE001
            log.warning("LLM translate failed, using built-in text: %s", e)
            notes.append("translate_fallback")
    if spoken is None:
        spoken = " ".join(llm.offline_lines(result.advice_keys, lang))
    return {"mode": mode, "profile": profile, "result": result, "spoken": spoken,
            "advice_en": lines_en, "asked": None, "done": True, "notes": notes}


@app.get("/api/samples")
def samples():
    return [{k: v for k, v in x.items() if k != "expect"} | {"expect": x["expect"]} for x in SAMPLES]


@app.get("/api/health")
def health():
    return {"ok": True, "llm": llm.enabled(), "model": llm.MODEL if llm.enabled() else None}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
