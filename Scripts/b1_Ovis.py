import os
import glob
import sys
import argparse
import logging

import torch
from PIL import Image
from transformers import AutoModelForCausalLM
from tqdm import tqdm  # progress bar

# Logging konfigurieren
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Feste Query; this is no longer input from the command line.
DEFAULT_QUERY = "Give a detailed description of the image."

def load_vlm(device):
    model = AutoModelForCausalLM.from_pretrained(
        "AIDC-AI/Ovis1.6-Gemma2-9B",
        torch_dtype=torch.bfloat16,
        multimodal_max_length=8192,
        trust_remote_code=True
    ).to(device)
    text_tokenizer = model.get_text_tokenizer()
    visual_tokenizer = model.get_visual_tokenizer()

    # Alternative Monkey-Patch: Override _get_hybrid_cache_for_llm to always return an empty cache,
    # bypassing the problematic "batch_size" parameter.
    if hasattr(model, "_get_hybrid_cache_for_llm"):
        logging.info("Overriding _get_hybrid_cache_for_llm to bypass cache creation.")
        model._get_hybrid_cache_for_llm = lambda *args, **kwargs: ()

    return model, text_tokenizer, visual_tokenizer

def ask_vlm_with_image(question, image, model, text_tokenizer, visual_tokenizer, device):
    # Build prompt with an <image> placeholder followed by the question.
    query = f'<image>\n{question}'
    prompt, input_ids, pixel_values = model.preprocess_inputs(query, [image])
    attention_mask = torch.ne(input_ids, text_tokenizer.pad_token_id)
    input_ids = input_ids.unsqueeze(0).to(device=device)
    attention_mask = attention_mask.unsqueeze(0).to(device=device)
    pixel_values = [pixel_values.to(dtype=visual_tokenizer.dtype, device=device)]
    
    with torch.inference_mode():
        gen_kwargs = dict(
            max_new_tokens=1024,
            do_sample=False,
            top_p=None,
            top_k=None,
            temperature=None,
            repetition_penalty=None,
            eos_token_id=model.generation_config.eos_token_id,
            pad_token_id=text_tokenizer.pad_token_id,
            use_cache=True  # Our patch above provides an empty cache.
        )
        output_ids = model.generate(
            input_ids, 
            pixel_values=pixel_values, 
            attention_mask=attention_mask, 
            **gen_kwargs
        )[0]
        out_comment = text_tokenizer.decode(output_ids, skip_special_tokens=True)
    
    return out_comment

def main(input_path, outdir):
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    
    # Check if the input is a directory – if so, process all JPG images.
    if os.path.isdir(input_path):
        image_files = sorted(glob.glob(os.path.join(input_path, "*.jpg")))
    else:
        image_files = [input_path]
    
    # Create the output directory if it doesn't exist. (No additional subfolder is created.)
    os.makedirs(outdir, exist_ok=True)
    
    # Load the VLM (with our monkey-patch)
    model, text_tokenizer, visual_tokenizer = load_vlm(device)
    
    # Use our fixed query.
    query = DEFAULT_QUERY

    # Process images with a progress bar.
    for f in tqdm(image_files, desc="Processing images", unit="image"):
        fn = os.path.splitext(os.path.basename(f))[0]
        image = Image.open(f)
        answer = ask_vlm_with_image(query, image, model, text_tokenizer, visual_tokenizer, device)
        logging.info(f"Antwort für {fn}:")
        logging.info(answer)
        
        # Save the answer as a TXT file directly in the output folder.
        with open(os.path.join(outdir, f"{fn}.txt"), 'w', encoding='utf-8') as out_file:
            out_file.write(answer)

if __name__ == '__main__':
    # Use positional arguments so that the call is:
    # python b1_Ovis.py <image_path_or_folder> <output_folder>
    if len(sys.argv) < 3:
        logging.error("Usage: python b1_Ovis.py <image_path_or_folder> <output_folder>")
        sys.exit(1)
        
    parser = argparse.ArgumentParser(
        description="Ask a question of a Visual Language Model (VLM) for images in a folder or a single image file."
    )
    parser.add_argument("input", type=str,
                        help='Path to an image or folder containing images')
    parser.add_argument("outdir", type=str,
                        help='Output directory for the generated text files')
    args = parser.parse_args()
    
    logging.info(f"Input: {args.input}\nOutput directory: {args.outdir}\nFixed Query: {DEFAULT_QUERY}\n")
    
    main(args.input, args.outdir)
