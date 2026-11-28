# Pehli Salah demo script (target 2:50, hard limit 3:00)

Record Chrome at http://localhost:8000 (start it with `docker compose up`). The left sidebar lists tested examples: tap one and it runs. Do ONE prompt by live voice so the video proves the microphone works, and say that plainly.

Tip: do a dry run first. If Telugu recognition is weak on your laptop, tap the Telugu sample instead and say so.

| Time | Screen | You say / do |
|---|---|---|
| 0:00-0:15 | Home page: sidebar, language chips, the "AI key not set" note | "Most families decide at home whether an illness is serious. Typing in English does not work for many people. Pehli Salah, first advice, lets you speak in Hindi, Telugu or English. The AI key is not set, so this runs fully offline." |
| 0:15-0:50 | Sidebar, Chest and heart: tap the Hindi **"सीने में जलन है, खाने के बाद..."**. It asks one question. Tap the **"Next, try answering"** chip | "Chest pain: gas or heart? It asks one smart question, then answers: likely gas, with a clear rule to call 108 if it does not ease." Point at the "How this answer was made" panel: heard, understood, rules fired. |
| 0:50-1:15 | Tap the English **"chest pain going to my left arm and I am sweating"** | "Same body part, different story. Pain spreading to the arm with sweating is an emergency: it says call 108 and gives the first steps while help comes." |
| 1:15-1:40 | **LIVE VOICE**: choose తెలుగు, tap the mic, say **"కుక్క కరిచింది"** | "Now live, by voice. A dog bite. Rabies is almost always fatal once symptoms start, so it says wash for fifteen minutes and get the injection today, in Telugu." |
| 1:40-2:05 | Sidebar, Private health: tap **"I have piles and blood in my stool..."**. Show the text and the "Listen (use earphones)" button | "Private topics are not read aloud on the speaker, so nobody nearby hears. The user can listen with earphones." |
| 2:05-2:25 | Sidebar, Emergencies: tap **"my baby is choking"** | "First-aid steps are spoken while help is on the way." |
| 2:25-2:50 | Terminal: `docker compose up`, then the browser; then `pytest` showing 51 passed | "One command starts it, no keys needed. The AI only understands speech. A tested rules engine, not the AI, decides urgency. Every example in the sidebar is checked by an automated test. If the AI is down it keeps working offline." |
| 2:50-3:00 | Home page | "Pehli Salah: a safe first answer, in your language, by voice." |

Upload to YouTube as Public or Unlisted. Paste the link in the form.
