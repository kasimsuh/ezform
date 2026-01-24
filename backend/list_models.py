# list_models.py
from dotenv import load_dotenv
from pathlib import Path
import os
from google import genai

# load .env from same folder as this file
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

key = os.getenv("GEMINI_API_KEY")
print("Using key present:", bool(key))

client = genai.Client(api_key=key)

try:
    pager = client.models.list()
    print("Iterating models returned by the pager...")
    for m in pager:
        # robust extraction of useful fields
        name = getattr(m, "name", None) or getattr(m, "model", None) or getattr(m, "id", None) or str(m)
        display = getattr(m, "display_name", None) or getattr(m, "title", None)
        # some SDK objects expose supported methods or metadata
        supported = getattr(m, "supported_methods", None) or getattr(m, "capabilities", None) or getattr(m, "methods", None)
        print("MODEL:", name)
        if display:
            print("  display_name:", display)
        if supported:
            print("  supported_methods/capabilities:", supported)
        print("-" * 60)
except Exception as e:
    import traceback
    traceback.print_exc()
    print("Error listing models:", type(e).__name__, str(e)[:500])
