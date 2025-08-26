import os
import re
import sys
from collections import defaultdict

def update_current_csv_from_metadata(line):
    """
    Extrahiert den CSV-Dateinamen aus Zeilen, die mit 
    "Using CSV metadata file:" beginnen.
    """
    parts = line.split("Using CSV metadata file:")
    if len(parts) < 2:
        return None
    file_str = parts[1].strip()
    return os.path.basename(file_str)

def extract_current_csv(processing_line):
    """
    Extrahiert den Dateinamen aus einer "Processing file:"-Zeile.
    
    Dieser Dateiname stammt ursprünglich aus dem Analysis-Ordner.
    """
    parts = processing_line.split("Processing file:")
    if len(parts) < 2:
        return None
    file_str = parts[1].strip()
    return os.path.basename(file_str)

def loose_csv_match(current_csv, candidate):
    """
    Vergleicht den aktuellen CSV-Dateinamen mit einem Kandidaten anhand der Basis-ID.
    
    Es wird angenommen, dass die Basis-ID die ersten beiden durch Unterstrich getrennten
    Teile des Dateinamens sind.
    """
    parts = current_csv.split('_')
    if len(parts) < 2:
        return False
    base_id = f"{parts[0]}_{parts[1]}"
    return base_id.lower() in candidate.lower()

