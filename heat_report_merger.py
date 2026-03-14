"""
heat_report_merger.py
=====================
Merges heat number report files (PDF/JPG/PNG) from the Bradken scan data directory.

HOW TO USE:
-----------
1. Edit the HEAT_NUMBERS list below with your heat numbers (one per line as strings).
2. Adjust BASE_PATH and YEAR if needed.
3. Run:  python heat_report_merger.py

OUTPUT:
-------
Three merged PDFs saved to Z:\Quality\VBM\VBM\Bradken\
Named like:  CHEMISTRY_HYDROGEN_merged.pdf
             IMPACT_merged.pdf
             TENSILE_merged.pdf

Each PDF contains all heat number reports across all months for that category.

NOTES:
------
- Supports two prefix series:
    CA-CL → JAN-DEC  (first series)
    CN-CY → JAN-DEC  (second series, CM is not used)
- Month folders are matched flexibly (e.g. JAN-25, JAN 25, JAN-2025, jan-2026, etc.)
- Files are matched by heat number using both "CA 59" and "CA59" style patterns.
- Supports .pdf, .jpg, .jpeg, .png files.
- Pages within each merged PDF follow the order of heat numbers as listed.
- Requires:  pip install pypdf pillow
"""

import os
import re
import sys
from pathlib import Path

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION — Edit these as needed
# ─────────────────────────────────────────────────────────────────────────────

YEAR = "25"  # Two-digit year, e.g. "25" for 2025

BASE_PATH = Path(r"Z:\Quality\VBM\VBM\Bradken\SCAN DATA\Heat wise Scan Data")
OUTPUT_PATH = Path(r"Z:\Quality\VBM\VBM\Bradken")

# Paste your heat numbers here, one per line (as strings):
HEAT_NUMBERS = """CA 59
CA 64
CA 66
CA 90
CA 91
CA 94
CB 164
CB 165
CB 166
CB 168
CB 169
CB 170
CB 192
CB 193
CB 194
CB 195
CB 196
CB 197
CB 198
CB 226
CB 227
CB 230
CB 232
CB 233
CB 234
CB 255
CB 257
CB 258
CB 259
CB 260
CB 262
CB 286
CB 287
CB 288
CB 289
CB 291
CB 293
CB 294
CB 319
CB 320
CB 321
CB 322
CB 323
CB 324
CB 325
CB 352
CB 354
CB 355
CB 356
CB 357
CB 388
CB 389
CB 390
CB 391
CB 392
CB 393
CB 394
CB 418
CB 419
CB 420
CB 421
CB 560
CB 561
CB 562
CB 584
CB 585
CB 586
CB 587
CB 588
CB 589
CB 590
CB 612
CB 613
CB 614
CB 615
CB 616
CB 617
CB 622
CB 639
CB 641
CB 642
CB 643
CB 665
CB 666
CB 668
CB 67
CC 29
CC 01
CC 02
CC 03
CC 04
CC 05
CC 06
CC 07
CC 31
CC 32
CC 34
CC 57
CC 59
CC 60
CC 79
CC 80
CC 81
CY 32
CY 535
CY 563
CY 568
CY 572
CY 592
CY 91""".strip().splitlines()

# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────────────────────

# Two series of prefixes both mapping JAN–DEC (CM is not used)
PREFIX_TO_MONTH = {
    # First series: CA–CL
    "CA": ("JAN", 1),
    "CB": ("FEB", 2),
    "CC": ("MAR", 3),
    "CD": ("APR", 4),
    "CE": ("MAY", 5),
    "CF": ("JUN", 6),
    "CG": ("JUL", 7),
    "CH": ("AUG", 8),
    "CI": ("SEP", 9),
    "CJ": ("OCT", 10),
    "CK": ("NOV", 11),
    "CL": ("DEC", 12),
    # Second series: CN–CY (CM not used)
    "CN": ("JAN", 1),
    "CO": ("FEB", 2),
    "CP": ("MAR", 3),
    "CQ": ("APR", 4),
    "CR": ("MAY", 5),
    "CS": ("JUN", 6),
    "CT": ("JUL", 7),
    "CU": ("AUG", 8),
    "CV": ("SEP", 9),
    "CW": ("OCT", 10),
    "CX": ("NOV", 11),
    "CY": ("DEC", 12),
}

SUBFOLDERS = {
    "CHEMISTRY_HYDROGEN": "CHEMISTRY & HYDROGEN",
    "IMPACT": "IMPACT",
    "TENSILE": "TENSILE",
}

SUPPORTED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}

