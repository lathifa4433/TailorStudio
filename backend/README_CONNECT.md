# Connecting the website to your live CatVTON model

## Every time you get a new Colab link (it changes on every restart)

### Step 1 — find the exact API format (do this first, always)
```
cd backend
python check_api.py https://your-current-link.gradio.live
```
This prints something like:
```
Client.predict() Usage Info
---------------------------
Named API endpoints: 1

 - predict(person_image, garment_image, ...) -> result
    api_name: "/predict"
```
Copy the **exact api_name** and the **exact parameter list** it shows.

### Step 2 — update tryon_demo.py
Open `backend/tryon_demo.py` and edit near the top:
```python
CATVTON_URL = "https://your-current-link.gradio.live"   # <- update this
CATVTON_API_NAME = "/predict"                             # <- match check_api.py
```
Then scroll to `_call_catvton()` and make sure the arguments passed into
`client.predict(...)` match, in the same order, what `check_api.py` printed.
The version shipped here is a reasonable guess at CatVTON's typical demo
signature (person image, garment image, category, steps, guidance scale,
seed) — but every CatVTON deployment can differ slightly, so **always
confirm with check_api.py rather than trusting the guess.**

### Step 3 — install what's needed (once)
```
pip install -r requirements.txt
```

### Step 4 — run it
```
python app.py
```
Then use the website as normal. The first real request will take
1-2 minutes (genuine AI generation on a free GPU) — that's expected.

## Built-in safety net
If CatVTON is unreachable for any reason (Colab stopped, link expired,
wrong api_name), `tryon_demo.py` automatically falls back to the old
placeholder renderer instead of crashing, and prints a clear message
in the terminal explaining why. Check that message first if results
suddenly look like the old blob-blend again — it means the connection
to CatVTON failed, not that something is broken in the website itself.
