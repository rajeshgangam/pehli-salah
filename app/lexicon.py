"""Offline stage-1 extractor: keyword lexicon for English, Hindi (Devanagari + Roman), Telugu (script + Roman).

Used when no API key is set, or when the LLM call fails. Biased toward over-detecting danger signs:
a false alarm costs a clinic visit, a miss can cost a life.
"""
import re

from .engine import Condition, Profile, Symptom

SYMPTOM_PATTERNS: dict[str, str] = {
    "fever": r"fever|temperature|chills|shiver|bukh[ae]r|thand lag|kampkampi|बुखार|बुख़ार|ज्वर|ठंड लग|कंपकंपी|कपकपी|జ్వరం|జ్వరము|జ్వరాలు|చలి|వణుకు|jwaram|jvaram",
    "cough": r"cough|khans[ei]|khaans[ei]|खांसी|खाँसी|खासी|దగ్గు|daggu",
    "breathless": r"breath(?:less|ing)|short of breath|can'?t breathe|wheez|saans|sans (?:fool|phool|lene)|सांस|साँस|सास फूल|ఊపిరి|ఆయాసం|ఉబ్బసం|upiri|ayasam",
    "chest_pain": r"chest (?:pain|tight|heav|pressure)|pain in (?:my )?chest|heart pain|seene (?:m(?:ein|e)|ka|me) (?:dard|bhaari)|सीने (?:में )?(?:दर्द|भारी|भारीपन|जकड़न|दबाव)|छाती (?:में )?(?:दर्द|भारी|जकड़न)|ఛాతి(?:లో)? నొప్పి|ఛాతీ(?:లో)? నొప్పి|ఛాతి బరువు|గుండె నొప్పి|గుండెల్లో నొప్పి|గుండెల్లో బరువు|gunde noppi|chaati noppi",
    "headache": r"head ?ache|migraine|pain in (?:my )?head|head (?:is )?(?:paining|hurting)|sir ?(?:dard|me dard)|sar ?dard|सिर ?दर्द|सर ?दर्द|सिर में दर्द|माइग्रेन|తలనొప్పి|తల నొప్పి|మైగ్రేన్|thala noppi|thalanoppi",
    "vomiting": r"vomit|throwing up|threw up|puking|\bulti|उल्टी|उलटी|वमन|వాంతి|వాంతులు|vanti",
    "diarrhea": r"diarrh|loose (?:motion|stool)|watery stool|\bdast\b|patla (?:pakhana|potty)|दस्त|पतला (?:पखाना|पाखाना|मल)|लूज़ मोशन|లూజ్ మోషన్|విరేచన|పలుచగా మలం|virechan",
    "abdominal_pain": r"stomach (?:pain|ache|hurts)|tummy|belly (?:pain|ache)|abdomen|abdominal|pet (?:m(?:ein|e)|ka) dard|pet dard|पेट (?:में )?दर्द|पेट दर्द|కడుపు నొప్పి|కడుపులో నొప్పి|kadupu noppi|kadupulo noppi",
    "rash": r"\brash|red spots|skin (?:spots|eruption)|\bdaane\b|दाने|चकत्ते|लाल धब्बे|దద్దుర్లు|దద్దురు|ఎర్రటి మచ్చలు",
    "sore_throat": r"sore throat|throat (?:pain|hurts|infection)|gala (?:kharab|dard|pak)|गले (?:में )?(?:दर्द|खराश|खराब|सूजन)|गला (?:खराब|दर्द)|గొంతు నొప్పి|గొంతులో నొప్పి|గొంతు మంట|gontu noppi",
    "body_ache": r"body (?:ache|pain|aches)|aching all over|badan (?:dard|tut|toot)|बदन दर्द|शरीर (?:में )?दर्द|बदन टूट|शरीर टूट|ఒళ్ళు నొప్పు|ఒళ్లు నొప్పు|ఒంటి నొప్పు|ఒళ్ళంతా నొప్పి|ollu noppulu",
    "fatigue": r"weak(?:ness)?\b|tired|fatigue|exhaust|no energy|kamzori|kamjori|thakan|कमज़ोरी|कमजोरी|थकान|थका|నీరసం|అలసట|అలసిపో|nirasam",
    "dizziness": r"dizz|giddy|light[- ]?headed|chakkar|चक्कर|सिर घूम|తల తిరుగ|తల తిరిగ|కళ్ళు తిరుగ|thala tiru",
    "heavy_bleeding": r"heavy bleeding|bleeding (?:a lot|heavily|too much|won'?t stop|not stopping)|lot of blood|bahut khoon|खून (?:बहुत|नहीं रुक)|बहुत (?:ज़्यादा )?खून|ఎక్కువ రక్తస్రావం|రక్తం ఆగడం లేదు|చాలా రక్తం",
    "bleeding": r"bleeding|blood coming|khoon (?:aa|beh|nikal)|खून (?:आ|बह|निकल)|रक्तस्राव|రక్తస్రావం|రక్తం వస్తోంది|రక్తం కారు",
    "blood_stool": r"blood in (?:the |my )?(?:stool|motion)|(?:stool|motion)s? (?:has|with|is) blood|blood (?:while|when|on) (?:passing|pooping|wiping|the tissue|toilet paper)|blood on (?:the )?(?:tissue|toilet paper)|bright red blood|potty (?:m(?:ein|e)) khoon|खून वाला (?:दस्त|मल|पखाना)|मल में खून|पॉटी में खून|शौच (?:में|के साथ) खून|టాయిలెట్లో రక్తం|మలంలో రక్తం|మల విసర్జనలో రక్తం|మలద్వారం నుండి రక్తం",
    "blood_cough": r"coughing (?:up )?blood|blood in (?:my )?(?:cough|sputum|spit)|spitting blood|खांसी में खून|खाँसी में खून|खून की खांसी|खांसते.*खून|దగ్గులో రక్తం|దగ్గితే రక్తం",
    "vomiting_blood": r"vomiting blood|vomit(?:ing)? (?:with |has )?blood|blood in (?:the |my )?vomit|उल्टी में खून|खून की उल्टी|వాంతిలో రక్తం|రక్తం వాంతి",
    "unconscious": r"unconscious|fainted|fainting|passed out|collapsed|not responding|unresponsive|behosh|बेहोश|नहीं उठ रहा|जवाब नहीं दे|స్పృహ తప్ప|స్పృహలో లేడ|స్పృహలో లేదు|కుప్పకూలి|స్పందించడం లేదు",
    "seizure": r"seizure|\bfits?\b|convulsion|epilep|shaking uncontrollably|daura|दौरा|मिर्गी|झटके|ఫిట్స్|మూర్ఛ|ఫిట్స్ వచ్చ",
    "stiff_neck": r"stiff neck|neck (?:is )?stiff|can'?t (?:bend|move) (?:my |his |her )?neck|गर्दन (?:में )?(?:अकड़|जकड़)|గర్దన్|మెడ బిగుసు|మెడ పట్టేసింది|మెడ బిగుతు",
    "sweating": r"sweat|perspir|pas(?:i|ee)na|पसीना|ठंडा पसीना|చెమట",
    "facial_droop": r"face (?:is )?(?:drooping|crooked|twisted)|drooping face|mouth (?:is )?(?:crooked|twisted)|चेहरा टेढ़ा|मुंह टेढ़ा|मुँह टेढ़ा|ముఖం వాలి|ముఖం వంకర|మొహం వంకర|నోరు వంకర",
    "one_side_weakness": r"one side (?:is )?(?:weak|numb|paralys)|weakness on one side|arm (?:and leg )?(?:is )?(?:weak|numb)|\bstroke\b|paralys|लकवा|पक्षाघात|आधे शरीर|एक तरफ.*(?:कमज़ोर|कमजोर|सुन्न)|పక్షవాతం|ఒకవైపు బలహీ|ఒకవైపు చేయి|ఒకవైపు తిమ్మిరి",
    "slurred_speech": r"slurred|speech (?:is )?(?:not clear|slurred|affected)|can'?t speak|trouble speaking|बोलने में (?:दिक्कत|लड़खड़|तकलीफ)|ज़बान लड़खड़|మాట తడబ|మాట రావడం లేదు|మాట ముద్దగా",
    "snake_bite": r"snake ?bite|snake bit|bitten by (?:a )?snake|saanp (?:ne )?kat|साँप ने काट|सांप ने काट|सर्पदंश|పాము కా|పాము కరి",
    "poisoning": r"poison|pesticide|insecticide|rat (?:poison|killer)|overdose|drank (?:acid|phenyl|kerosene)|ज़हर|जहर|कीटनाशक|विष खा|విషం|పురుగుల మందు|క్రిమిసంహారక",
    "weight_loss": r"weight loss|losing weight|lost weight|weight (?:is )?(?:falling|dropping)|वज़न (?:घट|कम|गिर)|वजन (?:घट|कम|गिर)|బరువు తగ్గ|బరువు తగ్గుతున్న",
    "night_sweats": r"night sweat|sweating at night|रात (?:में|को) पसीना|రాత్రి చెమట|రాత్రిపూట చెమట",
    "runny_nose": r"runny nose|running nose|blocked nose|stuffy nose|\bsneez|\bcold\b(?! water)|zukam|zukaam|naak (?:beh|bah|band)|जुकाम|ज़ुकाम|नाक (?:बह|बंद)|छींक|సర్ది|జలుబు|తుమ్ము|ముక్కు (?:కారు|మూత)|jalubu",
    "joint_pain": r"joint (?:pain|ache)|knee (?:pain|hurts)|arthritis|elbow pain|jodon|jodo|ghutne|जोड़ों|जोड़ो|घुटने|गठिया|కీళ్ల నొప్పి|కీళ్ళ నొప్పి|మోకాలి నొప్పి|మోకాళ్ల నొప్పి|keellu noppi",
    "back_pain": r"back (?:pain|ache)|lower back|spine pain|kamar (?:dard|m(?:ein|e) dard)|कमर (?:में )?दर्द|कमर दर्द|पीठ (?:में )?दर्द|నడుము నొప్పి|వెన్ను నొప్పి|వీపు నొప్పి|వెన్నునొప్పి|nadumu noppi",
    "toothache": r"tooth ?ache|tooth pain|teeth pain|dant (?:dard|m(?:ein|e) dard)|daant (?:dard|m(?:ein|e) dard)|दांत (?:में )?दर्द|दाँत (?:में )?दर्द|दाढ़ (?:में )?दर्द|పంటి నొప్పి|పన్ను నొప్పి|పళ్ళ నొప్పి|panti noppi",
    "ear_pain": r"ear ?ache|ear pain|pain in (?:my )?ear|ear (?:is )?(?:paining|discharge)|kaan (?:dard|m(?:ein|e) dard|se pani)|कान (?:में )?दर्द|कान दर्द|कान से (?:पानी|मवाद)|చెవి నొప్పి|చెవిలో నొప్పి|చెవి నుంచి|chevi noppi",
    "eye_pain": r"eye (?:pain|ache|hurts|is red|are red|infection)|red eyes?|pink eye|aankh (?:dard|laal|m(?:ein|e) dard)|(?:आंख|आँख) (?:में )?(?:दर्द|लाल|जलन)|(?:आंख|आँख) आ गई|కంటి నొప్పి|కళ్ళు ఎర్ర|కన్ను ఎర్ర|కళ్ళ నొప్పి|kanti noppi",
    "urine_burning": r"burning (?:while|when|in|during) (?:passing )?urin|burning urine|urine (?:burn|burning|infection)|painful urination|pee(?:ing)? (?:burns|hurts)|peshab (?:m(?:ein|e)|me) jalan|पेशाब (?:में )?(?:जलन|दर्द)|मूत्र (?:में )?जलन|मूत्र (?:में )?दर्द|మూత్రంలో మంట|మూత్రం మంట|మూత్రం పోసేటప్పుడు నొప్పి|moothram manta",
    "excess_thirst": r"very thirsty|too much thirst|excessive thirst|always thirsty|frequent urinat|urinating (?:a lot|often|frequently)|pyaas (?:zyada|jyada|bahut)|बहुत प्यास|ज़्यादा प्यास|ज्यादा प्यास|बार-बार पेशाब|बार बार पेशाब|ఎక్కువ దాహం|చాలా దాహం|తరచుగా మూత్రం|దాహం ఎక్కువ",
    "constipation": r"constipat|kabz|kabj|कब्ज़|कब्ज|మలబద్ధకం|మలబద్దకం|malabaddakam",
    "acidity": r"acidity|acid reflux|heartburn|gastric|\bgas (?:problem|trouble)|\bgas\b|khatti dakar|burning in (?:my )?stomach|खट्टी डकार|एसिडिटी|गैस|पेट (?:में )?जलन|ఎసిడిటీ|గ్యాస్|కడుపులో మంట|పుల్లటి త్రేన్పులు",
    "loss_of_appetite": r"no appetite|loss of appetite|lost appetite|not hungry|(?:don'?t|doesn'?t|do not) (?:feel like|want to) eat|bhookh (?:nahi|kam)|भूख (?:नहीं|कम|न लग)|ఆకలి (?:లేదు|వేయడం లేదు|తగ్గ|వెయ్యట్లేదు)|akali ledu",
    "palpitations": r"palpitation|heart (?:is )?(?:racing|pounding|beating fast|skipping)|dil (?:tez )?dhadak|ghabrahat|दिल (?:तेज़ |तेज )?धड़क|घबराहट|धड़कन (?:तेज़|तेज|बढ़)|గుండె దడ|గుండె వేగంగా|గుండె వేగం|గుండె కొట్టుకుంటోంది|gunde dada",
    "swelling": r"swell|swollen|puffy|sujan|सूजन|सूज(?:ा|ी|े)|వాపు|ఉబ్బి|vaapu|vapu",
    "itching": r"itch|khujli|खुजली|దురద|duruda",
    "burn_injury": r"\bburn(?:s|ed|t)?\b(?! (?:in|while|when))|scald|got burned|jal (?:gaya|gayi|gaye)|जल (?:गया|गई|गयी|गए)|जलने (?:से|का)|उबलता पानी|కాలింది|కాలిపోయ|కాలిన గాయం|కాలి(?:న|ంది) చోట",
    "injury": r"injur|accident|fell (?:down|off|from)|fall from|fracture|broken (?:bone|leg|arm|hand)|deep cut|\bcut (?:my|his|her)\b|\bwound|\bchot\b|\bghav\b|गिर (?:गया|गई|गयी|पड़ा)|चोट|घाव|एक्सीडेंट|दुर्घटना|हड्डी टूट|గాయం|దెబ్బ|ప్రమాదం|కింద పడ|ఎముక విరిగ|గాయమైంది",
    "yellow_eyes": r"yellow (?:eyes?|skin)|eyes (?:are |turned )?yellow|jaundice|peeli aankh|peelia|पीली (?:आंख|आँख|त्वचा)|आंखें पीली|आँखें पीली|पीलिया|कामला|కామెర్లు|కళ్లు పసుపు|కళ్ళు పసుపు|కళ్ళు పచ్చ|కళ్లు పచ్చ",
    "confusion": r"confus|disoriented|not making sense|talking nonsense|doesn'?t recognis|behaving strange|ulta[- ]?sidha bol|बेतुकी|उल्टा-सीधा बोल|भ्रमित|होश (?:में )?नहीं|पहचान नहीं|గందరగోళం|అర్థం లేకుండా|మతి|గుర్తుపట్టడం లేదు",
    "reduced_urine": r"(?:less|little|no) urine|not (?:passing|passed) urine|dark urine|fewer wet diapers|peshab (?:kam|nahi|band)|पेशाब (?:कम|नहीं|बंद|गहरा|पीला)|कम पेशाब|మూత్రం (?:తక్కువ|రావడం లేదు|ముదురు)|మూత్రం రావట్లేదు",
    "lethargy": r"lethargic|very sleepy|too sleepy|drowsy|hard to wake|won'?t wake|not waking|\blimp\b|\bsust\b|सुस्त|बहुत नींद|उठ नहीं रहा|जगाने पर नहीं|मत्तुगा|మత్తుగా|లేవడం లేదు|నిద్రమత్తు|వడలిపో",
    "not_drinking": r"(?:not|won'?t|can'?t|cannot|unable to|refus\w*) (?:to )?(?:drink|drinking|feed|keep (?:water|fluids|milk) down)|not (?:taking|drinking) (?:milk|water)|not feeding|paani nahi pi|दूध नहीं पी|पानी नहीं पी|नहीं पी रहा|नहीं पी पा|నీళ్లు తాగడం లేదు|పాలు తాగడం లేదు|తాగలేకపోతున్న|తాగట్లేదు",
    "heat_stroke": r"heat ?stroke|sun ?stroke|heat exhaustion|loo lag|लू लग|लू की चपेट|వడదెబ్బ|ఎండదెబ్బ",
    "piles": r"piles|h(?:a)?emorrhoid|bawasir|bavasir|बवासीर|मस्से|मस्सा|మొలలు|మొల్లలు|పైల్స్",
    "anal_pain": r"anal (?:pain|lump|swelling|fissure|abscess)|fissure|fistula|pain (?:in|around|near) (?:the |my )?(?:anus|anal|rectum|bottom)|rectal pain|lump (?:near|around|at) (?:the )?(?:anus|anal)|pain (?:while|when|during) (?:passing|pooping|defecating)|pain passing stool|g[ou]d[aa]+ (?:m(?:ein|e) )?(?:dard|jalan)|भगंदर|फिशर|गुदा (?:में |द्वार |पर )?(?:\S+ ){0,3}?(?:दर्द|जलन|गांठ|गाँठ|सूजन)|मल ?त्याग (?:के दौरान |में |करते समय )?दर्द|पॉटी (?:में|करते समय) (?:\S+ ){0,3}?दर्द|शौच (?:में|के दौरान) (?:\S+ ){0,3}?दर्द|మలద్వారం(?: వద్ద| దగ్గర|లో)? (?:నొప్పి|మంట|గడ్డ|వాపు)|మల విసర్జన(?:లో| సమయంలో)? నొప్పి|మలవిసర్జన(?:లో| సమయంలో)? నొప్పి|ఫిషర్|ఫిస్టులా",
    "black_stool": r"black(?:,| and)? (?:sticky |tarry )?(?:stool|motion|poop)|tarry stool|stool (?:is |was )?black|काला (?:चिपचिपा )?(?:मल|पखाना|पॉटी)|पॉटी काली|నల్లటి మలం|మలం నల్లగా|నల్లని మలం",
    "bowel_change": r"change in (?:my )?(?:bowel|toilet|stool)|bowel habit|pencil[- ]thin|narrow stool|thin stool|incomplete (?:evacuation|emptying)|never feel (?:empty|clear)|stomach (?:not|doesn'?t) clear|alternating (?:constipation|diarrh)|पेट साफ नहीं|मल (?:पतला|संकरा)|शौच की आदत|మలం సన్నగా|కడుపు శుభ్రం కా|మల విసర్జన అలవాటు",
    "genital_discharge": r"(?:vaginal|genital|penile|penis) discharge|discharge from (?:the |my )?(?:penis|vagina|private)|(?:white|yellow|green|smelly) discharge|pus from (?:the |my )?(?:penis|private)|safed paani|safed pani|सफेद पानी|सफ़ेद पानी|योनि से (?:स्राव|पानी|सफेद)|लिंग से (?:पस|मवाद|स्राव|पानी)|पेशाब की जगह से (?:पस|मवाद)|తెల్లబట్ట|యోని (?:స్రావం|నుండి)|పురుషాంగం నుండి|తెల్లటి స్రావం",
    "genital_sore": r"genital (?:sore|ulcer|blister|wart|rash|lump)|(?:sore|ulcer|blister|wart|rash|boil)s? (?:on|in|at) (?:my |the )?(?:penis|vagina|private|groin|genital)|private part (?:sore|ulcer|rash)|गुप्तांग (?:में |पर )?(?:घाव|छाले|दाने|फुंसी|मस्से)|लिंग (?:पर|में) (?:घाव|छाले|दाने|फुंसी)|योनि (?:पर|में) (?:घाव|छाले|दाने)|जननांग|గుప్తాంగ(?:ాల)?(?:లో| మీద| పై)? (?:పుండు|పొక్కులు|దద్దుర్లు|పుండ్లు)|పురుషాంగం (?:పై|మీద) (?:పుండు|పొక్కులు|దద్దుర్లు)|యోని (?:పై|మీద|లో) (?:పుండు|పొక్కులు)",
    "genital_itch": r"genital itch|itch(?:ing)? (?:in|on|around) (?:my |the )?(?:private|vagina|penis|groin|genital)|vaginal itch|(?:private part|groin) itch|गुप्तांग (?:में |पर )?खुजली|योनि (?:में )?खुजली|जांघ (?:में |पर )?खुजली|గుప్తాంగ(?:ాల)?(?:లో| మీద)? దురద|యోనిలో దురద|తొడల మధ్య దురద",
    "testicular_pain": r"testic|testes|scrot|(?:balls?|egg) (?:pain|swell|hurt)|अंडकोष|अंडकोश|फोते|వృషణ",
    "sex_pain": r"pain (?:during|while|in) (?:sex|intercourse)|painful (?:sex|intercourse)|sex (?:is |feels )?painful|hurts (?:during|while) sex|संभोग (?:के दौरान |में |करते समय )?दर्द|सेक्स (?:के दौरान |में |करते समय )?दर्द|संबंध बनाते समय दर्द|శృంగారం(?:లో| సమయంలో)? నొప్పి|సెక్స్(?:లో| సమయంలో)? నొప్పి",
    "sexual_dysfunction": r"erectile|erection (?:problem|issue|trouble|not|is not|doesn'?t|difficulty)|can'?t (?:get|keep) (?:an )?erection|impoten|premature ejaculation|ejaculat(?:e|ion) (?:too )?(?:early|fast|quick)|low (?:sex )?(?:desire|drive|libido)|no (?:sex )?(?:desire|drive)|sexual (?:weakness|problem|issue|dysfunction|performance)|mardana kamzori|sex power|\bdhat\b|इरेक्टाइल|स्तंभन|शीघ्रपतन|नामर्द|मर्दाना कमज़ोरी|मर्दाना कमजोरी|यौन (?:कमज़ोरी|कमजोरी|समस्या|शक्ति|इच्छा)|सेक्स (?:की )?(?:समस्या|कमज़ोरी|कमजोरी|पावर|इच्छा)|धात (?:गिरना|की)|అంగస్తంభన|శీఘ్ర స్ఖలన|లైంగిక (?:సమస్య|బలహీనత|సామర్థ్యం|కోరిక)|సెక్స్ సమస్య|నపుంసక",
    "sti_exposure": r"unprotected (?:sex|intercourse)|without (?:a )?condom|condom (?:broke|burst|tore|slipped)|risk of (?:hiv|aids|sti|std)|(?:exposed|exposure) to (?:hiv|aids)|worried about (?:hiv|aids)|slept with.{0,20}(?:hiv|sex worker)|बिना कंडोम|असुरक्षित (?:यौन|सेक्स|संबंध|संभोग)|कंडोम (?:फट|टूट|निकल)|एचआईवी (?:का|होने का) (?:खतरा|डर)|एड्स (?:का|होने का) (?:खतरा|डर)|కండోమ్ (?:లేకుండా|చిరిగ|పగిలి)|అసురక్షిత (?:శృంగారం|సెక్స్)|ఎయిడ్స్ (?:భయం|ముప్పు)|హెచ్ఐవి (?:భయం|ముప్పు)",
    "sexual_assault": r"\brape[ds]?\b|sexual(?:ly)? (?:assault|abus|harass)|molest|forced (?:me|her|him) (?:to )?(?:have )?sex|बलात्कार|यौन (?:उत्पीड़न|हमला|शोषण|हिंसा)|छेड़छाड़|ज़बरदस्ती (?:संबंध|सेक्स)|జబర్దస్తీ|అత్యాచారం|లైంగిక (?:దాడి|వేధింపు|వేధింపులు)|బలవంతంగా (?:శృంగారం|సెక్స్)",
    "blood_urine": r"blood in (?:the |my )?(?:urine|semen|pee)|bloody (?:urine|semen)|red (?:urine|pee)|(?:urine|pee) (?:is |was )?(?:red|bloody)|पेशाब (?:में )?खून|मूत्र (?:में )?(?:खून|रक्त)|वीर्य (?:में )?खून|పेశాబ్‌లో రక్తం|మూత్రంలో రక్తం|వీర్యంలో రక్తం",
    "foreign_object": r"(?:object|something|thing|bottle|toy) (?:is )?stuck (?:in|inside)|stuck (?:in|inside) (?:the |my )?(?:rectum|anus|vagina|bottom)|foreign (?:object|body) in (?:the )?(?:rectum|anus|vagina)|गुदा में (?:कुछ )?(?:फँस|फंस)|अंदर कुछ (?:फँस|फंस)|मलద్వారంలో ఏదో|ఇరుక్కుపోయింది",
    "missed_period": r"missed (?:my |her )?period|period(?:s)? (?:is |are )?(?:late|delayed|missed|not (?:coming|come|came))|no period|(?:मासिक|पीरियड)(?:s| धर्म)? (?:नहीं|मिस|देर|रुक|लेट)|पीरियड (?:नहीं आया|लेट)|నెలసరి (?:రాలేదు|ఆలస్యం|ఆగింది)|పీరియడ్స్ (?:రాలేదు|లేట్|ఆలస్యం)",
    "painful_erection": r"erection (?:that |which )?(?:won'?t|will not|does not|doesn'?t) (?:go (?:down|away)|stop|subside)|prolonged erection|priapism|इरेक्शन (?:नहीं )?(?:उतर|खत्म|जा रहा)|అంగం గట్టిగా ఉండిపోయ",
    "chest_burning": r"burning (?:in|sensation in|feeling in) (?:my |the )?chest|chest (?:burn|burning)|heartburn|gas (?:pain )?(?:in|is in) (?:my |the )?chest|chest pain after (?:eating|food|a meal|meals)|pain after (?:eating|food|meals?)|(?:burp|belch)(?:ing)?|sour (?:taste|water|belch)|seene m(?:ein|e) jalan|सीने (?:में )?जलन|खाने के बाद (?:सीने|छाती|पेट)|डकार|गैस (?:का|की) दर्द|గుండెల్లో మంట|ఛాతీలో మంట|భోజనం తర్వాత (?:ఛాతి|ఛాతీ|గుండె|నొప్పి)|త్రేన్పు|పుల్లటి",
    "arm_jaw_pain": r"pain (?:is )?(?:spreading|radiating|going|moving|travel+ing) (?:to|into|down) (?:my |the )?(?:left )?(?:arm|jaw|shoulder|back|neck)|(?:left )?(?:arm|shoulder|jaw) (?:pain|is paining|heav|numb)|jaw pain|pain in (?:my |the )?(?:left )?(?:arm|jaw)|बाएं हाथ (?:में )?(?:दर्द|भारी)|बायें हाथ|हाथ में दर्द फैल|जबड़े (?:में )?दर्द|कंधे (?:में )?दर्द फैल|ఎడమ చేయి (?:నొప్పి|లాగ|బరువు)|దవడ(?:లో)? నొప్పి|చేతికి నొప్పి వ్యాప|(?:ఎడమ )?చేయి(?:కి|లోకి)? (?:నొప్పి )?వ్యాప|దవడకు (?:నొప్పి )?వ్యాప|భుజానికి నొప్పి వ్యాప",
    "exertional_pain": r"(?:pain|tightness|pressure) (?:comes|starts|gets worse|appears|only) (?:on|when|while|with|after) (?:walking|climbing|exertion|exercise|working|effort|running)|(?:walking|climbing (?:the )?stairs|exertion|exercise|working) (?:causes|gives|brings|triggers)(?: me)?(?: chest)? pain|chest pain (?:on|when|while|with) (?:walking|climbing|exertion|exercise|effort)|चलने (?:पर|से|में) (?:सीने|छाती)|सीढ़ी(?:यां|याँ)? चढ़ने (?:पर|से)|मेहनत (?:करने )?(?:पर|से) (?:सीने|छाती)|నడిచినప్పుడు (?:ఛాతి|ఛాతీ|గుండె)|మెట్లు ఎక్కినప్పుడు|శ్రమ చేసినప్పుడు (?:ఛాతి|ఛాతీ)",
    "choking": r"chok(?:e|ing|ed)|something (?:is )?stuck in (?:his|her|my|the) (?:throat|windpipe)|swallowed (?:something|a coin|a seed)|गले में (?:कुछ )?(?:अटक|फँस|फंस)|दम घुट|खाना अटक|साँस की नली में|గొంతులో (?:ఏదో )?(?:ఇరుక్కుపోయ|అడ్డుపడ|ఇరుక్కుంది)|ఊపిరాడ(?:డం)? లేదు",
    "not_breathing": r"not breathing|stopped breathing|no pulse|heart (?:has )?stopped|cardiac arrest|isn'?t breathing|no breath|(?:साँस|सांस) (?:नहीं ले रहा|नहीं ले रही|बंद हो|रुक गई|रुक गयी|रुक गया)|नब्ज़ नहीं|नब्ज नहीं|धड़कन बंद|ఊపిరి (?:ఆగిపోయ|తీసుకోవడం లేదు)|శ్వాస (?:ఆగ|లేదు|తీసుకోవడం లేదు)|గుండె ఆగిపోయ|నాడి లేదు",
    "animal_bite": r"dog ?bite|(?:bitten|bit) by (?:a |the )?(?:dog|monkey|cat|bat|animal|stray)|(?:dog|monkey|cat|bat|puppy|stray) (?:bit|bite[sd]?|scratch(?:ed)?)|animal bite|rabies|कुत्ते (?:ने )?(?:काट|नोच)|कुत्ता (?:काट|नोच)|बंदर (?:ने )?काट|बिल्ली (?:ने )?(?:काट|खरोंच)|जानवर (?:ने )?काट|चमगादड़|रेबीज़|రేబీస్|కుక్క (?:కరిచ|కాటు)|కోతి కరిచ|పిల్లి (?:కరిచ|గీరి)|జంతువు (?:కరిచ|కాటు)|గబ్బిలం",
    "electric_shock": r"electric(?:al)? shock|electrocut|got (?:an? )?shock|current (?:lag|laga|mara)|बिजली (?:का )?(?:झटका|करंट|के झटके)|करंट (?:लग|का)|कर्रेंट|కరెంట్ (?:షాక్|కొట్టి|తగిలి)|విద్యుదాఘాత|షాక్ (?:కొట్టి|తగిలి)",
    "drowning": r"drown|fell (?:in|into) (?:the )?(?:water|well|pond|river|lake|tank)|pani m(?:ein|e) (?:dub|gir)|पानी में (?:डूब|गिर)|डूब (?:रहा|रही|गया|गई)|కాలువలో పడ|నీళ్లలో (?:మునిగ|పడ)|మునిగిపోయ|బావిలో పడ",
    "nosebleed": r"nose ?bleed|bleeding (?:from|through) (?:the |my |his |her )?nose|nose (?:is )?bleeding|naak se khoon|नाक से खून|नकसीर|ముక్కు (?:నుండి|నుంచి|లోంచి) రక్తం|ముక్కులో రక్తం|ముక్కు రక్తం",
    "fracture": r"fractur|broken (?:bone|leg|arm|hand|wrist|ankle|rib|finger)|bone (?:is )?(?:broken|sticking|out)|can'?t (?:move|walk on|put weight on) (?:my |his |her )?(?:leg|arm|hand|foot)|haddi (?:toot|tut)|हड्डी (?:टूट|टूटी|निकल)|फ्रैक्चर|हाथ टूट|पैर टूट|ఎముక (?:విరిగ|విరుగ|బయటకు)|ఫ్రాక్చర్|కాలు విరిగ|చేయి విరిగ",
    "allergic_reaction": r"allergic reaction|allergy (?:attack|reaction)|anaphyla|hives|lips? (?:are |is )?swollen|swollen lips?|face (?:is )?swollen|swelling of (?:the )?(?:face|lips|throat|tongue)|tongue (?:is )?swollen|एलर्जी (?:का )?(?:रिएक्शन|हो गई|हुई|के बाद)|होंठ सूज|चेहरा सूज|ज़ुबान सूज|जीभ सूज|ఎలర్జీ|అలర్జీ|పెదవులు వాచ|ముఖం వాచ|నాలుక వాచ",
    "eye_injury": r"chemical (?:in|splash|went into|got into|splashed)(?: in(?:to)?)? (?:my |his |her |the )?eye|acid (?:in|splash|went)|something (?:fell|went|got|is) in (?:my |his |her |the )?eye|eye injur|hit in (?:the |my )?eye|(?:आंख|आँख) में (?:केमिकल|तेज़ाब|तेजाब|कुछ गिर|कुछ चला गया|चोट)|కంట్లో (?:ఏదో|రసాయన|యాసిడ్|దెబ్బ|నలక)|కంటికి దెబ్బ",
    "sunken_eyes": r"sunken eyes|eyes (?:are |look )?sunken|eyes (?:have )?gone in|आंखें धंस|आँखें धँस|आँखें धंस|आंखें अंदर|కళ్ళు లోపలికి|కళ్లు లోపలికి|కళ్ళు గుంతలు|కళ్లు గుంతలు",
    "vision_blur": r"blurr?(?:ed|y)? vision|vision (?:is )?(?:blur|dim|gone)|cannot see|can'?t see|sudden(?:ly)? blind|dhundhla|धुंधला|धुँधला|दिखाई नहीं|नज़र (?:कमज़ोर|धुंधली)|మసకగా|చూపు మసక|చూపు కనిపించడం లేదు|కనిపించడం లేదు",
}

