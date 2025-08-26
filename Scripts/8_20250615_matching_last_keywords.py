import os
import sys
import re
import pandas as pd

# Globaler Cache für bereits geladene CSV-Dateien
cached_matches = {}
# Globaler Zähler für Kategorien aus den [Found: ...]-Einträgen
global_category_counts = {}

def build_matches_from_file(metadata_file):
    """
    Liest ein CSV-File ein und erstellt ein Dictionary, das jeden in der Spalte 
    "English Term" (in Kleinbuchstaben) gefundenen Keyword mit Tupeln 
    (Dateiname, Percentage, Category) verknüpft.
    """
    matches = {}
    try:
        df = pd.read_csv(metadata_file, on_bad_lines='skip')
    except Exception as e:
        print(f"Error reading {metadata_file}: {e}")
        return matches

    for _, row in df.iterrows():
        eng = row.get("English Term", "")
        if not isinstance(eng, str):
            continue
        eng_lower = eng.strip().lower()
        percentage = row.get("Percentage", "")
        if pd.notnull(percentage):
            percentage = str(percentage)
        else:
            percentage = ""
        category = row.get("Keyword", "")
        if isinstance(category, str):
            category = category.strip().lower()
        else:
            category = ""
        csv_basename = os.path.basename(metadata_file)
        if eng_lower not in matches:
            matches[eng_lower] = []
        matches[eng_lower].append((csv_basename, percentage, category))
    return matches

def extract_metadata_csv(processing_file_line, metadata_folder):
    """
    Extrahiert den Namensstamm aus der "Processing file:"-Zeile und ermittelt daraus den 
    korrekten CSV-Dateinamen.
    
    Schritte:
      1. Entferne den Suffix "_analysis.txt".
      2. Entferne trailing "_output", falls vorhanden.
      3. Falls im verbleibenden Namen der Begriff "_thumb-xl" vorkommt, wird mittels Regex nach
         einem Muster gesucht:
         - Falls der Name z. B. mit "-_thumb-xl" endet, wird dieser durch "--thumb-xl" ersetzt.
         - Der wesentliche Stamm (alles vor dem Suffix) wird ermittelt.
      4. Der gewünschte Candidate1 wird als:
             If (Suffix startet mit "--"): stem + "--thumb-xl.csv"
             Else: stem + "_thumb-xl.csv"
         Candidate2 wird als stem + "_output.csv" gebildet.
      5. Es wird im metadata_folder geprüft, ob Candidate1 (bevorzugt) bzw. Candidate2 existiert.
         Andernfalls wird Candidate1 gewählt und eine Warnung ausgegeben.
    """
    parts = processing_file_line.split("Processing file:")
    if len(parts) <= 1:
        return None
    proc_path = parts[1].strip()
    base = os.path.basename(proc_path)
    # 1. Entferne den Suffix "_analysis.txt"
    if base.endswith("_analysis.txt"):
        base = base[:-len("_analysis.txt")]
    # 2. Entferne trailing "_output" falls vorhanden
    if base.endswith("_output"):
        base = base[:-len("_output")]
    # 3. Korrigiere den Fall, dass wir fälschlicherweise "-_thumb-xl" statt "--thumb-xl" haben:
    base = re.sub(r'-_thumb-xl$', '--thumb-xl', base)
    # 4. Ermittele den Stammpart anhand eines Regex:
    m = re.match(r'^(.*?)([_-]{1,2}thumb-xl)$', base)
    if m:
        stem = m.group(1)
        suffix_found = m.group(2)  # z. B. "_thumb-xl" oder "--thumb-xl"
    else:
        stem = base.rstrip("_")
        suffix_found = ""
    # 5. Baue Candidate1:
    if suffix_found.startswith("--"):
        candidate1 = stem + "--thumb-xl.csv"
    else:
        candidate1 = stem + "_thumb-xl.csv"
    candidate2 = stem + "_output.csv"
    path_candidate1 = os.path.join(metadata_folder, candidate1)
    path_candidate2 = os.path.join(metadata_folder, candidate2)
    if os.path.isfile(path_candidate1):
        return candidate1
    elif os.path.isfile(path_candidate2):
        return candidate2
    else:
        print(f"WARNING: Neither {path_candidate1} nor {path_candidate2} found for stem {stem}. Using {candidate1}.")
        return candidate1

