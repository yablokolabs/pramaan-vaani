<p align="center"><img src="docs/brand/wordmark.png" alt="Pramaan Vaani: check your Form 16, hear what to fix" width="560"></p>

# Pramaan Vaani

**Live demo:** https://yablokolabs.github.io/pramaan-vaani/ (upload your own Form 16 and AIS for a live check, or press "Use a sample pack")

**Demo video (2 min 53 s):** https://yablokolabs.github.io/pramaan-vaani/demo/pramaan_vaani_demo.mp4 (dubbed into Hindi with Sarvam's dubbing: https://yablokolabs.github.io/pramaan-vaani/demo/pramaan_vaani_demo_hi.mp4)

Check your Form 16 against your AIS before you file, and hear what to fix in your own language.

Built on Sarvam AI for the **Sarvam Year-End Hackathon** (Dec 25 to 30, 2026), track **Save More Money**.

## Why

Every salaried person in India checks Form 16 against the Annual Information Statement before filing. TDS that the employer never deposited means a tax demand later. Bank interest left out of the return means a notice. A reader that gets one digit wrong and stays quiet is worse than no reader.

## How it works

![Architecture: Form 16 and AIS pages go through Sarvam Document AI, fixed rule checks with Sarvam Prism, Sarvam 105B with a Token Factory second opinion, Mayura and Bulbul, to the demo page, where Saaras, Dictate and Voice Agents let people ask back](docs/brand/architecture.png)

