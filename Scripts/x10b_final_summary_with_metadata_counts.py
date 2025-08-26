#!/usr/bin/env python3
import os
import re
import sys
import csv
from collections import defaultdict

# Wir verwenden hier eine loose CSV-Vergleichs-Funktion wie in vorherigen Schritten:
def loose_csv_match(current_csv, candidate):
    """
    Vergleicht zwei Dateinamen anhand der gemeinsamen Basis-ID.
    Es wird erwartet, dass die Basis-ID aus den ersten beiden durch Unterstrich getrennten Teilen besteht.
    Beispiel:
      "oai_DE-MUS-048017_sg101z_thumb-xl_output_analysis.txt"
      und
      "oai_DE-MUS-048017_stf3384_thumb-xl.csv"
    werden als übereinstimmend betrachtet, wenn "oai_DE-MUS-048017" in beiden vorkommt.
    """
    parts = current_csv.split('_')
    if len(parts) < 2:
        return False
    base_id = f"{parts[0]}_{parts[1]}"
    return base_id.lower() in candidate.lower()

########################################################################
# Teil 1: Parsen des final_grouped_results.txt (die Vorhersagen)

def parse_final_grouped_results(results_file):
    """
    Liest die aggregierte Datei (final_grouped_results.txt) und extrahiert
    für jede verarbeitete Datei (Processing file:) die prädizierten Keywords
    gruppiert nach Kategorie.
    
    Es wird ein Dictionary erzeugt:
      predictions = {
          file_name: {
              category: [keyword1, keyword2, ...],
              ...
          },
          ...
      }
    
    Beispiel (alle Strings werden in Kleinbuchstaben gespeichert):
    
      {
         "oai_DE-MUS-048017_sg101z_thumb-xl_output_analysis.txt" : {
              "bildelement": ["pointed roof", "drawing", ...],
              "motiv": ["main", "frankfurt am main", ...]
          },
         ...
      }
    """
    predictions = {}
    current_file = None
    current_category = None
    header_re = re.compile(r'^Processing file:\s*(.+)$')
    cat_re = re.compile(r'^==\s*(.+?)\s*==$')
    # Für die Keywordzeile erwarten wir: "<percentage> <keyword>"
    key_re = re.compile(r'^(?P<perc>\d+\.\d+)\s+(?P<kw>.+)$')
    
    with open(results_file, 'r', encoding='utf-8') as fin:
        for line in fin:
            line = line.strip()
            if not line:
                continue
            # Prüfe, ob es ein File-Header ist:
            m_header = header_re.match(line)
            if m_header:
                current_file = m_header.group(1).strip()
                predictions[current_file] = {}
                current_category = None
                continue
            # Prüfe auf einen Category-Header (z. B. "== Bildelement ==")
            m_cat = cat_re.match(line)
            if m_cat:
                current_category = m_cat.group(1).strip().lower()
                predictions[current_file][current_category] = []
                continue
            # Überspringe aggregierte Zeilen (wie "Total unique matches:" oder Striche)
            if line.startswith("Total unique matches:") or set(line) == set('='):
                continue

            # Prüfe, ob es eine Keywordzeile ist:
            m_key = key_re.match(line)
            if m_key and current_file and current_category:
                # Wir interessieren uns rein für den Keyword-Text – Prozentwert können wir optional ignorieren.
                keyword = m_key.group("kw").strip().lower()
                predictions[current_file][current_category].append(keyword)
    return predictions

########################################################################
# Teil 2: Laden der Ground Truth aus dem metadata‑Folder

def load_metadata_from_folder(metadata_folder):
    """
    Liest alle CSV-Dateien im übergebenen metadata-Folder.
    Es wird ein Dictionary erzeugt:
    
       ground_truth = {
           meta_filename: {
                category: { keyword1, keyword2, ... },
                ...
           },
           ...
       }
    
    Vorausgesetzt wird, dass jede CSV-Datei mindestens die folgenden Spalten enthält:
       "Keyword", "Concept ID", "German Term", "English Term"
    
    Als Matching-Wert nehmen wir – sofern vorhanden – den "English Term" (sonst den "German Term"),
    alles klein geschrieben.
    """
    ground_truth = {}
    for fname in os.listdir(metadata_folder):
        if fname.lower().endswith(".csv"):
            fpath = os.path.join(metadata_folder, fname)
            file_key = os.path.basename(fname)
            ground_truth[file_key] = defaultdict(set)
            try:
                with open(fpath, newline='', encoding='utf-8') as csvfile:
                    reader = csv.DictReader(csvfile)
                    for row in reader:
                        # Erwarte, dass die Spalte "Keyword" die Kategorie enthält
                        cat = row.get("Keyword", "").strip().lower()
                        # Bevorzuge "English Term" als Vergleichswert, falls vorhanden:
                        term = row.get("English Term", "").strip().lower()
                        if not term:
                            term = row.get("German Term", "").strip().lower()
                        if cat and term:
                            ground_truth[file_key][cat].add(term)
            except Exception as e:
                print(f"DEBUG: Fehler beim Verarbeiten von {fpath}: {e}")
    return ground_truth

