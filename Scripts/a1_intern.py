import os
import sys
import logging
import torch
from PIL import Image
from transformers import AutoProcessor, AutoModelForCausalLM

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

MODEL_ID = "OpenGVLab/InternVL3-14B"
PROMPT   = "Give a detailed description of the image."

# 1) Custom-Processor & Model laden
processor = AutoProcessor.from_pretrained(MODEL_ID, trust_remote_code=True)
model     = AutoModelForCausalLM.from_pretrained(
                MODEL_ID,
                trust_remote_code=True,
                torch_dtype=torch.float16,
                low_cpu_mem_usage=True
            ).to(device)

def process_image(img_path, out_folder):
    # a) Bild öffnen
    try:
        img = Image.open(img_path).convert("RGB")
    except Exception as e:
        logging.error("Load failed %s: %s", img_path, e)
        return

    # b) Processor-Aufruf injiziert Bild-Token und liefert alle Tensoren
    try:
        inputs = processor(
            images=[img],       # oder images=img
            text=PROMPT,
            return_tensors="pt",
            padding="max_length"  # oder True
        )
        # alles auf GPU
        for k, v in inputs.items():
            inputs[k] = v.to(device)

        # c) Generierung
        with torch.no_grad():
            gen_ids = model.generate(**inputs, max_new_tokens=250)

        # d) Decode
        text = processor.batch_decode(gen_ids, skip_special_tokens=True)[0]
        logging.info("OK %s → %s", os.path.basename(img_path), text[:60])
    except Exception:
        logging.exception("Generation failed for %s", img_path)
        return

    # e) in Datei schreiben
    fn = os.path.splitext(os.path.basename(img_path))[0] + "_out.txt"
    out_path = os.path.join(out_folder, fn)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
    logging.info("Saved %s", out_path)

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python a1_intern.py <image_or_folder> <output_folder>")
        sys.exit(1)

    src, dst = sys.argv[1], sys.argv[2]
    os.makedirs(dst, exist_ok=True)

    if os.path.isdir(src):
        imgs = sorted([os.path.join(src, fn)
                       for fn in os.listdir(src)
                       if fn.lower().endswith((".jpg","jpeg","png"))])
    else:
        imgs = [src]

    for img_path in imgs:
        process_image(img_path, dst)
