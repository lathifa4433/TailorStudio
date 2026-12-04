"""
Tailor Studio -- real AI try-on, connected to CatVTON's FastAPI wrapper
=========================================================================
This version talks to a plain FastAPI endpoint (api.py) running on the
college GPU PC, instead of going through gradio_client/the Gradio UI
schema -- much simpler and avoids all the "Too many arguments" /
schema-parsing issues we hit with the Gradio approach.

IMPORTANT -- update this every time:
--------------------------------------------------------------------
1. Make sure the GPU PC is on, Z: drive connected, and api.py is
   running there (uvicorn api:app --host 0.0.0.0 --port 8000).
2. Set CATVTON_API_URL below to http://<gpu-pc-ip>:8000/tryon
   -- find the IP by running `ipconfig` on the GPU PC.
   If your laptop is on the SAME network as that PC, this address
   should stay stable (doesn't expire like the old Colab links did).
--------------------------------------------------------------------
"""
import os
import shutil
import time
import traceback

import requests
from PIL import Image
from fabric_to_shirt import fabric_to_shirt

# ============================================================
# UPDATE THIS to match your GPU PC's address on the college network.
# ============================================================
CATVTON_API_URL = "http://127.0.0.1:8000/tryon"
CATVTON_HEALTH_URL = "http://127.0.0.1:8000/health"

MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 5
REQUEST_TIMEOUT_SECONDS = 180  # generation can take a while

TARGET_SIZE = (768, 1024)


def _resize_to_target(path, out_path, size=TARGET_SIZE):
    img = Image.open(path).convert("RGB")
    
    w, h = img.size
    target_w, target_h = size
    
    # Calculate dimensions that fit within the target box while preserving aspect ratio
    if w / h < target_w / target_h:
        new_h = target_h
        new_w = w * target_h // h
    else:
        new_w = target_w
        new_h = h * target_w // w
        
    img = img.resize((new_w, new_h), Image.LANCZOS)
    
    # Pad the remaining space with white background
    padded_img = Image.new("RGB", size, (255, 255, 255))
    padded_img.paste(img, ((target_w - new_w) // 2, (target_h - new_h) // 2))
    
    padded_img.save(out_path, quality=95)
    return out_path


def _call_catvton_api(person_path, garment_path, out_path):
    """Simple HTTP call to our own FastAPI wrapper -- no gradio_client,
    no schema parsing, just a plain file upload and a file back."""
    with open(person_path, "rb") as pf, open(garment_path, "rb") as gf:
        files = {
            "person_image": ("person.jpg", pf, "image/jpeg"),
            "cloth_image": ("cloth.jpg", gf, "image/jpeg"),
        }
        data = {
            "cloth_type": "upper",
            "num_inference_steps": 50,
            "guidance_scale": 3.5,
            "seed": 42,
        }
        resp = requests.post(
            CATVTON_API_URL,
            files=files,
            data=data,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    resp.raise_for_status()
    with open(out_path, "wb") as f:
        f.write(resp.content)


def run_demo_tryon(photo_path, fabric_path, out_path):
    work_dir = os.path.dirname(out_path) or "."
    shirt_path = os.path.join(work_dir, "_generated_shirt.jpg")
    resized_photo = os.path.join(work_dir, "_resized_photo.jpg")
    resized_shirt = os.path.join(work_dir, "_resized_shirt.jpg")

    fabric_to_shirt(fabric_path, shirt_path)
    _resize_to_target(photo_path, resized_photo)
    _resize_to_target(shirt_path, resized_shirt)

    last_exc = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            _call_catvton_api(resized_photo, resized_shirt, out_path)
            print(f"[tryon_demo] Used real CatVTON API (attempt {attempt}).")
            last_exc = None
            break
        except Exception as exc:
            last_exc = exc
            print(f"[tryon_demo] Attempt {attempt}/{MAX_RETRIES} failed: {exc}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY_SECONDS)

    if last_exc is not None:
        print("=" * 70)
        print("[tryon_demo] CatVTON API call failed -- falling back to the")
        print("placeholder renderer so the website still returns something.")
        print(f"Reason: {last_exc}")
        traceback.print_exc()
        print("Check: is the GPU PC on? Is api.py running there? Is")
        print(f"{CATVTON_API_URL} reachable from this laptop (same network)?")
        print("=" * 70)
        from tryon_demo_placeholder import run_demo_tryon as fallback_tryon
        fallback_tryon(photo_path, fabric_path, out_path)
