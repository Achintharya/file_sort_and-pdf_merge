"""
heat_report_merger.py
=====================
Merges heat number report files (PDF/JPG/PNG) from the Bradken scan data directory.

HOW TO USE:
-----------
Run:  python heat_report_merger.py
A simple GUI will open. Fill in Year, paths, and heat numbers, then click Merge.

OUTPUT:
-------
Three merged PDFs saved to the selected Output Path:
    CHEMISTRY_HYDROGEN_merged.pdf
    IMPACT_merged.pdf
    TENSILE_merged.pdf

NOTES:
------
- Supports two prefix series:
    CA-CL → JAN-DEC  (first series)
    CN-CY → JAN-DEC  (second series, CM is not used)
- Month folders are matched flexibly (e.g. JAN-25, JAN 25, JAN-2025, jan-2026, etc.)
- Files are matched by heat number using both "CA 59" and "CA59" style patterns.
- Supports .pdf, .jpg, .jpeg, .png files.
- Requires:  pip install pypdf pillow
"""

import os
import re
import sys
from pathlib import Path

# ─────────────────────────────────────────────────────────────────────────────
# DEFAULTS
# ─────────────────────────────────────────────────────────────────────────────

DEFAULT_YEAR       = "25"
DEFAULT_BASE_PATH  = r"Z:\Quality\VBM\VBM\Bradken\SCAN DATA\Heat wise Scan Data"
DEFAULT_OUTPUT_PATH = r"Z:\Quality\VBM\VBM\Bradken"

DEFAULT_HEAT_NUMBERS = """CA 59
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
CY 91"""

# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────────────────────

PREFIX_TO_MONTH = {
    "CA": ("JAN", 1),  "CB": ("FEB", 2),  "CC": ("MAR", 3),
    "CD": ("APR", 4),  "CE": ("MAY", 5),  "CF": ("JUN", 6),
    "CG": ("JUL", 7),  "CH": ("AUG", 8),  "CI": ("SEP", 9),
    "CJ": ("OCT", 10), "CK": ("NOV", 11), "CL": ("DEC", 12),
    "CN": ("JAN", 1),  "CO": ("FEB", 2),  "CP": ("MAR", 3),
    "CQ": ("APR", 4),  "CR": ("MAY", 5),  "CS": ("JUN", 6),
    "CT": ("JUL", 7),  "CU": ("AUG", 8),  "CV": ("SEP", 9),
    "CW": ("OCT", 10), "CX": ("NOV", 11), "CY": ("DEC", 12),
}

SUBFOLDERS = {
    "CHEMISTRY_HYDROGEN": "CHEMISTRY & HYDROGEN",
    "IMPACT": "IMPACT",
    "TENSILE": "TENSILE",
}

SUPPORTED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}

MONTH_NAMES = {
    "JAN": ["jan", "january"],   "FEB": ["feb", "february"],
    "MAR": ["mar", "march"],     "APR": ["apr", "april"],
    "MAY": ["may"],              "JUN": ["jun", "june"],
    "JUL": ["jul", "july"],      "AUG": ["aug", "august"],
    "SEP": ["sep", "sept", "september"],
    "OCT": ["oct", "october"],   "NOV": ["nov", "november"],
    "DEC": ["dec", "december"],
}

# ─────────────────────────────────────────────────────────────────────────────
# CORE LOGIC
# ─────────────────────────────────────────────────────────────────────────────

def parse_heat_number(raw: str):
    raw = raw.strip().upper()
    m = re.match(r'^([A-Z]{2})\s*(\d+)$', raw)
    if not m:
        return None
    prefix, number = m.group(1), m.group(2)
    if prefix not in PREFIX_TO_MONTH:
        return None
    return prefix, number


