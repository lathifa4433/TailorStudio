"""
Tailor Studio — backend
========================
Two responsibilities:
  1. Serve the fabric library (GET /api/fabrics)
  2. Take a customer photo + a chosen fabric and return a shirt preview
     (POST /api/tryon)

IMPORTANT — read this before you demo it:
------------------------------------------
`tryon_demo.py` is a *CPU-only, offline, placeholder* try-on. It roughly
finds the torso under the detected face and blends the fabric texture
into that region. It runs anywhere, instantly, with no GPU and no model
downloads — good enough to demo the full app flow end-to-end.

It is NOT the real virtual try-on model. For a realistic, garment-shaped,
properly-fitted result (folds, shadows, correct boundaries) you need to
swap in an actual VTON model — see "Swapping in the real AI model" in
README.md. That step needs a GPU (a free Colab/Kaggle GPU is enough to
start) and downloads model weights from Hugging Face, which is why it
isn't wired in by default here.
"""
import io
import json
import os
import re
import uuid
import threading
from flask import Flask, request, jsonify, send_file, send_from_directory, Response, stream_with_context
from flask_cors import CORS
from PIL import Image, ImageOps

from tryon_demo import run_demo_tryon

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "..", "frontend")
FABRIC_DIR = os.path.join(BASE_DIR, "..", "fabrics")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
CUSTOM_FABRIC_DIR = os.path.join(UPLOAD_DIR, "fabrics")
MANAGED_FABRIC_DIR = os.path.join(BASE_DIR, "managed_fabrics")
FABRIC_METADATA_FILE = os.path.join(MANAGED_FABRIC_DIR, "fabrics_metadata.json")
RESULT_DIR = os.path.join(BASE_DIR, "results")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(CUSTOM_FABRIC_DIR, exist_ok=True)
os.makedirs(MANAGED_FABRIC_DIR, exist_ok=True)
os.makedirs(RESULT_DIR, exist_ok=True)

ALLOWED_FABRIC_EXTS = {".png", ".jpg", ".jpeg"}
MAX_FABRIC_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_FABRIC_DIM = 800
_FABRIC_STORE_LOCK = threading.Lock()

app = Flask(__name__)
CORS(app)

FABRIC_LABELS = {
    "fabric_01_white_cotton.jpg": "White Cotton",
    "fabric_02_navy_cotton.jpg": "Navy Cotton",
    "fabric_03_brick_red.jpg": "Brick Red",
    "fabric_04_blue_check.jpg": "Blue Check",
    "fabric_05_gingham.jpg": "Red Gingham",
    "fabric_06_pinstripe.jpg": "Navy Pinstripe",
    "fabric_07_broad_stripe.jpg": "Sage Broad Stripe",
    "fabric_08_herringbone_tweed.jpg": "Herringbone Tweed",
}


def _builtin_fabric_entries():
    entries = []
    for fname in sorted(os.listdir(FABRIC_DIR)):
        if fname.lower().endswith((".jpg", ".jpeg", ".png")):
            fid = fname.rsplit(".", 1)[0]
            entries.append({
                "id": fid,
                "label": FABRIC_LABELS.get(fname, fid.replace("_", " ").title()),
                "description": "",
                "filename": fname,
                "storage": "builtin",
                "is_builtin": True,
            })
    return entries


def _read_store_unlocked():
    if os.path.isfile(FABRIC_METADATA_FILE):
        with open(FABRIC_METADATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return _builtin_fabric_entries()


def _write_fabric_store_unlocked(entries):
    tmp_path = FABRIC_METADATA_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)
    os.replace(tmp_path, FABRIC_METADATA_FILE)


