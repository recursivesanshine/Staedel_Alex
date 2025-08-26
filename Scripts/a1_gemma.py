import sys
import os
import logging
from PIL import Image
from tqdm import tqdm
import torch
from transformers import AutoProcessor, AutoModelForCausalLM
from huggingface_hub import login

# ———————————————————————————————————————————————
# Settings (hard-coded)
# ———————————————————————————————————————————————
HF_TOKEN = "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"  # HIER DEIN TOKEN EINTRAGEN
MODEL_NAME = "google/gemma-3-12b-pt"
USER_PROMPT = "Give a detailed description of the image."
MAX_TOKENS = 200
TORCH_DTYPE = torch.bfloat16
IMAGE_TOKEN = "<image>"

# ———————————————————————————————————————————————
# Logging konfigurieren
# ———————————————————————————————————————————————
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s • %(levelname)s • %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

# ———————————————————————————————————————————————
# Hugging Face Login
# ———————————————————————————————————————————————
try:
    login(token=HF_TOKEN)
    logging.info("Erfolgreich bei Hugging Face eingeloggt")
except Exception as e:
    logging.error(f"Login fehlgeschlagen: {e}")
    sys.exit(1)

# ———————————————————————————————————————————————
# Device & Modell laden
# ———————————————————————————————————————————————
device = "cuda" if torch.cuda.is_available() else "cpu"
if device == "cuda":
    os.environ["CUDA_VISIBLE_DEVICES"] = "0"

logging.info(f"Lade Gemma 3 Modell auf {device}…")

try:
    # Processor und Modell laden
    processor = AutoProcessor.from_pretrained(
        MODEL_NAME,
        token=HF_TOKEN
    )
    
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_NAME,
        torch_dtype=TORCH_DTYPE,
        device_map="auto",
        token=HF_TOKEN
    ).eval()
    
    logging.info(f"Originale Vokabulargröße: {len(processor.tokenizer)}")
    
    # Token zum Tokenizer hinzufügen falls benötigt
    if IMAGE_TOKEN not in processor.tokenizer.get_vocab():
        logging.info(f"Füge neues Token hinzu: '{IMAGE_TOKEN}'")
        processor.tokenizer.add_tokens([IMAGE_TOKEN])
        model.resize_token_embeddings(len(processor.tokenizer))
        logging.info(f"Neue Vokabulargröße: {len(processor.tokenizer)}")
        
        # Token als speziellen Token markieren
        processor.tokenizer.add_special_tokens({"additional_special_tokens": [IMAGE_TOKEN]})
    else:
        logging.info(f"Token '{IMAGE_TOKEN}' existiert bereits im Vokabular")
    
    # Token-ID für spätere Verwendung speichern
    image_token_id = processor.tokenizer.convert_tokens_to_ids(IMAGE_TOKEN)
    logging.info(f"Token-ID für '{IMAGE_TOKEN}': {image_token_id}")
    
    # Token-Verarbeitung testen
    test_prompt = f"{IMAGE_TOKEN}\n{USER_PROMPT}"
    inputs = processor.tokenizer(test_prompt, return_tensors="pt")
    token_ids = inputs["input_ids"][0].tolist()
    
    if image_token_id in token_ids:
        logging.info("Token wurde erfolgreich verarbeitet!")
    else:
        logging.warning("Token wurde nicht korrekt verarbeitet!")
    
except Exception as e:
    logging.error(f"Fehler beim Laden des Modells: {e}")
    sys.exit(1)

# ———————————————————————————————————————————————
# Funktion zum Verarbeiten eines einzelnen Bildes
# ———————————————————————————————————————————————
def process_image(image_path: str, output_folder: str):
    try:
        img = Image.open(image_path).convert("RGB")
    except Exception as e:
        logging.error(f"Kann Bild nicht öffnen '{image_path}': {e}")
        return

    stem = os.path.splitext(os.path.basename(image_path))[0]

    # Prompt mit Bild-Token erstellen
    text_prompt = f"{IMAGE_TOKEN}\n{USER_PROMPT}"
    
    try:
        # Text tokenisieren (inkl. unseres Tokens)
        text_inputs = processor.tokenizer(
            text_prompt,
            return_tensors="pt",
            padding=True,
            truncation=True
        )
        
        # Bild verarbeiten
        image_inputs = processor.image_processor(
            img,
            return_tensors="pt"
        )
        
        # Zusammenführen der Eingaben
        inputs = {
            "input_ids": text_inputs["input_ids"].to(model.device),
            "attention_mask": text_inputs["attention_mask"].to(model.device),
            "pixel_values": image_inputs["pixel_values"].to(model.device)
        }
        
        # Position des Bild-Tokens finden
        token_positions = torch.where(inputs["input_ids"] == image_token_id)
        
        if len(token_positions[0]) == 0:
            logging.error(f"Bild-Token nicht in Eingabe gefunden für '{stem}'")
            return
            
    except Exception as e:
        logging.error(f"Verarbeitung fehlgeschlagen für '{stem}': {e}")
        return

    # Generierung
    try:
        generated_ids = model.generate(
            **inputs, 
            max_new_tokens=MAX_TOKENS,
            do_sample=True,
            temperature=0.7,
            pad_token_id=processor.tokenizer.eos_token_id
        )
        
        # Dekodieren der generierten IDs
        text = processor.tokenizer.decode(
            generated_ids[0], 
            skip_special_tokens=True
        ).strip()
        
        # Bild-Token aus dem Output entfernen
        text = text.replace(IMAGE_TOKEN, "").strip()
        
        # Log-Ausgabe kürzen
        short_text = text[:60] + "…" if len(text) > 60 else text
        logging.info(f"[{stem}] → {short_text}")
        
    except Exception as e:
        logging.error(f"Generation fehlgeschlagen für '{stem}': {e}")
        return

    # Speichern
    out_path = os.path.join(output_folder, f"{stem}_gemma3.txt")
    try:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text)
        logging.info(f"Gespeichert: {out_path}")
    except Exception as e:
        logging.error(f"Konnte Ausgabedatei nicht schreiben für '{stem}': {e}")

# ———————————————————————————————————————————————
# Main: CLI-Aufruf
# ———————————————————————————————————————————————
if __name__ == "__main__":
    if len(sys.argv) != 3:
        logging.error("Usage: python a1_gemma.py <image_path_or_folder> <output_folder>")
        sys.exit(1)

    input_path, output_folder = sys.argv[1], sys.argv[2]
    os.makedirs(output_folder, exist_ok=True)

    # Einzelbild oder Ordner verarbeiten
    if os.path.isdir(input_path):
        image_paths = [
            os.path.join(input_path, fn)
            for fn in os.listdir(input_path)
            if fn.lower().endswith((".jpg", ".jpeg", ".png"))
        ]
    else:
        image_paths = [input_path]

    if not image_paths:
        logging.error("Keine Bilder gefunden. Bitte Pfad prüfen.")
        sys.exit(1)

    # Verarbeitung mit Fortschrittsanzeige
    for i, path in enumerate(tqdm(image_paths, desc="Verarbeite Bilder", unit="img")):
        try:
            process_image(path, output_folder)
        except KeyboardInterrupt:
            logging.warning("Benutzerabbruch! Beende Programm...")
            sys.exit(1)
        except Exception as e:
            logging.error(f"Fehler bei {path}: {e}")
        
        # GPU-Speicher regelmäßig leeren
        if i > 0 and i % 10 == 0 and torch.cuda.is_available():
            torch.cuda.empty_cache()

    logging.info("Alle Bilder verarbeitet!")