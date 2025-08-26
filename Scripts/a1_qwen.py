import sys
import os
import torch
from PIL import Image
from tqdm import tqdm  # Für die Progressbar
from transformers import AutoProcessor, AutoModelForVision2Seq
import logging

# Logging einrichten
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Prüfe, ob eine GPU verfügbar ist
device = "cuda" if torch.cuda.is_available() else "cpu"
if device == "cuda":
    os.environ["CUDA_VISIBLE_DEVICES"] = "1"

# Qwen2.5-VL-32B-Instruct (32B multimodal) laden
MODEL_ID = "Qwen/Qwen2.5-VL-32B-Instruct"
try:
    processor = AutoProcessor.from_pretrained(MODEL_ID)
    model = AutoModelForVision2Seq.from_pretrained(
        MODEL_ID,
        torch_dtype=torch.float16 if device=="cuda" else torch.float32,
        trust_remote_code=True
    ).to(device)
    logging.info(f"✅ Modell {MODEL_ID} geladen auf {device}")
except Exception as e:
    logging.error(f"Fehler beim Laden von Qwen Processor/Model: {e}")
    sys.exit(1)

def process_image(image_path, output_folder):
    try:
        image = Image.open(image_path).convert("RGB")
    except Exception as e:
        logging.error(f"Fehler beim Laden des Bildes: {e}")
        return

    image_filename = os.path.splitext(os.path.basename(image_path))[0]
    user_prompt = "Give a detailed description of the image."
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image"},
                {"type": "text", "text": user_prompt}
            ]
        },
    ]

    # Chat-Template mit Bild + Prompt
    prompt = processor.apply_chat_template(messages, add_generation_prompt=True)
    inputs = processor(text=prompt, images=[image], return_tensors="pt", padding=True).to(device)

    try:
        generated_ids = model.generate(**inputs, max_new_tokens=500)
        outputs = processor.batch_decode(generated_ids, skip_special_tokens=True)
        output_text = outputs[0]
        logging.info(f"Generated for {image_filename}: {output_text[:60]}…")
    except Exception as e:
        logging.error(f"Fehler bei der Generierung für {image_filename}: {e}")
        return

    # Speichern
    txt_path = os.path.join(output_folder, f"{image_filename}_output.txt")
    try:
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(output_text)
        logging.info(f"Output in {txt_path} gespeichert")
    except Exception as e:
        logging.error(f"Fehler beim Speichern für {image_filename}: {e}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        logging.error("Usage: python a1_qwen.py <input_image_or_folder> <output_folder>")
        sys.exit(1)

    input_path, output_folder = sys.argv[1], sys.argv[2]
    os.makedirs(output_folder, exist_ok=True)

    if os.path.isdir(input_path):
        images = [
            os.path.join(input_path, f)
            for f in os.listdir(input_path)
            if f.lower().endswith(('.jpg', '.jpeg', '.png'))
        ]
        for img in tqdm(images, desc="Processing images"):
            process_image(img, output_folder)
    elif os.path.isfile(input_path) and input_path.lower().endswith(('.jpg', '.jpeg', '.png')):
        process_image(input_path, output_folder)
    else:
        logging.error("Ungültiger Pfad. Bitte einen Ordner oder eine Bilddatei (.jpg/.png) angeben.")
