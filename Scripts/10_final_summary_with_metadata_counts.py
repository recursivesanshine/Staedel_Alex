#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import re
import csv
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

# Map accented and umlauted category names to a single canonical key
CAT_NORMALIZATION = {
    "atmosphäre": "atmosphäre",
    "atmosphère": "atmosphäre",
    # add more mappings if needed
}

def normalize_cat(cat: str) -> str:
    """
    Normalize category name to canonical key.
    """
    return CAT_NORMALIZATION.get(cat, cat)

# Order and display names for final breakdown
SUMMARY_ORDER = ["motiv", "bildelement", "assoziation", "atmosphäre", "emotion"]
FRIENDLY_NAMES = {
    "motiv": "Motiv",
    "bildelement": "Bildelemente",
    "assoziation": "Assoziation",
    "atmosphäre": "Atmosphäre",
    "emotion": "Emotion",
}

def load_metadata_counts(metadata_folder: str) -> Dict[str, Dict[str, int]]:
    """
    Load counts per category from all CSV files in metadata_folder.
    """
    metadata_counts: Dict[str, Dict[str, int]] = {}
    for fn in os.listdir(metadata_folder):
        if not fn.lower().endswith('.csv'):
            continue
        path = os.path.join(metadata_folder, fn)
        counts: Dict[str, int] = {}
        try:
            with open(path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
        except Exception as e:
            print(f"❌ Error reading '{path}': {e}")
            continue

        # look for summary block
        summary_found = False
        for i, line in enumerate(lines):
            if line.strip().startswith("Kategorie,Anzahl der Ergebnisse"):
                summary_found = True
                for l in lines[i+1:]:
                    l = l.strip()
                    if not l:
                        break
                    parts = l.split(',')
                    if len(parts) >= 2:
                        key = normalize_cat(parts[0].strip().lower())
                        try:
                            cnt = int(parts[1].strip())
                        except ValueError:
                            cnt = 0
                        counts[key] = cnt
                break

        # if no summary block, count Keyword rows
        if not summary_found:
            data_lines = []
            for line in lines:
                if not line.strip() or line.strip().startswith("Kategorie,Anzahl der Ergebnisse"):
                    break
                data_lines.append(line)
            reader = csv.DictReader(data_lines)
            for row in reader:
                key = normalize_cat(row.get("Keyword", "").strip().lower())
                if key:
                    counts[key] = counts.get(key, 0) + 1

        metadata_counts[fn] = counts

    return metadata_counts

def extract_current_csv(line: str) -> Optional[str]:
    """
    Extract the base CSV filename from a line like 'Processing file: ...'.
    """
    if not line.startswith("Processing file:"):
        return None
    raw = line.split("Processing file:", 1)[1].strip()
    base = os.path.basename(raw)
    if base.endswith("_output_analysis.txt"):
        base = base.replace("_output_analysis.txt", ".csv")
    elif base.endswith("_thumb-xl_analysis.txt"):
        base = base.replace("_thumb-xl_analysis.txt", ".csv")
    elif base.lower().endswith(".txt"):
        base = os.path.splitext(base)[0] + ".csv"
    return base

def loose_csv_match(cur: str, cand: str) -> bool:
    """
    Loose match two csv names by comparing the first two underscore parts
    and the numeric identifier.
    """
    p1 = cur.split('_')
    p2 = cand.split('_')
    if len(p1) < 3 or len(p2) < 3:
        return False
    if p1[0].lower() != p2[0].lower() or p1[1].lower() != p2[1].lower():
        return False
    n1 = p1[2].split('.')[0]
    n2 = p2[2].split('.')[0]
    return n1 == n2

def get_metadata_for_csv(name: str,
                         metadata: Dict[str, Dict[str, int]]
                        ) -> Dict[str, int]:
    """
    Return the metadata counts dict for a given csv name.
    """
    if name in metadata:
        return metadata[name]
    candidates = [fn for fn in metadata if loose_csv_match(name, fn)]
    if candidates:
        best = max(candidates, key=len)
        return metadata[best]
    return {}

def process_block(block: List[str],
                  metadata: Dict[str, Dict[str, int]]
                 ) -> Tuple[List[str], int, int]:
    """
    Process one block of lines:
    - Count per-category matches
    - Append recall lines and breakdown
    Returns:
    - processed lines
    - total matched
    - total possible
    """
    out: List[str] = []
    cat_counts: Dict[str, int] = defaultdict(int)
    current_cat: Optional[str] = None

    for line in block:
        # skip old match-rate lines
        if line.strip().startswith("Total unique matches:") or re.match(r'^\d+/\d+ matches in', line):
            continue

        m = re.match(r'^==\s*(.+?)\s*==$', line)
        if m:
            raw = m.group(1).strip().lower()
            current_cat = normalize_cat(raw)
            out.append(line)
            continue

        if current_cat and re.match(r'^\d+\.\d+\s+', line):
            cat_counts[current_cat] += 1
            out.append(line)
        else:
            out.append(line)

    total_matched = sum(cat_counts.values())

    # retrieve metadata counts for this file
    fname = extract_current_csv(block[0])
    meta_counts = get_metadata_for_csv(fname, metadata) if fname else {}
    total_possible = sum(meta_counts.get(c, 0) for c in SUMMARY_ORDER)

    # append recall lines
    out.append("")
    out.append(f"Recall Matching rate of the file: {total_matched} out of {total_possible} from all categories")
    pct = (total_matched / total_possible * 100) if total_possible else 0.0
    out.append(f"Recall Matching percentage of the file: {pct:.2f}%")
    out.append("")

    # per-category breakdown
    for cat in SUMMARY_ORDER:
        u = cat_counts.get(cat, 0)
        t = meta_counts.get(cat, 0)
        out.append(f"{u}/{t} matches in {FRIENDLY_NAMES[cat]} from total")

    return out, total_matched, total_possible

def add_metadata_counts_and_rates(input_file: str,
                                  metadata_folder: str,
                                  output_file: str) -> None:
    """
    Read the input, process each block, and write the corrected output,
    plus the overall average recall matching rate at the end with a barrier.
    """
    metadata = load_metadata_counts(metadata_folder)
    with open(input_file, 'r', encoding='utf-8') as f:
        text = f.read()

    blocks = re.findall(r'(Processing file:.*?)(?=\nProcessing file:|\Z)', text, flags=re.DOTALL)
    processed_blocks: List[str] = []

    total_rate_sum = 0.0
    file_count = 0

    for blk in blocks:
        lines = [ln.rstrip('\n') for ln in blk.split('\n') if ln.strip()]
        out_lines, matched, possible = process_block(lines, metadata)
        processed_blocks.append('\n'.join(out_lines))

        # accumulate per-file rate
        if possible > 0:
            total_rate_sum += (matched / possible)
            file_count += 1

    # combine all blocks
    final_text = '\n\n'.join(processed_blocks)

    # compute overall average recall rate
    overall_avg = (total_rate_sum / file_count * 100) if file_count else 0.0
    final_text += (
        "\n\n"
        "===============\n"
        f"Overall average recall matching rate across all {file_count} files: {overall_avg:.2f}%\n"
    )

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(final_text)

    print(f"✅ Corrected result file saved to: {output_file}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python 10_final_summary_with_metadata_counts.py "
              "<final_grouped_results.txt> <metadata_folder> [<output_file>]")
        sys.exit(1)

    input_path = sys.argv[1]
    metadata_folder = sys.argv[2]
    output_path = sys.argv[3] if len(sys.argv) > 3 else "final_results_corrected.txt"
    add_metadata_counts_and_rates(input_path, metadata_folder, output_path)
