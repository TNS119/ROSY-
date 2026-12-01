"""
Diagnostic test script to verify Gemini API Key and Live Model availability.
Usage: python backend/test_key.py [OPTIONAL_KEY_STRING]
"""
import sys
import os
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# Load .env
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from google import genai
from google.genai import types

def run_diagnostic():
    test_key = sys.argv[1] if len(sys.argv) > 1 else os.getenv("GEMINI_API_KEY")
    model_name = os.getenv("LIVE_MODEL", "gemini-3.1-flash-live-preview")

    print("=" * 60)
    print("🔑 ROSY Gemini Key & Live API Diagnostic Tool")
    print("=" * 60)

    if not test_key or test_key.startswith("your_"):
        print("❌ ERROR: No GEMINI_API_KEY provided in .env or arguments.")
        sys.exit(1)

    print(f"Key Prefix: {test_key[:14]}...")
    print(f"Target Live Model: {model_name}")

    client = genai.Client(api_key=test_key)

    print("\n1. Testing standard API handshake...")
    try:
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents="Hello! Return one word: 'Ready'.",
        )
        print(f"✅ Standard API SUCCESS: {resp.text.strip()}")
    except Exception as e:
        print(f"❌ Standard API FAILED: {e}")
        sys.exit(1)

    print("\n2. Testing real-time Gemini Live bidirectional streaming...")
    async def test_live():
        try:
            config = types.LiveConnectConfig(response_modalities=["AUDIO"])
            async with client.aio.live.connect(model=model_name, config=config) as session:
                print("✅ Gemini Live API bidirectional session SUCCESSFUL!")
                print("\n🎉 Your API key and Live model are 100% operational!")
        except Exception as e:
            print(f"❌ Gemini Live API failed: {e}")
            sys.exit(1)

    asyncio.run(test_live())

if __name__ == "__main__":
    run_diagnostic()