def build_month_folder_map(base_path: Path, year: str) -> dict:
    folder_map = {}
    if not base_path.exists():
        return folder_map

    year_2d = year.zfill(2)
    year_4d = "20" + year_2d

    name_to_abbr = {}
    for abbr, variants in MONTH_NAMES.items():
        for v in variants:
            name_to_abbr[v] = abbr
        name_to_abbr[abbr.lower()] = abbr

    for entry in base_path.iterdir():
        if not entry.is_dir():
            continue
        tokens = re.split(r'[\s\-_]+', entry.name.strip().lower())
        if len(tokens) < 2:
            continue
        month_token, year_token = tokens[0], tokens[1]
        if month_token not in name_to_abbr:
            continue
        if year_token not in (year_2d, year_4d):
            continue
        month_abbr = name_to_abbr[month_token]
        key = (month_abbr, year)
        if key not in folder_map:
            folder_map[key] = entry

    return folder_map


def find_file_for_heat(folder: Path, prefix: str, number: str):
    if not folder.exists():
        return None

    cand_space    = f"{prefix} {number}".lower()
    cand_nospace  = f"{prefix}{number}".lower()

    for f in folder.iterdir():
        if not f.is_file():
            continue
        if f.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        stem = f.stem.lower().strip()
        if stem == cand_space or stem == cand_nospace:
            return f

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
    from PIL import Image
    import io
    img = Image.open(image_path)
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PDF")
    return buf.getvalue()


def merge_files_to_pdf(file_paths: list, output_file: Path):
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


def run_merge(year: str, base_path: Path, output_path: Path,
              heat_numbers_text: str) -> str:
    """
    Core merge logic. Returns a summary string.
    """
    from collections import defaultdict

    heat_numbers = [line.strip() for line in heat_numbers_text.splitlines() if line.strip()]

    groups = defaultdict(lambda: defaultdict(list))
    skipped_unknown = []

    for raw in heat_numbers:
        parsed = parse_heat_number(raw)
        if parsed is None:
            skipped_unknown.append(raw)
            continue
        prefix, number = parsed
        month_abbr, _ = PREFIX_TO_MONTH[prefix]
        month_key = (month_abbr, year)
        for cat_key in SUBFOLDERS:
            groups[month_key][cat_key].append((prefix, number, raw))

    # Deduplicate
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

    folder_map = build_month_folder_map(base_path, year)

    category_files   = defaultdict(list)
    category_seen    = defaultdict(set)
    category_missing = defaultdict(set)
    months_not_found = set()

    for month_key in sorted(groups.keys()):
        month_abbr, yr = month_key
        cat_dict = groups[month_key]
        month_folder = folder_map.get(month_key)

        if month_folder is None:
            months_not_found.add(f"{month_abbr} {yr}")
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

    total_merged = 0
    for cat_key in SUBFOLDERS:
        files = category_files.get(cat_key, [])
        if not files:
            continue
        out_path = output_path / f"{cat_key}_merged.pdf"
        merge_files_to_pdf(files, out_path)
        total_merged += 1

    total_missing = sum(len(v) for v in category_missing.values())

    lines = []
    lines.append(f"Done.")
    lines.append(f"  Merged PDFs created : {total_merged}")
    if months_not_found:
        lines.append(f"  Month folders not found : {', '.join(sorted(months_not_found))}")
    if skipped_unknown:
        lines.append(f"  Unrecognised heat numbers skipped : {len(skipped_unknown)}")
        lines.append(f"    → {', '.join(skipped_unknown)}")
    lines.append(f"  Missing heat files  : {total_missing}")
    for cat_key, missing_set in category_missing.items():
        if missing_set:
            lines.append(f"    [{SUBFOLDERS[cat_key]}] → {', '.join(sorted(missing_set))}")
    lines.append(f"  Output folder       : {output_path}")
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
# GUI
# ─────────────────────────────────────────────────────────────────────────────

