# Pehli Salah

Voice-first symptom triage for India. Speak in your language, get a spoken answer on **how urgent it is and what to do**.

> Guidance only, not a diagnosis. Emergency numbers in India: **108** (ambulance) and **112** (any emergency).

**Demo video (2 min):** https://youtu.be/hmnZ9kp2ys0 · **Pitch deck:** [submission/PehliSalah_pitch_deck.pdf](submission/PehliSalah_pitch_deck.pdf)

## Run (no keys needed)

```bash
docker compose up --build
# open http://localhost:8000 in Chrome or Edge, allow the microphone, tap the mic
```

Languages: **English, Hindi, Telugu** (script or Roman letters, mixed speech is fine).
Optional: `ANTHROPIC_API_KEY=sk-ant-... docker compose up --build` lets Claude understand freer speech and phrase the answer naturally.
Without a key the app runs fully offline with a built-in vocabulary and vetted Hindi/Telugu advice.

Without Docker: `python -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/uvicorn app.main:app` · tests: `.venv/bin/pytest`

## How it works

```
 speech (browser Web Speech API, chosen language)
   │
   ▼  1. LISTEN   Claude turns messy speech/code-mixed text into a fixed schema
   │              (symptom ids, severity, duration, age, pregnancy). It does NOT judge urgency.
   │              Offline: keyword lexicon (en/hi/te).
   ▼  2. DECIDE   Deterministic rules engine (app/engine.py): red flags -> EMERGENCY / URGENT / SOON / HOME.
   │              No LLM, same input gives the same answer, unit-tested.
   ▼  3. TELL     Vetted English advice lines -> Claude translates into simple spoken language.
   │              Safety check: an emergency message must contain "108", else built-in text is used.
   ▼
 spoken answer (browser speech synthesis) + on-screen text and the full reasoning trace
```

Why this split: the model never decides how dangerous something is, so the safety-critical decision is auditable and testable. The
model is used only where language flexibility is needed (understanding speech, speaking naturally).

Failure behaviour: if the LLM is down, refuses, or returns a bad translation, the app silently falls back to the offline path (see `notes` in the API response and UI).

## Voices

A **Voice** picker under the language buttons lists the voices installed on the device (best first), with a Test button and a speed slider. If a device has no voice for a language, the Docker image provides a **built-in basic offline voice** (espeak-ng, Hindi/Telugu/English), so answers are still spoken; if that is unavailable the answer is shown as text. Emergency answers say call **108** (ambulance) or **112** (any emergency). Pehli Salah does not replace emergency services.

## Try it: sample prompts

The left sidebar lists 16 example prompts in English, Hindi and Telugu (chest pain, fever, bites, first aid, private health). Tap one to run it; two-step ones show a "Next, try answering" chip. The list lives in `app/samples.py` and `tests/test_samples.py` runs every sample through the pipeline and checks its stated urgency, so every example shown is tested.

## Flow details

- One follow-up voice question at most ("Who is unwell, and how old?"), skipped when the symptoms already look like an emergency. The mic reopens automatically.
- 85 symptoms recognised, including sensitive topics (piles, anal pain, black or bloody stool, bowel-habit change, genital discharge/sores, testicular pain, erection and sexual problems, HIV/STI exposure, sexual assault, missed period), plus: chest pain, palpitations, stroke signs, breathlessness, bleeding, meningitis signs, fever, cough, cold, diarrhoea/vomiting, jaundice, urine burning, thirst (sugar), swelling, burns, injuries, tooth/ear/eye/back/joint pain, acidity, constipation, itching, snake bite, poisoning.
- Rules cover: heart attack, stroke (FAST), newborn/child/elder fever, pregnancy danger signs (bleeding, high BP signs), long fever (dengue/malaria/typhoid test), dehydration (ORS), TB screening for long cough, UTI/kidney infection, burns first-aid, chronic-condition bump, anything lasting 7+ days, measured temperature (102°F+ urgent, 105°F+ emergency), child danger signs (very drowsy, cannot drink), heat stroke.
- The offline extractor understands number words (तीन दिन, మూడు రోజులు, teen din), age cues (newborn, बुज़ुर्ग, 8 महीने), pregnancy, long-term conditions.
- API: `POST /api/triage {text, lang, profile?, asked?}`; `GET /api/health`.

## Gas vs heart, and first aid

- **Chest pain triggers one smart follow-up** (heavy/squeezing/spreads to arm, jaw, back? or burning after food, better with a burp? plus age). Sweating, breathlessness, dizziness, severe pain or spread to arm/jaw is always an emergency. Effort-triggered pain is treated as possible angina (doctor today). Burning/after-food pain is called "gas-like" **only** if under 40, no diabetes/BP/heart disease and no red flags, and the message still carries the 108 safety net. Everything else is treated as possibly cardiac.
- **First-aid steps are spoken while help is coming** (max 2 in an emergency to stay short): CPR, choking (adult and baby), severe bleeding, snake bite (what NOT to do), seizure, unconscious, poisoning, heart attack, stroke, burns, fractures, dog/monkey bite (wash 15 min, rabies injection today), electric shock, drowning, nosebleed, allergic reaction, eye injury.

## Privacy for sensitive topics

For private topics (anal, sexual and reproductive health) the answer is **not read aloud automatically**. It is shown as text with a *Listen (use earphones)* button, and the advice adds a non-judgmental note. Sexual-assault answers give 112 / 181 and say it is not the person's fault. HIV exposure within 3 days points to PEP at a government hospital (free, private); later exposure points to ICTC testing.

## Limits (honest)

- Speech recognition uses the browser (Chrome/Edge). Quality for Indian languages depends on the device; typing is a fallback.
- Some devices lack a Telugu voice; the text is always shown.
- Offline extraction is keyword based, so very unusual phrasing can be missed; add words to `app/lexicon.py` or use an API key.
- Not a medical device. Rules are a small, conservative starter set and need clinical review before any real launch.

## Layout

`app/engine.py` rules · `app/catalog.py` vetted advice en/hi/te · `app/lexicon.py` offline extractor · `app/llm.py` Claude stages · `app/main.py` API · `static/index.html` voice UI · `tests/`
