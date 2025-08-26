#!/usr/bin/env python3
import sys
import os
import subprocess
import logging
import torch
from pathlib import Path
from PIL import Image
from tqdm import tqdm
import types

# ─── 0) Konfiguration ──────────────────────────────────────────────────────────
REPO_URL = "https://github.com/Gen-Verse/MMaDA.git"
REPO_DIR = Path(__file__).parent / "MMaDA"

# ─── 1) Logging ────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-8s %(message)s")
log = logging.getLogger()

# ─── 2) CLI prüfen ─────────────────────────────────────────────────────────────
if len(sys.argv) != 3:
    log.error("Usage: python a1_mmada_direct.py <images_folder> <output_folder>")
    sys.exit(1)
IMG_FOLDER, OUT_FOLDER = Path(sys.argv[1]), Path(sys.argv[2])
OUT_FOLDER.mkdir(exist_ok=True)

# ─── 3) Git-Repo klonen (falls noch nicht da) ──────────────────────────────────
if not REPO_DIR.exists():
    log.info(f"Cloning MMADA repo from {REPO_URL} …")
    subprocess.run(["git", "clone", REPO_URL, str(REPO_DIR)], check=True)

# ─── 4) Flash-Attn-Hack (verhindert GLIBC-Crashes) ─────────────────────────────
import transformers.utils.import_utils as imp
_orig = imp._is_package_available
imp._is_package_available = lambda pkg: False if pkg == "flash_attn" else _orig(pkg)
for m in ("flash_attn", "flash_attn.flash_attn_interface"):
    sys.modules[m] = types.ModuleType(m)

# ─── 5) Python-Pfad adden, damit custom_code & models gefunden werden ─────────
sys.path.insert(0, str(REPO_DIR))

# ─── 6) Device wählen ──────────────────────────────────────────────────────────
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
log.info(f"Using device: {DEVICE}")
if DEVICE == "cuda":
    os.environ["CUDA_VISIBLE_DEVICES"] = "0"

# ─── 7) HF-Imports ─────────────────────────────────────────────────────────────
from transformers import AutoProcessor, AutoModelForVision2Seq

# ─── 8) Processor & Model laden ────────────────────────────────────────────────
log.info("Loading MMADA processor & model from local repo …")
processor = AutoProcessor.from_pretrained(
    str(REPO_DIR),
    trust_remote_code=True,
    local_files_only=True
)
model = AutoModelForVision2Seq.from_pretrained(
    str(REPO_DIR),
    trust_remote_code=True,
    torch_dtype=torch.float16 if DEVICE == "cuda" else torch.float32,
    device_map="auto" if DEVICE=="cuda" else None,
    local_files_only=True
)
model.to(DEVICE).eval()
log.info("Model loaded ✅")

# ─── 9) Bild→Text Funktion ─────────────────────────────────────────────────────
def process_image(img_path: Path):
    img = Image.open(img_path).convert("RGB")
    prompt = "Give a detailed description of the image."
    inputs = processor(images=[img], text=[prompt], return_tensors="pt")
    inputs = {k: v.to(DEVICE) for k, v in inputs.items()}

    with torch.no_grad():
        out_ids = model.generate(
            **inputs,
            max_new_tokens=512,
            temperature=1.0,
            top_p=0.9,
            top_k=50
        )
    caption = processor.batch_decode(out_ids, skip_special_tokens=True)[0]
    log.info(f"{img_path.name} → {caption}")

    fout = OUT_FOLDER / f"{img_path.stem}_output.txt"
    fout.write_text(caption, encoding="utf-8")
    log.info(f"Saved → {fout}")

# ─── 10) Loop über Bilder ───────────────────────────────────────────────────────
if IMG_FOLDER.is_dir():
    imgs = sorted(IMG_FOLDER.glob("*.[jJ][pP][gG]")) + sorted(IMG_FOLDER.glob("*.[pP][nN][gG]"))
    for img in tqdm(imgs, desc="Images"):
        process_image(img)
elif IMG_FOLDER.is_file() and IMG_FOLDER.suffix.lower() in (".jpg", ".jpeg", ".png"):
    process_image(IMG_FOLDER)
else:
    log.error("Invalid input path. Must be file or folder of JPG/PNG images.")
    sys.exit(1)