def launch_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext

    root = tk.Tk()
    root.title("Heat Report Merger")
    root.resizable(True, True)

    PAD = 8
    ENTRY_W = 55

    # ── Helper: labeled row ──────────────────────────────────────────────────
    def labeled_entry(parent, label_text, default_val, row):
        tk.Label(parent, text=label_text, anchor="w").grid(
            row=row, column=0, sticky="w", padx=PAD, pady=(PAD, 2))
        var = tk.StringVar(value=default_val)
        entry = tk.Entry(parent, textvariable=var, width=ENTRY_W)
        entry.grid(row=row, column=1, sticky="ew", padx=(0, 4), pady=(PAD, 2))
        return var, entry

    def browse_folder(var):
        path = filedialog.askdirectory(initialdir=var.get() or "/")
        if path:
            var.set(path)

    # ── Layout ───────────────────────────────────────────────────────────────
    root.columnconfigure(0, weight=0)
    root.columnconfigure(1, weight=1)
    root.columnconfigure(2, weight=0)

    # Year
    year_var, _ = labeled_entry(root, "Year (2-digit):", DEFAULT_YEAR, row=0)

    # Base path
    base_var, _ = labeled_entry(root, "Scan Data Path:", DEFAULT_BASE_PATH, row=1)
    tk.Button(root, text="Browse…", command=lambda: browse_folder(base_var)).grid(
        row=1, column=2, padx=(0, PAD), pady=(PAD, 2))

    # Output path
    out_var, _ = labeled_entry(root, "Output Path:", DEFAULT_OUTPUT_PATH, row=2)
    tk.Button(root, text="Browse…", command=lambda: browse_folder(out_var)).grid(
        row=2, column=2, padx=(0, PAD), pady=(PAD, 2))

    # Heat numbers label
    tk.Label(root, text="Heat Numbers (one per line):", anchor="w").grid(
        row=3, column=0, columnspan=3, sticky="w", padx=PAD, pady=(PAD, 0))

    # Heat numbers text area
    heat_text = scrolledtext.ScrolledText(root, width=70, height=18, font=("Courier", 10))
    heat_text.grid(row=4, column=0, columnspan=3, sticky="nsew", padx=PAD, pady=(2, PAD))
    heat_text.insert("1.0", DEFAULT_HEAT_NUMBERS.strip())
    root.rowconfigure(4, weight=1)

    # Merge button
    def on_merge():
        year       = year_var.get().strip()
        base_path  = Path(base_var.get().strip())
        output_path = Path(out_var.get().strip())
        heat_text_val = heat_text.get("1.0", "end")

        if not year:
            messagebox.showerror("Error", "Year cannot be empty.")
            return

        merge_btn.config(state="disabled", text="Merging…")
        root.update_idletasks()

        try:
            summary = run_merge(year, base_path, output_path, heat_text_val)
        except Exception as exc:
            summary = f"ERROR: {exc}"

        status_text.config(state="normal")
        status_text.delete("1.0", "end")
        status_text.insert("1.0", summary)
        status_text.config(state="disabled")
        merge_btn.config(state="normal", text="Merge Reports")

    merge_btn = tk.Button(
        root, text="Merge Reports", command=on_merge,
        bg="#2563eb", fg="white", font=("Segoe UI", 11, "bold"),
        relief="flat", padx=16, pady=6, cursor="hand2"
    )
    merge_btn.grid(row=5, column=0, columnspan=3, pady=(0, PAD))

    # Status area
    tk.Label(root, text="Status:", anchor="w").grid(
        row=6, column=0, columnspan=3, sticky="w", padx=PAD)
    status_text = scrolledtext.ScrolledText(
        root, width=70, height=8, font=("Courier", 9), state="disabled",
        bg="#f0f0f0"
    )
    status_text.grid(row=7, column=0, columnspan=3, sticky="nsew",
                     padx=PAD, pady=(2, PAD))
    root.rowconfigure(7, weight=0)

    root.mainloop()


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def ensure_deps():
    try:
        import pypdf
    except ImportError:
        os.system(f"{sys.executable} -m pip install pypdf")
    try:
        from PIL import Image
    except ImportError:
        os.system(f"{sys.executable} -m pip install Pillow")


if __name__ == "__main__":
    ensure_deps()
    launch_gui()
