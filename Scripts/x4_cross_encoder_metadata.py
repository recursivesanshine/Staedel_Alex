import os
import csv
import sys
from tqdm import tqdm
from sentence_transformers import CrossEncoder

def extract_keywords_from_sections(file_path, sections_dict):
    """
    Scans the given text file and extracts keywords from sections defined in sections_dict.
    sections_dict: Ein Dictionary, das den kanonischen Kategorienamen (z.B. "atmosphere")
    auf eine Liste zulässiger Header-Varianten (z.B. ["Keywords for Atmosphere"]) abbildet.
    
    Rückgabe: Dictionary, das jeder kanonischen Kategorie ein Tupel (original_header, keywords list) zuordnet.
    """
    extracted_data = {}
    with open(file_path, 'r', encoding='utf-8') as file:
        lines = file.readlines()
    for canonical, variants in sections_dict.items():
        found = False
        for variant in variants:
            for i, line in enumerate(lines):
                # Suche case-insensitiv nach dem Musterschlüssel, z. B. "**Keywords for Atmosphere:**"
                if f"**{variant}:**".lower() in line.strip().lower():
                    found = True
                    original_header = line.strip().strip('*').strip(':')
                    keywords = []
                    # Lies Zeilen nach dem Header bis eine leere Zeile oder eine neue Section (beginnend mit "**") auftaucht
                    for keyword_line in lines[i+1:]:
                        if keyword_line.strip() == "" or keyword_line.strip().startswith('**'):
                            break
                        keywords.append(keyword_line.strip().strip('-').strip())
                    extracted_data[canonical] = (original_header, keywords)
                    break
            if found:
                break
        if not found:
            print(f"Section '{canonical}' not found in {file_path}.")
    return extracted_data

def extract_corpus_from_csv(csv_file_path, keyword_category):
    """
    Given the CSV metadata file and a keyword category, returns the list of English keywords.
    Dabei werden bestimmte Kategorienamen in das erwartete CSV-Format übersetzt.
    """
    corpus = []
    keyword_category = keyword_category.lower()
    category_mapping = {
        "atmosphere": "atmosphäre",
        "elements": "bildelement",
        "association": "assoziation",
        "motive": "motiv"
    }
    keyword_category = category_mapping.get(keyword_category, keyword_category)

    with open(csv_file_path, 'r', encoding='utf-8') as csvfile:
        reader = csv.reader(csvfile)
        header = next(reader)  # Überspringe Headerzeile
        for row in reader:
            if row[0].strip().lower() == keyword_category:
                corpus.append(row[-1].strip())
    return corpus

def main():
    if len(sys.argv) < 3:
        print("Usage: python cross_encoder_metadata.py path/to/your/text_folder_or_file path/to/your/csv_metadata_file")
        sys.exit(1)

    input_path = sys.argv[1]
    csv_metadata_file_path = sys.argv[2]
    output_file = "cross_encoded_summary.csv"

    # Initialisiere das Cross-Encoder Modell.
    model = CrossEncoder("cross-encoder/stsb-distilroberta-base")

    # Definiere die erlaubten Header-Varianten je Kategorie.
    # Dabei wird der kanonische Kategoriename als Schlüssel verwendet.
    sections_dict = {
        "atmosphere": ["Keywords for Atmosphere"],
        "emotion": ["Keywords for Emotion"],
        "elements": ["Picture Elements", "Elements of the Picture"],
        "association": ["Keywords for Association"],
        "motive": ["Keywords for Motive"]
    }
    
    # Bestimme die zu verarbeitenden Dateien
    file_list = [input_path] if os.path.isfile(input_path) else [
        os.path.join(input_path, f) for f in os.listdir(input_path) if f.endswith('.txt')
    ]
    total_files = len(file_list)
    
    with open(output_file, 'w', newline='', encoding='utf-8') as outcsv:
        writer = csv.writer(outcsv, delimiter='\t', quoting=csv.QUOTE_NONE)
        writer.writerow(["Cross Encoded Summary"])
        writer.writerow([])

        print(f"Processing {total_files} files...")
        # Eine einzige Fortschrittsanzeige für alle Dateien
        with tqdm(total=total_files, desc="Processing Files", unit="file") as pbar:
            for file_path in file_list:
                writer.writerow([f"Processing file: {file_path}"])
                writer.writerow([f"Using CSV metadata file: {csv_metadata_file_path}"])
                writer.writerow([])

                # Extrahiere die Keywords je Kategorie aus der Datei anhand der erlaubten Varianten
                extracted_data = extract_keywords_from_sections(file_path, sections_dict)
                for canonical, (header, queries) in extracted_data.items():
                    corpus = extract_corpus_from_csv(csv_metadata_file_path, canonical)
                    writer.writerow([f"== {header} =="])
                    
                    if not corpus:
                        writer.writerow([f"No corpus found for keyword category '{canonical}'. Skipping this section."])
                        writer.writerow([])
                        continue

                    for query in queries:
                        query_tokens = [token.strip() for token in query.split(',') if token.strip() and token.strip().lower() != "none"]
                        for q in query_tokens:
                            writer.writerow([f"-- Query: {q} --"])
                            sentence_combinations = [[q, sentence] for sentence in corpus]
                            if not sentence_combinations:
                                writer.writerow([f"No sentence combinations for query '{q}'. Skipping this query."])
                                continue

                            scores = model.predict(sentence_combinations)
                            sorted_sentences = sorted(
                                zip(scores, corpus),
                                reverse=True,
                                key=lambda x: x[0]
                            )
                            for score, sentence in sorted_sentences:
                                writer.writerow([f"{score:.2f}", sentence])
                            writer.writerow([])  # Trennt Queries
                    writer.writerow([])  # Trennt Sections
                writer.writerow([])  # Trennt Files

                pbar.update(1)

    print(f"\nResults saved to {output_file}")

if __name__ == "__main__":
    main()
