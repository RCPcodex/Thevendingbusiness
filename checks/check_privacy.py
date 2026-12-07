#!/usr/bin/env python3
"""Privacy grep for everything that could be published.

Terms come from upcoming-video-content/README.md ("What must never be published"
and "Do not publish"). BLOCK = must not ship. REVIEW = read in context.

    python3 checks/check_privacy.py          # scans content/, templates/, partials/, public/
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN = [ROOT / "content", ROOT / "templates", ROOT / "partials", ROOT / "public"]
EXT = {".md", ".yaml", ".yml", ".html", ".txt", ".xml", ".js", ".json", ".csv"}

BLOCK = [
    (r"missile", "government 'missile factory' customer"),
    (r"government contract", "government contracts"),
    (r"secure[- ]facility|security gate", "secure-facility detail"),
    (r"v[iy]s?tars?\b|vystar", "wholesaler named as his vendor (Vistar)"),
    (r"\bsysco\b|\bcisco\b", "distributor named as his vendor (Sysco)"),
    (r"shop ?rite", "regional supermarket tell"),
    (r"\butz\b", "regional chip brand tell"),
    (r"(?-i:\bWise\b)", "regional chip brand tell"),
    (r"chubby cheese|chuck ?e\.? ?cheese", "venue example from transcript"),
    (r"gave me a key", "gym key detail"),
    (r"covid|pandemic", "gym closure detail"),
    (r"\bdelis?\b", "trainee family's delis"),
    (r"driveway|drove an hour|an hour away|driving an hour", "NYE drive detail"),
    (r"\bhangar\b", "airport account detail"),
    (r"best customer", "current biggest customer line"),
    (r"to this day", "current-account line"),
    (r"\bmy (town|county|gym)\b", "reveals where he lives/operates"),
    (r"four different (bj|club|costco|sam)", "number of club locations he shops"),
    (r"\b2,500\b|2500 (staff|employees|people)", "plant headcount"),
    (r"quick ?chek|quick check\b", "regional 24-hour chain"),
    (r"\bpina\b", "transcription of the nightclub"),
    (r"\b70 ?(plus|\+)|seventy(-| )plus", "machine count"),
    (r"state over", "stolen-ATM location hint"),
    (r"family member", "referral detail"),
    (r"check-in desk", "referral detail"),
    (r"7 to 10 locations|(5|five) times a week, (6|six)", "route size"),
    (r"purple elephant|yellow octopus|mike smith vending|blue sky vending", "only one joke company name allowed"),
    (r"\bthirty stairs|\b30 stairs|\b20 stairs|twenty stairs", "stairway count detail"),
    (r"no course(s)? and no (sponsor|product)|never (have|take|do) (sponsors|sponsorships|ads)|no sponsors", "must not promise no sponsors/products"),
    (r"\bterminal\b(?! reader)", "airport terminal account (check context)"),
]

REVIEW = [
    (r"new york|\bnyc\b|new jersey|connecticut|long island|brooklyn|queens|bronx|staten island|manhattan|westchester|\bnj\b|\bct\b", "place name (broad NYC-area hint only)"),
    (r"\bairports?\b", "airport (generic venue type only)"),
    (r"\bchase\b|wells fargo", "bank name (generic example only, never his mall)"),
    (r"\b(\d+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|dozens? of|hundreds of)\s+(?:[a-z-]+\s+){0,2}(machines|atms)\b", "number + machines (must not be Ryan's count)"),
    (r"\b(i|we) (have|own|run|operate)\b[^.]{0,40}\b(machines|atms|locations|accounts)\b", "possible route-size statement"),
    (r"nordstrom|kate spade|lucky strike", "national example of a place type (fine if not his customer)"),
]


def strip_tags(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text)


def scan():
    hits_b, hits_r = [], []
    black_orchid = 0
    files = []
    for base in SCAN:
        if base.exists():
            files += [p for p in base.rglob("*") if p.is_file() and p.suffix in EXT]
    for p in files:
        raw = p.read_text(encoding="utf-8", errors="ignore")
        text = strip_tags(raw) if p.suffix in (".html", ".xml") else raw
        rel = p.relative_to(ROOT)
        if "content" in rel.parts:
            black_orchid += len(re.findall(r"black orchid", text, re.I))
        for ln, line in enumerate(text.splitlines(), 1):
            for pat, why in BLOCK:
                if "sponsor" in pat and re.search(r"(does not|doesn't|never) promise", line, re.I):
                    continue
                for m in re.finditer(pat, line, re.I):
                    hits_b.append((rel, ln, m.group(0), why, line.strip()[:140]))
            for pat, why in REVIEW:
                for m in re.finditer(pat, line, re.I):
                    hits_r.append((rel, ln, m.group(0), why, line.strip()[:140]))
    return files, hits_b, hits_r, black_orchid


def main():
    files, hb, hr, bo = scan()
    print(f"Scanned {len(files)} files.")
    if bo > 1:
        hb.append(("content/", 0, "Black Orchid", f"joke company name used {bo} times (max 1)", ""))
    src_r = [h for h in hr if h[0].parts[0] != "public"]
    print(f"\nBLOCK hits: {len(hb)}")
    for h in hb:
        print(f"  {h[0]}:{h[1]}  [{h[2]}]  {h[3]}\n      {h[4]}")
    print(f"\nREVIEW hits in source files: {len(src_r)} (built HTML repeats these; not listed)")
    for h in src_r:
        print(f"  {h[0]}:{h[1]}  [{h[2]}]  {h[3]}\n      {h[4]}")
    sys.exit(1 if hb else 0)


if __name__ == "__main__":
    main()
