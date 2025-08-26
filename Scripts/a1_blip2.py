import sys
import os
import torch
from PIL import Image
from tqdm import tqdm
from transformers import Blip2Processor, Blip2ForConditionalGeneration
import logging

# Logging konfigurieren
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# GPU-Setup
device = "cuda" if torch.cuda.is_available() else "cpu"
if device == "cuda":
    os.environ["CUDA_VISIBLE_DEVICES"] = "0"  # passe ggf. an

# Processor & XXL-Modell (~11 Mrd. Parameter) laden
try:
    processor = Blip2Processor.from_pretrained("Salesforce/blip2-flan-t5-xxl")
    model = Blip2ForConditionalGeneration.from_pretrained(
        "Salesforce/blip2-flan-t5-xxl",
        torch_dtype=torch.float16,
        device_map="auto",
    )
except Exception as e:
    logging.error(f"Fehler beim Laden von BLIP-2 XXL: {e}")
    sys.exit(1)

def process_image(image_path: str, output_folder: str):
    try:
        image = Image.open(image_path).convert("RGB")
    except Exception as e:
        logging.error(f"Fehler beim Laden des Bildes {image_path}: {e}")
        return

    fname = os.path.splitext(os.path.basename(image_path))[0]
    prompt = "You are a German-speaking image explainer. For each input, provide two to three fluent sentences."

    # 1) Raw-Inputs auf CPU erzeugen
    inputs = processor(images=image, text=prompt, return_tensors="pt")

    # 2) Pixel-Tensor zum Vision-Modul
    vision_dev = next(model.vision_model.parameters()).device
    inputs["pixel_values"] = inputs["pixel_values"].to(vision_dev, non_blocking=True)

    # 3) Text-Tensoren zum Language-Modul
    lm_dev = next(model.language_model.parameters()).device
    for key in ("input_ids", "attention_mask"):
        if key in inputs:
            inputs[key] = inputs[key].to(lm_dev, non_blocking=True)

    # 4) Generierung
    try:
        generated_ids = model.generate(
            **inputs,
            max_new_tokens=500,
            num_beams=3,
            length_penalty=1.0
        )
        text = processor.decode(generated_ids[0], skip_special_tokens=True)
        logging.info("Beschreibung für %s: %s", fname, text)
    except Exception as e:
        logging.error("Fehler bei der Generierung für %s: %s", fname, e)
        return

    # 5) Abspeichern
    out_path = os.path.join(output_folder, f"{fname}_output.txt")
    try:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text)
        logging.info("Output gespeichert: %s", out_path)
    except Exception as e:
        logging.error("Fehler beim Speichern für %s: %s", fname, e)

if __name__ == "__main__":
    if len(sys.argv) != 3:
        logging.error("Usage: python a1_blip2_xxl.py <image_path_or_folder> <output_folder>")
        sys.exit(1)

    inp, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)

    if os.path.isdir(inp):
        files = [
            os.path.join(inp, fn)
            for fn in os.listdir(inp)
            if fn.lower().endswith((".jpg", ".jpeg", ".png"))
        ]
        for path in tqdm(files, desc="Processing images", unit="img"):
            process_image(path, out)
    elif os.path.isfile(inp) and inp.lower().endswith((".jpg", ".jpeg", ".png")):
        process_image(inp, out)
    else:
        logging.error("Ungültiger Pfad – bitte Bild oder Ordner angeben.")
