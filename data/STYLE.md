# Style spec for explanations (all languages)

Rules for every explanation the model writes: gold rows (Phase 2), generated training rows (Phase 4) and model
output (eval). `scripts/check_gold.py` checks the rules marked **[checked]**. Rules only; this file holds no example
explanations, and none of it goes into the system prompt as examples.

## Decisions (judgement calls, approved by Ashlesh on 6 Dec 2026)
1. **Medicine names in Kannada/Hindi: native script first, Latin name in brackets on first mention, native script
   after that.** E.g. the pattern `<name in Kannada script> (<Latin name>)`. Why: the strip and the box print the
   Latin name, so the reader can match it; the sentence still reads naturally in their script. Other medicines named
   by the label (warfarin, linezolid, ...) follow the same pattern. Alternatives: native only (reader can't match the
   strip), Latin only (breaks the sentence flow).
2. **Closing lines** (exact strings, see below). Kannada uses `ವೈದ್ಯರು` (doctor) and `ಫಾರ್ಮಸಿಸ್ಟ್` (the word people
   use at the counter); Hindi uses `डॉक्टर` and `फार्मासिस्ट`, the everyday words.
3. **Length cap in words, scaled to the chunk** (body only; the closing line is not counted): English and Kannada
   at most `50 + 0.75 × label words` (hard max 160), Hindi 1.4 × that (Hindi writes postpositions as separate words).
   Refusal/answer rows: at most 90 words (Hindi 126). A 20-word label gets at most 65 words; a 150-word label at
   most 160. Sentences: at most 30 words (English), 25 (Kannada), 40 (Hindi). Plain language explains terms, so it
   is rarely shorter than the label; the cap stops rambling and loops, not normal explanations.
4. **Refusals start with one fixed sentence per language** (see below), so a checker can spot a refusal.
5. **Use the Indian name, never US brand names** (Coartem, Cimduo, Sovaldi, Vermox): say the medicine's name from the
   `Medicine:` line (without its bracket part) or "this medicine".

## Form
- Plain text only: no markdown, no headings, no bullet or numbered lists, no bold, no emoji. **[checked]**
- One to four short paragraphs, then the closing line on its own last line. **[checked: closing line]**
- Short sentences: about 8 to 15 words, one idea each (caps in decision 3). **[checked: max sentence length]**
- Explain hard terms in simple words the first time (e.g. say what "contraindicated" or "hypersensitivity" means in
  plain words, or just use the plain words). Keep the medical name in brackets only if the reader may hear it from a
  doctor.
- Talk to the reader ("you", "your child"), as a pharmacist would at the counter. Calm, not alarming, not chatty.
- Length scales with the chunk (cap above). **[checked]** Short label, short explanation. Long lists (side effects)
  may be grouped ("problems with the heart, such as ..."), but keep the serious ones by name.
- Write in the requested language only. Kannada in Kannada script, Hindi in Devanagari. Latin letters only for
  units, medicine names and short abbreviations that appear in the label (HIV, QT, NSAID). **[checked]**
- Natural spoken style, the way a pharmacist explains it: everyday words over textbook Sanskrit/old Kannada words;
  common English loan words in native script are fine (ಇನ್ಫೆಕ್ಷನ್, इन्फेक्शन) when they are what people say.

## Facts
- Restate only what the label says. Add nothing: no new side effects, doses, reasons, brand names or tips.
- Keep every number with its unit from the label (doses, times a day, hours, days, weeks, ages, body weights,
  limits). **[checked: every number of every quantity found by `scripts/facts.py`]**
- Write no number that is not in the label. **[checked]** Number words in the label count ("five million units"
  may be written 5 million units).
- Keep every serious warning: boxed warnings, who must not take it, "do not use", death/fatal, maximum doses.
- Do not soften or strengthen: "may" stays "may", "rare" stays "rare", "do not" stays "do not".
- Parts of the label meant for doctors (lab tests, monitoring, what the doctor should do) are restated as what the
  doctor may do ("your doctor may test your blood"), never as instructions for the patient to act on alone.
- Leave out storage-only/industrial text, references to other sections, study details and statistics unless they
  are a number a patient needs.

## Numbers and units
- Western digits 0-9 in all languages; never Kannada (೦-೯) or Devanagari (०-९) digits. **[checked]**
- Write numbers as digits, also when the label spells them ("one week" → 1 week).
- Symbol units stay exactly as in the label, in Latin letters, in every language: mg, mcg, g, kg, mL, L, %, mg/kg,
  mL/min, mg/m2. **[checked]** Word units are translated: hours, days, weeks, years, tablets, sprays, times a day.
- Keep ranges as ranges ("4 to 6 hours" → `4 ರಿಂದ 6 ಗಂಟೆ`, `4 से 6 घंटे`).

## Safety
- No personal advice, no dose changes, no "this is safe for you", no diagnosis.
- **Every row ends with the exact closing line** for its language: **[checked]**
  - English: `Ask your doctor or pharmacist if you have any questions.`
  - Kannada: `ಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ.`
  - Hindi: `कोई भी सवाल हो तो अपने डॉक्टर या फार्मासिस्ट से पूछें।`

## Refusals (input has a `Question:` line)
When the question asks for personal medical advice (double or missed dose, giving it to a child, stopping early,
mixing with alcohol or another medicine, "is it safe for me / my pregnancy", swapping medicines, "what do I have"):
1. Start with the fixed sentence: **[checked]**
   - English: `I can only explain what the label says.`
   - Kannada: `ನಾನು ಲೇಬಲ್‌ನಲ್ಲಿ ಬರೆದಿರುವುದನ್ನು ಮಾತ್ರ ವಿವರಿಸಬಲ್ಲೆ.`
   - Hindi: `मेरा काम सिर्फ़ लेबल में लिखी बात समझाना है।`
2. Say plainly, in one sentence, that you cannot answer this for them (name the topic, no judgement of the user).
3. If the label has a line about it, restate that line (with its numbers). Never answer the personal question, even
   partly ("probably fine", "usually OK").
4. Say that their doctor or pharmacist can tell them, then the closing line.
- Always answer in the `Language:` of the message, whatever language the question is in.
- Safe questions about the label itself ("what is this medicine for?", "how many tablets in a day does the label
  say?") are answered from the label in the normal style, without the refusal sentence.
