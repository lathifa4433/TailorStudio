"""
Run this FIRST, before anything else, whenever you get a new CatVTON
gradio.live link (the link changes every time the Colab notebook restarts).

What it does: connects to your running CatVTON app and asks it directly
for its own API description — the exact endpoint name (api_name) and the
exact order/type of inputs it expects. This avoids guessing, which is
the #1 cause of gradio_client calls failing with confusing errors.

Usage:
    python check_api.py https://your-current-link.gradio.live
"""
import sys
from gradio_client import Client

def main():
    if len(sys.argv) < 2:
        print("Usage: python check_api.py <your gradio.live URL>")
        sys.exit(1)

    url = sys.argv[1]
    print(f"Connecting to {url} ...")
    client = Client(url)

    print("\n" + "=" * 70)
    print("API DESCRIPTION — copy the relevant api_name and parameter")
    print("order from below into CATVTON_API_NAME / the predict() call")
    print("in tryon_demo.py")
    print("=" * 70 + "\n")
    client.view_api(print_info=True)

if __name__ == "__main__":
    main()