def _load_fabric_store():
    with _FABRIC_STORE_LOCK:
        existed = os.path.isfile(FABRIC_METADATA_FILE)
        entries = _read_store_unlocked()
        if not existed:
            _write_fabric_store_unlocked(entries)
            return entries

        # Ensure all 8 original predefined fabrics stay registered even if added later
        existing_ids = {item.get("id") for item in entries}
        changed = False
        for builtin in _builtin_fabric_entries():
            if builtin["id"] not in existing_ids:
                entries.append(builtin)
                changed = True
        if changed:
            _write_fabric_store_unlocked(entries)
        return entries


def _fabric_image_path(entry) -> str:
    if entry.get("storage") == "managed":
        return os.path.join(MANAGED_FABRIC_DIR, entry["filename"])
    return os.path.join(FABRIC_DIR, entry["filename"])


def _fabric_public_payload(entry):
    if entry.get("storage") == "managed":
        image_url = f"/managed-fabrics/{entry['filename']}"
    else:
        image_url = f"/fabrics/{entry['filename']}"
    return {
        "id": entry["id"],
        "label": entry["label"],
        "description": entry.get("description", ""),
        "image_url": image_url,
        "filename": entry["filename"],
        "is_builtin": bool(entry.get("is_builtin", False)),
    }


@app.get("/")
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.get("/<path:filename>")
def static_files(filename):
    # Serve frontend static assets (styles.css, app.js, etc.)
    return send_from_directory(FRONTEND_DIR, filename)


@app.get("/api/fabrics")
def list_fabrics():
    entries = _load_fabric_store()
    return jsonify([_fabric_public_payload(e) for e in entries])


@app.post("/api/fabrics")
def add_fabric():
    label = (request.form.get("label") or "").strip()
    description = (request.form.get("description") or "").strip()[:140]
    if not label:
        return jsonify({"error": "Please enter a fabric name."}), 400
    if len(label) > 60:
        return jsonify({"error": "Fabric name must be 60 characters or fewer."}), 400

    image_file = request.files.get("image")
    if not image_file or not image_file.filename:
        return jsonify({"error": "Please upload a fabric image."}), 400

    try:
        saved_path = _save_validated_fabric(image_file, dest_dir=MANAGED_FABRIC_DIR, prefix="owner")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    saved_filename = os.path.basename(saved_path)
    new_entry = {
        "id": f"owner_{uuid.uuid4().hex[:10]}",
        "label": label,
        "description": description,
        "filename": saved_filename,
        "storage": "managed",
        "is_builtin": False,
    }

    with _FABRIC_STORE_LOCK:
        entries = _read_store_unlocked()
        entries.append(new_entry)
        _write_fabric_store_unlocked(entries)

    return jsonify(_fabric_public_payload(new_entry)), 201


@app.put("/api/fabrics/<fabric_id>")
def update_fabric(fabric_id):
    label = (request.form.get("label") or "").strip()
    description = (request.form.get("description") or "").strip()[:140]
    if not label:
        return jsonify({"error": "Fabric name cannot be empty."}), 400
    if len(label) > 60:
        return jsonify({"error": "Fabric name must be 60 characters or fewer."}), 400

    image_file = request.files.get("image")
    new_filename = None
    if image_file and image_file.filename:
        try:
            saved_path = _save_validated_fabric(image_file, dest_dir=MANAGED_FABRIC_DIR, prefix="managed")
            new_filename = os.path.basename(saved_path)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    old_managed_file = None
    updated_entry = None
    with _FABRIC_STORE_LOCK:
        entries = _read_store_unlocked()
        for entry in entries:
            if entry.get("id") == fabric_id:
                entry["label"] = label
                entry["description"] = description
                if new_filename:
                    if entry.get("storage") == "managed" and entry.get("filename"):
                        old_managed_file = entry["filename"]
                    entry["filename"] = new_filename
                    entry["storage"] = "managed"
                updated_entry = entry
                break
        if updated_entry is None:
            if new_filename:
                fp = os.path.join(MANAGED_FABRIC_DIR, new_filename)
                if os.path.isfile(fp):
                    os.remove(fp)
            return jsonify({"error": "Fabric not found."}), 404
        _write_fabric_store_unlocked(entries)

    if old_managed_file and old_managed_file != new_filename:
        old_path = os.path.join(MANAGED_FABRIC_DIR, old_managed_file)
        if os.path.isfile(old_path):
            os.remove(old_path)

    return jsonify(_fabric_public_payload(updated_entry))