# Month abbreviation → full names (for flexible folder matching)
MONTH_NAMES = {
    "JAN": ["jan", "january"],
    "FEB": ["feb", "february"],
    "MAR": ["mar", "march"],
    "APR": ["apr", "april"],
    "MAY": ["may"],
    "JUN": ["jun", "june"],
    "JUL": ["jul", "july"],
    "AUG": ["aug", "august"],
    "SEP": ["sep", "sept", "september"],
    "OCT": ["oct", "october"],
    "NOV": ["nov", "november"],
    "DEC": ["dec", "december"],
}

# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def parse_heat_number(raw: str):
    """
    Parse a heat number string like 'CA 59' or 'CA59'.
    Returns (prefix, number_str) or None if invalid.
    Both CA-CL and CN-CY series are supported.
    """
    raw = raw.strip().upper()
    m = re.match(r'^([A-Z]{2})\s*(\d+)$', raw)
    if not m:
        return None
    prefix, number = m.group(1), m.group(2)
    if prefix not in PREFIX_TO_MONTH:
        return None
    return prefix, number


def build_month_folder_map(base_path: Path, year: str) -> dict:
    """
    Scan base_path and build a mapping:
        (month_abbr, year) -> actual folder Path

    Handles folder name variations like:
        JAN 25, JAN-25, JAN_25, jan-25
        JAN 2025, JAN-2025, JAN_2025
        JAN-2026, JAN-26, january-25, etc.
    """
    folder_map = {}

    if not base_path.exists():
        return folder_map

    # Build a regex that matches any month variant + separator + 2 or 4 digit year
    # We'll parse each directory name and try to identify month + year
    year_2d = year.zfill(2)          # e.g. "25"
    year_4d = "20" + year_2d         # e.g. "2025"

    # Build reverse lookup: all lowercase variants → canonical month abbr
    name_to_abbr = {}
    for abbr, variants in MONTH_NAMES.items():
        for v in variants:
            name_to_abbr[v] = abbr
        # Also map the abbr itself
        name_to_abbr[abbr.lower()] = abbr

    for entry in base_path.iterdir():
        if not entry.is_dir():
            continue

        name = entry.name.strip()
        name_lower = name.lower()

        # Tokenize: split on spaces, dashes, underscores
        tokens = re.split(r'[\s\-_]+', name_lower)

        if len(tokens) < 2:
            continue

        # Try token[0] as month, token[1] as year
        month_token = tokens[0]
        year_token  = tokens[1]

        if month_token not in name_to_abbr:
            continue

        # Accept 2-digit or 4-digit year that matches
        if year_token not in (year_2d, year_4d):
            continue

        month_abbr = name_to_abbr[month_token]
        key = (month_abbr, year)
        # First match wins; don't overwrite
        if key not in folder_map:
            folder_map[key] = entry

    return folder_map


def find_file_for_heat(folder: Path, prefix: str, number: str) -> Path | None:
    """
    Search `folder` for a file matching the heat number.
    Tries both 'CA 59' and 'CA59' style names, case-insensitive.
    Supports .pdf, .jpg, .jpeg, .png
    """
    if not folder.exists():
        return None

    # Build candidate patterns (with and without space)
    candidates_with_space = f"{prefix} {number}".lower()
    candidates_no_space   = f"{prefix}{number}".lower()

    for f in folder.iterdir():
        if not f.is_file():
            continue
        if f.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        stem = f.stem.lower().strip()
        if stem == candidates_with_space or stem == candidates_no_space:
            return f

    # Fallback: regex match (e.g. file might have extra chars)
    pattern = re.compile(
        rf'^{re.escape(prefix)}\s*{re.escape(number)}(\s|_|-|\.)*$',
        re.IGNORECASE
    )
    for f in folder.iterdir():
        if not f.is_file():
            continue
        if f.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        if pattern.match(f.stem.strip()):
            return f

    return None


def image_to_pdf_bytes(image_path: Path) -> bytes:
    """Convert a JPG/PNG image to PDF bytes using Pillow."""
    from PIL import Image
    import io
    img = Image.open(image_path)
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PDF")
    return buf.getvalue()


