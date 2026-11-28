# Pehli Salah demo script (target 2:50, hard limit 3:00)

Record Chrome at http://localhost:8000 with the mic on. Speak the lines in the language shown. Say the narration over the screen.
Tip: do one dry run first. If Telugu recognition is weak on your laptop, type the line instead and say so.

| Time | Screen | You say / do |
|---|---|---|
| 0:00-0:15 | Home page, language chips visible, "AI key not set" note | "Most families decide at home whether an illness is serious. Typing in English does not work for many people. Pehli Salah lets you just speak, in Hindi, Telugu or English." |
| 0:15-0:55 | Choose हिन्दी. Tap mic. Say: **"सीने में जलन है, खाने के बाद, खट्टी डकार भी आती है"**. It asks one question out loud. Answer: **"मेरी उम्र 28 साल है, जलन जैसा है"** | "Chest pain: gas or heart? It asks one smart question, then answers: likely gas, with a clear rule to call 108 if it does not ease." Point at the "How this answer was made" panel: heard, understood, rules fired. |
| 0:55-1:25 | Choose English. Say: **"chest pain going to my left arm and I am sweating"** | "Same body part, different story. Pain spreading to the arm with sweating is an emergency: it says call 108 and speaks the first steps while help comes." |
| 1:25-1:55 | Choose తెలుగు. Say: **"కుక్క కరిచింది"** | "A dog bite. Even if it looks small, rabies is almost always fatal once symptoms start. It says wash for fifteen minutes and get the injection today, in Telugu." |
| 1:55-2:20 | English. Say: **"I have piles and blood in my stool, I am 32 years old"**. Show the text and the "Listen (use earphones)" button | "Private topics are not read aloud on the speaker, so nobody nearby hears. The user can listen with earphones." |
| 2:20-2:50 | Terminal: `docker compose up`, then the browser. Then show `pytest` output (33 passed) | "One command starts it, no keys needed. The AI only understands speech. A tested rules engine, not the AI, decides urgency. If the AI is down, it keeps working offline." |
| 2:50-3:00 | Title card or home page | "Pehli Salah: a safe first answer, in your language, by voice." |

Upload to YouTube as Public or Unlisted. Paste the link in the form.
