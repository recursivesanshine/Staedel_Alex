#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import re
import sys
from collections import defaultdict

# Definierte Kategorien und Reihenfolge
SUMMARY_ORDER = ["motiv", "bildelement", "assoziation", "atmosphère", "emotion"]

# Friendly-Names für Ausgabe
FRIENDLY_NAMES = {
    "motiv":       "Motiv",
    "bildelement": "Bildelemente",
    "assoziation": "Assoziation",
    "atmosphère":  "Atmosphäre",
    "emotion":     "Emotion"
}

# Mapping: gekürzter Header (lowercase) → interne Kategorie
ANALYSIS_HEADER_MAPPING = {
    "atmosphere":               "atmosphère",
    "emotion":                  "emotion",
    "elements of the picture":  "bildelement",
    "motive":                   "motiv",
    "association":              "assoziation"
}

def extract_csv_from_processing_line(line: str) -> str:
    """Extrahiert aus 'Processing file:' den CSV-Dateinamen."""
    if not line.startswith("Processing file:"):
        return ""
    fn = line.split("Processing file:")[1].strip()
    base = os.path.basename(fn)
    if base.lower().endswith(".csv"):
        return base
    if base.endswith("_analysis.txt"):
        return base.replace("_analysis.txt", ".csv")
    if base.lower().endswith(".txt"):
        return os.path.splitext(base)[0] + ".csv"
    return base

def get_corresponding_analysis_file(csv_filename: str, analysis_folder: str) -> str:
    """
    Sucht im analysis_folder nach:
      1) <name>_analysis.txt
      2) <name>_output_analysis.txt
    und liefert den existierenden Pfad.
    """
    base = csv_filename.replace(".csv", "")
    cand1 = os.path.join(analysis_folder, f"{base}_analysis.txt")
    cand2 = os.path.join(analysis_folder, f"{base}_output_analysis.txt")
    if os.path.exists(cand1):
        return cand1
    if os.path.exists(cand2):
        return cand2
    return cand1

def count_llm_keywords_in_analysis_file(analysis_file: str) -> dict:
    """
    Liest ab 'Output:' alle **…:**-Abschnitte und zählt
    die Keywords pro interner Kategorie.
    """
    counts = defaultdict(int)
    print(f"[DEBUG] Lade Analysis-Datei: {analysis_file}")
    if not os.path.exists(analysis_file):
        print(f"[WARN] Datei nicht gefunden: {analysis_file}")
        return {}

    text = ""
    try:
        text = open(analysis_file, "r", encoding="utf-8").read()
    except Exception as e:
        print(f"[ERROR] Lesen fehlgeschlagen: {e}")
        return {}

    if "Output:" not in text:
        print(f"[WARN] 'Output:'-Marker fehlt in {analysis_file}")
        return {}

    lines = text.split("Output:", 1)[1].splitlines()
    pattern = re.compile(
        r'^\s*\*\*\s*(?:Keywords\s+for\s+)?'
        r'(?P<header>[^:]+?)\s*:\s*\*\*\s*(?P<list>.*)$',
        re.IGNORECASE
    )

    i = 0
    while i < len(lines):
        raw = lines[i].strip()
        m = pattern.match(raw)
        if m:
            header = m.group("header").strip().lower()
            kws = m.group("list").strip()
            if not kws and i + 1 < len(lines):
                nxt = lines[i + 1].strip()
                if nxt and not nxt.startswith("**"):
                    kws = nxt
                    i += 1

            if kws and kws.lower() != "none":
                items = [kw.strip() for kw in kws.split(",") if kw.strip()]
                cat = ANALYSIS_HEADER_MAPPING.get(header)
                if cat:
                    counts[cat] += len(items)
        i += 1

    print(f"[DEBUG] Gefundene LLM-Counts: {dict(counts)}")
    return counts

def update_breakdown_line(line: str, llm_counts: dict) -> str:
    """
    Ergänzt 'X/Y matches in <Friendly> from total'
    um eine zweite, deutsche Erklärung am Ende.
    """
    pat = re.compile(r"^\s*(\d+)/(\d+) matches in (.+?) from total")
    m = pat.match(line)
    if not m:
        return line

    found, total, friendly = m.group(1), m.group(2), m.group(3).strip()
    key = friendly.lower()
    if key == "atmosphäre":
        key = "atmosphère"
    if key == "bildelemente":
        key = "bildelement"

    llm_num = llm_counts.get(key, 0)
    # Deutsche zweite Satzhälfte
    extra = f"{llm_num} vom LLM generierte Schlüsselwörter in Kategorie {friendly}."
    return f"{found}/{total} matches in {friendly} from total. {extra}"

def process_block(block: str, analysis_folder: str) -> str:
    """Verarbeitet einen Textblock und updated alle Breakdown-Zeilen."""
    lines = block.split("\n")
    if not lines:
        return block

    csv_fn      = extract_csv_from_processing_line(lines[0])
    analysis_fn = get_corresponding_analysis_file(csv_fn, analysis_folder)
    counts      = count_llm_keywords_in_analysis_file(analysis_fn)

    out = []
    for ln in lines:
        if "matches in" in ln:
            out.append(update_breakdown_line(ln, counts))
        else:
            out.append(ln)
    return "\n".join(out)

def process_final_results(final_file: str, analysis_folder: str, output_file: str):
    """Hauptfunktion: Liest die final_results, verarbeitet und schreibt die Ausgabe."""
    if not os.path.exists(final_file):
        print(f"[ERROR] Datei nicht gefunden: {final_file}")
        return

    text   = open(final_file, "r", encoding="utf-8").read()
    blocks = re.findall(r"(Processing file:.*?)(?=\nProcessing file:|\Z)",
                        text, flags=re.DOTALL)

    results = [process_block(b, analysis_folder) for b in blocks]
    out_txt = "\n\n".join(results)

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(out_txt)
    print(f"[INFO] Geschrieben: {output_file}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python script.py final_results_corrected.txt <analysis_folder> [output_file]")
        sys.exit(1)

    final_results = sys.argv[1]
    analysis_dir  = sys.argv[2]
    output_file   = sys.argv[3] if len(sys.argv) > 3 else "final_statistics_complete.txt"
    process_final_results(final_results, analysis_dir, output_file)
