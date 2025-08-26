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
    Er wird zunächst übernommen, später aber von der CSV-Metadaten-Zeile überschrieben.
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
    Teile des Dateinamens sind. Dadurch werden beispielsweise:
      "oai_DE-MUS-048017_sg328_carl-spitzweg-widower-sg328--thumb-xl.csv"
    und
      "oai_DE-MUS-048017_sg328_carl-spitzweg-widower-sg328--thumb-xl.csv"
    als übereinstimmend betrachtet – unabhängig davon, aus welchem Ordner sie stammen.
    """
    parts = current_csv.split('_')
    if len(parts) < 2:
        return False
    base_id = f"{parts[0]}_{parts[1]}"
    return base_id.lower() in candidate.lower()

def process_summary_file(input_file, output_file):
    """
    Verarbeitet die Zusammenfassungsdatei (z. B. updated_cross_encoded_summary.txt).

    Für jede Keyword-Zeile werden der Prozentwert, das Keyword und
    der [Found: ...]-Text extrahiert. Anschließend wird geprüft, ob
    einer der Einträge im Found-Text (im Format "filename (metadata_category)")
    sowohl loose mit dem aktuellen CSV übereinstimmt als auch die 
    Metadaten-Kategorie exakt der erlaubten Kategorie (laut Mapping) entspricht.
    
    Das Mapping der Summary-Kategorien zu erlaubten Metadaten-Kategorien:
      - "Keywords for Atmosphere" → "atmosphäre"
      - "Keywords for Emotion" → "emotion"
      - "Elements of the Picture" → "bildelement"
      - "Keywords for Association" → "assoziation"
      - "Keywords for Motive" → "motiv"
    
    Wichtig: Wird in der Zusammenfassungsdatei auch eine Zeile gefunden, die mit 
    "Using CSV metadata file:" beginnt, wird der aktuelle Dateiname (current_csv)
    durch den aus dem Metadaten-Ordner (mit .csv-Endung) ersetzt.
    """
    if not os.path.exists(input_file):
        print(f"❌ Error: The input file '{input_file}' does not exist.")
        sys.exit(1)
        
    # Regex zum Extrahieren von Prozentwert, Keyword und Found-Text.
    pattern = re.compile(
        r'^(?P<perc>\s*\d+\.\d+)\s+(?P<keyword>.*?)\s+\[Found:\s*(?P<found>.*?)\]$'
    )
    
    # Ergebnisse: results[current_csv][allowed_category][keyword] = perc
    results = defaultdict(lambda: defaultdict(dict))
    current_csv = None
    current_summary_category = None
    
    # Mapping von Summary-Kategorien zu erlaubten Metadaten-Kategorien.
    allowed_mapping = {
        "Keywords for Atmosphere": "atmosphäre",
        "Keywords for Emotion": "emotion",
        "Elements of the Picture": "bildelement",
        "Keywords for Association": "assoziation",
        "Keywords for Motive": "motiv"
    }
    
    with open(input_file, 'r', encoding='utf-8') as fin:
        for line in fin:
            line = line.rstrip('\n')
            
            # Erkenne initialen Verarbeitungsblock anhand von "Processing file:".
            if line.startswith("Processing file:"):
                current_csv = extract_current_csv(line)
                print(f"DEBUG: Processing file detected. current_csv set to: {current_csv}")
                # Bei Erkennen eines neuen Blocks wird die Summary-Kategorie zurückgesetzt.
                current_summary_category = None
                continue
            
            # Überschreibe current_csv, wenn eine CSV-Metadaten-Zeile gefunden wird.
            if line.startswith("Using CSV metadata file:"):
                new_csv = update_current_csv_from_metadata(line)
                if new_csv:
                    current_csv = new_csv
                    print(f"DEBUG: CSV metadata file detected. current_csv updated to: {current_csv}")
                continue
            
            # Erkenne neuen Abschnitt anhand eines Headers, z. B. "== Keywords for Emotion =="
            if line.startswith("== "):
                raw_cat = line.strip("= ").strip()
                current_summary_category = raw_cat
                print(f"DEBUG: Summary category detected: {current_summary_category}")
                continue
            
            # Überspringe Zeilen mit "-- Query:".
            if line.startswith("-- Query:"):
                continue
            
            # Verarbeite Keyword-Zeilen mit [Found: ...]
            m = pattern.match(line)
            if m and current_csv and current_summary_category:
                keyword = m.group("keyword").strip()
                found_text = m.group("found").strip()
                try:
                    perc = float(m.group("perc").strip())
                except ValueError:
                    print(f"DEBUG: Unable to convert percentage; skipping line.")
                    continue
                
                found_list = [item.strip() for item in found_text.split(",")]
                print(f"DEBUG: Processing keyword '{keyword}' with percentage {perc}.")
                print(f"DEBUG: Found list: {found_list}")
                
                # Bestimme die erlaubte Metadaten-Kategorie anhand des Mappings.
                allowed_meta = allowed_mapping.get(current_summary_category)
                if not allowed_meta:
                    print(f"DEBUG: No allowed metadata category for '{current_summary_category}'; skipping line.")
                    continue
                
                valid_found = False
                # Prüfe jeden Eintrag in der Found-Liste.
                for item in found_list:
                    m_item = re.match(r'([^()]+)\(([^()]+)\)', item)
                    if m_item:
                        candidate_fn = m_item.group(1).strip()
                        candidate_meta = m_item.group(2).strip().lower()
                        print(f"DEBUG: Candidate '{candidate_fn}' with metadata category '{candidate_meta}'")
                        if loose_csv_match(current_csv, candidate_fn) and candidate_meta == allowed_meta.lower():
                            valid_found = True
                            break
                    else:
                        print(f"DEBUG: Candidate '{item}' does not match expected pattern; skipping.")
                if valid_found:
                    if keyword not in results[current_csv][allowed_meta] or perc > results[current_csv][allowed_meta][keyword]:
                        results[current_csv][allowed_meta][keyword] = perc
                    print(f"DEBUG: Recorded keyword '{keyword}' under '{allowed_meta}'.")
                else:
                    print("DEBUG: No valid match found; skipping keyword.")
            else:
                continue
    
    # Erstelle die finale Ausgabe.
    output_lines = []
    if not results:
        output_lines.append("No matching keyword lines found based on the filtering condition.")
    else:
        for csv_file, categories in results.items():
            header = f"Processing file: {csv_file}"
            output_lines.append("\n" + header)
            output_lines.append("=" * len(header))
            total_matches = sum(len(keywords) for keywords in categories.values())
            output_lines.append(f"\nTotal unique matches: {total_matches}")
            
            summary_order = ["atmosphäre", "emotion", "bildelement", "assoziation", "motiv"]
            for cat in summary_order:
                if cat in categories and categories[cat]:
                    sorted_keywords = sorted(
                        categories[cat].items(), key=lambda x: x[1], reverse=True
                    )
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
        print("❌ Usage: python 9_matching_processing_results_file_name.py updated_cross_encoded_summary.txt")
        sys.exit(1)
    
    INPUT_FILE = sys.argv[1]
    OUTPUT_FILE = sys.argv[2] if len(sys.argv) == 3 else "final_grouped_results.txt"
    process_summary_file(INPUT_FILE, OUTPUT_FILE)
