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

# Initialisiere Processor und Model
try:
    processor = AutoProcessor.from_pretrained(
        "Gen-Verse/MMaDA-8B-Base",
        trust_remote_code=True
    )
    model = AutoModelForVision2Seq.from_pretrained(
        "Gen-Verse/MMaDA-8B-Base",
        torch_dtype=torch.float16,
        trust_remote_code=True,
    ).to(device)
except Exception as e:
    logging.error(f"Error loading model or processor: {e}")
    exit()

# Funktion zur Verarbeitung eines einzelnen Bildes
def process_image(image_path, output_folder):
    try:
        image = Image.open(image_path).convert("RGB")
    except Exception as e:
        logging.error(f"Fehler beim Laden des Bildes: {e}")
        return

    # Extrahiere den Dateinamen ohne Endung
    image_filename = os.path.splitext(os.path.basename(image_path))[0]

    # Erzeuge die Eingabe-Nachrichten
    user_prompt = "<s>### Human: Could you please give a detailed description of this image?\n### Assistant:"
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image"},
                {"type": "text", "text": user_prompt}
            ]
        },
    ]

    # Bereite die Eingaben vor
    prompt = processor.apply_chat_template(messages, add_generation_prompt=True)
    inputs = processor(text=prompt, images=[image], return_tensors="pt", padding=True)
    inputs = inputs.to(device)

    # Generiere den Output
    try:
        with torch.no_grad(), torch.cuda.amp.autocast(enabled=(device=="cuda")):
            generated_ids = model.generate(
                **inputs,
                max_new_tokens=500,
                temperature=0.7,
                top_p=0.9,
                do_sample=True,
            )
        generated_texts = processor.batch_decode(generated_ids, skip_special_tokens=True)
        output_text = generated_texts[0].split("</s>")[0].strip()
        logging.info("Generated Text for %s: %s", image_filename, output_text)
    except Exception as e:
        logging.error("Fehler bei der Textgenerierung für %s: %s", image_filename, e)
        return

    # Speichere den Output in einer Textdatei im angegebenen Ausgabeordner
    txt_file_path = os.path.join(output_folder, f"{image_filename}_output.txt")
    try:
        with open(txt_file_path, mode='w', encoding='utf-8') as file:
            file.write(output_text)
        logging.info("Output erfolgreich in %s gespeichert", txt_file_path)
    except Exception as e:
        logging.error("Fehler beim Speichern des Outputs in TXT-Datei für %s: %s", image_filename, e)

if __name__ == "__main__":
    # Überprüfe, ob genau zwei Eingabeparameter übergeben wurden:
    # (1) Pfad zu einem Bild oder Bildordner, (2) Pfad zum Ausgabeordner
    if len(sys.argv) != 3:
        logging.error("Usage: python a1_mmada.py <image_path_or_folder> <output_folder>")
        sys.exit(1)
    
    input_path = sys.argv[1]
    output_folder = sys.argv[2]
    
    # Falls der Ausgabeordner nicht existiert, lege ihn an.
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
        logging.info("Ausgabeordner '%s' wurde erstellt.", output_folder)
    
    if os.path.isdir(input_path):
        # Verarbeite alle Bilddateien im angegebenen Ordner mit Fortschrittsanzeige
        image_paths = [
            os.path.join(input_path, file)
            for file in os.listdir(input_path)
            if file.lower().endswith(('.jpg', '.jpeg', '.png'))
        ]
        for image_path in tqdm(image_paths, desc="Processing images", unit="image"):
            process_image(image_path, output_folder)
    elif os.path.isfile(input_path) and input_path.lower().endswith(('.jpg', '.jpeg', '.png')):
        # Verarbeite eine einzelne Bilddatei
        process_image(input_path, output_folder)
    else:
        logging.error("Ungültiger Eingabepfad. Bitte gib einen Pfad zu einem Ordner oder einer Bilddatei an.")
