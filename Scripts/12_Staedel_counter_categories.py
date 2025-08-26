import os
import re
import sys
import csv
from collections import defaultdict

# Define target category keys with acceptable synonyms (all in lowercase)
TARGET_CATEGORIES = {
    "motiv": ["motiv"],
    "bildelement": ["bildelement", "bildelemente"],
    "assoziation": ["assoziation"],
    "atmosphäre": ["atmosphäre"],
    "emotion": ["emotion"]
}

def parse_summary_section(file_path):
    """
    Reads a CSV file and extracts the summary section (assuming that the summary
    section starts with a header line containing "Kategorie,Anzahl der Ergebnisse").
    
    Returns a dictionary mapping category keys (lowercase, stripped) to integer counts.
    """
    summary = {}
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    except Exception as e:
        print(f"Error reading file {file_path}: {e}")
        return summary

    # Remove blank lines and strip whitespace
    lines = [line.strip() for line in lines if line.strip() != '']

    # Find the index where the summary starts
    summary_index = None
    for i, line in enumerate(lines):
        if line.lower().startswith("kategorie") and "anzahl" in line.lower():
            summary_index = i
            break

    if summary_index is None:
        return summary

    # Process each summary row until a line without a comma is encountered.
    for line in lines[summary_index+1:]:
        if ',' not in line:
            break
        parts = line.split(',')
        if len(parts) < 2:
            continue
        cat = parts[0].strip().lower()
        try:
            count = int(parts[1].strip())
        except ValueError:
            count = 0
        summary[cat] = count
    return summary

def count_categories_in_folder(csv_folder):
    """
    Iterates over all CSV files in csv_folder. For each file, the summary section is
    parsed, and for each target category, two Zahlen werden ermittelt:
    
      - Files: Wird gezählt, ob die Datei mindestens einen Treffer in dieser Kategorie hat.
      - Keywords: Die absolute Anzahl der Keywords, die in der Datei für diese Kategorie
                  angegeben sind, wird aufsummiert.
    
    Returns:
      total_files: Total number of CSV files processed.
      file_counts: Dictionary with the count of files (images) per category.
      keyword_totals: Dictionary with the total number of keywords found per category.
    """
    total_files = 0
    file_counts = {
        "emotion": 0,
        "picture elements": 0,
        "atmosphere": 0,
        "association": 0,
        "motiv": 0
    }
    keyword_totals = {
        "emotion": 0,
        "picture elements": 0,
        "atmosphere": 0,
        "association": 0,
        "motiv": 0
    }

    for filename in os.listdir(csv_folder):
        if filename.lower().endswith(".csv"):
            total_files += 1
            file_path = os.path.join(csv_folder, filename)
            summary = parse_summary_section(file_path)
            
            # For "motiv"
            count_motiv = summary.get("motiv", 0)
            if count_motiv > 0:
                file_counts["motiv"] += 1
            keyword_totals["motiv"] += count_motiv

            # For "picture elements", consider both "bildelement" and "bildelemente"
            count_bildelement = summary.get("bildelement", 0) + summary.get("bildelemente", 0)
            if count_bildelement > 0:
                file_counts["picture elements"] += 1
            keyword_totals["picture elements"] += count_bildelement

            # For "assoziation"
            count_assoziation = summary.get("assoziation", 0)
            if count_assoziation > 0:
                file_counts["association"] += 1
            keyword_totals["association"] += count_assoziation

            # For "atmosphäre" (maps to "atmosphere" in output)
            count_atmosphäre = summary.get("atmosphäre", 0)
            if count_atmosphäre > 0:
                file_counts["atmosphere"] += 1
            keyword_totals["atmosphere"] += count_atmosphäre

            # For "emotion"
            count_emotion = summary.get("emotion", 0)
            if count_emotion > 0:
                file_counts["emotion"] += 1
            keyword_totals["emotion"] += count_emotion
    
    return total_files, file_counts, keyword_totals

def main():
    if len(sys.argv) < 2:
        print("Usage: python 12_Staedel_counter_categories.py <csv_folder_path> [output_txt_file] --> Staedel_counter_output.txt")
        sys.exit(1)
    csv_folder = sys.argv[1]
    if not os.path.isdir(csv_folder):
        print(f"Error: {csv_folder} is not a valid folder path.")
        sys.exit(1)

    # Use provided output file name, or default to "Staedel_counter_output.txt"
    output_file = sys.argv[2] if len(sys.argv) >= 3 else "Staedel_counter_output.txt"

    total_files, file_counts, keyword_totals = count_categories_in_folder(csv_folder)

    output_lines = []
    output_lines.append(f"Processed {total_files} CSV files.\n")
    output_lines.append("Number of CSV-files (images) containing keywords for each category:")
    output_lines.append(f"Emotion: {file_counts['emotion']}")
    output_lines.append(f"Picture Elements: {file_counts['picture elements']}")
    output_lines.append(f"Atmosphere: {file_counts['atmosphere']}")
    output_lines.append(f"Association: {file_counts['association']}")
    output_lines.append(f"Motiv: {file_counts['motiv']}\n")

    output_lines.append("Total number of keywords found in each category:")
    output_lines.append(f"Emotion: {keyword_totals['emotion']}")
    output_lines.append(f"Picture Elements: {keyword_totals['picture elements']}")
    output_lines.append(f"Atmosphere: {keyword_totals['atmosphere']}")
    output_lines.append(f"Association: {keyword_totals['association']}")
    output_lines.append(f"Motiv: {keyword_totals['motiv']}")

    # Save to a file
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            for line in output_lines:
                f.write(line + "\n")
        print(f"Output written to {output_file}")
    except Exception as e:
        print(f"Error writing output file: {e}")

    # Also print output to terminal
    print("\n".join(output_lines))