The diagram follows the [diagram-design](https://github.com/cathrynlavery/diagram-design) architecture rules, in Yabloko Labs colours. Rebuild it with `python scripts/make_architecture.py <commit>`.

| Step | What happens | Sarvam product |
|---|---|---|
| 1 Read | Each page is read twice: **Extract** fills a schema with a confidence and a page box per field; **Parse** turns the page into text, and fields are pulled out by label matching | Document AI |
| 2 Check | Cross-field rules (quarters add up, slab tax, cess, 87A rebate) and Form 16 vs AIS reconciliation: TDS per quarter, PAN, undeclared interest. A page that carries an instruction to an AI, or fails an identity check, has nothing auto-accepted | (rules) |
| 3 Decide | Each value is accepted, sent for review or abstained, so a wrong value is never accepted silently. Clear cases follow plain rules; borderline ones go to Prism, which answers "can this value be used without a person checking?" with a probability | Prism |
| 4 Explain | What to fix, in plain words. 105B writes the note but may not add any number that is not in the findings (if it does, fixed wording is used). Mayura translates it into 10 Indian languages, falling back to Sarvam Translate if an amount goes missing, and Bulbul reads it aloud | Sarvam 105B, Mayura, Sarvam Translate, Bulbul |
| 5 Second check | A different model, Qwen on Token Factory, reads the findings and the note and says whether the note tells the person the same thing. The number check can't see meaning, this can. If it disagrees, the fixed wording is used | Token Factory |
| 6 Ask out loud | The person asks a question in their own language. Saaras turns it into English text, 105B answers from the findings only (same no-new-numbers rule), Mayura translates the answer back and Bulbul reads it | Saaras, Sarvam 105B, Mayura, Bulbul |
| 7 Write to HR | Most fixes are the employer's. The person says what they want to tell HR, in their own language; Dictate turns the voice note into clean text and 105B writes a short email in English with the exact amounts from the findings | Dictate, Sarvam 105B |
| 8 Talk it through | A Voice Agents agent (prompt in `agent/AGENT_PROMPT.md`) gets the person's findings as a variable when the call starts and answers only from them. In the demo call, a spoken Hindi question got a Hindi answer with the right amounts: Rs 26,994, Rs 24,294 and the Rs 2,700 gap | Voice Agents |

### Live check on the demo page

The demo page runs the real check on documents you upload. The browser sends each page to Document AI and the borderline fields to Prism through a small Cloudflare Worker (`worker/`) that holds the Sarvam key, takes PNG, JPG or PDF under 5 MB, caps checks per day and stores nothing. The rules, decisions and reconciliation then run in the browser with Pyodide, from the same Python files as the pipeline (`vaani/web.py` wraps them), so the live check and `scripts/check_packs.py` give the same answer. `scripts/live_check_test.py` sends a sample pack through the deployed Worker as an end-to-end test.

## Build log

- **Day 1 (Dec 25):** Document AI reader with two independent reads per page, synthetic test packs, scoring against ground truth, offline tests.
  First run on 4 packs (clean, blur, skew, photocopy; 176 fields): the Extract read got **99.4%** of fields right. Its one wrong field had confidence 0.72, against a mean of 0.985 on right ones, so confidence already separates them. The Parse read's label matching was written for another model's Markdown and gets 21.6%; adapting it to Document AI's text is next.

- **Day 2 (Dec 26):** the second read now handles Document AI's table output (HTML tables, an amount in its own block, OCR slips like "5FT-016"). Added Pramaan's cross-field rules and Form 16 vs AIS reconciliation, and a decision step that settles clear cases by rule and asks Prism about the rest.
  Full check on all 8 packs (clean, blur, skew, photocopy, low resolution, phone photo, handwritten fix, planted AI instruction; 352 fields):
  - **0 wrong values accepted.** 80.7% of fields were accepted without a person looking; the rest went to review.
  - Planted Form 16 vs AIS problems: 6 found, 0 false alarms. The other 3 were shown as "check this" instead of being called findings: two sit on the page with a planted instruction to the AI (by design, nothing there is trusted), one on a blurred AIS whose PAN the two reads disagreed on.
  - Prism was asked about 7 borderline fields and sent all 7 to review, including that blurred PAN (read as ZZVPR2556N by one read, ZZVPR2554N by the other).
  - On the skewed pack, the second read shifted Part B's amounts by one row; the page check caught that the reads disagreed on 84% of fields and sent the page to review, rather than trusting either read.

- **Day 3 (Dec 26):** the findings now become a short note in English and 10 Indian languages (Hindi, Bengali, Tamil, Telugu, Kannada, Malayalam, Marathi, Gujarati, Punjabi, Odia), each read aloud by Bulbul, on a small demo page (`docs/`).
  - A first run showed Mayura sometimes dropped an amount (Tamil lost one of three) or turned "Q1" into "first half". Quarters are now written as months ("the April to June quarter"), and every translation is checked: if any rupee amount is missing, it is translated again with Sarvam Translate. On the regenerated demo, all 40 translations kept every amount.
  - The handwritten-fix pack had a struck-out figure read as a negative amount. Amounts on these pages cannot be negative, so such a value is now treated as unreadable and the person is asked to check that quarter.

- **Day 4 (Dec 27):** two more Sarvam products.
  - **Token Factory** gives every note a second opinion from Qwen. On the 4 demo packs it agreed with 3 and flagged 1: on the handwritten-fix pack, 105B had added "let us know once you have had a look", which is not in the findings. The number check had passed that note, because it added no number. New runs now fall back to the fixed wording when this happens.
  - **Saaras** hears spoken questions. Two sample questions, one in Hindi and one in Telugu, were transcribed correctly into English, answered from the findings, and read back in the same language.
  - **Content Studio** dubbed the whole demo video into Hindi (`scripts/make_dub.py`), so a Hindi speaker can follow the walkthrough.
  - **Voice Agents**: made the Pramaan Vaani agent, which takes the findings as a call variable. A spoken Hindi question ("why does the tax look different in my Form 16 and AIS?") got a Hindi answer with the right amounts. The demo call is on the page, with its audio (`scripts/talk_to_agent.py`).
  - **Dictate** turns a voice note into the email to HR. A Hindi voice note asking HR to fix the April to June TDS came out as clean Hindi text, and 105B turned it into a short English email with the Rs 26,994, Rs 24,294 and Rs 2,700 from the findings.
  - **Live check**: the demo page now checks documents you upload, through a small Worker that holds the key, with the same Python checks running in the browser.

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
python scripts/make_voice.py              # note, 10 translations, audio, demo page in docs/demo
python scripts/make_extras.py             # Token Factory second check, spoken questions with Saaras
python scripts/make_letter.py             # voice note to HR with Dictate
python scripts/talk_to_agent.py           # a call with the Voice Agents agent (needs SARVAM_ORG_ID, SARVAM_WORKSPACE_ID, SARVAM_AGENT_ID, SARVAM_AGENT_KEY)
python scripts/make_dub.py                # demo video dubbed into Hindi
bash scripts/make_video.sh                # demo video from docs/video screenshots and the audio (needs ffmpeg)
python -m pytest -q tests         # offline, no key needed
# live check server: add CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID as repo secrets; the deploy-api workflow puts worker/ online
# and writes its address to docs/demo/api.json
```
