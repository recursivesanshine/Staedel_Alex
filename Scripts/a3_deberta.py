#!/usr/bin/env python3
import os
import sys
import glob
import re
import logging
import pandas as pd
import spacy
from transformers import pipeline, AutoTokenizer, T5ForConditionalGeneration
from tqdm import tqdm  # progress bar

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# Determine which device to use: GPU if available, otherwise CPU.
try:
    import torch
    DEVICE = 0 if torch.cuda.is_available() else -1
except ImportError:
    DEVICE = -1
logger.info(f"Device set to use {'GPU' if DEVICE == 0 else 'CPU'}.")

# Load spaCy English model
try:
    nlp = spacy.load("en_core_web_sm")
except Exception as e:
    logger.error("Please install the spaCy model 'en_core_web_sm' using: python -m spacy download en_core_web_sm")
    sys.exit(1)

# Constants
MODEL_NAME = "t5-large"
MAX_INPUT_TOKENS = 512

# Initialize zero-shot classifier for classifying adjectives.
# Now including candidate labels: Atmosphere, Emotion, Motive, and Association.
# Using Model https://huggingface.co/MoritzLaurer/deberta-v3-large-zeroshot-v2.0
zero_shot_classifier = pipeline(
    "zero-shot-classification",
    model="MoritzLaurer/deberta-v3-large-zeroshot-v2.0", 
    device=DEVICE
)

def remove_leading_articles(text_str: str) -> str:
    """
    Remove any leading article (a, an, or the) from the input text.
    Uses a regex with case-insensitive matching.
    """
    return re.sub(r'^(?:a|an|the)\s+', '', text_str, flags=re.IGNORECASE).strip()

def extract_keywords(text: str) -> dict:
    """
    Process the input text using spaCy and extract candidate keywords in five categories:
      - Atmosphere: adjectives or expressions contributing to a general ambience.
      - Emotion: adjectives or expressions linked to feelings (e.g., modifying "expression", "face", or "mood").
      - Elements: noun chunks (2–3 words) representing components of the picture.
      - Motive: keywords indicating intent, theme, or reasoning.
      - Association: keywords related to connections or relationships.
      
    Returns a dictionary with keys "Atmosphere", "Emotion", "Elements", "Motive", "Association".
    """
    doc = nlp(text)
    
    atmosphere_candidates = set()
    emotion_candidates = set()
    elements_candidates = set()
    motive_candidates = set()
    association_candidates = set()

    # Zero-Shot-Classification Paramters: 
    # https://huggingface.co/docs/transformers/main/main_classes/pipelines#transformers.ZeroShotClassificationPipeline
    hypothesis_template = "This adjective belongs to category {}"
    multi_label = False
    CLASSIFICATION_THRESHOLD = 0.4
    
    # Process adjectives with a dependency heuristic and zero-shot classification
    for token in doc:
        if token.pos_ == "ADJ" and token.is_alpha and not token.is_stop and len(token.lemma_) > 2:
            print("adjektiv: ", token)
            head_text = token.head.text.lower()
            candidate = token.lemma_.lower()
            if head_text in {"expression", "face", "mood"}:
                emotion_candidates.add(candidate)
            else:
                result = zero_shot_classifier(
                    candidate, 
                    ["Atmosphere", "Emotion", "Motive", "Association"],
                    multi_label=multi_label,
                    hypothesis_template=hypothesis_template
                )
                print("Zero-Shot-Classification", result)
                for i, score in enumerate(result["scores"]):
                    if score >= CLASSIFICATION_THRESHOLD:
                        label = result["labels"][i]
                        if label == "Atmosphere":
                            atmosphere_candidates.add(candidate)
                        elif label == "Emotion":
                            emotion_candidates.add(candidate)
                        elif label == "Motive":
                            motive_candidates.add(candidate)
                        elif label == "Association":
                            association_candidates.add(candidate)
    
    for chunk in doc.noun_chunks:
        words = chunk.text.split()
        if 2 <= len(words) <= 3:
            candidate = re.sub(r'[^\w\s]', '', chunk.text).strip().lower()
            candidate = remove_leading_articles(candidate)
            if candidate and len(candidate.split()) <= 3:
                elements_candidates.add(candidate)
                if "reason" in candidate or "intent" in candidate or "motive" in candidate:
                    motive_candidates.add(candidate)
                elif "connection" in candidate or "relation" in candidate or "association" in candidate:
                    association_candidates.add(candidate)
    
    return {
        "Atmosphere": sorted(list(atmosphere_candidates)),
        "Emotion": sorted(list(emotion_candidates)),
        "Elements": sorted(list(elements_candidates)),
        "Motive": sorted(list(motive_candidates)),
        "Association": sorted(list(association_candidates))
    }

