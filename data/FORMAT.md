# Input format (DRAFT, frozen in Phase 3)

Each row is one chat turn: a **system prompt** (instructions, written in Phase 3) and a **user message** built by code
from the label data. The user message holds data only, no instructions:

```
Language: <English | Kannada | Hindi>
Medicine: <Indian name>[ (US name: <openFDA generic name>)]
Section: <plain section title>
Label text:
<cleaned label chunk, wording unchanged>
```

- The `(US name: ...)` part is added only when the US name differs from the Indian name (paracetamol / acetaminophen).
- Section titles are plain English (`Dosage`, `Who should not take it`, `Side effects`, ...), mapped from openFDA field
  names in `scripts/make_phase0_samples.py` (`SECTION_TITLES`). Phase 1 owns the final list.
- The label text is always English (US FDA label). Only the output language changes.

## Examples (one per language, same chunk)

```
Language: English
Medicine: Cetirizine (US name: cetirizine hydrochloride)
Section: When using this product
Label text:
When using this product • drowsiness may occur • avoid alcoholic drinks • alcohol, sedatives, and tranquilizers may increase drowsiness • be careful when driving a motor vehicle or operating machinery
```

```
Language: Kannada
Medicine: Cetirizine (US name: cetirizine hydrochloride)
Section: When using this product
Label text:
When using this product • drowsiness may occur • avoid alcoholic drinks • alcohol, sedatives, and tranquilizers may increase drowsiness • be careful when driving a motor vehicle or operating machinery
```

```
Language: Hindi
Medicine: Cetirizine (US name: cetirizine hydrochloride)
Section: When using this product
Label text:
When using this product • drowsiness may occur • avoid alcoholic drinks • alcohol, sedatives, and tranquilizers may increase drowsiness • be careful when driving a motor vehicle or operating machinery
```

## Expected output (all languages)
Short plain-language restatement of the label text, numbers in digits 0-9 with the same units, no added advice,
last line tells the reader to ask their doctor or pharmacist.