@app.delete("/api/fabrics/<fabric_id>")
def delete_fabric(fabric_id):
    deleted_managed_file = None
    with _FABRIC_STORE_LOCK:
        entries = _read_store_unlocked()
        target_idx = None
        for idx, entry in enumerate(entries):
            if entry.get("id") == fabric_id:
                target_idx = idx
                break
        if target_idx is None:
            return jsonify({"error": "Fabric not found."}), 404
        target = entries[target_idx]
        if target.get("is_builtin"):
            return jsonify({"error": "Original predefined fabrics are protected and cannot be deleted."}), 400
        if target.get("storage") == "managed" and target.get("filename"):
            deleted_managed_file = target["filename"]
        entries.pop(target_idx)
        _write_fabric_store_unlocked(entries)

    if deleted_managed_file:
        fp = os.path.join(MANAGED_FABRIC_DIR, deleted_managed_file)
        if os.path.isfile(fp):
            os.remove(fp)

    return jsonify({"deleted": fabric_id})


@app.get("/fabrics/<path:filename>")
def serve_fabric(filename):
    return send_from_directory(FABRIC_DIR, filename)


@app.get("/managed-fabrics/<path:filename>")
def serve_managed_fabric(filename):
    return send_from_directory(MANAGED_FABRIC_DIR, filename)


@app.get("/results/<path:filename>")
def serve_result(filename):
    return send_from_directory(RESULT_DIR, filename)


def _build_download_name(fabric_id: str, ext: str) -> str:
    label = None
    if fabric_id:
        for entry in _load_fabric_store():
            if entry.get("id") == fabric_id:
                label = entry.get("label")
                break
        if not label:
            for fname, friendly in FABRIC_LABELS.items():
                if fname.rsplit(".", 1)[0] == fabric_id:
                    label = friendly
                    break
    raw = label or fabric_id or "result"
    slug = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-") or "result"
    return f"tailorstudio-{slug}-tryon.{ext}"


@app.get("/api/download/<filename>")
def download_result(filename):
    fmt = (request.args.get("format") or "png").strip().lower()
    if fmt == "jpeg":
        fmt = "jpg"
    if fmt not in ("png", "jpg"):
        return jsonify({"error": "Unsupported format. Use png or jpg."}), 400

    safe_name = os.path.basename(filename)
    if not safe_name or safe_name != filename:
        return jsonify({"error": "Invalid filename"}), 400

    result_dir_real = os.path.realpath(RESULT_DIR)
    file_path = os.path.realpath(os.path.join(result_dir_real, safe_name))
    if not file_path.startswith(result_dir_real + os.sep) or not os.path.isfile(file_path):
        return jsonify({"error": "Result image not found"}), 404

    fabric_id = (request.args.get("fabric") or "").strip()
    download_name = _build_download_name(fabric_id, fmt)

    buf = io.BytesIO()
    with Image.open(file_path) as img:
        if fmt == "png":
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")
            img.save(buf, format="PNG")
            mimetype = "image/png"
        else:
            if img.mode != "RGB":
                img = img.convert("RGB")
            img.save(buf, format="JPEG", quality=95, subsampling=0)
            mimetype = "image/jpeg"

    buf.seek(0)
    return send_file(
        buf,
        mimetype=mimetype,
        as_attachment=True,
        download_name=download_name,
    )