# "specific beats generic": if a more specific id matched, drop the generic one it contains.
SUPPRESS = {
    "cough": ["blood_cough"], "vomiting": ["vomiting_blood"], "sweating": ["night_sweats"],
    "injury": ["burn_injury", "snake_bite", "foreign_object", "fracture", "eye_injury", "electric_shock"],
    "swelling": ["burn_injury", "testicular_pain"],
    "abdominal_pain": ["acidity"],
    "itching": ["genital_itch"],
    "breathless": ["not_breathing"], "acidity": ["chest_burning"],
    "bleeding": ["heavy_bleeding", "blood_stool", "blood_cough", "vomiting_blood", "blood_urine", "nosebleed"],
}

SEVERE = (r"severe|very (?:bad|high|painful|much)|unbearable|worst|too much|extreme|terrible|bahut (?:tez|zyada|jyada|jada)|"
          r"बहुत (?:तेज़|तेज|ज़्यादा|ज्यादा|तेज़ी)|असहनीय|सहन नहीं|तेज़ (?:दर्द|बुखार)|तेज बुखार|"
          r"తీవ్ర|చాలా (?:ఎక్కువ|తీవ్ర|నొప్పి)|భరించలేని|ఓర్చుకోలేని|విపరీత")
MILD = r"mild|slight|little|thoda|thodi|थोड़ा|थोड़ी|हल्का|हल्की|కొంచెం|కొద్దిగా|స్వల్ప|తేలికపాటి"
PREGNANT = r"pregnan|expecting|garbhwati|garbhvati|गर्भवती|गर्भावस्था|प्रेग्नेंट|గర్భిణ|గర్భవతి|గర్భం"
COND = {
    "diabetes": r"diabet|sugar (?:patient|problem|disease)|मधुमेह|डायबिटीज|शुगर (?:की बीमारी|पेशेंट|का मरीज)|షుగర్ (?:వ్యాధి|పేషెంట్|ఉంది)|మధుమేహ",
    "hypertension": r"blood pressure|\bbp\b|hypertension|ब्लड प्रेशर|रक्तचाप|బీపీ|రక్తపోటు",
    "heart_disease": r"heart (?:disease|patient|problem|surgery)|bypass|stent|दिल की बीमारी|हृदय रोग|గుండె జబ్బు|గుండె సమస్య",
    "asthma": r"asthma|दमा|अस्थमा|ఆస్తమా|ఉబ్బసం",
    "kidney_disease": r"kidney (?:disease|problem|failure|patient)|dialysis|किडनी (?:की|खराब|फेल)|डायलिसिस|కిడ్నీ (?:సమస్య|జబ్బు|వ్యాధి)|డయాలసిస్",
}

