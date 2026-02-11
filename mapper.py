"""
hs_mapper/mapper.py
Core engine for mapping product descriptions to HS sections.
"""

import csv
import json
import re
from pathlib import Path
from typing import Optional


# ─────────────────────────────────────────────
#  Constants
# ─────────────────────────────────────────────

OVERRIDE_BOOST = 1.0   # Added to score when an override keyword fires
MIN_CONFIDENCE  = 0.0  # Below this we call it "unknown"

# ─────────────────────────────────────────────
#  HSMapper
# ─────────────────────────────────────────────

class HSMapper:
    """
    Weights every matched keyword and picks the HS section with the highest
    cumulative score. Override keywords get an additional OVERRIDE_BOOST.
    """

    def __init__(self, data_dir: str = "data"):
        self.data_dir    = Path(data_dir)
        self.keywords_en: list[dict] = []
        self.keywords_hi: dict[str, str] = {}
        self.hs_sections: dict        = {}
        self._load_data()

    # ── loaders ──────────────────────────────────────────────────────────────

    def _load_data(self):
        self._load_keywords_en()
        self._load_keywords_hi()
        self._load_hs_sections()

    def _load_keywords_en(self):
        path = self.data_dir / "keywords_en.csv"
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                self.keywords_en.append({
                    "keyword":         row["keyword"].strip().lower(),
                    "canonical_token": row["canonical_token"].strip().lower(),
                    "hs_section":      row["hs_section"].strip(),
                    "hs_chapter":      row["hs_chapter"].strip(),
                    "weight":          float(row["weight"]),
                    "is_override":     row["is_override"].strip().lower() == "yes",
                })

    def _load_keywords_hi(self):
        path = self.data_dir / "keywords_hi.csv"
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                self.keywords_hi[row["keyword_hi"].strip()] = \
                    row["canonical_token"].strip().lower()

    def _load_hs_sections(self):
        path = self.data_dir / "hs_sections.json"
        with open(path, encoding="utf-8") as f:
            self.hs_sections = json.load(f)

    # ── normalisation ─────────────────────────────────────────────────────────

    def _normalize(self, text: str) -> str:
        """
        1. Lower-case
        2. Replace Hindi tokens with their canonical English equivalent
        3. Strip non-alphanumeric characters (keep spaces, %, /)
        4. Collapse whitespace
        """
        text = text.lower().strip()

        # Hindi → canonical English
        for hi, en in self.keywords_hi.items():
            text = text.replace(hi, f" {en} ")

        # Remove noisy punctuation
        text = re.sub(r"[^\w\s%./]", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    # ── scoring ───────────────────────────────────────────────────────────────

    @staticmethod
    def _word_match(phrase: str, text: str) -> bool:
        """
        True if `phrase` appears as a complete word / phrase in `text`.
        Handles multi-word phrases (e.g. 'ms coil') and single tokens.
        Uses word boundaries so 'tin' won't match inside 'printing'.
        """
        pattern = r"(?<![a-z0-9_])" + re.escape(phrase) + r"(?![a-z0-9_])"
        return bool(re.search(pattern, text))

    def _score(self, normalized_text: str) -> tuple[dict, list]:
        """
        Returns (section_scores, matched_tokens).
        section_scores: {section_id: cumulative_score}
        matched_tokens: list of dicts describing every hit
        """
        scores   = {s: 0.0 for s in self.hs_sections}
        matched  = []

        for kw in self.keywords_en:
            # Match on the original keyword phrase OR the canonical token
            hit = (self._word_match(kw["keyword"], normalized_text) or
                   self._word_match(kw["canonical_token"], normalized_text))

            if not hit:
                continue

            section = kw["hs_section"]
            boost   = OVERRIDE_BOOST if kw["is_override"] else 0.0
            scores[section] += kw["weight"] + boost

            matched.append({
                "keyword":    kw["keyword"],
                "canonical":  kw["canonical_token"],
                "section":    section,
                "chapter":    kw["hs_chapter"],
                "weight":     kw["weight"],
                "override":   kw["is_override"],
            })

        return scores, matched

    # ── public API ────────────────────────────────────────────────────────────

    def map(self, product_description: str) -> dict:
        """
        Map a product description string to an HS section.

        Returns a result dict with:
          - section        : best-match section ID  (e.g. "XV")
          - section_name   : human-readable name
          - confidence     : 0–1 float
          - gst_default    : default GST % for the section
          - scores         : all section scores (useful for debugging)
          - matched_tokens : every keyword that fired
          - override       : True if at least one override keyword fired
          - suggested_codes: sample HS codes from the winning section
        """
        normalized = self._normalize(product_description)
        scores, matched = self._score(normalized)

        total = sum(scores.values())
        if total == 0:
            return self._unknown_result(product_description)

        best = max(scores, key=scores.get)
        confidence = round(scores[best] / total, 3)
        override_fired = any(m["override"] for m in matched)

        section_data = self.hs_sections[best]

        return {
            "input":          product_description,
            "section":        best,
            "section_name":   section_data["name"],
            "confidence":     confidence,
            "gst_default":    section_data["gst_default"],
            "scores":         {k: round(v, 3) for k, v in scores.items()},
            "matched_tokens": matched,
            "override":       override_fired,
            "suggested_codes": list(section_data.get("common_codes", {}).items())[:3],
        }

    def batch_map(self, descriptions: list[str]) -> list[dict]:
        return [self.map(d) for d in descriptions]

    def run_tests(self, test_csv: str = "data/test_cases.csv") -> dict:
        """
        Run all rows in test_cases.csv, comparing predicted section to
        expected_section.  Returns a summary dict.
        """
        results = []
        with open(test_csv, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                pred   = self.map(row["input"])
                passed = pred["section"] == row["expected_section"].strip()
                results.append({
                    "input":    row["input"],
                    "expected": row["expected_section"].strip(),
                    "got":      pred["section"],
                    "conf":     pred["confidence"],
                    "override": pred["override"],
                    "passed":   passed,
                })

        passed_n = sum(1 for r in results if r["passed"])
        total_n  = len(results)

        return {
            "total":    total_n,
            "passed":   passed_n,
            "failed":   total_n - passed_n,
            "accuracy": round(passed_n / total_n, 3) if total_n else 0,
            "details":  results,
        }

    # ── helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _unknown_result(text: str) -> dict:
        return {
            "input":          text,
            "section":        "UNKNOWN",
            "section_name":   "No match found",
            "confidence":     0.0,
            "gst_default":    None,
            "scores":         {},
            "matched_tokens": [],
            "override":       False,
            "suggested_codes": [],
        }
