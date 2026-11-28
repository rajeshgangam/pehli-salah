"""Sample prompts shown in the left sidebar.

Single source of truth: the UI lists these, and tests/test_samples.py runs every one through the
real pipeline and asserts the stated urgency, so a prompt that is shown is a prompt that is tested.
expect: 0 = care at home, 1 = doctor in 2-3 days, 2 = doctor today, 3 = emergency.
then:   optional answer to the follow-up question the app asks after the first sentence.
"""

SAMPLES = [
    # ---- Chest and heart
    {"cat": "Chest and heart", "lang": "hi", "expect": 0,
     "text": "सीने में जलन है, खाने के बाद, खट्टी डकार भी आती है",
     "then": "मेरी उम्र 28 साल है, जलन जैसा है"},
    {"cat": "Chest and heart", "lang": "en", "expect": 3,
     "text": "chest pain going to my left arm and I am sweating"},
    {"cat": "Chest and heart", "lang": "te", "expect": 3,
     "text": "ఛాతీ నొప్పి ఎడమ చేయికి వ్యాపిస్తోంది, చెమటలు కూడా"},
    # ---- Fever and infections
    {"cat": "Fever and infections", "lang": "hi", "expect": 2,
     "text": "मुझे तीन दिन से बुखार और सिर दर्द है",
     "then": "मेरी उम्र 30 साल है"},
    {"cat": "Fever and infections", "lang": "te", "expect": 2,
     "text": "నాకు మూడు రోజులుగా జ్వరం ఉంది, వయసు 35"},
    {"cat": "Fever and infections", "lang": "en", "expect": 3,
     "text": "my 2 month old baby has fever"},
    {"cat": "Fever and infections", "lang": "en", "expect": 2,
     "text": "cough for 3 weeks with night sweats, I am 40 years old"},
    {"cat": "Fever and infections", "lang": "en", "expect": 0,
     "text": "I have a mild cold and sneezing for 2 days, I am 25",},
    # ---- Emergencies and first aid
    {"cat": "Emergencies and first aid", "lang": "hi", "expect": 2,
     "text": "कुत्ते ने काट लिया है, घाव छोटा है"},
    {"cat": "Emergencies and first aid", "lang": "hi", "expect": 3,
     "text": "मेरे पिताजी को लू लग गई है और बुखार 104 डिग्री है"},
    {"cat": "Emergencies and first aid", "lang": "en", "expect": 3,
     "text": "my baby is choking"},
    {"cat": "Emergencies and first aid", "lang": "te", "expect": 0,
     "text": "నాకు పంటి నొప్పి ఉంది, వయసు 30"},
    # ---- Private health (answer is shown, not read aloud)
    {"cat": "Private health", "lang": "en", "expect": 1,
     "text": "I have piles and blood in my stool, I am 32 years old"},
    {"cat": "Private health", "lang": "en", "expect": 2,
     "text": "burning while passing urine with fever, I am 28 years"},
    {"cat": "Private health", "lang": "en", "expect": 2,
     "text": "I had unprotected sex yesterday and I am worried about HIV, age 26"},
    {"cat": "Private health", "lang": "te", "expect": 3,
     "text": "వృషణంలో హఠాత్తుగా చాలా తీవ్రమైన నొప్పి వచ్చింది, వయసు 22"},
]
