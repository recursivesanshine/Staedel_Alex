#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This script reads a report of matched keywords per file, enriches each block
with precision and F1‐score, then appends exactly one overall average recall,
precision and F1 matching rate across all files. Alte Summaries am Ende werden
zuverlässig entfernt.
"""

import os
import re
import argparse
from collections import defaultdict

ANALYSIS_HEADER_MAPPING = {
    "motive":                   "motiv",
    "elements of the picture":  "bildelement",
    "association":              "assoziation",
    "atmosphere":               "atmosphäre",
    "emotion":                  "emotion",
}

def extract_csv_filename(line: str) -> str:
    if not line.startswith("Processing file:"):
        return ""
    path = line.split("Processing file:", 1)[1].strip()
    base = os.path.basename(path)
    if base.lower().endswith(".csv"):
        return base
    if base.endswith("_analysis.txt"):
        return base.replace("_analysis.txt", ".csv")
    if base.lower().endswith(".txt"):
        return os.path.splitext(base)[0] + ".csv"
    return base

def find_analysis_file(csv_filename: str, folder: str) -> str:
    base  = os.path.splitext(csv_filename)[0]
    cand1 = os.path.join(folder, f"{base}_analysis.txt")
    cand2 = os.path.join(folder, f"{base}_output_analysis.txt")
    if os.path.exists(cand1):
        return cand1
    if os.path.exists(cand2):
        return cand2
    return cand1

def count_llm_keywords(path: str) -> dict:
    counts = defaultdict(int)
    if not os.path.exists(path):
        return counts
    text = open(path, encoding="utf-8").read()
    if "Output:" not in text:
        return counts

    lines = text.split("Output:", 1)[1].splitlines()
    pattern = re.compile(
        r'^\s*\*\*\s*(?:Keywords\s+for\s+)?'
        r'(?P<header>[^:]+?)\s*:\s*\*\*\s*(?P<list>.*)$',
        re.IGNORECASE
    )

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        m = pattern.match(line)
        if m:
            header = m.group("header").strip().lower()
            kws    = m.group("list").strip()
            # Wenn Liste in der nächsten Zeile steht
            if not kws and i+1 < len(lines):
                nxt = lines[i+1].strip()
                if nxt and not nxt.startswith("**"):
                    kws = nxt
                    i += 1
            if kws and kws.lower() != "none":
                items = [w.strip() for w in kws.split(",") if w.strip()]
                cat = ANALYSIS_HEADER_MAPPING.get(header)
                if cat:
                    counts[cat] += len(items)
        i += 1

    return counts

def update_breakdown_line(line: str, llm_counts: dict) -> str:
    pat = re.compile(r"^\s*(\d+)/(\d+) matches in (.+?) from total")
    m   = pat.match(line)
    if not m:
        return line

    tp, total, catname = m.group(1), m.group(2), m.group(3).strip()
    key = catname.lower()
    if key == "bildelemente":
        key = "bildelement"
    generated = llm_counts.get(key, 0)

    return (
        f"{tp}/{total} matches in {catname} from total. "
        f"{tp}/{generated} vom LLM generierte Schlüsselwörter in Kategorie {catname}."
    )

def process_block(block: str, analysis_folder: str) -> tuple[str, float, float]:
    lines      = block.splitlines()
    csv_fn     = extract_csv_filename(lines[0]) if lines else ""
    ana_path   = find_analysis_file(csv_fn, analysis_folder)
    llm_counts = count_llm_keywords(ana_path)
    total_pred = sum(llm_counts.values())

    # TP und Gold-Total aus Recall-Zeile extrahieren
    rec = re.search(
        r"Recall Matching rate of the file:\s*(\d+)\s*out of\s*(\d+)",
        block
    )
    tp         = int(rec.group(1)) if rec else 0
    gold_total = int(rec.group(2)) if rec else 0

    enriched_lines = []
    for ln in lines:
        if "matches in" in ln and "LLM generierte" not in ln:
            enriched_lines.append(update_breakdown_line(ln, llm_counts))
        else:
            enriched_lines.append(ln)

        if ln.startswith("Recall Matching percentage"):
            enriched_lines.append("")  # Leerzeile vor Precision
            enriched_lines.append(
                f"Precision Matching rate of the file: {tp} out of {total_pred} from all categories"
            )
            prec_pct = (tp / total_pred * 100) if total_pred else 0.0
            enriched_lines.append(
                f"Precision Matching percentage of the file: {prec_pct:.2f}%"
            )
            enriched_lines.append("")  # Leerzeile vor F1
            precision = tp / total_pred if total_pred else 0.0
            recall    = tp / gold_total  if gold_total else 0.0
            f1        = (2 * precision * recall / (precision + recall)
                         if (precision + recall) else 0.0)
            enriched_lines.append(f"F1-Score of the file: {f1:.2f}")
            enriched_lines.append("")  # Leerzeile nach F1

    return "\n".join(enriched_lines), \
           (tp / gold_total * 100 if gold_total else 0.0), \
           (tp / total_pred * 100 if total_pred else 0.0)

def main():
    parser = argparse.ArgumentParser(
        description="Enhance keyword matching report with precision/F1 and overall averages."
    )
    parser.add_argument("report_file",   help="Text report with 'Processing file:' blocks")
    parser.add_argument("analysis_folder", help="Folder with *_analysis.txt files")
    args = parser.parse_args()

    raw   = open(args.report_file, encoding="utf-8").read()
    lines = raw.splitlines()

    # 1) Entferne trailing blank lines
    while lines and not lines[-1].strip():
        lines.pop()

    # 2) Entferne alte Summary-Zeilen am Ende
    while lines and (re.match(r"^=+$", lines[-1]) or lines[-1].startswith("Overall average")):
        lines.pop()

    clean = "\n".join(lines) + "\n"

    # 3) Extrahiere alle "Processing file:"-Blöcke
    blocks = re.findall(
        r"(Processing file:.*?)(?=\nProcessing file:|\Z)",
        clean, flags=re.DOTALL
    )

    sum_rec   = 0.0
    sum_prec  = 0.0
    enriched  = []

    for blk in blocks:
        txt, r_pct, p_pct = process_block(blk, args.analysis_folder)
        enriched.append(txt)
        sum_rec  += r_pct
        sum_prec += p_pct

    n_files = len(blocks)
    avg_rec = (sum_rec / n_files) if n_files else 0.0
    avg_prc = (sum_prec / n_files) if n_files else 0.0

    # 4) Berechne overall F1 aus avg_rec & avg_prc
    overall_f1 = (2 * avg_rec * avg_prc / (avg_rec + avg_prc)) \
                 if (avg_rec + avg_prc) else 0.0

    # 5) Baue das finale Ergebnis mit genau einem Summary-Block
    result = "\n\n".join(enriched)
    result += "\n\n===============\n"
    result += f"Overall average recall matching rate across all {n_files} files: {avg_rec:.2f}%\n"
    result += f"Overall average precision matching rate across all {n_files} files: {avg_prc:.2f}%\n"
    result += f"Overall average F1-Score across all {n_files} files: {overall_f1:.2f}%\n"
    result += "===============\n"

    with open("final_statistics_complete.txt", "w", encoding="utf-8") as fout:
        fout.write(result)

    print("Enriched report written to: final_statistics_complete.txt")


if __name__ == "__main__":
    main()