def find_matching_metadata_file(predicted_file, ground_truth):
    """
    Sucht in den Keys von ground_truth (die CSV-Dateinamen) nach einer Datei, 
    die im loose_match mit dem predicted_file übereinstimmt.
    """
    for meta_file in ground_truth.keys():
        if loose_csv_match(predicted_file, meta_file):
            return meta_file
    return None

########################################################################
# Teil 3: Vergleich – statistische Auswertung

def compare_predictions_with_ground_truth(predictions, ground_truth):
    """
    Vergleicht die prädizierten Keywords (aus final_grouped_results.txt) mit den
    Ground-Truths aus dem metadata-Folder.
    
    Ausgabe: Ein Dictionary stats, das pro Datei und pro Kategorie folgende Werte enthält:
       {"match": Anzahl der übereinstimmenden Keywords,
        "pred_total": Anzahl prädizierter Keywords,
        "gt_total": Anzahl der Ground Truth Keywords (falls gefunden)}
    
    Beispiel:
       stats = {
          "oai_DE-MUS-048017_sg101z_thumb-xl_output_analysis.txt": {
                "categories": {
                   "bildelement": {"match": 10, "pred_total": 31, "gt_total": 40},
                   "motiv": {"match": 3,  "pred_total": 5,  "gt_total": 7},
                   ...
                },
                "overall": {"match": 13, "pred_total": 36}
          },
          ...
       }
    """
    stats = {}
    for pred_file, cat_dict in predictions.items():
        file_stats = {"categories": {}, "overall": {"match": 0, "pred_total": 0}}
        # Suche in den Ground-Truths (metadata) nach einer CSV-Datei, die zum prädizierten File passt.
        meta_key = find_matching_metadata_file(pred_file, ground_truth)
        if meta_key:
            meta = ground_truth[meta_key]
        else:
            meta = {}  # keine Ground Truth gefunden
        for cat, pred_list in cat_dict.items():
            pred_set = set(pred_list)
            gt_set = meta.get(cat, set())
            match_count = len(pred_set.intersection(gt_set))
            file_stats["categories"][cat] = {
                "match": match_count,
                "pred_total": len(pred_set),
                "gt_total": len(gt_set)
            }
            file_stats["overall"]["match"] += match_count
            file_stats["overall"]["pred_total"] += len(pred_set)
        stats[pred_file] = file_stats
    return stats

def print_stats(stats):
    """
    Gibt die statistische Auswertung pro Datei und Kategorie aus.
    """
    for pred_file, file_stats in stats.items():
        print("\nProcessing file:", pred_file)
        overall = file_stats["overall"]
        perc = (overall["match"] / overall["pred_total"] * 100) if overall["pred_total"] > 0 else 0.0
        print("Overall: {} matches out of {} predictions ({}% matching)".format(
            overall["match"], overall["pred_total"], f"{perc:.2f}"
        ))
        for cat, cat_stats in file_stats["categories"].items():
            print("  {}: {} matches of {} predictions (ground truth: {} items)".format(
                cat.capitalize(),
                cat_stats["match"], cat_stats["pred_total"], cat_stats["gt_total"]
            ))
            
########################################################################
# Main

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python 10_final_summary_with_metadata_counts.py final_grouped_results.txt metadata_folder_path")
        sys.exit(1)
    
    final_results_file = sys.argv[1]
    metadata_folder = sys.argv[2]
    
    print("Lade Vorhersagen aus:", final_results_file)
    predictions = parse_final_grouped_results(final_results_file)
    print("Anzahl verarbeiteter Dateien:", len(predictions))
    
    print("Lade Ground Truths aus dem Metadata-Ordner:", metadata_folder)
    ground_truth = load_metadata_from_folder(metadata_folder)
    print("Anzahl geladener Metadaten-Dateien:", len(ground_truth))
    
    stats = compare_predictions_with_ground_truth(predictions, ground_truth)
    print("\nStatistische Auswertung:")
    print_stats(stats)
