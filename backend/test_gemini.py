import google.generativeai as genai
from dotenv import load_dotenv
import os

load_dotenv()

genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

print("🔍 Checking available Gemini models...\n")

try:
    models = genai.list_models()
    print("Available models that support generateContent:")
    for model in models:
        if 'generateContent' in model.supported_generation_methods:
            print(f"  ✅ {model.name}")
    print("\nTry using one of these model names in your app!")
except Exception as e:
    print(f"Error: {e}")