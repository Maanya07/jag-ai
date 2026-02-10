import os
from flask import Flask, session, request, redirect, url_for, jsonify
from flask_session import Session
import msal
import requests
from dotenv import load_dotenv
from pinecone import Pinecone
from sentence_transformers import SentenceTransformer
import google.generativeai as genai
from flask_cors import CORS 

load_dotenv()

app = Flask(__name__)
CORS(app, supports_credentials=True)  # ✅ Added credentials support for sessions

# --- CONFIGURATION ---
app.config["SECRET_KEY"] = "jag_ai_super_secret_key"
app.config["SESSION_TYPE"] = "filesystem"
app.config["SESSION_FILE_DIR"] = "./flask_session_cache"
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_USE_SIGNER"] = True
Session(app)

# --- AI SETUP ---
print("🧠 Loading AI Brains...")
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
pinecone_index = pc.Index("jag-ai-index") 
embed_model = SentenceTransformer('all-MiniLM-L6-v2')

genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
chat_model = genai.GenerativeModel('models/gemini-2.5-flash')  # ✅ Use the model from your test
print("✅ AI Ready with Gemini 2.5 Flash!")

# --- MSAL CONFIG ---
CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")
AUTHORITY = os.getenv("AUTHORITY")
REDIRECT_PATH = os.getenv("REDIRECT_PATH")
SCOPE = os.getenv("SCOPE").split()

def _build_msal_app(cache=None):
    return msal.ConfidentialClientApplication(
        CLIENT_ID, authority=AUTHORITY,
        client_credential=CLIENT_SECRET, token_cache=cache)

@app.route("/")
def index():
    if not session.get("user"):
        return '<a href="/login"><h1>Sign In to Jag AI</h1></a>'
    return f"""
    <h1>🤖 Jag AI Backend</h1>
    <p>Logged in as: <b>{session['user'].get('name')}</b></p>
    <hr>
    <h3><a href="/ingest-emails">📥 Memorize Emails</a></h3>
    <p><i>React frontend at: http://localhost:5173</i></p>
    <p><a href="/logout">Logout</a></p>
    """

@app.route("/login")
def login():
    session.clear()
    flow = _build_msal_app().initiate_auth_code_flow(
        SCOPE, redirect_uri=url_for("authorized", _external=True))
    session["flow"] = flow
    return redirect(flow["auth_uri"])

@app.route("/getAToken")
def authorized():
    try:
        cache = msal.SerializableTokenCache()
        result = _build_msal_app(cache=cache).acquire_token_by_auth_code_flow(
            session.get("flow", {}), request.args)
        if "error" in result:
            return f"Login Failed: {result.get('error_description')}"
        session["user"] = result.get("id_token_claims")
        session["token_cache"] = cache.serialize()
        return redirect(url_for("index"))
    except ValueError:
        return "Login failed."

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/ingest-emails", methods=["GET", "POST"])  # ✅ Support both GET and POST
def ingest_emails():
    if not session.get("token_cache"): 
        if request.is_json:
            return jsonify({"error": "Not authenticated"}), 401
        return redirect(url_for("login"))
    
    try:
        # Get Emails
        cache = msal.SerializableTokenCache()
        cache.deserialize(session["token_cache"])
        msal_app = _build_msal_app(cache=cache)
        accounts = msal_app.get_accounts()
        if not accounts: 
            if request.is_json:
                return jsonify({"error": "No accounts found"}), 401
            return redirect(url_for("login"))
        
        result = msal_app.acquire_token_silent(SCOPE, account=accounts[0])
        if not result or "access_token" not in result:
            if request.is_json:
                return jsonify({"error": "Token acquisition failed"}), 401
            return redirect(url_for("login"))
        
        headers = {'Authorization': 'Bearer ' + result['access_token']}
        response = requests.get(
            'https://graph.microsoft.com/v1.0/me/messages?$top=20', 
            headers=headers)
        
        if response.status_code != 200:
            error_msg = f"Microsoft Graph API error: {response.status_code}"
            if request.is_json:
                return jsonify({"error": error_msg}), response.status_code
            return f"<h1>Error: {response.status_code}</h1>"
        
        emails = response.json().get('value', [])
        
        # Process emails
        vectors = []
        for email in emails:
            subject = email.get('subject', 'No Subject')
            sender = email.get('from', {}).get('emailAddress', {}).get('address', 'Unknown')
            body = email.get('bodyPreview', '')
            received_time = email.get('receivedDateTime', 'Unknown Date')
            
            full_text = f"Date: {received_time}\nFrom: {sender}\nSubject: {subject}\nContent: {body}"
            vector = embed_model.encode(full_text).tolist()
            
            vectors.append({
                "id": email['id'], 
                "values": vector, 
                "metadata": {"text": full_text[:1000]}
            })
        
        # Upload to Pinecone
        if vectors:
            pinecone_index.upsert(vectors=vectors)
            print(f"✅ Ingested {len(vectors)} emails")
        
        # Return response based on request type
        if request.is_json:
            return jsonify({
                "success": True,
                "count": len(emails),
                "message": f"Successfully memorized {len(emails)} emails!"
            })
        
        return f"<h1>✅ Memorized {len(emails)} emails!</h1><a href='/'>Back to Home</a>"
    
    except Exception as e:
        print(f"Error in ingest_emails: {str(e)}")
        if request.is_json:
            return jsonify({"error": str(e)}), 500
        return f"<h1>Error: {str(e)}</h1>"

@app.route("/chat", methods=["POST"])  # ✅ Only POST for API
def chat():
    try:
        # Get query from request
        if request.is_json:
            data = request.get_json()
            user_query = data.get("query", "").strip()
        else:
            user_query = request.form.get("query", "").strip()
        
        if not user_query:
            return jsonify({"error": "No query provided"}), 400
        
        # 1. Search Pinecone
        query_vector = embed_model.encode(user_query).tolist()
        search_results = pinecone_index.query(
            vector=query_vector,
            top_k=3,
            include_metadata=True
        )
        
        # 2. Build Context
        context_text = ""
        sources = []
        matches = search_results.get('matches', [])
        
        if not matches:
            return jsonify({
                "answer": "I couldn't find any relevant emails. Have you ingested your emails yet?",
                "sources": []
            })
        
        for match in matches:
            text = match['metadata']['text']
            context_text += f"- {text}\n\n"
            sources.append({
                "text": text[:200] + "...",
                "score": round(match['score'], 3)
            })
        
        # 3. Ask Gemini
        prompt = f"""You are a helpful personal assistant. Answer the user's question based ONLY on the following emails.
If the answer is not in the emails, say "I couldn't find that information in your recent emails."
Be concise and friendly.

USER QUESTION: {user_query}

RELEVANT EMAILS:
{context_text}

Provide a clear, conversational answer:"""
        
        try:
            model_resp = chat_model.generate_content(prompt)
            ai_response = model_resp.text
        except Exception as e:
            print(f"Gemini error: {str(e)}")
            return jsonify({
                "error": f"AI model error: {str(e)}"
            }), 500
        
        # Return JSON response
        return jsonify({
            "answer": ai_response,
            "sources": sources
        })
    
    except Exception as e:
        print(f"Error in chat: {str(e)}")
        return jsonify({"error": str(e)}), 500

# ✅ Health check endpoint for frontend
@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "ai_loaded": chat_model is not None,
        "pinecone_connected": pinecone_index is not None
    })

if __name__ == "__main__":
    app.run(port=5000, debug=True)