DAY = r"(?:days?|din(?:on|o)?|दिन(?:ों|ो)?|రోజులు|రోజుల|రోజు)"
WEEK = r"(?:weeks?|hafta|hafte|haphte|हफ्ते|हफ़्ते|हफ्तों|हफ्ता|सप्ताह|వారాలు|వారం|వారాల)"
MONTH = r"(?:months?|mahine|mahina|mahino|महीने|महीना|महीनों|నెలలు|నెల|నెలల)"
YEAR = r"(?:years?|yrs?|saal|sal|साल|वर्ष|ఏళ్ళు|ఏళ్ల|ఏళ్లు|సంవత్సర)"

WORDNUM = {
    # English
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "fifteen": 15, "twenty": 20,
    # Hindi, Roman
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "chah": 6, "saat": 7,
    "aath": 8, "nau": 9, "das": 10, "pandrah": 15, "bees": 20,
    # Hindi, Devanagari
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "छे": 6, "सात": 7, "आठ": 8, "नौ": 9,
    "दस": 10, "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14, "पंद्रह": 15, "पन्द्रह": 15, "बीस": 20, "तीस": 30,
    # Telugu, script
    "ఒక": 1, "ఒకటి": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "ఆరు": 6, "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9,
    "పది": 10, "పదిహేను": 15, "ఇరవై": 20, "ముప్పై": 30,
    # Telugu, Roman
    "okati": 1, "oka": 1, "rendu": 2, "moodu": 3, "nalugu": 4, "aidu": 5, "aaru": 6, "edu": 7, "enimidi": 8,
    "tommidi": 9, "padi": 10,
}
_WORDS = "|".join(re.escape(w) for w in sorted(WORDNUM, key=len, reverse=True))
NUM = r"(\d+(?:\.\d+)?|" + _WORDS + r")"


