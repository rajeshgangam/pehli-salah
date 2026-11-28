from app import lexicon
from app.engine import Profile, Symptom, triage
from app.catalog import CATALOG
from app.main import api_triage, TriageRequest


def P(*syms, age=30.0, **kw):
    return Profile(symptoms=[Symptom(id=s[0], severity=s[1] if len(s) > 1 else "unknown",
                                     duration_days=s[2] if len(s) > 2 else None) for s in syms],
                   age_years=age, **kw)


def test_chest_pain_with_sweating_is_emergency():
    assert triage(P(("chest_pain",), ("sweating",))).level == 3


def test_infant_fever_emergency():
    assert triage(P(("fever",), age=0.1)).level == 3


def test_mild_cold_home():
    r = triage(P(("cough", "mild", 1), ("sore_throat",)))
    assert r.level == 0 and "t_cough" in r.advice_keys


def test_fever_three_days_urgent():
    assert triage(P(("fever", "unknown", 3))).level == 2


def test_tb_screen_soon_and_urgent():
    assert triage(P(("cough", "unknown", 15))).level == 1
    assert triage(P(("cough", "unknown", 15), ("night_sweats",))).level == 2


def test_followup_age_asked_once_for_non_emergency():
    r = triage(Profile(symptoms=[Symptom(id="cough")]))
    assert r.followup == "q_age"
    assert triage(Profile(symptoms=[Symptom(id="cough")]), allow_followup=False).followup is None


def test_emergency_never_delayed_by_followup():
    assert triage(Profile(symptoms=[Symptom(id="seizure")])).followup is None


def test_pregnancy_bleeding_emergency():
    assert triage(P(("bleeding",), pregnant=True)).level == 3


def test_deterministic():
    p = P(("fever", "unknown", 2), ("headache",))
    assert triage(p).model_dump() == triage(p).model_dump()


def test_catalog_complete_and_keys_exist():
    for k, v in CATALOG.items():
        assert {"en", "hi", "te"} <= set(v), k
    for k in ("h_3", "r_stroke", "a_emergency"):
        assert "108" in CATALOG["h_3"]["en"]
    for text in ("fever for 3 days", "chest pain and sweating", "बुखार 3 दिन से"):
        r = triage(lexicon.extract(text), allow_followup=False)
        assert all(k in CATALOG for k in r.advice_keys)


def test_offline_lexicon_languages():
    assert {s.id for s in lexicon.extract("मुझे तीन दिन से बुखार और सिर दर्द है").symptoms} >= {"fever", "headache"}
    assert {s.id for s in lexicon.extract("నాకు జ్వరం మరియు దగ్గు ఉంది").symptoms} >= {"fever", "cough"}
    assert lexicon.extract("bukhar 5 din se").symptoms[0].duration_days == 5
    assert lexicon.extract("my son is 8 months old with fever").age_years == 8 / 12
    assert {s.id for s in lexicon.extract("coughing blood").symptoms} == {"blood_cough"}


