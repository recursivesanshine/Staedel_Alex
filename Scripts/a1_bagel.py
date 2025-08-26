import sys
import os
import logging
from PIL import Image
from tqdm import tqdm
from transformers import pipeline

# Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(levelname)s — %(message)s")

# 1) Pipeline initialisieren
MODEL_ID = "ByteDance-Seed/BAGEL-7B-MoT"
device = 0 if os.environ.get("CUDA_VISIBLE_DEVICES", None) is not None else -1

logging.info(f"Loading image-to-text pipeline for {MODEL_ID} on device {device}")
pipe = pipeline(
    task="image-to-text",
    model=MODEL_ID,
    trust_remote_code=True,
    device=device
)

# 2) Funktion, um ein Bild zu beschreiben
def process_image(image_path, output_folder):
    name = os.path.splitext(os.path.basename(image_path))[0]
    try:
        img = Image.open(image_path).convert("RGB")
    except Exception as e:
        logging.error("Cannot load %s: %s", image_path, e)
        return

    # Pipeline aufrufen
    try:
        out = pipe(img, max_new_tokens=500)
        desc = out[0]["generated_text"]
        logging.info("%s → %s", name, desc)
    except Exception as e:
        logging.error("Generation failed for %s: %s", name, e)
        return

    # Ergebnis speichern
    os.makedirs(output_folder, exist_ok=True)
    out_file = os.path.join(output_folder, f"{name}_desc.txt")
    try:
        with open(out_file, "w", encoding="utf-8") as f:
            f.write(desc)
        logging.info("Saved: %s", out_file)
    except Exception as e:
        logging.error("Saving failed for %s: %s", name, e)

# 3) CLI-Interface
if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python a1_bagel.py <image_or_folder> <output_folder>", file=sys.stderr)
        sys.exit(1)

    inp, out_dir = sys.argv[1], sys.argv[2]
    if os.path.isdir(inp):
        files = [f for f in os.listdir(inp) if f.lower().endswith((".jpg",".jpeg",".png"))]
        for fn in tqdm(files, desc="Processing"):
            process_image(os.path.join(inp, fn), out_dir)
    else:
        process_image(inp, out_dir)
