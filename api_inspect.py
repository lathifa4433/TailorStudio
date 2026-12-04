"""
CatVTON FastAPI wrapper.

Reuses the exact same model initialization as app.py (CatVTONPipeline,
AutoMasker, VaeImageProcessor) and calls the same underlying inference
logic that app.py's submit_function uses - bypassing Gradio entirely.

Run with:
    uvicorn api:app --host 0.0.0.0 --port 8000
"""

import argparse
import io
import os
import sys
import tempfile
from datetime import datetime

# ---------------------------------------------------------------------------
# IMPORTANT: Set HF_HOME to the Z: cache BEFORE any huggingface_hub imports
# so that snapshot_download / model loading uses the already-downloaded models
# rather than trying to re-download to C: (which has no free space).
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_HF_CACHE = os.path.join(_HERE, ".cache", "huggingface")
os.environ.setdefault("HF_HOME", _HF_CACHE)
os.environ.setdefault("HUGGINGFACE_HUB_CACHE", os.path.join(_HF_CACHE, "hub"))
os.environ.setdefault("TRANSFORMERS_CACHE", os.path.join(_HF_CACHE, "hub"))

import numpy as np
import torch
import uvicorn
from diffusers.image_processor import VaeImageProcessor
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from huggingface_hub import snapshot_download
from PIL import Image

# Make sure imports from the CatVTON project root work even when uvicorn is
# launched from a different working directory.
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from model.cloth_masker import AutoMasker, vis_mask
from model.pipeline import CatVTONPipeline
from utils import init_weight_dtype, resize_and_crop, resize_and_padding

# ---------------------------------------------------------------------------
# Parse args - identical defaults to app.py so the same models are loaded.
# ---------------------------------------------------------------------------
def parse_args():
    parser = argparse.ArgumentParser(description="CatVTON FastAPI server")
    parser.add_argument(
        "--base_model_path",
        type=str,
        default="booksforcharlie/stable-diffusion-inpainting",
    )
    parser.add_argument(
        "--resume_path",
        type=str,
        default="zhengchong/CatVTON",
    )
    parser.add_argument(
        "--output_dir",
        type=str,
        default="resource/demo/output",
    )
    parser.add_argument("--width",  type=int, default=768)
    parser.add_argument("--height", type=int, default=1024)
    parser.add_argument("--repaint", action="store_true")
    parser.add_argument("--allow_tf32", action="store_true", default=True)
    parser.add_argument(
        "--mixed_precision",
        type=str,
        default="bf16",
        choices=["no", "fp16", "bf16"],
    )
    # uvicorn passes its own CLI args; ignore unknown ones so argparse does not
    # choke when this module is loaded by uvicorn.
    args, _unknown = parser.parse_known_args()
    return args


args = parse_args()

# ---------------------------------------------------------------------------
# Model initialisation - EXACT same code as app.py (module-level).
# Use local_files_only=True to avoid any network/disk write attempts.
# ---------------------------------------------------------------------------
repo_path = snapshot_download(repo_id=args.resume_path, local_files_only=True)

pipeline = CatVTONPipeline(
    base_ckpt=args.base_model_path,
    attn_ckpt=repo_path,
    attn_ckpt_version="mix",
    weight_dtype=init_weight_dtype(args.mixed_precision),
    use_tf32=args.allow_tf32,
    skip_safety_check=True,
    device="cuda",
)

mask_processor = VaeImageProcessor(
    vae_scale_factor=8,
    do_normalize=False,
    do_binarize=True,
    do_convert_grayscale=True,
)

automasker = AutoMasker(
    densepose_ckpt=os.path.join(repo_path, "DensePose"),
    schp_ckpt=os.path.join(repo_path, "SCHP"),
    device="cuda",
)

# ---------------------------------------------------------------------------
# Helper image-grid utility (same as app.py)
# ---------------------------------------------------------------------------
def image_grid(imgs, rows, cols):
    assert len(imgs) == rows * cols
    w, h = imgs[0].size
    grid = Image.new("RGB", size=(cols * w, rows * h))
    for i, img in enumerate(imgs):
        grid.paste(img, box=(i % cols * w, i // cols * h))
    return grid


# ---------------------------------------------------------------------------
# Core inference - mirrors app.py submit_function but accepts plain PIL Images
# ---------------------------------------------------------------------------
def run_tryon(
    person_pil,
    cloth_pil,
    cloth_type="upper",
    num_inference_steps=50,
    guidance_scale=3.5,
    seed=42,
    mask_pil=None,
):
    person_image = resize_and_crop(person_pil, (args.width, args.height))
    cloth_image  = resize_and_padding(cloth_pil, (args.width, args.height))

    if mask_pil is not None:
        mask = mask_pil.convert("L")
        mask_arr = np.array(mask)
        mask_arr[mask_arr > 0] = 255
        mask = Image.fromarray(mask_arr)
        mask = resize_and_crop(mask, (args.width, args.height))
    else:
        mask = automasker(person_image, cloth_type)["mask"]

    mask = mask_processor.blur(mask, blur_factor=9)

    generator = None
    if seed != -1:
        generator = torch.Generator(device="cuda").manual_seed(seed)

    result_image = pipeline(
        image=person_image,
        condition_image=cloth_image,
        mask=mask,
        num_inference_steps=num_inference_steps,
        guidance_scale=guidance_scale,
        generator=generator,
    )[0]

    tmp_folder = args.output_dir
    date_str = datetime.now().strftime("%Y%m%d%H%M%S")
    save_dir  = os.path.join(tmp_folder, date_str[:8])
    os.makedirs(save_dir, exist_ok=True)
    save_path = os.path.join(save_dir, date_str[8:] + ".png")
    masked_person = vis_mask(person_image, mask)
    image_grid([person_image, masked_person, cloth_image, result_image], 1, 4).save(save_path)

    return result_image, save_path


# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------
app = FastAPI(
    title="CatVTON API",
    description="Virtual try-on inference endpoint backed by CatVTON.",
    version="1.0.0",
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tryon")
async def tryon(
    person_image: UploadFile = File(...),
    cloth_image:  UploadFile = File(...),
    cloth_type:   str  = Form("upper"),
    num_inference_steps: int   = Form(50),
    guidance_scale:      float = Form(3.5),
    seed:                int   = Form(42),
):
    if cloth_type not in ("upper", "lower", "overall"):
        raise HTTPException(
            status_code=422,
            detail=f"cloth_type must be upper/lower/overall, got '{cloth_type}'",
        )

    try:
        person_bytes = await person_image.read()
        cloth_bytes  = await cloth_image.read()
        person_pil = Image.open(io.BytesIO(person_bytes)).convert("RGB")
        cloth_pil  = Image.open(io.BytesIO(cloth_bytes)).convert("RGB")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not decode image: {exc}")

    try:
        result_pil, save_path = run_tryon(
            person_pil=person_pil,
            cloth_pil=cloth_pil,
            cloth_type=cloth_type,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale,
            seed=seed,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Inference error: {exc}")

    os.makedirs(args.output_dir, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(
        suffix=".png", delete=False, dir=args.output_dir
    )
    result_pil.save(tmp.name, format="PNG")
    tmp.close()

    return FileResponse(
        tmp.name,
        media_type="image/png",
        filename="tryon_result.png",
    )


if __name__ == "__main__":
    os.chdir(_HERE)
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=False)
