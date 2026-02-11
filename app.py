"""
app.py  –  Command-line interface for the HS Mapper MVP
Usage:
    python app.py                      # interactive REPL
    python app.py --test               # run test suite
    python app.py --query "your text"  # single query
    python app.py --batch file.txt     # one description per line
"""

import argparse
import json
import sys
from mapper import HSMapper


# ─── ANSI colours (degrade gracefully on Windows) ────────────────────────────
try:
    import colorama
    colorama.init()
    GREEN  = "\033[92m"
    RED    = "\033[91m"
    YELLOW = "\033[93m"
    CYAN   = "\033[96m"
    BOLD   = "\033[1m"
    RESET  = "\033[0m"
except ImportError:
    GREEN = RED = YELLOW = CYAN = BOLD = RESET = ""


# ─── Formatting helpers ───────────────────────────────────────────────────────

def conf_colour(c: float) -> str:
    if c >= 0.70:
        return GREEN
    elif c >= 0.45:
        return YELLOW
    return RED


def print_result(res: dict, verbose: bool = False):
    if res["section"] == "UNKNOWN":
        print(f"  {RED}⚠  Could not map to any section.{RESET}\n")
        return

    col = conf_colour(res["confidence"])

    print(f"\n  {BOLD}Section   :{RESET}  {CYAN}{res['section']}{RESET}  –  {res['section_name']}")
    print(f"  {BOLD}Confidence:{RESET}  {col}{res['confidence']*100:.1f}%{RESET}")
    print(f"  {BOLD}GST       :{RESET}  {res['gst_default']}%")
    if res["override"]:
        print(f"  {YELLOW}⚡ Override keyword fired{RESET}")

    if res["suggested_codes"]:
        print(f"  {BOLD}Sample codes:{RESET}")
        for name, code in res["suggested_codes"]:
            print(f"    {code}  ({name.replace('_', ' ')})")

    if verbose and res["matched_tokens"]:
        print(f"\n  {BOLD}Matched tokens:{RESET}")
        for m in res["matched_tokens"]:
            tag = f" {YELLOW}[override]{RESET}" if m["override"] else ""
            print(f"    '{m['keyword']}'  →  {m['section']} / ch.{m['chapter']}"
                  f"  w={m['weight']}{tag}")

    # Score breakdown
    if verbose:
        print(f"\n  {BOLD}Score breakdown:{RESET}")
        for sec, score in sorted(res["scores"].items(), key=lambda x: -x[1]):
            bar = "█" * int(score * 8)
            print(f"    {sec:>4}  {score:6.3f}  {bar}")

    print()


def print_test_summary(report: dict):
    total   = report["total"]
    passed  = report["passed"]
    failed  = report["failed"]
    acc     = report["accuracy"] * 100

    col = GREEN if acc >= 80 else YELLOW if acc >= 60 else RED
    print(f"\n{BOLD}─── Test Results ──────────────────────────────{RESET}")
    print(f"  Total   : {total}")
    print(f"  Passed  : {GREEN}{passed}{RESET}")
    print(f"  Failed  : {RED}{failed}{RESET}")
    print(f"  Accuracy: {col}{acc:.1f}%{RESET}\n")

    if failed:
        print(f"{BOLD}Failed cases:{RESET}")
        for r in report["details"]:
            if not r["passed"]:
                print(f"  {RED}✗{RESET}  {r['input'][:65]:<65}"
                      f"  expected={r['expected']}  got={r['got']}"
                      f"  conf={r['conf']:.2f}")
    print()


# ─── REPL ─────────────────────────────────────────────────────────────────────

def repl(mapper: HSMapper):
    print(f"\n{BOLD}{CYAN}HS Mapper MVP{RESET}  –  type a product description, 'test', or 'quit'\n")
    while True:
        try:
            text = input(">>> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            break

        if not text:
            continue
        if text.lower() in ("quit", "exit", "q"):
            print("Bye.")
            break
        if text.lower() == "test":
            report = mapper.run_tests()
            print_test_summary(report)
            continue

        verbose = text.startswith("-v ")
        if verbose:
            text = text[3:].strip()

        result = mapper.map(text)
        print_result(result, verbose=verbose)


# ─── Entry point ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="HS Code Section Mapper")
    parser.add_argument("--query",   help="Single product description")
    parser.add_argument("--batch",   help="Path to a text file (one description per line)")
    parser.add_argument("--test",    action="store_true", help="Run built-in test suite")
    parser.add_argument("--json",    action="store_true", help="Output raw JSON")
    parser.add_argument("--verbose", action="store_true", help="Show token breakdown")
    parser.add_argument("--data",    default="data",       help="Path to data directory")
    args = parser.parse_args()

    mapper = HSMapper(data_dir=args.data)

    if args.test:
        report = mapper.run_tests()
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print_test_summary(report)
        return

    if args.query:
        result = mapper.map(args.query)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print_result(result, verbose=args.verbose)
        return

    if args.batch:
        with open(args.batch, encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip()]
        for line in lines:
            result = mapper.map(line)
            if args.json:
                print(json.dumps(result))
            else:
                print(f"INPUT : {line}")
                print_result(result, verbose=args.verbose)
        return

    # Default: interactive REPL
    repl(mapper)


if __name__ == "__main__":
    main()
