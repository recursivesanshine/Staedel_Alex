#!/usr/bin/env python3
import os
import csv
import sys
import argparse

def parse_args():
    parser = argparse.ArgumentParser(
        description="Zählt CSV-Dateien ohne echte Treffer (alle Werte in 'Anzahl der Ergebnisse' = 0)."
    )
    parser.add_argument(
        "folder",
        help="Pfad zum Ordner mit CSV-Dateien"
    )
    return parser.parse_args()

def is_zero_entries_csv(path):
    """
    Liefert True, wenn in der Datei ab der Zeile 'Kategorie,Anzahl der Ergebnisse'
    ausschließlich Nullen in der zweiten Spalte stehen.
    """
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        # alle Zeilen einlesen und reine Leerzeilen entfernen
        rows = [row for row in reader if any(cell.strip() for cell in row)]

    # Suche nach dem Header der Ergebnisliste
    for idx, row in enumerate(rows):
        if len(row) >= 2 \
           and row[0].strip().lower() == "kategorie" \
           and "anzahl" in row[1].strip().lower():
            # ab der nächsten Zeile die Werte prüfen
            for data_row in rows[idx+1:]:
                try:
                    if int(data_row[1].strip()) > 0:
                        return False
                except (ValueError, IndexError):
                    # Zeile überspringen, wenn sie nicht dem Format entspricht
                    continue
            # alle überprüften Zeilen waren 0 oder ungültig
            return True

    # Wenn kein solcher Header gefunden wurde, ist es keine 0-Eintrags-Datei
    return False

def main():
    args = parse_args()
    folder = args.folder

    if not os.path.isdir(folder):
        print(f"Fehler: '{folder}' ist kein gültiges Verzeichnis.")
        sys.exit(1)

    empty_count = 0
    for root, _, files in os.walk(folder):
        for fname in files:
            if not fname.lower().endswith(".csv"):
                continue
            path = os.path.join(root, fname)
            if is_zero_entries_csv(path):
                empty_count += 1

    print(f"CSV-Dateien mit 0 Einträgen: {empty_count}")

if __name__ == "__main__":
    main()
