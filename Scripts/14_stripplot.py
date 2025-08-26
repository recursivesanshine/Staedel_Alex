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
    "font.size":        26,   # Basis-Schriftgröße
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

def parse_file(path):
    """
    Parst Zeilen 'X / Y matches in CAT from total …' und liefert DataFrame
    mit Spalten category, matches, total, percent.
    """
    pattern = re.compile(
        r"^(\d+)\s*/\s*(\d+)\s+matches\s+in\s+(.+?)\s+from total",
        re.IGNORECASE
    )
    recs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = pattern.search(line)
            if not m:
                continue
            matches, tot = int(m.group(1)), int(m.group(2))
            raw = m.group(3).strip().lower()
            cat = CATEGORY_MAP.get(raw)
            if not cat or tot == 0:
                continue
            recs.append({
                "category": cat,
                "matches":  matches,
                "total":    tot,
                "percent":  matches / tot * 100
            })
    return pd.DataFrame(recs)

def parse_counter_file(path):
    """
    Liest Staedel_counter_output.txt ein und extrahiert
    'Total number of keywords found in each category' als ground-truth.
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

    # fehlende Kategorien mit 0 auffüllen
    for cat in CATEGORIES:
        totals.setdefault(cat, 0)

    if not totals:
        sys.stderr.write(f"[Error] Keine Totals in {path} gefunden.\n")
        sys.exit(1)
    return totals

def plot_multi_strip(df, categories, models, totals, out_png="strip_multi.png"):
    """
    Stripplot mit Jitter (per-Image percent aus df.percent).
    """
    sns.set_theme(style="whitegrid")
    plt.figure(figsize=(22, 14))  # große Figur

    # Stripplot auf Basis der per-Image %-Spalte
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
    plt.ylabel("Recall Agreement Rate (%)", fontsize=28, fontweight="bold")
    plt.title("Agreement Rates per Category and Model", fontsize=30, fontweight="bold")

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
            "Usage: python 14_stripplot.py "
            "<file1> <Model1> <file2> <Model2> <file3> <Model3> <counter_file>"
        )
        sys.exit(1)

    stats   = [(args[0], args[1]), (args[2], args[3]), (args[4], args[5])]
    counter = args[6]

    dfs, models = [], []
    for path, name in stats:
        if not os.path.exists(path):
            print(f"Error: File not found: {path}")
            sys.exit(1)
        df = parse_file(path)
        if df.empty:
            print(f"Warning: Keine Daten in {os.path.basename(path)}")
            continue
        df["model"] = name
        dfs.append(df)
        models.append(name)
        print(f"Loaded {len(df)} rows from {os.path.basename(path)} as '{name}'")

    if not dfs:
        print("Error: No valid datasets to plot.")
        sys.exit(1)

    df_all = pd.concat(dfs, ignore_index=True)
    totals = parse_counter_file(counter)
    plot_multi_strip(df_all, CATEGORIES, models, totals)

if __name__ == "__main__":
    main()
