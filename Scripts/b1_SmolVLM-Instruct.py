import sys
import os
import torch
from PIL import Image
from tqdm import tqdm  # Für die Fortschrittsanzeige
from transformers import AutoProcessor, AutoModelForVision2Seq
import logging

# Logging einrichten
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Prüfe, ob eine GPU verfügbar ist
device = "cuda" if torch.cuda.is_available() else "cpu"
if device == "cuda":
    os.environ["CUDA_VISIBLE_DEVICES"] = "1"

# Verwende einen Revision-Token, der für dein Setup (GLIBC 2.31) kompatibel ist.
# Hier setzen wir als Beispiel die Revision "44e9715". Bitte prüfe auf der Modellseite,
# ob dieser Commit-Hash (oder ein anderer gültiger Token) verfügbar und geeignet ist.
downgrade_revision = "44e9715"

# Initialisiere Processor und Model mit der angegebenen älteren Revision
try:
    processor = AutoProcessor.from_pretrained("HuggingFaceTB/SmolVLM-Instruct", revision=downgrade_revision)
    model = AutoModelForVision2Seq.from_pretrained(
        "HuggingFaceTB/SmolVLM-Instruct",
        revision=downgrade_revision,
        torch_dtype=torch.float32,
    ).to(device)
except Exception as e:
    logging.error("Error loading model or processor (Revision %s): %s", downgrade_revision, e)
    exit()

# Funktion zur Verarbeitung eines einzelnen Bildes
def process_image(image_path, output_folder):
    try:
        image = Image.open(image_path)
    except Exception as e:
        logging.error("Fehler beim Laden des Bildes: %s", e)
        return

    # Extrahiere den Dateinamen ohne Endung
    image_filename = os.path.splitext(os.path.basename(image_path))[0]

    # Erzeuge die Eingabe-Nachrichten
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

    # Bereite die Eingaben vor
    prompt = processor.apply_chat_template(messages, add_generation_prompt=True)
    inputs = processor(text=prompt, images=[image], return_tensors="pt")
    inputs = inputs.to(device)

    # Generiere den Output
    try:
        generated_ids = model.generate(**inputs, max_new_tokens=500)
        generated_texts = processor.batch_decode(generated_ids, skip_special_tokens=True)
        output_text = generated_texts[0]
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
        logging.error("Usage: python b1_SmolVLM-Instruct.py <image_path_or_folder> <output_folder>")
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