if __name__ == "__main__":
    main()
import os
import re
import sys
import csv
from collections import defaultdict

# Define target category keys with acceptable synonyms (all in lowercase)
TARGET_CATEGORIES = {
    "motiv": ["motiv"],
    "bildelement": ["bildelement", "bildelemente"],
    "assoziation": ["assoziation"],
    "atmosphäre": ["atmosphäre"],
    "emotion": ["emotion"]
}

def parse_summary_section(file_path):
    """
    Reads a CSV file and extracts the summary section (assuming that the summary
    section starts with a header line containing "Kategorie,Anzahl der Ergebnisse").
    
    Returns a dictionary mapping category keys (lowercase, stripped) to integer counts.
    """
    summary = {}
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    except Exception as e:
        print(f"Error reading file {file_path}: {e}")
        return summary

    # Remove blank lines and strip whitespace
    lines = [line.strip() for line in lines if line.strip() != '']

    # Find the index where the summary starts
    summary_index = None
    for i, line in enumerate(lines):
        if line.lower().startswith("kategorie") and "anzahl" in line.lower():
            summary_index = i
            break

    if summary_index is None:
        return summary

    # Process each summary row until a line without a comma is encountered.
    for line in lines[summary_index+1:]:
        if ',' not in line:
            break
        parts = line.split(',')
        if len(parts) < 2:
            continue
        cat = parts[0].strip().lower()
        try:
            count = int(parts[1].strip())
        except ValueError:
            count = 0
        summary[cat] = count
    return summary

def count_categories_in_folder(csv_folder):
    """
    Iterates over all CSV files in csv_folder. For each file, the summary section is
    parsed, and for each target category, two Zahlen werden ermittelt:
    
      - Files: Wird gezählt, ob die Datei mindestens einen Treffer in dieser Kategorie hat.
      - Keywords: Die absolute Anzahl der Keywords, die in der Datei für diese Kategorie
                  angegeben sind, wird aufsummiert.
    
    Returns:
      total_files: Total number of CSV files processed.
      file_counts: Dictionary with the count of files (images) per category.
      keyword_totals: Dictionary with the total number of keywords found per category.
    """
    total_files = 0
    file_counts = {
        "emotion": 0,
        "picture elements": 0,
        "atmosphere": 0,
        "association": 0,
        "motiv": 0
    }
    keyword_totals = {
        "emotion": 0,
        "picture elements": 0,
        "atmosphere": 0,
        "association": 0,
        "motiv": 0
    }

    for filename in os.listdir(csv_folder):
        if filename.lower().endswith(".csv"):
            total_files += 1
            file_path = os.path.join(csv_folder, filename)
            summary = parse_summary_section(file_path)
            
            # For "motiv"
            count_motiv = summary.get("motiv", 0)
            if count_motiv > 0:
                file_counts["motiv"] += 1
            keyword_totals["motiv"] += count_motiv

            # For "picture elements", consider both "bildelement" and "bildelemente"
            count_bildelement = summary.get("bildelement", 0) + summary.get("bildelemente", 0)
            if count_bildelement > 0:
                file_counts["picture elements"] += 1
            keyword_totals["picture elements"] += count_bildelement

            # For "assoziation"
            count_assoziation = summary.get("assoziation", 0)
            if count_assoziation > 0:
                file_counts["association"] += 1
            keyword_totals["association"] += count_assoziation

            # For "atmosphäre" (maps to "atmosphere" in output)
            count_atmosphäre = summary.get("atmosphäre", 0)
            if count_atmosphäre > 0:
                file_counts["atmosphere"] += 1
            keyword_totals["atmosphere"] += count_atmosphäre

            # For "emotion"
            count_emotion = summary.get("emotion", 0)
            if count_emotion > 0:
                file_counts["emotion"] += 1
            keyword_totals["emotion"] += count_emotion
    
    return total_files, file_counts, keyword_totals

def main():
    if len(sys.argv) < 2:
        print("Usage: python 12_Staedel_counter_categories.py <csv_folder_path> [output_txt_file] --> Staedel_counter_output.txt")
        sys.exit(1)
    csv_folder = sys.argv[1]
    if not os.path.isdir(csv_folder):
        print(f"Error: {csv_folder} is not a valid folder path.")
        sys.exit(1)

    # Use provided output file name, or default to "Staedel_counter_output.txt"
    output_file = sys.argv[2] if len(sys.argv) >= 3 else "Staedel_counter_output.txt"

    total_files, file_counts, keyword_totals = count_categories_in_folder(csv_folder)

    output_lines = []
    output_lines.append(f"Processed {total_files} CSV files.\n")
    output_lines.append("Number of files (images) containing keywords for each category:")
    output_lines.append(f"Emotion: {file_counts['emotion']}")
    output_lines.append(f"Picture Elements: {file_counts['picture elements']}")
    output_lines.append(f"Atmosphere: {file_counts['atmosphere']}")
    output_lines.append(f"Association: {file_counts['association']}")
    output_lines.append(f"Motiv: {file_counts['motiv']}\n")

    output_lines.append("Total number of keywords found in each category:")
    output_lines.append(f"Emotion: {keyword_totals['emotion']}")
    output_lines.append(f"Picture Elements: {keyword_totals['picture elements']}")
    output_lines.append(f"Atmosphere: {keyword_totals['atmosphere']}")
    output_lines.append(f"Association: {keyword_totals['association']}")
    output_lines.append(f"Motiv: {keyword_totals['motiv']}")

    # Save to a file
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            for line in output_lines:
                f.write(line + "\n")
        print(f"Output written to {output_file}")
    except Exception as e:
        print(f"Error writing output file: {e}")

    # Also print output to terminal
    print("\n".join(output_lines))

if __name__ == "__main__":
    main()