def process_summary_file(input_file, output_file):
    """
    Verarbeitet die Zusammenfassungsdatei (z. B. updated_cross_encoded_summary.txt).

    Für jede Keyword-Zeile (mit [Found: ...]) werden Prozentwert, Keyword und der Found-Text
    extrahiert. Jeder Eintrag in der Found-Liste kann entweder im Format "filename (metadatenkategorie)"
    oder nur "filename" vorliegen.
    
    Es wird geprüft, ob einer der Einträge (mittels loose matching) zum ursprünglichen CSV-Dateinamen passt – 
    für Einträge mit Klammern wird außerdem die Metadatenkategorie geprüft.
    
    Das Mapping der Summary-Kategorien zu erlaubten Metadatenkategorien:
      - "Keywords for Atmosphere" → "atmosphäre"
      - "Keywords for Emotion" → "emotion"
      - "Elements of the Picture" → "bildelement"
      - "Keywords for Association" → "assoziation"
      - "Keywords for Motive" → "motiv"
    
    Wichtig: Wird eine "Using CSV metadata file:"-Zeile gefunden, wird der aktuelle CSV-Name 
    durch den Namen aus dieser Zeile ersetzt – dieser endet mit .csv.
    """
    if not os.path.exists(input_file):
        print(f"❌ Error: The input file '{input_file}' does not exist.")
        sys.exit(1)
        
    # Regex zum Extrahieren von Prozentwert, Keyword und Found-Text.
    pattern = re.compile(r'^(?P<perc>\d+\.\d+)\s+(?P<keyword>.+?)\s+\[Found:\s*(?P<found>.+?)\]$')
    
    results = defaultdict(lambda: defaultdict(dict))
    current_csv = None
    original_csv = None  # Speichert den ursprünglichen CSV-Dateinamen
    current_summary_category = None
    
    allowed_mapping = {
        "Keywords for Atmosphere": "atmosphäre",
        "Keywords for Emotion": "emotion",
        "Elements of the Picture": "bildelement",
        "Keywords for Association": "assoziation",
        "Keywords for Motive": "motiv"
    }
    
    with open(input_file, 'r', encoding='utf-8') as fin:
        for line in fin:
            line = line.strip()
            if not line:
                continue
            
            # Verarbeite "Processing file:"-Zeilen.
            if line.startswith("Processing file:"):
                original_csv = extract_current_csv(line)
                current_csv = original_csv  # Für das Matching beibehalten
                print(f"DEBUG: Processing file detected. original_csv set to: {original_csv}")
                current_summary_category = None
                continue
            
            # Aktualisiere current_csv, wenn eine "Using CSV metadata file:"-Zeile erscheint.
            if line.startswith("Using CSV metadata file:"):
                new_csv = update_current_csv_from_metadata(line)
                print(f"DEBUG: CSV metadata file detected. current_csv updated to: {new_csv} for matching purposes.")
                current_csv = new_csv
                continue
            
            # Verarbeite Header-Zeilen, z. B. "== Elements of the Picture =="
            if line.startswith("== "):
                raw_cat = line.strip("= ").strip()
                current_summary_category = raw_cat
                print(f"DEBUG: Summary category detected: {current_summary_category}")
                continue
            
            if line.startswith("-- Query:"):
                continue
            
            m = pattern.match(line)
            if m and current_csv and current_summary_category:
                keyword = m.group("keyword").strip()
                found_text = m.group("found").strip()
                try:
                    perc = float(m.group("perc").strip())
                except ValueError:
                    print("DEBUG: Unable to convert percentage; skipping line.")
                    continue
                
                found_list = [item.strip() for item in found_text.split(",")]
                print(f"DEBUG: Processing keyword '{keyword}' with percentage {perc}.")
                print(f"DEBUG: Found list: {found_list}")
                
                allowed_meta = allowed_mapping.get(current_summary_category)
                if not allowed_meta:
                    print(f"DEBUG: No allowed metadata category for '{current_summary_category}'; skipping line.")
                    continue
                
                valid_found = False
                for item in found_list:
                    m_item = re.match(r'([^()]+)(?:\s*\(([^()]+)\))?', item)
                    if m_item:
                        candidate_fn = m_item.group(1).strip()
                        candidate_meta = m_item.group(2).strip().lower() if m_item.group(2) else None
                        print(f"DEBUG: Candidate '{candidate_fn}' with metadata category '{candidate_meta}'")
                        
                        if loose_csv_match(current_csv, candidate_fn):
                            if candidate_meta:
                                if candidate_meta == allowed_meta.lower():
                                    valid_found = True
                                    break
                            else:
                                valid_found = True
                                break
                    else:
                        print(f"DEBUG: Candidate '{item}' does not match expected pattern; skipping.")
                if valid_found:
                    if keyword not in results[current_csv][allowed_meta] or perc > results[current_csv][allowed_meta][keyword]:
                        results[current_csv][allowed_meta][keyword] = perc
                    print(f"DEBUG: Recorded keyword '{keyword}' under '{allowed_meta}'.")
                else:
                    print("DEBUG: No valid match found for keyword; skipping.")
            else:
                continue

    output_lines = []
    if not results:
        output_lines.append("No matching keyword lines found based on the filtering condition.")
    else:
        for csv_file, categories in results.items():
            # Hier wird current_csv verwendet – wir nehmen an, dass current_csv bereits den CSV-Name (mit .csv) enthält.
            header = f"Processing file: {csv_file}"
            output_lines.append("\n" + header)
            output_lines.append("=" * len(header))
            total_matches = sum(len(keywords) for keywords in categories.values())
            output_lines.append(f"\nTotal unique matches: {total_matches}")
            
            summary_order = ["atmosphäre", "emotion", "bildelement", "assoziation", "motiv"]
            for cat in summary_order:
                if cat in categories and categories[cat]:
                    sorted_keywords = sorted(categories[cat].items(), key=lambda x: x[1], reverse=True)
                    output_lines.append(f"\n== {cat.capitalize()} ==")
                    for kw, p in sorted_keywords:
                        output_lines.append(f"{p:.2f}\t{kw}")
            output_lines.append("")
    
    if os.path.dirname(output_file):
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as fout:
        fout.write("\n".join(output_lines))
    
    print(f"✅ Final filtered and grouped summary saved to {output_file}")

if __name__ == "__main__":
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("❌ Usage: python 9_matching_processing_results_file_name.py updated_cross_encoded_summary.txt [final_grouped_results.txt]")
        sys.exit(1)
    
    INPUT_FILE = sys.argv[1]
    OUTPUT_FILE = sys.argv[2] if len(sys.argv) == 3 else "final_grouped_results.txt"
    process_summary_file(INPUT_FILE, OUTPUT_FILE)