def merge_files_to_pdf(file_paths: list, output_file: Path):
    """
    Merge a list of PDF/image files into a single PDF at output_file.
    """
    from pypdf import PdfWriter
    import io

    writer = PdfWriter()

    for fp in file_paths:
        ext = fp.suffix.lower()
        if ext == ".pdf":
            from pypdf import PdfReader
            try:
                reader = PdfReader(str(fp))
                for page in reader.pages:
                    writer.add_page(page)
            except Exception:
                pass
        elif ext in {".jpg", ".jpeg", ".png"}:
            try:
                pdf_bytes = image_to_pdf_bytes(fp)
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(pdf_bytes))
                for page in reader.pages:
                    writer.add_page(page)
            except Exception:
                pass

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "wb") as f:
        writer.write(f)


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main():
    # Check dependencies
    try:
        import pypdf
    except ImportError:
        os.system(f"{sys.executable} -m pip install pypdf")
        import pypdf

    try:
        from PIL import Image
    except ImportError:
        os.system(f"{sys.executable} -m pip install Pillow")
        from PIL import Image

    # ── Step 1: Parse heat numbers and group by (month_key, category) ────────
    from collections import defaultdict

    # Structure: { (month_abbr, year): { cat_key: [ (prefix, number, raw) ] } }
    groups = defaultdict(lambda: defaultdict(list))

    skipped_unknown = []

    for raw in HEAT_NUMBERS:
        raw = raw.strip()
        if not raw:
            continue

        parsed = parse_heat_number(raw)
        if parsed is None:
            skipped_unknown.append(raw)
            continue

        prefix, number = parsed
        month_abbr, _ = PREFIX_TO_MONTH[prefix]
        month_key = (month_abbr, YEAR)

        for cat_key in SUBFOLDERS:
            groups[month_key][cat_key].append((prefix, number, raw))

    # Deduplicate (prefix, number) per group while preserving order
    for month_key in groups:
        for cat_key in groups[month_key]:
            seen = set()
            deduped = []
            for item in groups[month_key][cat_key]:
                uid = (item[0], item[1])
                if uid not in seen:
                    seen.add(uid)
                    deduped.append(item)
            groups[month_key][cat_key] = deduped

    # ── Step 2: Build flexible month-folder map ───────────────────────────────
    folder_map = build_month_folder_map(BASE_PATH, YEAR)

    # ── Step 3: Collect files per category across all months ─────────────────
    # Structure: { cat_key: [Path, ...] }  — tracked by resolved path to prevent dups
    category_files    = defaultdict(list)
    category_seen     = defaultdict(set)    # cat_key → set of resolved paths already added
    # Per-category missing: cat_key → set of raw heat strings
    category_missing  = defaultdict(set)
    months_not_found  = set()

    for month_key in sorted(groups.keys()):
        month_abbr, year = month_key
        cat_dict = groups[month_key]

        month_folder = folder_map.get(month_key)

        if month_folder is None:
            months_not_found.add(f"{month_abbr} {year}")
            # Only record unique heat numbers once (use first cat_key as reference)
            # Missing applies per-category
            for cat_key, heat_list in cat_dict.items():
                for _, _, raw in heat_list:
                    category_missing[cat_key].add(raw)
            continue

        for cat_key, heat_list in cat_dict.items():
            subfolder_name = SUBFOLDERS[cat_key]
            report_folder  = month_folder / subfolder_name

            if not report_folder.exists():
                for _, _, raw in heat_list:
                    category_missing[cat_key].add(raw)
                continue

            for prefix, number, raw in heat_list:
                fp = find_file_for_heat(report_folder, prefix, number)
                if fp:
                    resolved = fp.resolve()
                    if resolved not in category_seen[cat_key]:
                        category_seen[cat_key].add(resolved)
                        category_files[cat_key].append(fp)
                else:
                    category_missing[cat_key].add(raw)

    # ── Step 4: Produce 3 final merged PDFs ───────────────────────────────────
    total_merged = 0

    for cat_key, subfolder_name in SUBFOLDERS.items():
        files = category_files.get(cat_key, [])
        if not files:
            continue

        out_filename = f"{cat_key}_merged.pdf"
        out_path = OUTPUT_PATH / out_filename
        merge_files_to_pdf(files, out_path)
        total_merged += 1

    # ── Summary ───────────────────────────────────────────────────────────────
    total_missing = sum(len(v) for v in category_missing.values())

    print(f"\n{'='*60}")
    print(f"Done.")
    print(f"  Merged PDFs created : {total_merged}")
    if months_not_found:
        print(f"  Month folders not found : {', '.join(sorted(months_not_found))}")
    if skipped_unknown:
        print(f"  Unrecognised heat numbers skipped : {len(skipped_unknown)}")
        print(f"    → {', '.join(skipped_unknown)}")
    print(f"  Missing heat files  : {total_missing}")
    for cat_key, missing_set in category_missing.items():
        if missing_set:
            print(f"    [{SUBFOLDERS[cat_key]}] → {', '.join(sorted(missing_set))}")
    print(f"  Output folder       : {OUTPUT_PATH}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
