import os
import csv
import sys
import time
from sentence_transformers import CrossEncoder

def extract_keywords_from_sections(file_path, sections_dict):
    """
    Scans the given text file starting from the "Output:" (or "Summary:") section to find keyword sections 
    and extracts the subsequent lines until a new section header is reached.
    
    sections_dict is a dict mapping canonical category names (e.g. 'atmosphere') to a list of allowed header variants.
    """
    extracted_data = {}
    with open(file_path, 'r', encoding='utf-8') as file:
        lines = file.readlines()

    # Suche nach dem Beginn des Output-Blocks (ab "Output:" oder "Summary:")
    output_start_idx = 0
    for i, line in enumerate(lines):
        lower_line = line.strip().lower()
        if lower_line.startswith("output:") or lower_line.startswith("summary:"):
            output_start_idx = i
            break

    # Verwende nur die Zeilen ab dem identifizierten Startpunkt.
    lines = lines[output_start_idx:]

    # Für jede Kategorie werden alle erlaubten Headervarianten durchsucht.
    for canonical, header_variants in sections_dict.items():
        section_found = False
        for header in header_variants:
            search_string = f"**{header}:**"
            for i, line in enumerate(lines):
                if search_string.lower() in line.strip().lower():
                    section_found = True
                    # Bereinige die Überschrift (entfernt führende Sterne und Doppelpunkte)
                    headline = line.strip().strip('*').strip(':')
                    keywords = []
                    # Lies die Zeilen nach der Überschrift bis zum nächsten Abschnittsheader
                    for keyword_line in lines[i+1:]:
                        if keyword_line.strip().startswith("**"):
                            break
                        if not keyword_line.strip():
                            continue
                        keywords.append(keyword_line.strip().strip('-').strip())
                    extracted_data[headline] = keywords
                    break  # Sobald ein erlaubter Header gefunden wurde, brechen wir ab.
            if section_found:
                break
        if not section_found:
            print(f"Section '{canonical}' not found in {file_path}.")
    return extracted_data

def extract_corpus_from_csv(csv_file_path, keyword_category):
    """
    Given the CSV metadata file and a keyword category, returns the list of keywords.
    Dabei wird z.B. aus 'atmosphere' in der CSV 'atmosphäre' erwartet.
    """
    # Mapping von unserem Kanonischen Namen zu CSV-spezifischen Kategoriebezeichnungen.
    category_mapping = {
        "atmosphere": "atmosphäre",
        "emotion": "emotion",
        "picture elements": "bildelement",
        "motive": "motiv",
        "association": "assoziation"
    }
    
    key = keyword_category.lower()
    if key in category_mapping:
        key = category_mapping[key]

    corpus = []
    with open(csv_file_path, 'r', encoding='utf-8') as csvfile:
        reader = csv.reader(csvfile)
        header = next(reader)  # Überspringe die Header-Zeile
        for row in reader:
            # Es wird angenommen, dass in Spalte 0 die Kategorie steht und in der letzten Spalte das Keyword.
            if row[0].strip().lower() == key:
                corpus.append(row[-1].strip())
    return corpus

def get_category_from_headline(headline):
    """
    Ermittelt die Kategorie basierend auf der Überschrift.
    
    Unterstützte Kategorien:
      - atmosphere (wenn "atmosphere" vorkommt)
      - emotion (wenn "emotion" vorkommt)
      - picture elements (wenn "element" oder "picture" vorkommt)
      - motive (wenn "motive" vorkommt)
      - association (wenn "association" vorkommt)
    """
    low = headline.lower()
    if "atmosphere" in low:
        return "atmosphere"
    elif "emotion" in low:
        return "emotion"
    elif "element" in low or "picture" in low:
        return "picture elements"
    elif "motive" in low:
        return "motive"
    elif "association" in low:
        return "association"
    else:
        return None