def _num(tok: str) -> float:
    return float(WORDNUM[tok]) if tok in WORDNUM else float(tok)


def extract_duration(text: str) -> float | None:
    m = re.search(NUM + r"\s*[- ]?\s*" + WEEK, text)
    if m:
        return _num(m.group(1)) * 7
    m = re.search(NUM + r"\s*[- ]?\s*" + MONTH + r"\s*(?:se|से|నుండి|నుంచి|since|for)", text)
    if m:
        return _num(m.group(1)) * 30
    m = re.search(NUM + r"\s*[- ]?\s*" + DAY, text)
    if m:
        return _num(m.group(1))
    if re.search(r"a week|one week|ek hafta|एक हफ्ता|ఒక వారం", text):
        return 7
    if re.search(r"day before yesterday|parso|परसों|ఎల్లుండి|మొన్న", text):
        return 2
    if re.search(r"yesterday|last night|kal (?:se|raat)|raat se|कल (?:से|रात)|रात से|నిన్న", text):
        return 1
    if re.search(r"since morning|this morning|today|aaj|आज|सुबह से|ఈ రోజు|ఈరోజు|ఉదయం నుండి|ఉదయం నుంచి", text):
        return 0.5
    return None


AGE_WORDS = [  # (pattern, age in years)
    (r"newborn|new born|just born|नवजात|अभी पैदा|అప్పుడే పుట్టిన|నవజాత", 0.02),
    (r"\bbaby\b|infant|toddler|शिशु|दूध पीता|పసికందు|పసిపాప|చంటి|పాలు తాగే", 0.5),
    (r"elderly|old (?:man|woman|person|age)|grand(?:father|mother|pa|ma)|दादा|दादी|नाना|नानी|बुज़ुर्ग|बुजुर्ग|वृद्ध|తాత|అవ్వ|అమ్మమ్మ|నాన్నమ్మ|వృద్ధ|ముసలి", 70.0),
]


