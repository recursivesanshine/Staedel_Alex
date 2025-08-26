import os
import sys
import re
import pandas as pd

def build_matches(folder_path):
    """
    Scans every CSV file in folder_path for matching keywords.
    Each CSV is expected to have the columns "Keyword", "English Term" and optionally "Percentage".
    
    Returns a dictionary mapping lower-case English term -> list of (filename, csv_keyword, percentage) tuples.
    """
    matches = {}
    
    # Loop over all CSV files in the folder
    for filename in os.listdir(folder_path):
        if filename.endswith('.csv'):
            file_path = os.path.join(folder_path, filename)
            try:
                # Falls in der Datei ein zweiter Abschnitt (Statistik) vorhanden ist, sollte dieser herausgefiltert werden.
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = []
                    for line in f:
                        if line.strip().startswith("Kategorie,Anzahl der Ergebnisse"):
                            break
                        lines.append(line)
                    csv_data = "".join(lines)
                from io import StringIO
                df = pd.read_csv(StringIO(csv_data), on_bad_lines='skip')
            except Exception as e:
                print(f"Error reading {file_path}: {e}")
                continue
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
                # Lese auch die Kategorie aus der Spalte "Keyword"
                csv_keyword = row.get("Keyword", "").strip()
                if eng_lower not in matches:
                    matches[eng_lower] = []
                matches[eng_lower].append((filename, csv_keyword, percentage))
    return matches

def update_threshold_file(threshold_file, matches, output_file, metadata_folder):
    """
    Reads the threshold file (keeping its sections and structure) and for every line:
    
    - Replaces header "Cross Encoded Summary" with "Updated Cross Encoded Summary".
    - Extracts the target CSV filename from the "Processing file:" line.
    - Replaces the CSV metadata file line with a path using the target CSV from the provided metadata_folder.
    - For lines starting with a numeric percentage and a keyword, appends matching CSV occurrences – and now also the category under which it was found.
    - Writes all other lines unchanged.
    - Finally, appends a summary of result counts per category.
    """
    pattern = re.compile(r'^(\s*\d+\.\d+)\s+(.*)$')
    output_lines = []
    target_csv = None  # will hold the CSV filename derived from the analysis file
    
    # Mapping von Section-Headern zu internen Kategorien:
    header_to_category = {
        "== Keywords for Atmosphere ==": "atmosphäre",
        "== Keywords for Emotion ==": "emotion",
        "== Elements of the Picture ==": "bildelement",
        "== Keywords for Association ==": "assoziation",
        "== Keywords for Motive ==": "motiv"
    }
    # Statistiken initialisieren
    stats = {
        "motiv": 0,
        "bildelement": 0,
        "assoziation": 0,
        "atmosphäre": 0,
        "emotion": 0
    }
    current_category = None
    
    # Read the threshold file lines.
    with open(threshold_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    for line in lines:
        line = line.rstrip('\n')
        stripped_line = line.strip()
        
        # Prüfe, ob die Zeile ein bekannter Abschnittsheader ist.
        if stripped_line in header_to_category:
            current_category = header_to_category[stripped_line]
            output_lines.append(line)
            continue

        # Ersetze "Cross Encoded Summary"
        if stripped_line == "Cross Encoded Summary":
            output_lines.append("Updated Cross Encoded Summary")
            
        # Bearbeite "Processing file:"-Zeile
        elif line.startswith("Processing file:"):
            m = re.search(r'/([^/]+)_analysis\.txt$', line)
            if m:
                analysis_basename = m.group(1)
                target_csv = f"{analysis_basename}.csv"
            output_lines.append(line)
        
        # Bearbeite "Using CSV metadata file:"-Zeile
        elif line.startswith("Using CSV metadata file:"):
            if target_csv:
                correct_csv = os.path.join(metadata_folder, target_csv)
                if not os.path.exists(correct_csv):
                    csv_files = [f for f in os.listdir(metadata_folder) if f.lower().endswith('.csv')]
                    if csv_files:
                        correct_csv = os.path.join(metadata_folder, csv_files[0])
                    else:
                        correct_csv = "No CSV file found in provided metadata folder"
            else:
                csv_files = [f for f in os.listdir(metadata_folder) if f.lower().endswith('.csv')]
                if csv_files:
                    correct_csv = os.path.join(metadata_folder, csv_files[0])
                else:
                    correct_csv = "No CSV file found in provided metadata folder"
            new_line = "Using CSV metadata file: " + correct_csv
            output_lines.append(new_line)
        
        # Verarbeite Zeilen mit numerischer Prozentangabe und Keyword.
        else:
            m = pattern.match(line)
            if m:
                perc_text = m.group(1)
                keyword_text = m.group(2).strip()
                keyword_lower = keyword_text.lower()
                
                # Zähle Treffer in der aktuellen Kategorie
                if current_category in stats:
                    stats[current_category] += 1
                
                if keyword_lower in matches and target_csv:
                    found_entries_all = matches[keyword_lower]
                    # Filtere nach Einträgen, deren Dateiname target_csv entspricht.
                    found_entries = [(fn, csv_keyword, pt) for fn, csv_keyword, pt in found_entries_all if fn == target_csv]
                    
                    if found_entries:
                        entry_strs = []
                        for fn, csv_keyword, pt in found_entries:
                            if pt:
                                entry_str = f"{fn} ({pt}, {csv_keyword})"
                            else:
                                entry_str = f"{fn} ({csv_keyword})"
                            entry_strs.append(entry_str)
                        entries_str = ", ".join(entry_strs)
                        new_line = f"{perc_text}\t{keyword_text} [Found: {entries_str}]"
                        output_lines.append(new_line)
                    else:
                        output_lines.append(line)
                else:
                    output_lines.append(line)
            else:
                output_lines.append(line)
    
    # Füge die statistische Zusammenfassung am Ende hinzu:
    output_lines.append("")
    output_lines.append("=== Statistische Zusammenfassung ===")
    output_lines.append("Kategorie\tAnzahl der Ergebnisse")
    for cat in ["motiv", "bildelement", "assoziation", "atmosphäre", "emotion"]:
        output_lines.append(f"{cat}\t{stats[cat]}")
    
    with open(output_file, 'w', encoding='utf-8') as f_out:
        for outline in output_lines:
            f_out.write(outline + "\n")
    
    print(f"Updated file saved as {output_file}")

def main():
    if len(sys.argv) < 3:
        print("Usage: python 8_matching_last_keywords.py cross_encoded_summary_threshold.csv <metadata_single_folder_path>")
        sys.exit(1)
    
    threshold_file = sys.argv[1]
    metadata_folder = sys.argv[2]
    output_file = "updated_cross_encoded_summary.txt"
    
    print("Scanning CSV files for matching keywords...")
    matches = build_matches(metadata_folder)
    print("Matches found:")
    for key, val in matches.items():
        print(f"{key}: {val}")
    
    print("Updating the summary file with CSV matches...")
    update_threshold_file(threshold_file, matches, output_file, metadata_folder)

if __name__ == "__main__":
    main()
