import os
import re
import sys
from collections import defaultdict

def parse_analysis_counts(file_path):
    """
    Liest eine Analysis-TXT-Datei und liefert:
    - anzahl Keywords pro Kategorie
    """
    counts = defaultdict(int)

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        print(f"Fehler beim Lesen von {file_path}: {e}")
        return counts

    # Regex-Muster für die Kategorien
    patterns = {
        "atmosphere": r"\*\*Keywords for Atmosphere:\*\*\s*(.*)",
        "emotion": r"\*\*Keywords for Emotion:\*\*\s*(.*)",
        "picture elements": r"\*\*Elements of the Picture:\*\*\s*(.*)",
        "motiv": r"\*\*Keywords for Motive:\*\*\s*(.*)",
        "association": r"\*\*Keywords for Association:\*\*\s*(.*)"
    }

    for category, pattern in patterns.items():
        match = re.search(pattern, content, re.IGNORECASE)
        if match:
            keywords_str = match.group(1).strip()
            if keywords_str.lower() != "none":
                keywords = [k.strip() for k in keywords_str.split(",") if k.strip()]
                counts[category] = len(keywords)

    return counts


def main():
    if len(sys.argv) < 2:
        print("Usage: python analysis_counter.py <txt_folder> [output_file]")
        sys.exit(1)

    txt_folder = sys.argv[1]
    if not os.path.isdir(txt_folder):
        print(f"Fehler: {txt_folder} ist kein gültiger Ordner.")
        sys.exit(1)

    output_file = sys.argv[2] if len(sys.argv) >= 3 else "analysis_counter_output.txt"

    total_files = 0
    file_counts = defaultdict(int)   # Anzahl Dateien mit mind. 1 Keyword pro Kategorie
    keyword_totals = defaultdict(int)  # Gesamtsumme aller Keywords pro Kategorie

    for filename in os.listdir(txt_folder):
        if filename.lower().endswith(".txt"):
            total_files += 1
            file_path = os.path.join(txt_folder, filename)
            counts = parse_analysis_counts(file_path)

            for cat in ["emotion", "picture elements", "atmosphere", "association", "motiv"]:
                if counts[cat] > 0:
                    file_counts[cat] += 1
                keyword_totals[cat] += counts[cat]

    # Ausgabeformat wie gewünscht
    output_lines = []
    output_lines.append(f"Processed {total_files} TXT files.\n")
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

    # Datei speichern
    try:
        with open(output_file, "w", encoding="utf-8") as f:
            f.write("\n".join(output_lines))
        print(f"Output written to {output_file}")
    except Exception as e:
        print(f"Fehler beim Schreiben der Output-Datei: {e}")

    # Auch in der Konsole anzeigen
    print("\n".join(output_lines))


if __name__ == "__main__":
    main()