def extract_age(text: str, awaiting_age: bool) -> float | None:
    for m in re.finditer(NUM + r"\s*[- ]?\s*" + MONTH + r"\s*(?:old|ka|ki|का|की|ఉన్న|వయసు)?", text):
        after = text[m.end(): m.end() + 12]
        if not re.match(r"\s*(?:se|से|నుండి|నుంచి|since|ago)", after) and not re.search(r"for\s*$", text[:m.start()]):
            return _num(m.group(1)) / 12
    for m in re.finditer(NUM + r"\s*[- ]?\s*" + YEAR, text):
        after = text[m.end(): m.end() + 12]
        before = text[:m.start()]
        if re.match(r"\s*(?:se|से|ago|since|నుండి|నుంచి|back)", after) or re.search(r"for\s*$", before):
            continue  # a duration ("diabetes for 5 years"), not an age
        return _num(m.group(1))
    m = re.search(r"\b(?:age|aged)\s*(?:is\s*)?(\d{1,3})\b|उम्र\s*(\d{1,3})|వయసు\s*(\d{1,3})|వయస్సు\s*(\d{1,3})", text)
    if m:
        return float(next(g for g in m.groups() if g))
    m = re.search(r"\b(?:i am|i'm|im|he is|she is|he's|she's|(?:my|our) (?:son|daughter|mother|father|mom|dad|wife|husband|baby|child|grandfather|grandmother) is) (\d{1,3})\b(?!\s*(?:days?|weeks?|months?|hours?|din|%|degrees?))", text)
    if m and 0 < float(m.group(1)) < 120:
        return float(m.group(1))
    for pat, age in AGE_WORDS:
        if re.search(pat, text):
            return age
    if awaiting_age:
        m = re.search(NUM, text)
        if m:
            return _num(m.group(1))
    return None