def _save_validated_fabric(file_storage, dest_dir=CUSTOM_FABRIC_DIR, prefix="custom") -> str:
    ext = os.path.splitext(file_storage.filename or "")[1].lower()
    mimetype = (file_storage.mimetype or "").lower()
    if ext not in ALLOWED_FABRIC_EXTS:
        if not ext and mimetype in ("image/png", "image/jpeg"):
            ext = ".png" if mimetype == "image/png" else ".jpg"
        else:
            raise ValueError("Unsupported fabric image format. Please upload a PNG, JPG, or JPEG image.")

    raw = file_storage.read(MAX_FABRIC_BYTES + 1)
    if not raw:
        raise ValueError("Uploaded fabric image is empty.")
    if len(raw) > MAX_FABRIC_BYTES:
        raise ValueError("Uploaded fabric image exceeds the 10 MB size limit.")

    try:
        with Image.open(io.BytesIO(raw)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img)
            if img.width < 16 or img.height < 16:
                raise ValueError("Uploaded fabric image is too small (minimum 16x16 pixels).")
            if img.mode != "RGB":
                img = img.convert("RGB")
            if img.width > MAX_FABRIC_DIM or img.height > MAX_FABRIC_DIM:
                img.thumbnail((MAX_FABRIC_DIM, MAX_FABRIC_DIM), Image.LANCZOS)

            save_ext = ".png" if ext == ".png" else ".jpg"
            out_name = f"{prefix}_{uuid.uuid4().hex}{save_ext}"
            out_path = os.path.join(dest_dir, out_name)
            if save_ext == ".png":
                img.save(out_path, format="PNG")
            else:
                img.save(out_path, format="JPEG", quality=95)
            return out_path
    except ValueError:
        raise
    except Exception:
        raise ValueError("Uploaded fabric file is corrupted or not a valid image.")


@app.post("/api/tryon")
def tryon():
    if "photo" not in request.files or not request.files["photo"].filename:
        return jsonify({"error": "No photo uploaded"}), 400

    custom_fabric = request.files.get("custom_fabric")
    if custom_fabric and custom_fabric.filename:
        try:
            fabric_path = _save_validated_fabric(custom_fabric)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
    else:
        fabric_id = request.form.get("fabric_id")
        if not fabric_id:
            return jsonify({"error": "No fabric_id or custom fabric provided"}), 400

        matched = None
        for entry in _load_fabric_store():
            if entry.get("id") == fabric_id:
                matched = entry
                break
        if not matched:
            return jsonify({"error": "Unknown fabric_id"}), 404
        fabric_path = _fabric_image_path(matched)
        if not os.path.isfile(fabric_path):
            return jsonify({"error": "Fabric image file not found"}), 404

    photo = request.files["photo"]
    photo_path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex}.jpg")
    photo.save(photo_path)

    result_name = f"{uuid.uuid4().hex}.jpg"
    result_path = os.path.join(RESULT_DIR, result_name)

    # Run inference in a background thread so we can stream keep-alive bytes
    # to Cloudflare while CatVTON processes (prevents the 100-second tunnel timeout).
    result_holder = {"url": None, "error": None}
    done_event = threading.Event()

    def _run():
        try:
            run_demo_tryon(photo_path, fabric_path, result_path)
            result_holder["url"] = f"/results/{result_name}"
        except Exception as exc:
            result_holder["error"] = str(exc)
        finally:
            done_event.set()

    threading.Thread(target=_run, daemon=True).start()

    def _generate():
        # Send a space every 5 seconds while waiting — Cloudflare sees activity
        # and resets its idle timer, preventing the 100-second upstream timeout.
        # JSON.parse() on the frontend ignores leading/trailing whitespace.
        while not done_event.wait(timeout=5):
            yield " "
        if result_holder["error"]:
            yield json.dumps({"error": f"Could not process photo: {result_holder['error']}"})
        else:
            yield json.dumps({
                "result_url": result_holder["url"],
                "result_filename": result_name,
            })

    return Response(
        stream_with_context(_generate()),
        content_type="application/json",
        status=200,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=True)
