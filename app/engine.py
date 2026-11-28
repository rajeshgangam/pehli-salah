"""Deterministic triage engine. No LLM, no randomness: same input -> same output.

Stage 2 of the pipeline. The LLM only turns speech into a Profile (stage 1) and
turns the vetted advice into the user's language (stage 3). Urgency is decided here.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

SYMPTOM_IDS = [
    "fever", "cough", "breathless", "chest_pain", "headache", "vomiting", "diarrhea",
    "abdominal_pain", "rash", "sore_throat", "body_ache", "fatigue", "dizziness",
    "bleeding", "heavy_bleeding", "blood_stool", "blood_cough", "vomiting_blood",
    "unconscious", "seizure", "stiff_neck", "sweating", "facial_droop",
    "one_side_weakness", "slurred_speech", "snake_bite", "poisoning",
    "weight_loss", "night_sweats",
    # added: everyday complaints and more danger signs
    "runny_nose", "joint_pain", "back_pain", "toothache", "ear_pain", "eye_pain",
    "urine_burning", "excess_thirst", "constipation", "acidity", "loss_of_appetite",
    "palpitations", "swelling", "itching", "burn_injury", "injury", "yellow_eyes",
    "vision_blur", "confusion", "reduced_urine",
    "lethargy", "not_drinking", "heat_stroke",
    # anal / bowel
    "piles", "anal_pain", "black_stool", "bowel_change",
    # sexual and reproductive health
    "genital_discharge", "genital_sore", "genital_itch", "testicular_pain", "sex_pain",
    "sexual_dysfunction", "sti_exposure", "sexual_assault", "blood_urine", "foreign_object",
    "missed_period", "painful_erection",
    # chest pain discriminators
    "chest_burning", "arm_jaw_pain", "exertional_pain",
    # first-aid situations
    "choking", "not_breathing", "animal_bite", "electric_shock", "drowning", "nosebleed",
    "fracture", "allergic_reaction", "eye_injury",
    "sunken_eyes",
]
SENSITIVE = {
    "piles", "anal_pain", "black_stool", "bowel_change", "genital_discharge", "genital_sore",
    "genital_itch", "testicular_pain", "sex_pain", "sexual_dysfunction", "sti_exposure",
    "sexual_assault", "foreign_object", "missed_period", "painful_erection",
}
SymptomId = Literal[tuple(SYMPTOM_IDS)]  # type: ignore[valid-type]
Severity = Literal["mild", "moderate", "severe", "unknown"]
Condition = Literal["diabetes", "hypertension", "heart_disease", "asthma", "kidney_disease"]
LEVEL_NAMES = ["HOME", "SOON", "URGENT", "EMERGENCY"]


class Symptom(BaseModel):
    id: SymptomId
    severity: Severity = "unknown"
    duration_days: Optional[float] = None


class Profile(BaseModel):
    symptoms: list[Symptom] = Field(default_factory=list)
    age_years: Optional[float] = None
    pregnant: Optional[bool] = None
    conditions: list[Condition] = Field(default_factory=list)
    temperature_f: Optional[float] = None  # measured body temperature, if the speaker gave a number

    def merge(self, new: "Profile") -> "Profile":
        by_id = {s.id: s for s in self.symptoms}
        for s in new.symptoms:
            old = by_id.get(s.id)
            if old:
                if s.severity != "unknown":
                    old.severity = s.severity
                if s.duration_days is not None:
                    old.duration_days = s.duration_days
            else:
                by_id[s.id] = s
        return Profile(
            symptoms=list(by_id.values()),
            age_years=new.age_years if new.age_years is not None else self.age_years,
            pregnant=new.pregnant if new.pregnant is not None else self.pregnant,
            conditions=sorted(set(self.conditions) | set(new.conditions)),
            temperature_f=new.temperature_f if new.temperature_f is not None else self.temperature_f,
        )


class Finding(BaseModel):
    level: int
    reason: str  # catalog key, e.g. "r_chest_emergency"


class Result(BaseModel):
    level: int
    level_name: str
    findings: list[Finding]
    advice_keys: list[str]
    followup: Optional[str] = None  # catalog key of a question to ask first
    assumptions: list[str] = Field(default_factory=list)
    sensitive: bool = False  # topic is private: the UI should not read it aloud automatically


TIPS = {
    "fever": "t_fever", "cough": "t_cough", "diarrhea": "t_ors", "vomiting": "t_vomit",
    "sore_throat": "t_throat", "headache": "t_rest", "body_ache": "t_rest",
    "fatigue": "t_rest", "dizziness": "t_dizzy", "loss_of_appetite": "t_rest",
    "runny_nose": "t_cold", "acidity": "t_acidity", "constipation": "t_constipation",
    "itching": "t_itch", "burn_injury": "t_burn", "injury": "t_wound",
    "toothache": "t_pain_local", "ear_pain": "t_pain_local", "back_pain": "t_pain_local",
    "joint_pain": "t_pain_local", "chest_burning": "t_acidity", "piles": "t_piles", "anal_pain": "t_anal",
}
STEPS = {  # symptom -> catalog key of a spoken first-aid instruction
    "not_breathing": "fa_cpr", "choking": "fa_choking", "drowning": "fa_drowning", "electric_shock": "fa_shock",
    "heavy_bleeding": "fa_bleeding", "snake_bite": "fa_snake", "seizure": "fa_seizure",
    "unconscious": "fa_unconscious", "poisoning": "fa_poison", "chest_pain": "fa_heart",
    "chest_burning": "fa_heart", "facial_droop": "fa_stroke", "one_side_weakness": "fa_stroke",
    "slurred_speech": "fa_stroke", "allergic_reaction": "fa_allergy", "burn_injury": "t_burn",
    "fracture": "fa_fracture", "animal_bite": "fa_bite", "eye_injury": "fa_eye", "nosebleed": "fa_nose",
    "injury": "t_wound",
}  # order = priority when we must keep an emergency message short
# Age only changes the advice for these; for a dog bite or a burn we do not delay the answer to ask it.
AGE_SENSITIVE = {"fever", "diarrhea", "vomiting", "cough", "breathless", "abdominal_pain", "headache", "rash",
                 "dizziness", "chest_pain", "chest_burning", "bowel_change", "blood_stool", "fatigue", "body_ache",
                 "lethargy", "not_drinking", "sore_throat", "runny_nose"}
HEART_ONLY_IN_EMERGENCY = {"chest_pain", "chest_burning"}
FIRST_AID = {"t_ors", "t_burn", "t_wound"}  # shown even when the person must see a doctor today


def _findings(p: Profile) -> list[Finding]:
    s = {x.id: x for x in p.symptoms}
    has = lambda *ids: any(i in s for i in ids)  # noqa: E731
    sev = lambda i: s[i].severity if i in s else "unknown"  # noqa: E731
    dur = lambda i: (s[i].duration_days or 0) if i in s else 0  # noqa: E731
    age = p.age_years
    out: list[Finding] = []
    add = lambda lvl, r: out.append(Finding(level=lvl, reason=r))  # noqa: E731

    if has("unconscious", "seizure", "snake_bite", "poisoning"):
        add(3, "r_emergency_general")
    if has("facial_droop", "one_side_weakness", "slurred_speech"):
        add(3, "r_stroke")
    chest_any = has("chest_pain", "chest_burning")
    red_chest = has("breathless", "sweating", "arm_jaw_pain", "dizziness") or \
        sev("chest_pain") == "severe" or sev("chest_burning") == "severe"
    if chest_any:
        if red_chest:
            add(3, "r_chest_emergency")
        elif has("exertional_pain"):
            add(2, "r_angina")
        elif has("chest_burning") and age is not None and age < 40 and not p.conditions:
            add(1 if has("chest_pain") else 0, "r_chest_gas")  # gas-like, young, no risk factors, no red flags
        elif has("chest_burning"):
            add(2, "r_chest_burning_check")
        else:
            add(2, "r_chest_urgent")
    if has("breathless"):
        add(3 if sev("breathless") == "severe" else 2,
            "r_breath_severe" if sev("breathless") == "severe" else "r_breath")
    if has("blood_cough", "vomiting_blood", "heavy_bleeding"):
        add(3, "r_bleeding")
    if has("blood_stool"):
        if has("piles") and not has("weight_loss", "bowel_change") and age is not None and age < 40:
            add(1, "r_piles_bleed")
        else:
            add(2, "r_blood_stool")
        if has("weight_loss", "bowel_change") or (age is not None and age >= 45):
            add(2, "r_colon_screen")
    if has("black_stool"):
        add(2, "r_black_stool")
    if has("bowel_change"):
        add(2, "r_colon_screen") if (has("weight_loss") or (age is not None and age >= 45)) else add(1, "r_bowel_change")
    if has("anal_pain"):
        if has("fever"):
            add(2, "r_anal_abscess")
        elif sev("anal_pain") == "severe":
            add(2, "r_anal_severe")
        elif dur("anal_pain") >= 3:
            add(1, "r_anal_persist")
    if has("genital_discharge", "genital_sore", "genital_itch"):
        add(1, "r_sti")
    if has("genital_discharge") and has("fever", "abdominal_pain"):
        add(2, "r_pid")
    if has("testicular_pain"):
        add(3, "r_testis_emergency") if sev("testicular_pain") == "severe" else add(2, "r_testis")
    if has("painful_erection"):
        add(3, "r_priapism")
    if has("sex_pain"):
        add(1, "r_sex_pain")
    if has("sexual_dysfunction"):
        add(1, "r_sexual_dys")
    if has("sti_exposure"):
        recent = dur("sti_exposure") <= 3  # 0 when unknown: treat as possibly recent (PEP window)
        add(2, "r_pep") if recent else add(1, "r_sti_test")
    if has("sexual_assault"):
        add(3, "r_assault")
    if has("blood_urine"):
        add(2, "r_blood_urine")
    if has("foreign_object"):
        add(2, "r_foreign")
    if has("missed_period"):
        if has("bleeding", "heavy_bleeding") or (has("abdominal_pain") and sev("abdominal_pain") == "severe"):
            add(3, "r_ectopic")
        else:
            add(1, "r_missed_period")
    if has("stiff_neck") and has("fever"):
        add(3, "r_mening")
    if has("fever") and age is not None:
        if age < 0.25:
            add(3, "r_infant_young")
        elif age < 2:
            add(2, "r_child_fever")
        elif age >= 60:
            add(1, "r_fever_elder")
    if p.pregnant:
        if has("bleeding", "heavy_bleeding") or (has("abdominal_pain") and sev("abdominal_pain") == "severe"):
            add(3, "r_preg_emergency")
        elif has("fever", "vomiting", "headache", "dizziness"):
            add(2, "r_preg_urgent")
    if has("fever"):
        if sev("fever") == "severe":
            add(2, "r_fever_severe")
        if dur("fever") >= 3:
            add(2, "r_fever_long")
        elif dur("fever") >= 2 and has("headache", "body_ache"):
            add(1, "r_fever_check")
        if has("rash"):
            add(2, "r_fever_rash")
    if has("fever") and has("nosebleed", "bleeding"):
        add(2, "r_dengue_warning")  # WHO: bleeding from nose/gums after fever = severe-dengue warning sign
    if has("sunken_eyes"):
        add(2, "r_sunken")
    if has("diarrhea"):
        if has("vomiting"):
            add(2, "r_dehydration")
        if age is not None and age < 5:
            add(2, "r_diarrhea_child")
        if dur("diarrhea") >= 3:
            add(2, "r_dehydration")
    if has("vomiting") and dur("vomiting") >= 2:
        add(2, "r_vomit_long")
    if has("abdominal_pain"):
        if sev("abdominal_pain") == "severe":
            add(2, "r_abd_severe")
        elif dur("abdominal_pain") >= 3:
            add(1, "r_persistent")
    if has("headache"):
        if sev("headache") == "severe":
            add(2, "r_head_severe")
        elif dur("headache") >= 7:
            add(1, "r_persistent")
    if has("cough") and dur("cough") >= 14:
        if has("blood_cough", "weight_loss", "night_sweats", "fever"):
            add(2, "r_tb_urgent")
        else:
            add(1, "r_tb")
    if has("dizziness") and sev("dizziness") == "severe":
        add(2, "r_dizzy_severe")
    if has("rash") and not has("fever") and dur("rash") >= 7:
        add(1, "r_persistent")
    tf = p.temperature_f
    if tf is not None and tf >= 105:
        add(3, "r_fever_very_high")
    elif tf is not None and tf >= 102.2:
        add(2, "r_fever_severe")
    if has("fever") and has("headache") and sev("headache") == "severe":
        add(3, "r_fever_headache")
    if has("fever") and has("abdominal_pain"):
        add(2, "r_fever_abdomen")
    if has("lethargy"):
        add(3, "r_lethargy_child") if age is not None and age < 5 else add(2, "r_lethargy")
    if has("not_drinking"):
        add(2, "r_not_drinking")
    if has("heat_stroke"):
        add(3, "r_heat_severe") if (has("fever") or (tf or 0) >= 104) else add(2, "r_heat")
    if has("not_breathing"):
        add(3, "r_not_breathing")
    if has("choking"):
        add(3, "r_choking")
    if has("drowning"):
        add(3, "r_drowning")
    if has("electric_shock"):
        add(3 if has("unconscious", "burn_injury") or sev("electric_shock") == "severe" else 2, "r_electric")
    if has("animal_bite"):
        add(2, "r_animal_bite")
    if has("fracture"):
        add(2, "r_fracture")
    if has("allergic_reaction"):
        add(3, "r_anaphylaxis") if has("breathless", "swelling") else add(2, "r_allergy")
    if has("eye_injury"):
        add(2, "r_eye_injury")
    if has("confusion"):
        add(3, "r_confusion")
    if has("reduced_urine"):
        add(2, "r_reduced_urine") if has("diarrhea", "vomiting", "fever") else add(1, "r_reduced_urine_mild")
    if has("palpitations"):
        if has("chest_pain", "breathless", "dizziness", "sweating"):
            add(2, "r_palp_urgent")
        else:
            add(1, "r_palp")
    if has("yellow_eyes"):
        add(2, "r_jaundice")
    if has("vision_blur"):
        if p.pregnant and has("headache"):
            add(3, "r_preg_eclampsia")
        else:
            add(2, "r_vision")
    if has("burn_injury"):
        if sev("burn_injury") == "severe":
            add(3, "r_burn_severe")
        elif sev("burn_injury") != "mild":
            add(2, "r_burn")
    if has("injury") and sev("injury") == "severe":
        add(2, "r_injury")
    if has("urine_burning"):
        add(2, "r_uti_urgent") if has("fever", "back_pain") else add(1, "r_uti")
    if has("excess_thirst"):
        add(1, "r_thirst")
    if has("swelling"):
        add(2, "r_preg_swelling") if p.pregnant else add(1, "r_swelling")
    if has("eye_pain") and sev("eye_pain") == "severe":
        add(2, "r_eye_severe")
    if any((x.duration_days or 0) >= 7 for x in p.symptoms):
        add(1, "r_persistent")
    if p.conditions and p.symptoms and max([f.level for f in out] + [0]) == 0:
        add(1, "r_chronic")
    return out


def triage(p: Profile, allow_followup: bool = True) -> Result:
    if not p.symptoms:
        return Result(level=0, level_name="HOME", findings=[], advice_keys=[], followup="q_symptom")
    findings = _findings(p)
    level = max([f.level for f in findings] + [0])

    ids = {x.id for x in p.symptoms}
    if allow_followup and level < 3 and ids & {"chest_pain", "chest_burning"}:
        return Result(level=level, level_name=LEVEL_NAMES[level], findings=findings,
                      advice_keys=[], followup="q_chest")
    if allow_followup and level < 3 and p.age_years is None and ids & AGE_SENSITIVE \
            and (level < 2 or ids & {"fever", "diarrhea"}):
        return Result(level=level, level_name=LEVEL_NAMES[level], findings=findings,
                      advice_keys=[], followup="q_age")

    assumptions = []
    if p.age_years is None:
        assumptions.append("assumed_adult")
    keys = [f"h_{level}"]
    seen: set[str] = set()
    pool = [f for f in findings if f.level == 3][:3] if level == 3 else findings  # keep emergencies short
    for f in sorted(pool, key=lambda f: -f.level):
        if f.reason not in seen:
            seen.add(f.reason)
            keys.append(f.reason)
    steps: list[str] = []
    for sid, key in STEPS.items():
        if sid in ids and key not in steps and (sid not in HEART_ONLY_IN_EMERGENCY or level == 3):
            steps.append(key)
    if level == 3:
        keys += steps[:2]
        keys.append("a_emergency")
    else:
        for x in p.symptoms:
            tip = TIPS.get(x.id)
            if tip and tip not in keys and (level <= 1 or tip in FIRST_AID):
                keys.append(tip)
        keys += [k for k in steps if k not in keys]
        if "diarrhea" in ids and p.age_years is not None and p.age_years < 5:
            keys.append("t_zinc")  # WHO: zinc 10-14 days + keep feeding for children
        keys.append("a_phc" if level >= 1 else "a_worse")
    if "sexual_assault" in ids:
        keys.append("a_assault")
    elif level < 3 and ids & SENSITIVE:
        keys.append("a_private")
    if level < 3:  # keep emergency messages short; 108 is already the first thing said
        keys.append("disclaimer")
    return Result(level=level, level_name=LEVEL_NAMES[level], findings=findings,
                  advice_keys=keys, assumptions=assumptions, sensitive=bool(ids & SENSITIVE))