def process_block(block_lines, metadata_folder):
    """
    Verarbeitet einen Block aus der Analysis-Datei.
    
    - Aus der "Processing file:"-Zeile wird der Namensstamm extrahiert und mittels 
      extract_metadata_csv der korrekte CSV-Dateiname konstruiert.
    - Falls im Header eine Zeile "Using CSV metadata file:" vorhanden ist, wird diese 
      aktualisiert – sie zeigt auf <metadata_folder>/<CSV-Dateiname>.
    - Anschließend werden die Keyword‑Zeilen verarbeitet: Für Zeilen, die mit einem 
      Prozentwert beginnen, wird in der zugehörigen CSV (mittels Cache) nach Treffern gesucht.
      Bei einem Treffer wird der "[Found: …]"-Eintrag ergänzt, und die gefundenen Kategorien
      werden in einem globalen Zähler gesammelt.
    """
    global global_category_counts
    out_lines = []
    header_lines = []
    content_lines = []
    header_done = False
    processing_file_line = None

    for line in block_lines:
        if not header_done:
            header_lines.append(line)
            if line.startswith("Processing file:"):
                processing_file_line = line.strip()
            if line.strip() == "":
                header_done = True
        else:
            content_lines.append(line)
    
    updated_header_lines = []
    metadata_csv = None
    if processing_file_line:
        metadata_csv = extract_metadata_csv(processing_file_line, metadata_folder)
    if not metadata_csv:
        print("WARNING: Kein CSV-Dateiname aus Processing file extrahiert.")
    for line in header_lines:
        if line.startswith("Using CSV metadata file:"):
            if metadata_csv:
                new_line = f"Using CSV metadata file: {os.path.join(metadata_folder, metadata_csv)}"
            else:
                new_line = line
            updated_header_lines.append(new_line)
        else:
            updated_header_lines.append(line)
    
    out_lines.extend(updated_header_lines)
    out_lines.append("")  # Genau eine Leerzeile nach dem Header

    metadata_matches = {}
    if metadata_csv:
        if metadata_csv in cached_matches:
            metadata_matches = cached_matches[metadata_csv]
        else:
            csv_path = os.path.join(metadata_folder, metadata_csv)
            if os.path.isfile(csv_path):
                metadata_matches = build_matches_from_file(csv_path)
                cached_matches[metadata_csv] = metadata_matches
            else:
                print(f"WARNING: CSV-Datei {csv_path} nicht gefunden!")
    
    pattern = re.compile(r'^(\s*\d+\.\d+)\s+(.*)$')
    for line in content_lines:
        line_out = line
        m = pattern.match(line)
        if m:
            perc_text = m.group(1)
            keyword_text = m.group(2).strip()
            keyword_lower = keyword_text.lower()
            if keyword_lower in metadata_matches:
                found_entries = metadata_matches[keyword_lower]
                unique = {}
                for fn, pt, cat in found_entries:
                    if fn not in unique:
                        unique[fn] = set()
                    unique[fn].add(cat)
                for fn, cats in unique.items():
                    for cat in cats:
                        global_category_counts[cat] = global_category_counts.get(cat, 0) + 1
                found_str = ", ".join([f"{fn} ({', '.join(sorted(unique[fn]))})" for fn in sorted(unique)])
                line_out = f"{perc_text}\t{keyword_text} [Found: {found_str}]"
        out_lines.append(line_out)
    return out_lines

def split_into_blocks(file_lines):
    """
    Teilt den Inhalt der Analysis-Datei in Blöcke.
    Jeder Block beginnt mit einer Zeile, die mit "Processing file:" startet.
    """
    blocks = []
    current_block = []
    for line in file_lines:
        if line.startswith("Processing file:"):
            if current_block:
                blocks.append(current_block)
            current_block = [line]
        else:
            current_block.append(line)
    if current_block:
        blocks.append(current_block)
    return blocks

def append_summary():
    """
    Hängt zum Schluss eine statistische Zusammenfassung an,
    in der alle in den [Found: …]-Einträgen vorkommenden Kategorien ausgegeben werden.
    Erwartete Kategorien (motiv, bildelement, assoziation, atmosphäre, emotion)
    werden mit 0 ausgegeben, falls sie nicht gefunden wurden.
    """
    expected = ["motiv", "bildelement", "assoziation", "atmosphäre", "emotion"]
    summary_counts = {}
    for cat in expected:
        summary_counts[cat] = global_category_counts.get(cat, 0)
    for cat, cnt in global_category_counts.items():
        if cat not in summary_counts:
            summary_counts[cat] = cnt
    summary_lines = []
    summary_lines.append("=== Statistische Zusammenfassung ===")
    summary_lines.append("Kategorie\tAnzahl der Ergebnisse")
    for cat, cnt in summary_counts.items():
        summary_lines.append(f"{cat}\t{cnt}")
    return summary_lines

def main():
    if len(sys.argv) < 3:
        print("Usage: python 8_matching_last_keywords.py <analysis_threshold_txt> <metadata_single_folder>")
        sys.exit(1)
    
    analysis_file = sys.argv[1]
    metadata_folder = sys.argv[2]
    output_file = "updated_cross_encoded_summary.txt"
    
    try:
        with open(analysis_file, 'r', encoding='utf-8') as f:
            file_lines = [line.rstrip("\n") for line in f]
    except Exception as e:
        print(f"Error reading {analysis_file}: {e}")
        sys.exit(1)
    
    # Überspringe alle Zeilen vor der ersten "Processing file:"-Zeile (alten Header entfernen)
    for idx, line in enumerate(file_lines):
        if line.startswith("Processing file:"):
            file_lines = file_lines[idx:]
            break

    blocks = split_into_blocks(file_lines)
    print(f"Found {len(blocks)} blocks in the analysis file.")
    
    output_lines = []
    output_lines.append("Updated Cross Encoded Summary")
    output_lines.append("")
    output_lines.append("")
    
    for i, block in enumerate(blocks):
        processed = process_block(block, metadata_folder)
        output_lines.extend(processed)
        if i < len(blocks) - 1:
            output_lines.append("")
    
    summary_lines = append_summary()
    output_lines.extend([""] + summary_lines)
    
    try:
        with open(output_file, 'w', encoding='utf-8') as f_out:
            for line in output_lines:
                f_out.write(line + "\n")
        print(f"Updated file saved as {output_file}")
    except Exception as e:
        print(f"Error writing output file: {e}")

if __name__ == "__main__":
    main()
