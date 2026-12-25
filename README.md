# Pramaan Vaani

Check your Form 16 against your AIS before you file, and hear what to fix in your own language.

Built on Sarvam AI for the **Sarvam Year-End Hackathon** (Dec 25 to 30, 2026), track **Save More Money**.

## Why

Every salaried person in India checks Form 16 against the Annual Information Statement before filing. TDS that the employer never deposited means a tax demand later. Bank interest left out of the return means a notice. A reader that gets one digit wrong and stays quiet is worse than no reader.

## How it works

| Step | What happens | Sarvam product |
|---|---|---|
| 1 Read | Each page is read twice: **Extract** fills a schema with a confidence and a page box per field; **Parse** turns the page into text, and fields are pulled out by label matching | Document AI |
| 2 Check | Cross-field rules (quarters add up, slab tax, cess, 87A rebate) and Form 16 vs AIS reconciliation: TDS per quarter, PAN, undeclared interest. A page that carries an instruction to an AI, or fails an identity check, has nothing auto-accepted | (rules) |
| 3 Decide | Each value is accepted, sent for review or abstained, so a wrong value is never accepted silently. Clear cases follow plain rules; borderline ones go to Prism, which answers "can this value be used without a person checking?" with a probability | Prism |
| 4 Explain | What to fix, in plain words, translated and read aloud | Sarvam 105B, Mayura, Bulbul (planned) |

## Build log

- **Day 1 (Dec 25):** Document AI reader with two independent reads per page, synthetic test packs, scoring against ground truth, offline tests.
  First run on 4 packs (clean, blur, skew, photocopy; 176 fields): the Extract read got **99.4%** of fields right. Its one wrong field had confidence 0.72, against a mean of 0.985 on right ones, so confidence already separates them. The Parse read's label matching was written for another model's Markdown and gets 21.6%; adapting it to Document AI's text is next.

- **Day 2 (Dec 26):** the second read now handles Document AI's table output (HTML tables, an amount in its own block, OCR slips like "5FT-016"). Added Pramaan's cross-field rules and Form 16 vs AIS reconciliation, and a decision step that settles clear cases by rule and asks Prism about the rest.
  Full check on all 8 packs (clean, blur, skew, photocopy, low resolution, phone photo, handwritten fix, planted AI instruction; 352 fields):
  - **0 wrong values accepted.** 80.7% of fields were accepted without a person looking; the rest went to review.
  - Planted Form 16 vs AIS problems: 6 found, 0 false alarms. The other 3 were shown as "check this" instead of being called findings: two sit on the page with a planted instruction to the AI (by design, nothing there is trusted), one on a blurred AIS whose PAN the two reads disagreed on.
  - Prism was asked about 7 borderline fields and sent all 7 to review, including that blurred PAN (read as ZZVPR2556N by one read, ZZVPR2554N by the other).
  - On the skewed pack, the second read shifted Part B's amounts by one row; the page check caught that the reads disagreed on 84% of fields and sent the page to review, rather than trusting either read.

## What is reused

`pramaan_core/` is copied unchanged from our earlier open-source project [Pramaan](https://github.com/yablokolabs/pramaan) (built on BharatGen's Patram model): the field list, the FY 2025-26 tax maths, the Markdown label matching and the synthetic Form 16 / AIS generator. Everything else in this repo is new work for this hackathon.

## Data

Only synthetic, fictional tax documents are used (`data/samples`, made by `scripts/make_samples.py`). No real person's tax data is sent to any API.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env              # add SARVAM_API_KEY
python scripts/smoke.py           # checks every Sarvam product used
python scripts/read_samples.py --packs 4
python scripts/score_reads.py
python scripts/check_packs.py --packs 8   # read, decide (with Prism), reconcile, score
python -m pytest -q tests         # offline, no key needed
```
