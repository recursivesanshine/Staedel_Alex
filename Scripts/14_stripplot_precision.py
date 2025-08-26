#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import re
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import matplotlib as mpl

# ─── Globale Schriftgrößen ─────────────────────────────────────────────────────
mpl.rcParams.update({
    "font.size":        26,   # Basis
    "axes.titlesize":   30,   # Titel
    "axes.labelsize":   28,   # Achsen
    "xtick.labelsize":  26,   # xtick
    "ytick.labelsize":  26,   # ytick
    "legend.fontsize":  26,   # Legende
})

# feste Reihenfolge und Mapping der Kategorien
CATEGORIES = ["motive", "picture elements", "association", "atmosphere", "emotion"]
CATEGORY_MAP = {
    "motiv":        "motive",
    "bildelemente": "picture elements",
    "assoziation":  "association",
    "atmosphäre":   "atmosphere",
    "emotion":      "emotion"
}

def parse_file_precision(path):
    """
    Parst Zeilen wie:
    15/53 vom LLM generierte Schlüsselwörter in Kategorie Bildelemente.
    und liefert DataFrame mit category, matches, generated, percent.
    """
    pattern = re.compile(
        r"\b(\d+)\s*/\s*(\d+)\s+vom LLM generierte Schlüsselwörter in Kategorie\s+([A-Za-zÄÖÜäöüß ]+)",
        re.IGNORECASE
    )
    recs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = pattern.search(line)
            if not m:
                continue
            matches = int(m.group(1))
            generated_total = int(m.group(2))
            raw_cat = m.group(3).strip().rstrip('.').lower()
            if raw_cat in CATEGORY_MAP:
                cat = CATEGORY_MAP[raw_cat]
            else:
                continue
            percent = (matches / generated_total * 100) if generated_total > 0 else 0.0
            recs.append({
                "category": cat,
                "matches": matches,
                "generated": generated_total,
                "percent": percent
            })
    return pd.DataFrame(recs)

def parse_analysis_counter_file(path):
    """
    Liest analysis_counter_output.txt ein und extrahiert
    'Total number of keywords found in each category' als dict.
    """
    totals = {}
    start = False
    with open(path, 'r', encoding="utf-8") as f:
        for line in f:
            if 'Total number of keywords found in each category' in line:
                start = True
                continue
            if start:
                m = re.match(r'^\s*(.+?):\s*(\d+)', line)
                if m:
                    raw = m.group(1).strip().lower()
                    cnt = int(m.group(2))
                    if raw in CATEGORY_MAP:
                        cat = CATEGORY_MAP[raw]
                    elif raw in CATEGORIES:
                        cat = raw
                    else:
                        continue
                    totals[cat] = cnt
                elif line.strip() == "":
                    break
    for cat in CATEGORIES:
        totals.setdefault(cat, 0)
    if not totals:
        sys.stderr.write(f"[Error] Keine Totals in {path} gefunden.\n")
        sys.exit(1)
    return totals

def plot_multi_strip_precision(df, categories, models, totals, out_png="strip_multi_precision.png"):
    """
    Stripplot für Precision pro Kategorie und Modell.
    """
    sns.set_theme(style="whitegrid")
    plt.figure(figsize=(22, 14))  # große Figur

    sns.stripplot(
        x="category",
        y="percent",
        hue="model",
        data=df,
        order=categories,
        hue_order=models,
        palette="tab10",
        dodge=True,
        jitter=0.25,
        size=7,   # Punkte größer
        alpha=0.8
    )

    plt.ylim(0, 100)
    plt.xlabel("Category", fontsize=28, fontweight="bold")
    plt.ylabel("Precision (%)", fontsize=28, fontweight="bold")
    plt.title("Precision per Category and Model", fontsize=30, fontweight="bold")

    # Legende unten, horizontal
    plt.legend(
        title="Model",
        title_fontsize=28,
        fontsize=26,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),  # unterhalb des Charts
        ncol=len(models)              # alle Modelle nebeneinander
    )

    plt.xticks(fontsize=26, fontweight="bold")
    plt.yticks(fontsize=26, fontweight="bold")

    plt.tight_layout()

    plt.savefig(out_png, dpi=150, bbox_inches="tight")
    print("Plot saved to", os.path.abspath(out_png))
    plt.show()

def main():
    args = sys.argv[1:]
    if len(args) != 7:
        print(
            "Usage: python 14_stripplot_precision.py "
            "<file1> <Model1> <file2> <Model2> <file3> <Model3> <analysis_counter_output>"
        )
        sys.exit(1)

    stats   = [(args[0], args[1]), (args[2], args[3]), (args[4], args[5])]
    counter = args[6]

    dfs, models = [], []
    for path, name in stats:
        if not os.path.exists(path):
            print(f"Error: File not found: {path}")
            sys.exit(1)
        df = parse_file_precision(path)
        if df.empty:
            print(f"Warning: Keine Precision-Daten in {os.path.basename(path)}")
            continue
        df["model"] = name
        dfs.append(df)
        models.append(name)
        print(f"Loaded {len(df)} rows from {os.path.basename(path)} as '{name}'")

    if not dfs:
        print("Error: No valid datasets to plot.")
        sys.exit(1)

    df_all = pd.concat(dfs, ignore_index=True)
    totals = parse_analysis_counter_file(counter)
    plot_multi_strip_precision(df_all, CATEGORIES, models, totals)

if __name__ == "__main__":
    main()
