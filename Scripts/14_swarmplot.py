#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import re
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt

# fixed order and mapping of categories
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
    Parse each line matching 'X / Y matches in CAT from total …'
    and return a DataFrame with columns: category, matches, total, percent.
    """
    pattern = re.compile(
        r"^(\d+)\s*/\s*(\d+)\s+matches\s+in\s+(.+?)\s+from total",
        re.IGNORECASE
    )
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = pattern.search(line)
            if not m:
                continue
            matches, total = int(m.group(1)), int(m.group(2))
            raw_cat = m.group(3).strip().lower()
            eng_cat = CATEGORY_MAP.get(raw_cat)
            if eng_cat is None or total == 0:
                continue
            records.append({
                "category": eng_cat,
                "matches":  matches,
                "total":    total,
                "percent":  matches / total * 100
            })
    return pd.DataFrame(records)

def plot_multi_swarm(df, categories, models, out_png="swarm_multi.png"):
    """
    Generate a swarm plot:
      - x: category
      - y: percent
      - hue: model
    Adds summary statistics for each model at the bottom.
    """
    sns.set_theme(style="whitegrid")
    plt.figure(figsize=(12, 7))

    sns.swarmplot(
        x="category",
        y="percent",
        hue="model",
        data=df,
        order=categories,
        hue_order=models,
        palette="Set3",
        dodge=True,
        size=3,       # deutlich kleinere Marker
        alpha=0.6     # halb-transparent
    )

    plt.ylim(0, 100)
    plt.xlabel("Category")
    plt.ylabel("Agreement Rate (%)")
    plt.title("Agreement Rates per Category and Model (Swarm Plot)")
    plt.legend(title="Model", bbox_to_anchor=(1.02, 1), loc="upper left")
    plt.tight_layout()
    plt.subplots_adjust(bottom=0.28)

    # build summary strings for each model
    summaries = []
    for model in models:
        sub = df[df["model"] == model]
        agg = (
            sub.groupby("category")
               .agg(matches=("matches","sum"), total=("total","sum"))
               .reindex(index=categories, fill_value=0)
        )
        parts = [
            f"{cat}: {int(r.matches)}/{int(r.total)} = {r.matches/r.total*100:.2f}%"
            for cat, r in agg.iterrows()
        ]
        summaries.append(f"{model}: " + "   ".join(parts))

    summary_text = "\n".join(summaries)
    plt.figtext(
        0.01, 0.01, summary_text,
        ha="left", va="bottom",
        fontsize=9, family="monospace"
    )

    plt.savefig(out_png, dpi=150, bbox_inches="tight")
    print("Plot saved to", os.path.abspath(out_png))
    plt.show()

def main():
    args = sys.argv[1:]
    if len(args) < 4 or len(args) % 2 != 0:
        print(
            "Usage: python 14_swarmplot.py "
            "<file1> <Model1> <file2> <Model2> ... <fileN> <ModelN>"
        )
        sys.exit(1)

    pairs = [(args[i], args[i+1]) for i in range(0, len(args), 2)]
    dfs = []
    model_names = []

    for path, model in pairs:
        if not os.path.exists(path):
            print(f"Error: File not found: {path}")
            sys.exit(1)
        df = parse_file(path)
        if df.empty:
            print(f"Warning: No valid data in {os.path.basename(path)}")
            continue
        df["model"] = model
        dfs.append(df)
        model_names.append(model)
        print(f"Loaded {len(df)} rows from {os.path.basename(path)} as '{model}'")

    if not dfs:
        print("Error: No valid datasets to plot.")
        sys.exit(1)

    df_all = pd.concat(dfs, ignore_index=True)
    plot_multi_swarm(df_all, CATEGORIES, model_names)

if __name__ == "__main__":
    main()
