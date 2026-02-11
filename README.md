# HS Mapper MVP

A lightweight keyword-scoring engine that maps Indian trade product descriptions
(English + Hindi) to HS Sections, GST rates, and suggested HS codes.

## Coverage (MVP)

| Section | Name | Chapters |
|---------|------|----------|
| II | Vegetable Products (spices, grains) | 06–14 |
| VI | Chemical & Allied Products | 28–38 |
| XI | Textiles & Textile Articles | 50–63 |
| XV | Base Metals & Articles | 72–83 |

---

## Quick Start

```bash
pip install -r requirements.txt

# Interactive REPL
python app.py

# Single query
python app.py --query "Organic turmeric powder 8% moisture"

# Verbose output (shows matched tokens + score breakdown)
python app.py --query "Turmeric extract 95% curcumin API" --verbose

# Run built-in test suite
python app.py --test

# Batch mode (one description per line)
python app.py --batch my_products.txt

# JSON output (for integration)
python app.py --query "MS coil 1.2mm cold rolled" --json
```

---

## How the Scoring Works

```
1. Normalize input text
   - lowercase
   - replace Hindi tokens → canonical English
   - strip punctuation

2. Initialize section_scores = {II: 0, VI: 0, XI: 0, XV: 0}

3. For each keyword that matches:
   section_scores[section] += keyword.weight
   if keyword.is_override:
       section_scores[section] += 1.0   # override boost

4. Pick section with highest score
5. confidence = winning_score / total_score
```

### Weight Guide

| Keyword type | Weight range |
|---|---|
| Core material (turmeric, steel) | 0.90–0.98 |
| Product form (garment, coil) | 0.75–0.88 |
| Descriptor (organic, dyed, gsm) | 0.30–0.60 |
| Override keyword (api, extract, blend) | weight + 1.0 boost |

---

## Override Keywords

These fire a +1.0 boost to their section, overriding ambiguous descriptions:

| Keyword | Section |
|---|---|
| `api` | VI – Chemicals |
| `extract` | VI – Chemicals |
| `curcumin` | VI – Chemicals |
| `bulk drug` | VI – Chemicals |
| `active ingredient` | VI – Chemicals |
| `blend` | XI – Textiles |
| `mixed fiber` | XI – Textiles |
| `spice blend` | II – Vegetable |
| `pickle` | II – Vegetable |
| `ready to eat` | II – Vegetable |

---

## Project Structure

```
hs_mapper_project/
├── data/
│   ├── keywords_en.csv     # 150+ English keywords with weights
│   ├── keywords_hi.csv     # 38 Hindi → canonical token mappings
│   ├── hs_sections.json    # Section metadata, GST rates, sample codes
│   └── test_cases.csv      # 50 realistic Indian trade descriptions
├── mapper.py               # Core HSMapper engine (no dependencies)
├── app.py                  # CLI app (REPL, batch, test runner)
└── requirements.txt
```

---

## Known Limitations (Day 1 MVP)

- Only 4 HS sections. The full HS has 21 sections and 99 chapters.
- Keyword weighting is hand-tuned, not ML-trained.
- Ambiguous descriptions with two strong signals (e.g. "cotton extract")
  will resolve based on whichever section accumulates more weight.
- No HS code prediction below chapter level — that requires
  a rules engine or trained classifier (Day 3+).
- Numerics (1.2mm, 200 gsm) are captured but not used structurally yet.

---

## Extending the System

**Add a new section:** Add rows to `keywords_en.csv` with the new section ID,
and add the section entry to `hs_sections.json`.

**Add more Hindi terms:** Add rows to `keywords_hi.csv`.

**Fix a misclassification:** Either raise the weight of the correct-section
keyword, or mark a discriminating keyword as `is_override = yes`.