def extract_temperature(text: str) -> float | None:
    """Body temperature in Fahrenheit from phrases like '103 F', '39.5 degrees', 'बुखार 102'."""
    m = (re.search(r"(\d{2,3}(?:\.\d)?)\s*(?:°|degrees?|deg\b|डिग्री|డిగ్రీ)", text)
         or re.search(r"(?:fever|temp(?:erature)?|bukh[ae]r|बुखार|तापमान|జ్వరం|ఉష్ణోగ్రత)\D{0,12}(\d{2,3}(?:\.\d)?)\b", text))
    if not m:
        return None
    v = float(m.group(1))
    if 35 <= v <= 43:
        return v * 9 / 5 + 32
    if 95 <= v <= 110:
        return v
    return None


def extract(text: str, awaiting_age: bool = False) -> Profile:
    t = text.lower()
    matched = [sid for sid, pat in SYMPTOM_PATTERNS.items() if re.search(pat, t)]
    for generic, specifics in SUPPRESS.items():
        if generic in matched and any(s in matched for s in specifics):
            matched.remove(generic)
    if re.search(r"heart attack|दिल का दौरा|హార్ట్ అటాక్|గుండెపోటు", t) and "chest_pain" not in matched:
        matched.append("chest_pain")
    dur = extract_duration(t)
    sev = "severe" if re.search(SEVERE, t) else "mild" if re.search(MILD, t) else "unknown"
    symptoms = [Symptom(id=s, severity=sev, duration_days=dur) for s in matched]  # type: ignore[arg-type]
    conditions: list[Condition] = [c for c, pat in COND.items() if re.search(pat, t)]  # type: ignore[misc]
    preg = True if re.search(PREGNANT, t) else None
    return Profile(symptoms=symptoms, age_years=extract_age(t, awaiting_age), pregnant=preg, conditions=conditions,
                   temperature_f=extract_temperature(t))
