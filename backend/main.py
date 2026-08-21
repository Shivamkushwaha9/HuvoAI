import os
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any, List
import uuid

# Import agent interface
from backend.agent import process_message, analyze_conversation, get_default_memory

app = FastAPI(title="Northstar Homes AI Conversational Bot")

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory session store
# Structure: { session_id: { "history": [...], "memory": {...} } }
sessions: Dict[str, Dict[str, Any]] = {}

class ChatRequest(BaseModel):
    session_id: str
    message: str
    simulate_booking_failure: bool = False

class ChatResponse(BaseModel):
    reply: str
    memory: Dict[str, Any]
    is_gemini_active: bool

class AnalyticsRequest(BaseModel):
    session_id: str

class ResetRequest(BaseModel):
    session_id: str

@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    session_id = request.session_id
    user_msg = request.message.strip()
    
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id is required")
        
    # Initialize session if not present
    if session_id not in sessions:
        sessions[session_id] = {
            "history": [],
            "memory": get_default_memory()
        }
        
    session = sessions[session_id]
    
    # Process user message
    reply, updated_memory = process_message(
        history=session["history"],
        user_message=user_msg,
        current_memory=session["memory"],
        simulate_booking_failure=request.simulate_booking_failure
    )
    
    # Update history
    session["history"].append({"role": "user", "content": user_msg})
    session["history"].append({"role": "model", "content": reply})
    
    # Update memory
    session["memory"] = updated_memory
    
    is_gemini_active = os.getenv("GEMINI_API_KEY") is not None
    
    return ChatResponse(
        reply=reply,
        memory=updated_memory,
        is_gemini_active=is_gemini_active
    )

@app.get("/api/status")
async def status_endpoint():
    from backend.agent import BASE_DIR
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=BASE_DIR / ".env")
    load_dotenv()
    is_gemini_active = os.getenv("GEMINI_API_KEY") is not None
    return {"is_gemini_active": is_gemini_active}

@app.post("/api/analytics")
async def analytics_endpoint(request: AnalyticsRequest):
    session_id = request.session_id
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
        
    session = sessions[session_id]
    analytics = analyze_conversation(session["history"], session["memory"])
    return {"analytics": analytics}

@app.post("/api/reset")
async def reset_endpoint(request: ResetRequest):
    session_id = request.session_id
    if session_id in sessions:
        sessions[session_id] = {
            "history": [],
            "memory": get_default_memory()
        }
    return {"status": "success"}

# Serve static frontend folder (must be mounted after API routes)
frontend_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
else:
    print(f"Warning: Frontend directory '{frontend_dir}' not found.")
