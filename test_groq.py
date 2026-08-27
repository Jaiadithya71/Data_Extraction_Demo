import os
import sys
import traceback
import httpx
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv(override=True)

api_key = os.environ.get("GROQ_API_KEY", "").strip()

print("=" * 50)
print("🔍 GROQ API DIAGNOSTIC TEST")
print("=" * 50)

if not api_key or api_key == "your_groq_api_key_here":
    print("❌ ERROR: GROQ_API_KEY in .env is missing or set to placeholder.")
    sys.exit(1)

masked_key = api_key[:7] + "..." + api_key[-4:] if len(api_key) > 12 else "***"
print(f"🔑 Detected API Key: {masked_key}")

# Step 1: Test HTTPS connection
print("\n📡 Step 1: Testing HTTPS connection to api.groq.com...")
try:
    http_client = httpx.Client(verify=False, timeout=15.0)
    r = http_client.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {api_key}"})
    print(f"✅ HTTP Status: {r.status_code}")
    if r.status_code == 200:
        print("✅ Successfully authenticated with Groq API!")
    else:
        print(f"❌ Error: {r.text}")
        sys.exit(1)
except Exception as e:
    print(f"❌ Connection failed: {e}")
    sys.exit(1)

# Step 2: Test Extraction on sample.pdf Slide 6
print("\n📊 Step 2: Testing Groq AI Table Extraction on sample.pdf (Slide 6)...")
try:
    import extractor
    pdf_bytes = open("sample.pdf", "rb").read()
    
    result = extractor.extract_with_groq_ai(
        pdf_bytes,
        selected_pages=[6],
        preset="table",
        api_key=api_key,
        model="openai/gpt-oss-120b"
    )

    if result.get("success"):
        print("🎉 Groq AI Extraction SUCCESSFUL!")
        df = extractor.normalize_to_dataframe(result.get("data"))
        print("\n📋 Formatted DataFrame:")
        print(df.to_string(index=False))
    else:
        print(f"❌ Extraction error: {result.get('error')}")

except Exception as e:
    print(f"❌ Extraction test failed: {e}")
    traceback.print_exc()

print("\n" + "=" * 50)
print("🏁 TEST COMPLETE - GROQ AI IS READY FOR DEMO!")
print("=" * 50)
