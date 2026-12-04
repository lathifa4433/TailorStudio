# Fitting Room — Men's Custom-Shirt Virtual Try-On (Phase 1 prototype)

A working website: customer uploads a photo, picks a fabric from the shop's
digital fabric wall, and sees a preview of themselves wearing a shirt in
that fabric.

This matches the confirmed project scope: **photo capture → digital fabric
library → AI overlay onto the shirt region → compare fabrics before
stitching.** No collar/sleeve/button customization in this version.

---

## What's actually in this build

```
tailorstudio/
├── frontend/          the website (HTML/CSS/JS, no framework needed)
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── backend/            Flask API
│   ├── app.py          routes: /api/fabrics, /api/tryon
│   ├── tryon_demo.py    <-- the placeholder try-on (see below)
│   ├── make_fabrics.py  generates the 8 starter fabric swatches
│   └── requirements.txt
└── fabrics/             8 default fabric images (generated, replace with
                         real shop photos any time)
```

## Running it locally

```bash
cd backend
pip install -r requirements.txt
python3 app.py                 # runs on http://localhost:5050

# in a second terminal
cd frontend
python3 -m http.server 8080    # runs on http://localhost:8080
```

Open `http://localhost:8080` in a browser. The frontend talks to the
backend at `http://localhost:5050` by default (see `API_BASE` at the top
of `app.js` — change it if you deploy the backend elsewhere).

To use your own fabrics instead of the generated defaults: drop `.jpg`
files into `/fabrics`, named however you like, and add a friendly label
for each in `FABRIC_LABELS` in `backend/app.py`. No other code changes
needed — the wall and dropdown pick them up automatically.

---

## Important: read this before you demo or submit this

**`tryon_demo.py` is a placeholder, not the real AI model.** It is CPU-only
and needs no downloads, so the whole site runs instantly on a laptop with
no GPU. It works like this:
1. Finds the face with OpenCV's built-in face detector.
2. Guesses a torso box below the face (pure geometry — a rule of thumb,
   not real body understanding).
3. Blends the chosen fabric into that box, using the photo's own
   brightness as shading, so it isn't a flat paste.

This is enough to demonstrate the **full product flow** end-to-end —
upload, pick, preview, compare — but the shirt "shape" is just a soft
oval, not a real garment silhouette, and it won't handle turned poses,
loose clothing, or unusual photos well. Be upfront about this if you're
showing it to reviewers: it proves the architecture works, not the final
visual quality.

## Swapping in the real AI model (next step, not done here)

To get an actually realistic result — a proper shirt shape, correct
folds, shadows, and fit — replace the contents of `tryon_demo.py` with a
call to a real virtual try-on model. Two solid open-source options:

- **CatVTON** — https://github.com/Zheng-Chong/CatVTON — lighter weight,
  reported to run under 8GB VRAM at 1024×768.
- **IDM-VTON** — https://github.com/yisol/IDM-VTON — well documented,
  built around VITON-HD/DressCode.

Why this isn't wired in already:
- Both need a **GPU** to run at usable speed (a free Google Colab or
  Kaggle GPU is enough to start).
- Both download multi-gigabyte model weights from **Hugging Face**,
  which this build environment can't reach.
- **Check the license before using either commercially** — at last
  check IDM-VTON's code/checkpoints are CC BY-NC-SA (non-commercial).
  If this tool is meant for real shop use, confirm current licensing
  terms for whichever model you pick, or budget time to negotiate one.

The swap itself is small in code terms: `run_demo_tryon(photo_path,
fabric_path, out_path)` in `tryon_demo.py` is the only function
`app.py` calls. Keep that same function signature, and replace its
insides with a call to the chosen model's inference script (most of
these repos ship a `python inference.py --person ... --cloth ...
--output ...`-style script you can call, or import directly). Nothing
in the frontend or the rest of the backend needs to change.

One more real gap: these VTON models expect a *garment image* (a photo
of a shirt), not a flat fabric swatch. You'll still need the small
"fabric → simple shirt-shaped image" step described earlier in this
project's planning — even a basic flat shirt template with the fabric
mapped onto it is enough input for these models to work with.

---

## Known limitations of this whole build (not just the demo function)

- No body/pose diversity testing done — only tried on a synthetic test
  image and simple front-facing photos.
- No garment shaping — again, it's a soft region, not a shirt outline.
- No production deployment setup (no HTTPS, no auth, no file cleanup
  for uploaded photos — add these before any public deployment).
- Flask's dev server is used here for simplicity — swap for a real WSGI
  server (gunicorn, etc.) before deploying anywhere real.