def main():
    if len(sys.argv) < 3:
        print("Usage: python cross_encoder_metadata.py path/to/your/text_folder_or_file metadata_keyword_extract_complete.csv")
        sys.exit(1)

    input_path = sys.argv[1]
    csv_metadata_file_path = sys.argv[2]
    output_file = "cross_encoded_summary.txt"

    # Initialisiere das Cross-Encoder Modell.
    model = CrossEncoder("cross-encoder/stsb-distilroberta-base")

    # Definiere die erlaubten Headervarianten pro Kategorie.
    sections_dict = {
        "atmosphere": ["Keywords for Atmosphere"],
        "emotion": ["Keywords for Emotion"],
        "picture elements": ["Picture Elements", "Elements of the Picture"],
        "motive": ["Keywords for Motive"],
        "association": ["Keywords for Association"]
    }
    
    # Bestimme die zu verarbeitenden TXT-Dateien.
    if os.path.isfile(input_path):
        file_list = [input_path]  # einzelne Datei
    elif os.path.isdir(input_path):
        file_list = [os.path.join(input_path, f) for f in os.listdir(input_path) if f.lower().endswith('.txt')]
    else:
        print(f"Invalid input path: {input_path}")
        sys.exit(1)
    
    # Vorab: Berechne die Gesamtzahl der Queries (Keywords) über alle Dateien.
    global_total_queries = 0
    for file_path in file_list:
        extracted_data = extract_keywords_from_sections(file_path, sections_dict)
        for headline, queries in extracted_data.items():
            for query in queries:
                tokens = [token.strip() for token in query.split(',') if token.strip() and token.strip().lower() != "none"]
                global_total_queries += len(tokens)

    global_query_counter = 0  # Zähler über alle Queries
    total_files = len(file_list)
    start_time = time.time()

    with open(output_file, 'w', encoding='utf-8') as outtxt:
        outtxt.write("Cross Encoded Summary\n\n")
        
        for idx, file_path in enumerate(file_list, start=1):
            elapsed = time.time() - start_time
            avg_time = elapsed / idx
            estimated_total = avg_time * total_files
            time_remaining = estimated_total - elapsed
            sys.stdout.write(
                f"\rProcessing file {idx}/{total_files}  |  Elapsed: {int(elapsed)}s  |  Remaining: {int(time_remaining)}s"
            )
            sys.stdout.flush()
            
            outtxt.write(f"\nProcessing file: {file_path}\n")
            outtxt.write(f"Using CSV metadata file: {csv_metadata_file_path}\n\n")
            
            extracted_data = extract_keywords_from_sections(file_path, sections_dict)
            
            # Berechne die Anzahl der Queries in der aktuellen Datei
            file_total_queries = 0
            for headline, queries in extracted_data.items():
                for query in queries:
                    tokens = [token.strip() for token in query.split(',') if token.strip() and token.strip().lower() != "none"]
                    file_total_queries += len(tokens)
            local_query_counter = 0  # Zähler pro Datei
            
            for headline, queries in extracted_data.items():
                category = get_category_from_headline(headline)
                if not category:
                    outtxt.write(f"Could not determine category from headline: {headline}. Skipping.\n\n")
                    continue

                corpus = extract_corpus_from_csv(csv_metadata_file_path, category)
                outtxt.write(f"== {headline} ==\n")
                print(f"\nCorpus for category '{category}': {corpus}")

                if not corpus:
                    outtxt.write(f"No corpus found for keyword category '{category}'. Skipping this section.\n\n")
                    continue

                for query in queries:
                    query_tokens = [token.strip() for token in query.split(',') if token.strip() and token.strip().lower() != "none"]
                    for q in query_tokens:
                        print(f"Processing Query: {q}")
                        local_query_counter += 1
                        global_query_counter += 1
                        sys.stdout.write(
                            f"\rQuery progress (this file): {local_query_counter}/{file_total_queries}  |  Overall queries: {global_query_counter}/{global_total_queries}  |  File progress: {idx}/{total_files}"
                        )
                        sys.stdout.flush()
                        
                        outtxt.write(f"-- Query: {q} --\n")
                        sentence_combinations = [[q, sentence] for sentence in corpus]
                        if not sentence_combinations:
                            outtxt.write(f"No sentence combinations for query '{q}'. Skipping this query.\n")
                            continue

                        scores = model.predict(sentence_combinations)
                        sorted_sentences = sorted(
                            zip(scores, corpus),
                            reverse=True,
                            key=lambda x: x[0]
                        )

                        for score, sentence in sorted_sentences:
                            outtxt.write(f"{score:.2f}\t{sentence}\n")
                            print(f"{score:.2f}\t{sentence}")
                        outtxt.write("\n")
                outtxt.write("\n")
            outtxt.write("\n")
        
    print(f"\n\nResults saved to {output_file}")

if __name__ == "__main__":
    main()
