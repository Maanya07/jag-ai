import os
import time
from pinecone import Pinecone, ServerlessSpec
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

# 1. Load the keys
load_dotenv()
api_key = os.getenv("PINECONE_API_KEY")

if not api_key:
    print("❌ Error: PINECONE_API_KEY not found in .env file!")
    exit()

print("✅ Found API Key.")

# 2. Connect to Pinecone
pc = Pinecone(api_key=api_key)
index_name = "jag-ai-index"

# 3. Check if the index exists, if not, create it
existing_indexes = pc.list_indexes().names()

if index_name not in existing_indexes:
    print(f"📦 Creating new index: {index_name}...")
    pc.create_index(
        name=index_name,
        dimension=384, # The "size" of the AI thoughts (for MiniLM model)
        metric="cosine", # How we measure similarity
        spec=ServerlessSpec(cloud="aws", region="us-east-1") # Free tier settings
    )
    # Wait for it to be ready
    while not pc.describe_index(index_name).status["ready"]:
        time.sleep(1)
    print("✅ Index created successfully!")
else:
    print(f"✅ Index '{index_name}' already exists.")

# 4. Test the AI Model (The "Brain")
print("🧠 Loading AI Model (this might take a moment)...")
model = SentenceTransformer('all-MiniLM-L6-v2')

test_sentence = "This is a test email about a meeting."
vector = model.encode(test_sentence)

print(f"✅ Success! Turned text into a list of {len(vector)} numbers.")
print("🚀 Phase 2 Setup Complete: Database and AI Brain are ready.")