class Analyzer:
    def __init__(self):
        self.tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
        self.model = T5ForConditionalGeneration.from_pretrained(MODEL_NAME)
        self.summarizer = pipeline(
            "summarization",
            model=MODEL_NAME,
            tokenizer=MODEL_NAME,
            device=DEVICE
        )
        logger.info(f"{MODEL_NAME} loaded for summarization.")

    def generate_summary(self, text: str) -> str:
        """
        Generate a summary of the input text using T5-large’s summarization pipeline.
        The summary is adjusted to exactly 125 characters (padded or truncated),
        with a dot appended if missing, and enclosed in double quotes.
        """
        clean_text = re.sub(r"[^\w\s\-.,;:'\"]", "", text).strip()
        summary_result = self.summarizer(clean_text, max_length=60, min_length=30)[0]['summary_text']
        if len(summary_result) < 125:
            summary = summary_result.ljust(125)
        else:
            summary = summary_result[:125]
        summary = summary.rstrip()
        if not summary.endswith('.'):
            summary += '.'
        return '"' + summary + '"'

    def generate_analysis(self, text: str) -> str:
        """
        Generate the final analysis output:
          1. A 125-character summary of the input text.
          2. Extract candidate keywords and classify them into:
             - Atmosphere
             - Emotion
             - Elements
             - Motive
             - Association
        """
        summary = self.generate_summary(text)
        keywords = extract_keywords(text)
        atmosphere_str = ", ".join(keywords.get("Atmosphere", [])) or "None"
        emotion_str = ", ".join(keywords.get("Emotion", [])) or "None"
        elements_str = ", ".join(keywords.get("Elements", [])) or "None"
        motive_str = ", ".join(keywords.get("Motive", [])) or "None"
        association_str = ", ".join(keywords.get("Association", [])) or "None"
        
        return (
            f"Summary:\n{summary}\n\n"
            f"**Keywords for Atmosphere:**\n{atmosphere_str}\n\n"
            f"**Keywords for Emotion:**\n{emotion_str}\n\n"
            f"**Elements of the Picture:**\n{elements_str}\n\n"
            f"**Keywords for Motive:**\n{motive_str}\n\n"
            f"**Keywords for Association:**\n{association_str}"
        )

def process_csv_file(csv_path: str, analyzer: Analyzer, output_folder: str):
    """
    Process a CSV file (with a "Description" column) and generate analysis for each row.
    Write the results to an output .txt file in the specified output folder.
    A progress bar shows the progress through the CSV rows.
    """
    try:
        df = pd.read_csv(csv_path)
        output_lines = []
        # Use tqdm to display progress for processing rows
        for idx, row in tqdm(df.iterrows(), total=len(df), desc="Processing CSV rows", unit="row"):
            content = str(row.get("Description", "")).strip()
            if not content:
                logger.warning(f"Skipping empty row {idx+1}")
                continue
            analysis = analyzer.generate_analysis(content)
            output_lines.append(f"Input {idx+1}:\n{content}\n\nOutput:\n{analysis}\n\n{'-' * 40}\n")
        
        output_filename = os.path.splitext(os.path.basename(csv_path))[0] + "_analysis.txt"
        output_file = os.path.join(output_folder, output_filename)
        with open(output_file, "w", encoding="utf-8") as f:
            f.writelines(output_lines)
        logger.info(f"Saved {len(output_lines)} analyses to {output_file}")
    except Exception as e:
        logger.error(f"File processing failed: {e}")

def process_txt_file(txt_path: str, analyzer: Analyzer, output_folder: str):
    """
    Process a .txt file and generate analysis for its content.
    Write the result to an output .txt file in the specified output folder.
    """
    try:
        with open(txt_path, "r", encoding="utf-8") as f:
            content = f.read().strip()
        logger.info(f"Processing file: {txt_path}")
        analysis = analyzer.generate_analysis(content)
        output_filename = os.path.splitext(os.path.basename(txt_path))[0] + "_analysis.txt"
        output_file = os.path.join(output_folder, output_filename)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(f"Input:\n{content}\n\nOutput:\n{analysis}\n\n{'-' * 40}\n")
        logger.info(f"Saved analysis to {output_file}")
    except Exception as e:
        logger.error(f"File processing failed: {e}")

def main():
    # Expecting two arguments: input path and output folder.
    if len(sys.argv) != 3:
        logger.error("Usage: python a3_t5-large-summary-keywordgen.py <input_file_or_directory> <output_folder>")
        sys.exit(1)

    input_path = sys.argv[1]
    output_folder = sys.argv[2]

    # Ensure the output folder exists; if not, create it.
    if not os.path.exists(output_folder):
        try:
            os.makedirs(output_folder)
            logger.info(f"Created output folder: {output_folder}")
        except Exception as e:
            logger.error(f"Failed to create output folder: {e}")
            sys.exit(1)

    analyzer = Analyzer()

    if os.path.isdir(input_path):
        files = glob.glob(os.path.join(input_path, "*"))
        # Use tqdm to show progress for multiple files.
        for file in tqdm(files, desc="Processing files", unit="file"):
            if file.endswith(".csv"):
                process_csv_file(file, analyzer, output_folder)
            elif file.endswith(".txt"):
                process_txt_file(file, analyzer, output_folder)
    elif input_path.endswith(".csv"):
        process_csv_file(input_path, analyzer, output_folder)
    elif input_path.endswith(".txt"):
        process_txt_file(input_path, analyzer, output_folder)
    else:
        logger.error("Unsupported file type. Please provide a .csv or .txt file, or a directory containing them.")

if __name__ == "__main__":
    main()