def test_end_to_end_offline_two_turn(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r1 = api_triage(TriageRequest(text="I have cough and cold for 2 days", lang="en"))
    assert not r1["done"] and r1["asked"] == "q_age"
    r2 = api_triage(TriageRequest(text="I am 30 years", lang="en", profile=r1["profile"], asked="q_age"))
    assert r2["done"] and r2["result"].level == 0
    r3 = api_triage(TriageRequest(text="सीने में दर्द और पसीना", lang="hi"))
    assert r3["done"] and r3["result"].level == 3 and "108" in r3["spoken"]


def ids(text, **kw):
    return {s.id for s in lexicon.extract(text, **kw).symptoms}


def test_number_words_in_hindi_telugu_roman():
    d = lambda t: lexicon.extract(t).symptoms[0].duration_days  # noqa: E731
    assert d("मुझे तीन दिन से बुखार है") == 3
    assert d("నాకు మూడు రోజులుగా జ్వరం") == 3
    assert d("bukhar teen din se hai") == 3
    assert d("దగ్గు రెండు వారాలుగా ఉంది") == 14
    assert d("खांसी दो हफ्ते से") == 14


def test_new_symptoms_en_hi_te():
    assert "urine_burning" in ids("burning while passing urine")
    assert "urine_burning" in ids("पेशाब में जलन")
    assert "urine_burning" in ids("మూత్రంలో మంట")
    assert "palpitations" in ids("గుండె దడగా ఉంది")
    assert "palpitations" in ids("ghabrahat ho rahi hai")
    assert "yellow_eyes" in ids("आँखें पीली हो गई हैं")
    assert "toothache" in ids("daant dard bahut hai")
    assert "joint_pain" in ids("నాకు మోకాలి నొప్పి")
    assert "back_pain" in ids("कमर दर्द")
    assert "runny_nose" in ids("zukam and sneezing")
    assert "one_side_weakness" in ids("मेरी माँ को लकवा मार गया")
    assert "sweating" in ids("seene mein dard aur pasina")


def test_age_cues_and_duration_not_mistaken_for_age():
    assert lexicon.extract("newborn has fever").age_years < 0.1
    assert lexicon.extract("बच्चा 8 महीने का है").age_years == 8 / 12
    assert lexicon.extract("grandfather has fever").age_years == 70
    p = lexicon.extract("diabetes for 5 years and fever")
    assert p.age_years is None and p.conditions == ["diabetes"]
    assert lexicon.extract("मेरी उम्र 45 साल है").age_years == 45


def test_new_rules():
    assert triage(P(("urine_burning",), ("fever",))).level == 2
    assert triage(P(("urine_burning",))).level == 1
    assert triage(P(("burn_injury", "severe"))).level == 3
    r = triage(P(("burn_injury", "mild")))
    assert r.level == 0 and "t_burn" in r.advice_keys
    assert triage(P(("yellow_eyes",))).level == 2
    assert triage(P(("vision_blur",), ("headache",), pregnant=True)).level == 3
    assert triage(P(("palpitations",), ("sweating",))).level == 2
    assert triage(P(("back_pain", "unknown", 10))).level == 1
    assert triage(P(("injury", "severe"))).level == 2


def test_unknown_language_falls_back_to_english(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = api_triage(TriageRequest(text="chest pain and sweating", lang="ta"))
    assert r["spoken"].startswith("This looks like an emergency")


def test_gaps_found_in_external_cross_check():
    assert triage(P(("confusion",))).level == 3
    assert triage(P(("reduced_urine",), ("diarrhea",))).level == 2
    assert triage(P(("reduced_urine",))).level == 1
    assert "confusion" in ids("दादाजी बेतुकी बातें कर रहे हैं")
    assert "reduced_urine" in ids("పిల్లవాడికి మూత్రం తక్కువగా వస్తోంది")
    assert "reduced_urine" in ids("fewer wet diapers than usual")


def test_webmd_cross_check_gaps():
    assert triage(P(("fever",), ("headache", "severe"))).level == 3
    assert triage(P(("fever",), ("abdominal_pain",))).level == 2
    assert triage(P(("lethargy",), age=2)).level == 3
    assert triage(P(("lethargy",), age=40)).level == 2
    assert triage(P(("not_drinking",))).level == 2
    assert triage(P(("heat_stroke",), ("fever",))).level == 3
    assert triage(P(("heat_stroke",))).level == 2
    assert triage(Profile(symptoms=[Symptom(id="fever")], age_years=30, temperature_f=106)).level == 3
    assert triage(Profile(symptoms=[Symptom(id="fever")], age_years=30, temperature_f=103)).level == 2
    assert triage(Profile(symptoms=[Symptom(id="fever")], age_years=30, temperature_f=100.8)).level == 0


def test_temperature_and_new_phrases():
    f = lambda t: lexicon.extract(t).temperature_f  # noqa: E731
    assert f("fever 103 F") == 103 and f("बुखार 39.5 डिग्री") > 103 and f("temperature is 102") == 102
    assert f("fever for 3 days") is None and f("bukhar 10 din se") is None
    assert "heat_stroke" in ids("उसे लू लग गई है") and "heat_stroke" in ids("వడదెబ్బ తగిలింది")
    assert "not_drinking" in ids("बच्चा दूध नहीं पी रहा") and "lethargy" in ids("baby is very sleepy and limp")


def test_anal_and_bowel():
    assert triage(P(("piles",))).level == 0 and "t_piles" in triage(P(("piles",))).advice_keys
    assert triage(P(("piles",), ("blood_stool",), age=30)).level == 1
    assert triage(P(("piles",), ("blood_stool",), age=50)).level == 2
    assert triage(P(("blood_stool",), ("weight_loss",))).level == 2
    assert triage(P(("black_stool",))).level == 2
    assert triage(P(("anal_pain",), ("fever",))).level == 2
    assert triage(P(("anal_pain", "unknown", 5))).level == 1
    assert triage(P(("bowel_change",), age=30)).level == 1
    assert triage(P(("bowel_change",), age=55)).level == 2


def test_sexual_health():
    assert triage(P(("testicular_pain", "severe"))).level == 3
    assert triage(P(("testicular_pain",))).level == 2
    assert triage(P(("genital_discharge",))).level == 1
    assert triage(P(("genital_discharge",), ("fever",))).level == 2
    assert triage(P(("sti_exposure", "unknown", 1))).level == 2      # inside the 72h PEP window
    assert triage(P(("sti_exposure", "unknown", 20))).level == 1
    assert triage(P(("sexual_assault",))).level == 3
    assert "a_assault" in triage(P(("sexual_assault",))).advice_keys
    assert triage(P(("sexual_dysfunction",))).level == 1
    assert triage(P(("missed_period",))).level == 1
    assert triage(P(("missed_period",), ("bleeding",))).level == 3
    assert triage(P(("painful_erection",))).level == 3
    assert triage(P(("blood_urine",))).level == 2


def test_privacy_flag_and_private_note():
    r = triage(P(("genital_discharge",)))
    assert r.sensitive and "a_private" in r.advice_keys
    assert not triage(P(("fever",))).sensitive
    assert "a_private" not in triage(P(("testicular_pain", "severe"))).advice_keys  # emergency stays short


def test_lexicon_sensitive_topics_en_hi_te():
    assert {"blood_stool", "piles"} <= ids("potty mein khoon aa raha hai aur bawasir hai")
    assert "anal_pain" in ids("मुझे पॉटी करते समय गुदा में बहुत तेज़ दर्द है")
    assert "anal_pain" in ids("pain while passing stool")
    assert "testicular_pain" in ids("వృషణంలో నొప్పి")
    assert "sexual_dysfunction" in ids("सेक्स की समस्या और शीघ्रपतन है")
    assert "sti_exposure" in ids("unprotected sex yesterday, worried about HIV")
    assert "sexual_assault" in ids("बलात्कार हुआ")
    assert "black_stool" in ids("stool is black and sticky") and "blood_stool" not in ids("stool is black and sticky")
    assert "blood_urine" in ids("blood in urine") and "bleeding" not in ids("blood in urine")
    assert "genital_discharge" in ids("सफेद पानी की समस्या है")
    assert "missed_period" in ids("నా పీరియడ్స్ రాలేదు")
    assert "foreign_object" in ids("bottle stuck in rectum")


def test_all_advice_keys_have_three_languages():
    for sid in [s for s in __import__("app.engine", fromlist=["x"]).SYMPTOM_IDS]:
        r = triage(P((sid,), ("fever",)), allow_followup=False)
        assert all(k in CATALOG and {"en", "hi", "te"} <= set(CATALOG[k]) for k in r.advice_keys), sid


def Pn(*syms, age=30.0, **kw):  # same as P but severity/duration default
    return P(*syms, age=age, **kw)


def test_gas_vs_heart_chest_pain():
    # young, burning after food, no red flags -> gas-like, not an ER trip
    r = triage(P(("chest_pain",), ("chest_burning",), age=28), allow_followup=False)
    assert r.level == 1 and "r_chest_gas" in [f.reason for f in r.findings]
    # same story at 55, or with sugar/BP -> do NOT assume gas
    assert triage(P(("chest_pain",), ("chest_burning",), age=55), allow_followup=False).level == 2
    assert triage(P(("chest_burning",), age=30, conditions=["diabetes"]), allow_followup=False).level == 2
    # red flags always win, even if it "burns"
    assert triage(P(("chest_burning",), ("sweating",), age=25)).level == 3
    assert triage(P(("chest_pain",), ("arm_jaw_pain",))).level == 3
    assert triage(P(("chest_pain",), ("chest_burning",), ("breathless",), age=25)).level == 3
    # effort-triggered pain = angina pattern
    assert triage(P(("chest_pain",), ("exertional_pain",)), allow_followup=False).level == 2
    # burning alone, young, no risk -> mild, with the 108 safety net in the text
    r = triage(P(("chest_burning",), age=25), allow_followup=False)
    assert r.level == 0 and "t_acidity" in r.advice_keys and "108" in CATALOG["r_chest_gas"]["en"]


def test_chest_followup_asked_once_and_never_for_emergency():
    assert triage(Profile(symptoms=[Symptom(id="chest_pain")])).followup == "q_chest"
    assert triage(Profile(symptoms=[Symptom(id="chest_pain")]), allow_followup=False).followup is None
    assert triage(Profile(symptoms=[Symptom(id="chest_pain"), Symptom(id="sweating")])).followup is None


def test_first_aid_steps_spoken_in_emergencies_and_kept_short():
    r = triage(P(("not_breathing",), ("unconscious",), ("seizure",), ("snake_bite",)))
    assert r.level == 3 and "fa_cpr" in r.advice_keys and "a_emergency" in r.advice_keys
    assert sum(k.startswith("fa_") for k in r.advice_keys) <= 2
    assert "fa_heart" in triage(P(("chest_pain",), ("sweating",))).advice_keys
    assert "fa_heart" not in triage(P(("chest_pain",)), allow_followup=False).advice_keys
    assert "fa_choking" in triage(P(("choking",))).advice_keys
    assert "t_burn" in triage(P(("burn_injury", "severe"))).advice_keys
    assert "fa_snake" in triage(P(("snake_bite",))).advice_keys
    assert "fa_bleeding" in triage(P(("heavy_bleeding",))).advice_keys


def test_first_aid_situations_levels():
    assert triage(P(("animal_bite",))).level == 2 and "fa_bite" in triage(P(("animal_bite",))).advice_keys
    assert triage(P(("fracture",))).level == 2 and "fa_fracture" in triage(P(("fracture",))).advice_keys
    assert triage(P(("electric_shock",))).level == 2
    assert triage(P(("electric_shock",), ("unconscious",))).level == 3
    assert triage(P(("drowning",))).level == 3
    assert triage(P(("allergic_reaction",), ("breathless",))).level == 3
    assert triage(P(("allergic_reaction",), ("swelling",))).level == 3
    assert triage(P(("allergic_reaction",))).level == 2
    assert triage(P(("eye_injury",))).level == 2 and "fa_eye" in triage(P(("eye_injury",))).advice_keys
    r = triage(P(("nosebleed",)))
    assert r.level == 0 and "fa_nose" in r.advice_keys


def test_lexicon_chest_and_first_aid_en_hi_te():
    assert {"chest_pain", "chest_burning"} <= ids("chest pain after eating, with burping")
    assert "chest_burning" in ids("सीने में जलन और खट्टी डकार")
    assert "chest_burning" in ids("భోజనం తర్వాత గుండెల్లో మంట")
    assert "acidity" not in ids("burning in my chest")
    assert "arm_jaw_pain" in ids("chest pain spreading to my left arm and jaw")
    assert "arm_jaw_pain" in ids("सीने में दर्द और बाएं हाथ में दर्द")
    assert "exertional_pain" in ids("chest pain when climbing stairs")
    assert "exertional_pain" in ids("सीढ़ी चढ़ने पर सीने में दर्द")
    assert "choking" in ids("my baby is choking")
    assert "choking" in ids("गले में कुछ अटक गया है")
    assert "not_breathing" in ids("he is not breathing") and "breathless" not in ids("he is not breathing")
    assert "animal_bite" in ids("कुत्ते ने काट लिया")
    assert "animal_bite" in ids("కుక్క కరిచింది")
    assert "animal_bite" in ids("bitten by a monkey")
    assert "electric_shock" in ids("बिजली का झटका लगा")
    assert "drowning" in ids("बच्चा पानी में डूब गया")
    assert "nosebleed" in ids("नाक से खून आ रहा है") and "bleeding" not in ids("नाक से खून आ रहा है")
    assert "fracture" in ids("हड्डी टूट गई है") and "injury" not in ids("broken leg")
    assert "allergic_reaction" in ids("lips are swollen after eating prawns")
    assert "eye_injury" in ids("chemical splashed in my eye") and "injury" not in ids("chemical splashed in my eye")


def test_end_to_end_chest_two_turns_offline(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r1 = api_triage(TriageRequest(text="I have chest pain after eating", lang="en"))
    assert not r1["done"] and r1["asked"] == "q_chest"
    r2 = api_triage(TriageRequest(text="it is burning, I am 27 years old", lang="en", profile=r1["profile"], asked="q_chest"))
    assert r2["done"] and r2["result"].level == 1 and "gas" in r2["spoken"].lower()
    r3 = api_triage(TriageRequest(text="chest pain going to my left arm", lang="en"))
    assert r3["done"] and r3["result"].level == 3 and "108" in r3["spoken"] and "aspirin" in r3["spoken"]


def test_age_question_only_when_age_matters():
    assert triage(Profile(symptoms=[Symptom(id="animal_bite")])).followup is None
    assert triage(Profile(symptoms=[Symptom(id="burn_injury")])).followup is None
    assert triage(Profile(symptoms=[Symptom(id="fever")])).followup == "q_age"
    assert triage(Profile(symptoms=[Symptom(id="diarrhea", duration_days=4)])).followup == "q_age"  # child changes it
    assert "arm_jaw_pain" in ids("ఛాతీ నొప్పి ఎడమ చేయికి వ్యాపిస్తోంది")
    assert "disclaimer" not in triage(P(("not_breathing",))).advice_keys


def test_who_cross_check_fixes():
    # rodents do not transmit rabies (WHO): no rabies advice for a rat bite
    assert "animal_bite" not in ids("a rat bit my finger") and "animal_bite" in ids("a bat bit him")
    # dengue: bleeding after fever is a warning sign; never advise ibuprofen/aspirin
    assert triage(P(("fever",), ("nosebleed",))).level == 2
    assert "ibuprofen" in CATALOG["t_fever"]["en"] and "इबुप्रोफेन" in CATALOG["t_fever"]["hi"]
    # dehydration: sunken eyes; zinc + feeding for young children with diarrhoea
    assert triage(P(("sunken_eyes",))).level == 2 and "sunken_eyes" in ids("आँखें धँस गई हैं")
    assert "t_zinc" in triage(P(("diarrhea",), age=3)).advice_keys
    assert "t_zinc" not in triage(P(("diarrhea",), age=30)).advice_keys
    assert "heart level" not in CATALOG["fa_snake"]["en"]


def test_bare_age_phrases():
    a = lambda t: lexicon.extract(t).age_years  # noqa: E731
    assert a("I am 25") == 25 and a("my son is 7") == 7 and a("she's 60 and has fever") == 60
    assert a("I am 3 days into fever") is None and a("I am 25 days sick") is None
    assert a("fever 103 degrees") is None


def test_emergency_headline_names_108_and_112_in_all_languages():
    for lang in ("en", "hi", "te"):
        assert "108" in CATALOG["h_3"][lang] and "112" in CATALOG["h_3"][lang], lang
