# Northstar Homes | AI Sales Agent Conversational Bot

This is a clean, single-page application (SPA) dashboard and FastAPI backend featuring "Alia", the AI Sales Assistant representing **Northstar Homes** for the luxury residential project **"Northstar One"** in Sector 79, Gurugram.

The solution operates in two modes:
1. **Gemini Live Mode**: (Recommended) When `GEMINI_API_KEY` is provided, it calls the Gemini 2.5 Flash model directly, using the system prompt and history to engage in natural dialogue, while performing structured data extraction and post-conversation analytics.
2. **Conversational Simulator Mode**: When no API key is set, a smart, rule-based simulator acts on the prompt rules. It supports bilingual conversation (English/Hindi/Hinglish), budget qualification, objection handling, booking site visits, booking failure simulations, DND logging, and escalation.

---

## 🚀 How to Run the Bot

### 1. Install Dependencies
Make sure you have Python 3.8+ installed. In your terminal, run:
```bash
pip install fastapi uvicorn google-generativeai python-dotenv
```

### 2. Configure Gemini API Key (Optional)
To test the real LLM conversation quality:
1. Create a `.env` file in the `backend/` directory (or workspace root).
2. Add your Gemini API key:
   ```env
   GEMINI_API_KEY=AIzaSyYourKeyHere...
   ```
*(If no key is configured, the bot will automatically fall back to the smart simulator, displaying "Simulating Agent" in the UI header).*

### 3. Launch the Server
From the workspace root (`c:\Users\HP\Desktop\HuvoAI`), start the Uvicorn server:
```bash
uvicorn backend.main:app --reload --port 8000
```

### 4. Open the Web App
Open your web browser and navigate to:
**[http://localhost:8000](http://localhost:8000)**

You will be greeted by a premium dark-themed dashboard.

---

## 🛠️ UI Features & Interactive Testing

The web dashboard is divided into three key panels:
- **Left Column: Chat Interface**: Chat with Alia. Use the **Quick Action Chips** to test standard sentences instantly.
- **Right Column (Top): Live Conversation Memory**: Displays the qualified data extracted from the chat in real-time (Name, Phone, Budget, Config, and Site Visit Date/Time). Updates animate with a flash highlight.
- **Right Column (Middle): Simulation Controls**: 
  - **Simulate Booking Behavior**: Toggle this switch to force site-visit booking API failures. You can verify that the agent politely handles the booking failure and redirects the conversation to a callback schedule.
  - **End Chat & Generate Analytics**: Clicking this manually ends the chat and triggers a post-conversation analytics modal summarizing language, budget, configurations, site-visit details, follow-ups, and escalation flags.
- **Right Column (Bottom): Interactive Scenario Replays**: Run automated user flows by clicking the "Run Replay" buttons:
  - **Scenario A**: Qualifies user, prices, and books site visit successfully.
  - **Scenario B**: Handles price and location objections, fails booking (toggle auto-checked), and requests callback.
  - **Scenario C**: Customer requests DND removal.
  - **Scenario D**: Asks unknown queries (floor plans, diwali discount) and escalates to a human manager.

---

## 📋 Run Automated Test Scripts via Command Line

We have included a Python command-line script that executes the four customer scenario test suites and prints the side-by-side inputs, expected behaviors, actual outputs, and parsed analytics to the console.

To run the terminal test suite:
```bash
python tests/test_scenarios.py
```
*(Windows terminal outputs are automatically configured to use UTF-8 to display the Rupee `₹` symbol correctly).*

---

## 💡 Key Assumptions

1. **Bilingual Target Audience**: Prospective Gurugram buyers communicate fluidly across English, Hindi, and Hinglish. The bot must transition styles dynamically based on user input.
2. **Strict Factual Boundary**: Real estate agents must not invent prices or discount details to avoid legal or brand liability. The bot is strictly restricted to project-supplied pricing (2 BHK from ₹1.35 Cr, 3 BHK from ₹1.75 Cr) and must decline to answer other specific details (floor plans, possession, unit numbers), directing them to human sales executives.
3. **Session Store**: For simplicity, chat history and qualification states are stored in-memory. Resetting the conversation or restarting the server starts a fresh session.

---

## ⚠️ Known Limitations

1. **Simulator Limits**: The fallback simulator uses advanced regex and keyword parsing. While it mimics the prompt guidelines perfectly for the main conversational pathways and objections, it cannot sustain highly unstructured, out-of-context discussions. Providing a `GEMINI_API_KEY` lifts this restriction entirely.
2. **In-Memory Volatility**: Since states are kept in RAM, database persistence (SQLite/PostgreSQL) and session cookies would be required for a production multi-user deployment.

---

## 🤖 AI Tools Used

- **Antigravity**: An agentic coding assistant developed by Google DeepMind, used to design the system prompt, write the Python and Javascript codebases, test the interaction rules, and build this interface documentation.
- **Google Gemini (gemini-2.5-flash)**: Used as the active conversational engine and post-conversation transcript analyst.
