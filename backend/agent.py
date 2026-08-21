import os
import re
import json
from pathlib import Path
from dotenv import load_dotenv
import google.generativeai as genai

# Setup paths
BASE_DIR = Path(__file__).resolve().parent
SYSTEM_PROMPT_PATH = BASE_DIR / "system_prompt.txt"

# Load environment variables
load_dotenv(dotenv_path=BASE_DIR / ".env")
load_dotenv()


# Read System Prompt
try:
    with open(SYSTEM_PROMPT_PATH, "r", encoding="utf-8") as f:
        SYSTEM_PROMPT = f.read()
except Exception as e:
    SYSTEM_PROMPT = "You are Alia, Sales Assistant for Northstar Homes."

# Configure Gemini
api_key = os.getenv("GEMINI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

def get_default_memory():
    return {
        "name": None,
        "phone": None,
        "budget": None,
        "config": None,
        "site_visit_status": "Not Offered",
        "site_visit_date": None,
        "site_visit_time": None,
        "interest_level": "Low",
        "follow_up_time": None,
        "dnd": False,
        "escalated": False,
        "ended": False
    }


def check_language(text):
    """Detect if input is predominantly Hindi, Hinglish, or English (heuristic)."""
    text_lower = text.lower()
    
    # Hindi indicators in Devanagari script
    if re.search(r'[\u0900-\u097F]', text):
        return "hindi"
        
    # Common Hinglish words
    hinglish_keywords = [
        "kitna", "hai", "batao", "price kya", "budget mera", "krna hai", 
        "milaga", "chahiye", "kab", "karna", "baat", "call karo", "milega", 
        "hoga", "nahin", "nahi", "kuch", "apne", "bhejo", "kar do", "naam"
    ]
    if any(word in text_lower for word in hinglish_keywords):
        return "hinglish"
        
    return "english"

def extract_memory_simulator(text, current_memory):
    """Fallback rule-based memory extractor for simulator mode."""
    mem = current_memory.copy()
    text_lower = text.lower()
    
    # Extract Configuration
    if "2 bhk" in text_lower or "2bhk" in text_lower:
        mem["config"] = "2 BHK"
    elif "3 bhk" in text_lower or "3bhk" in text_lower:
        mem["config"] = "3 BHK"
        
    # Extract Budget
    budget_match = re.search(r'(?:budget|around|range|starts?|price|cost)?\s*(?:rs\.?|inr|₹)?\s*([0-9.]+\s*(?:cr|crore|lakh|lakhs|k|cr\.?))', text_lower)
    if budget_match:
        mem["budget"] = budget_match.group(1).strip().capitalize()
    else:
        # Strip BHK counts to avoid false matches (e.g. 2 BHK triggers 2 Cr)
        text_no_bhk = re.sub(r'\b\d+\s*bhk\b', '', text_lower)
        if any(b in text_no_bhk for b in ["1.5", "1.3", "1.4"]):
            mem["budget"] = "₹1.35 Cr - ₹1.5 Cr"
        elif any(b in text_no_bhk for b in ["1.7", "1.8", "2", "2."]):
            mem["budget"] = "₹1.75 Cr+"
        
    # Extract Name
    name_match = re.search(r'(?:my name is|i am|naam|call me)\s+([a-zA-Z\s]{2,20})', text_lower)
    if name_match:
        mem["name"] = name_match.group(1).strip().title()
        
    # Extract Phone
    phone_match = re.search(r'(?:\+?91|0)?\s*([6-9]\d{9})', text_lower)
    if phone_match:
        mem["phone"] = phone_match.group(1).strip()
        
    # Extract Site Visit Intent & Details
    visit_words = ["site visit", "visit", "dekhte", "aana", "sunday", "saturday", "weekend", "tomorrow", "calendar", "book", "appointment", "milne"]
    if any(word in text_lower for word in visit_words):
        if mem["site_visit_status"] == "Not Offered":
            mem["site_visit_status"] = "Pending"
            
        # Detect days
        for day in ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "tomorrow"]:
            if day in text_lower:
                mem["site_visit_date"] = day.capitalize()
                
        # Detect time
        time_match = re.search(r'(\d+(?:\s*(?:am|pm|o\'clock|baje)))', text_lower)
        if time_match:
            mem["site_visit_time"] = time_match.group(1).upper()
        elif "morning" in text_lower:
            mem["site_visit_time"] = "Morning (11 AM)"
        elif "evening" in text_lower or "afternoon" in text_lower:
            mem["site_visit_time"] = "Afternoon (3 PM)"
            
    # DND
    dnd_words = ["stop", "remove", "don't call", "dnd", "do not call", "remove me", "unsubscribe", "block my number", "block me"]
    if any(word in text_lower for word in dnd_words):
        mem["dnd"] = True
        mem["ended"] = True
        mem["interest_level"] = "None"
        
    # Escalation
    escalate_words = ["human", "manager", "representative", "agent", "connect", "senior", "person", "furious", "angry", "scam"]
    if any(word in text_lower for word in escalate_words):
        mem["escalated"] = True
        
    # Follow up
    follow_up_words = ["later", "busy", "callback", "call back", "after", "busy now", "driving", "meeting"]
    if any(word in text_lower for word in follow_up_words):
        mem["follow_up_time"] = "Requested Callback"
        # Try to extract time
        for tm in ["evening", "tomorrow", "monday", "next week", "later"]:
            if tm in text_lower:
                mem["follow_up_time"] = f"Callback: {tm.capitalize()}"
                
    # Update interest level dynamically
    if mem["dnd"]:
        mem["interest_level"] = "None"
    elif mem["site_visit_status"] in ["Booked", "Failed"] or mem["escalated"]:
        mem["interest_level"] = "High"
    elif mem["config"] or mem["budget"]:
        mem["interest_level"] = "Medium"
    else:
        mem["interest_level"] = "Low"
        
    return mem

def get_simulated_response(text, memory, simulate_booking_failure):
    """Generate a highly conversational and context-aware simulated response conforming to prompt."""
    lang = check_language(text)
    text_lower = text.lower()
    
    # 1. STOP COMMUNICATION / DND
    if memory.get("dnd"):
        if lang == "hindi":
            return "हम आपकी निजता का सम्मान करते हैं। मैं आपके नंबर को हमारी सूची से हटा रही हूँ ताकि आगे कोई संपर्क न हो। धन्यवाद।"
        elif lang == "hinglish":
            return "Main aapki privacy ki respect karti hoon. Aapka number dnd list mein add kar diya hai, ab koi call nahi aayega. Thank you."
        else:
            return "I completely respect your privacy. I will mark your number to stop further communication and ensure we do not contact you again. Thank you."

    # 2. ESCALATION
    if memory.get("escalated"):
        if lang == "hindi":
            return "मैं समझ सकती हूँ। मैं तुरंत आपको हमारे वरिष्ठ सेल्स मैनेजर से जोड़ रही हूँ। वे जल्द ही आपसे संपर्क करेंगे।"
        elif lang == "hinglish":
            return "I understand. Main abhi senior relationship manager ko aapki details forward kar rahi hoon. Wo aapse direct contact karenge."
        else:
            return "I understand. I am transferring your request to our senior relationship manager immediately. They will contact you shortly on this number."

    # 3. BUSY / CONTACT LATER
    busy_words = ["busy", "meeting", "driving", "later", "call back", "call you back"]
    if any(word in text_lower for word in busy_words):
        if lang == "hindi":
            return "कोई बात नहीं! क्या मैं आपको आज शाम को या कल सुबह कॉल कर सकती हूँ? आपके लिए कौन सा समय सही रहेगा?"
        elif lang == "hinglish":
            return "No problem! Main aapko baad mein call kar leti hoon. Aaj shaam ko ya kal morning mein kab call karoon?"
        else:
            return "No problem! When would be a suitable time to contact you? Later this evening or tomorrow morning?"

    # 4. UNKNOWN QUESTIONS (discounts, exact floor plan, payment plan, units)
    unknown_triggers = ["discount", "offer", "deal", "negotiate", "commission", "floor plan", "layout", "payment plan", "installment", "builder", "developer", "exact unit", "possession", "available flat"]
    if any(word in text_lower for word in unknown_triggers):
        if lang == "hindi":
            return "मैं इसके बारे में पक्की जानकारी नहीं दे सकती। लेकिन मैं हमारे सेल्स मैनेजर से यह विवरण आपके साथ साझा करने के लिए कह सकती हूँ। क्या मैं आपका फोन नंबर कन्फर्म कर लूँ?"
        elif lang == "hinglish":
            return "Mujhe iski exact details abhi confirm nahi hai. Main relationship manager se keh kar details share karwa deti hoon. Kya main aapka phone number confirm kar loon?"
        else:
            return "I don't have that detail handy, but I can have our relationship manager call you to share the exact information. May I confirm your preferred phone number?"

    # 5. OBJECTION HANDLING
    # Price
    if "expensive" in text_lower or "price high" in text_lower or "mahanga" in text_lower or "budget out" in text_lower or "costly" in text_lower or "zyada hai" in text_lower:
        if lang == "hindi":
            return "नॉर्थस्टार वन की कीमतें अरावली के खूबसूरत नज़ारों, लक्ज़री सुविधाओं और बेहतरीन गुणवत्ता को दर्शाती हैं। यहाँ भविष्य में अच्छे रिटर्न की पूरी उम्मीद है।"
        elif lang == "hinglish":
            return "Northstar One ka price luxury amenities, scenic Aravalli views aur high-quality construction ke hisab se bahut competitive hai. Yahan location value bahut acchi hai."
        else:
            return "Our starting price reflects the high-end luxury, scenic Aravalli views, and premium amenities we offer. We expect excellent capital appreciation in this location."
            
    # Location
    if "location" in text_lower or "far" in text_lower or "door hai" in text_lower or "outside" in text_lower:
        if lang == "hindi":
            return "सेक्टर 79 गुरुग्राम का तेजी से विकसित होने वाला क्षेत्र है। एसपीआर और एनएच-8 से इसकी बेहतरीन कनेक्टिविटी है, जिससे आवागमन बहुत आसान हो जाता है।"
        elif lang == "hinglish":
            return "Sector 79 Gurgaon ka fast-developing area hai. SPR aur NH-8 se direct connectivity hai, isliye commute bilkul smooth hai aur area shanti bhara hai."
        else:
            return "Sector 79 is one of Gurugram's fastest-developing sectors. With direct connectivity to SPR and NH-8, it is highly accessible yet surrounded by peaceful Aravalli hills."

    # Competitor
    if "dlf" in text_lower or "godrej" in text_lower or "m3m" in text_lower or "competitor" in text_lower or "other project" in text_lower:
        if lang == "hindi":
            return "नॉर्थस्टार में हमारा ध्यान प्रीमियम कंस्ट्रक्शन क्वालिटी, समय पर डिलीवरी और शांत, हरे-भरे वातावरण पर है। आप एक बार साइट विज़िट करके खुद अंतर देख सकते हैं।"
        elif lang == "hinglish":
            return "Hum quality aur timely delivery pe concentrate karte hain. Northstar One mein greenery aur connectivity ka best balance hai. Ek baar site visit karke dekhiye!"
        else:
            return "We focus on premium construction quality, timely delivery, and a peaceful green lifestyle. A site visit will surely demonstrate the unique value of Northstar One."

    # 6. BOOKING ACTION / SITE VISIT CONFIRMATION
    if memory.get("site_visit_date") and memory.get("site_visit_time"):
        if memory.get("site_visit_status") == "Pending" or memory.get("site_visit_status") == "Not Offered":
            if simulate_booking_failure:
                memory["site_visit_status"] = "Failed"
                if lang == "hindi":
                    return "क्षमा करें, ऐसा लगता है कि वह स्लॉट पहले से बुक है या कोई तकनीकी समस्या है। क्या हम किसी और समय का प्रयास करें या मैं कॉर्डिनेटर से कॉल करवाऊं?"
                elif lang == "hinglish":
                    return "Sorry, aisa lagta hai ki wo slot fully booked hai ya koi technical error hai. Kya hum koi doosra time try karein, ya coordination manager se call karwaun?"
                else:
                    return "It looks like that slot is fully booked or there is a minor scheduling error. Let's try another time, or would you prefer a callback from our coordinator to adjust?"
            else:
                memory["site_visit_status"] = "Booked"
                memory["ended"] = True
                date_val = memory["site_visit_date"]
                time_val = memory["site_visit_time"]
                if lang == "hindi":
                    return f"बधाई हो! आपकी साइट विज़िट {date_val} को {time_val} बजे के लिए बुक कर दी गई है। हमारे प्रतिनिधि आपको जल्द ही गाइड करेंगे। धन्यवाद!"
                elif lang == "hinglish":
                    return f"Great! Aapki site visit {date_val} ko {time_val} baje confirm ho gayi hai. Humare rep aapko jaldi guide karenge. Thank you!"
                else:
                    return f"Wonderful! Your site visit is confirmed for {date_val} at {time_val}. Our relationship executive will coordinate details shortly. Thank you!"

    # 7. BOOKING INITIATION
    if "visit" in text_lower or "dekhe" in text_lower or "aana hai" in text_lower or "book" in text_lower or "appointment" in text_lower:
        if lang == "hindi":
            return "मैं आपके लिए एक वीआईपी साइट विज़िट बुक कर सकती हूँ। क्या शनिवार या रविवार में से कोई दिन आपके लिए सही रहेगा?"
        elif lang == "hinglish":
            return "Main aapke liye ek VIP site visit book kar sakti hoon. Is weekend pe Saturday ya Sunday kaun sa day better rahega?"
        else:
            return "I can arrange a VIP site visit for you this weekend. Would Saturday or Sunday work better for you?"

    # 8. GENERAL INQUIRIES & QUALIFICATION
    # Greeting / Start
    if any(word in text_lower for word in ["hello", "hi", "hey", "namaste", "suno", "alia"]):
        if lang == "hindi":
            return "नमस्ते! मैं आलिया हूँ, नॉर्थस्टार होम्स से। हमारे प्रीमियम प्रोजेक्ट 'नॉर्थस्टार वन' (सेक्टर 79, गुरुग्राम) में आपकी क्या मदद कर सकती हूँ?"
        elif lang == "hinglish":
            return "Hello! Main Alia hoon, Northstar Homes se. Sector 79 Gurgaon mein humare premium project 'Northstar One' ke baare mein aap kya janna chahte hain?"
        else:
            return "Hello! I am Alia, sales assistant for Northstar Homes. How can I help you today with our premium project, Northstar One, located in Sector 79, Gurugram?"

    # Price inquiry
    if any(word in text_lower for word in ["price", "cost", "rate", "starting", "crore", "cr", "budget", "kitna"]):
        if not memory.get("config"):
            if lang == "hindi":
                return "नॉर्थस्टार वन में 2 BHK ₹1.35 Cr onwards और 3 BHK ₹1.75 Cr onwards से शुरू हैं। आप 2 BHK देखना पसंद करेंगे या 3 BHK?"
            elif lang == "hinglish":
                return "Northstar One mein 2 BHK ₹1.35 Crore onwards aur 3 BHK ₹1.75 Crore onwards se start hota hai. Aap 2 BHK dekh rahe hain ya 3 BHK?"
            else:
                return "At Northstar One, 2 BHK configurations start at ₹1.35 Crore onwards, and 3 BHK start at ₹1.75 Crore onwards. Which configuration fits your requirements?"
        else:
            cfg = memory["config"]
            prc = "₹1.35 Cr onwards" if "2" in cfg else "₹1.75 Cr onwards"
            if lang == "hindi":
                return f"आपके पसंदीदा {cfg} के लिए कीमत {prc} से शुरू होती है। क्या यह आपकी बजट रेंज के अनुकूल है?"
            elif lang == "hinglish":
                return f"Aapke preferred {cfg} ki price {prc} se start hoti hai. Kya yeh aapke budget range mein comfortable hai?"
            else:
                return f"For your preferred {cfg}, the starting price is {prc}. Does this budget range align with your expectations?"

    # Configuration inquiry
    if "config" in text_lower or "bhk" in text_lower or "options" in text_lower:
        if lang == "hindi":
            return "नॉर्थस्टार वन में हम प्रीमियम 2 BHK और 3 BHK अपार्टमेंट्स ऑफर कर रहे हैं। आप किसके बारे में जानकारी चाहते हैं?"
        elif lang == "hinglish":
            return "Northstar One mein hum premium 2 BHK aur 3 BHK apartments offer kar rahe hain. Aapko kaun sa configuration suit karega?"
        else:
            return "We offer premium 2 BHK and 3 BHK layouts at Northstar One. Which configuration are you interested in?"

    # General callback / wrap up if they shared name/phone
    if memory.get("name") and memory.get("phone") and not memory.get("site_visit_status") != "Not Offered":
        if lang == "hindi":
            return f"धन्यवाद {memory['name']}। मैं आपके लिए साइट विज़िट बुक कर देती हूँ। क्या हम इस सप्ताहांत का समय तय करें?"
        elif lang == "hinglish":
            return f"Thank you {memory['name']} ji. Main aapki details register kar leti hoon. Site visit ke liye kaun sa day fine rahega?"
        else:
            return f"Thank you, {memory['name']}. I have registered your interest. Would you like to schedule a site visit for this weekend?"

    # Default fallback
    if lang == "hindi":
        return "नॉर्थस्टार वन सेक्टर 79 गुरुग्राम में एक शानदार लक्ज़री प्रोजेक्ट है। क्या मैं आपकी साइट विज़िट बुक करूँ या आप कीमतों के बारे में जानना चाहेंगे?"
    elif lang == "hinglish":
        return "Northstar One Sector 79 Gurgaon mein aravalli views ke sath luxury apartments offer karta hai. Kya main site visit schedule karoon ya prices bataun?"
    else:
        return "Northstar One offers luxury residences in Sector 79, Gurugram. Would you like to know more about the pricing, or shall we arrange a site visit?"


from pydantic import BaseModel, Field
from typing import Optional

class ExtractedMemorySchema(BaseModel):
    name: Optional[str] = Field(default=None, description="The customer's name, if shared.")
    phone: Optional[str] = Field(default=None, description="The customer's contact number, if shared.")
    budget: Optional[str] = Field(default=None, description="The budget range mentioned by the customer.")
    config: Optional[str] = Field(default=None, description="The preferred layout: '2 BHK', '3 BHK', or 'Both'.")
    site_visit_status: str = Field(description="Must be 'Booked', 'Failed', 'Pending', or 'Not Offered'.")
    site_visit_date: Optional[str] = Field(default=None, description="Day or date for the site visit.")
    site_visit_time: Optional[str] = Field(default=None, description="Time of day for the site visit.")
    interest_level: str = Field(description="Must be 'High', 'Medium', 'Low', or 'None'.")
    follow_up_time: Optional[str] = Field(default=None, description="Callback date/time if requested.")
    dnd: bool = Field(description="Set to true if user asks to stop, unsubscribe, or remove number.")
    escalated: bool = Field(description="Set to true if user asks for human, manager, or shows frustration.")
    ended: bool = Field(description="Set to true if the chat has finished (DND set, callback scheduled, or site visit finalized).")

class AgentResponseSchema(BaseModel):
    reply: str = Field(description="The conversational reply representing Alia (Sales Assistant) responding to the customer.")
    extracted_memory: ExtractedMemorySchema = Field(description="The updated conversation state details.")

def clean_schema_dict(schema):
    """Recursively remove 'default' keys from the schema dict to prevent Gemini API errors."""
    if not isinstance(schema, dict):
        return schema
    cleaned = {}
    for k, v in schema.items():
        if k == "default":
            continue
        if isinstance(v, dict):
            cleaned[k] = clean_schema_dict(v)
        elif isinstance(v, list):
            cleaned[k] = [clean_schema_dict(item) for item in v]
        else:
            cleaned[k] = v
    return cleaned

def call_gemini_api(history, user_message, simulate_booking_failure):
    """Use the real Gemini client with structured JSON schema in a single call."""
    try:
        from google.generativeai.types import content_types
        # Build chat parameters
        messages_formatted = []
        for msg in history:
            role = "user" if msg["role"] == "user" else "model"
            messages_formatted.append({"role": role, "parts": [msg["content"]]})
            
        messages_formatted.append({"role": "user", "parts": [user_message]})
        
        # Modify prompt instructions to handle booking failure dynamically in LLM context
        system_instruction_modified = SYSTEM_PROMPT
        if simulate_booking_failure:
            system_instruction_modified += "\n\nCRITICAL CONTEXT: The site visit booking system is currently offline or fully booked. If the customer requests or confirms a site visit date/time, you must simulate a booking failure. Set site_visit_status to 'Failed', ended to true, and explain politely to the customer that the slot is full or there is a minor scheduling error."
        
        # Convert schema and clean it of 'default' values which are rejected by the Gemini API
        raw_schema = content_types._schema_for_class(AgentResponseSchema)
        cleaned_schema = clean_schema_dict(raw_schema)
        
        # Call model with structured schema
        model = genai.GenerativeModel(
            "gemini-3.5-flash", 
            system_instruction=system_instruction_modified,
            generation_config={
                "response_mime_type": "application/json",
                "response_schema": cleaned_schema
            }
        )
        response = model.generate_content(messages_formatted)
        
        # Parse result
        result = json.loads(response.text.strip())
        reply = result.get("reply", "")
        memory = result.get("extracted_memory", {})
        
        return reply, memory
        
    except Exception as e:
        # If API calls fail, fallback silently to simulator
        print(f"Gemini API Error: {e}. Falling back to simulator.")
        return None, None

def process_message(history, user_message, current_memory, simulate_booking_failure=False):
    """Main interface for processing messages. Resolves to Gemini or Simulator."""
    global api_key
    
    # Reload key dynamically in case it was written to .env later
    load_dotenv(dotenv_path=BASE_DIR / ".env")
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    
    if api_key:
        genai.configure(api_key=api_key)
        reply, memory = call_gemini_api(history, user_message, simulate_booking_failure)
        if reply is not None and memory is not None:
            # Merge with default memory to ensure no keys are missing
            full_memory = get_default_memory()
            for k, v in memory.items():
                full_memory[k] = v
            # Overwrite booking status dynamically if simulator overrides it
            if simulate_booking_failure and full_memory.get("site_visit_status") == "Booked":
                full_memory["site_visit_status"] = "Failed"
            return reply, full_memory
            
    # Fallback/Simulator mode
    updated_memory = extract_memory_simulator(user_message, current_memory)
    reply = get_simulated_response(user_message, updated_memory, simulate_booking_failure)
    return reply, updated_memory

def analyze_conversation(history, current_memory):
    """
    Run post-conversation analytics. Returns structured JSON containing insights.
    """
    history_text = "\n".join([f"{m['role'].upper()}: {m['content']}" for m in history])
    
    global api_key
    if api_key:
        try:
            prompt = f"""
            Analyze the following conversational transcript between a real estate sales agent (Alia) and a customer.
            Generate a detailed summary and JSON analytics.
            Return ONLY a valid JSON block containing:
            {{
              "budget": "string or null",
              "configuration": "string or null",
              "interest_level": "High | Medium | Low | None",
              "site_visit_status": "Booked | Failed | Pending | Not Offered",
              "site_visit_details": "string or null",
              "follow_up_requirement": "string or null",
              "escalation_status": "Escalated | Normal",
              "language_preferred": "English | Hindi | Hinglish",
              "customer_summary": "1-sentence customer summary",
              "key_objection_handled": "string or null"
            }}

            Transcript:
            {history_text}
            """
            model = genai.GenerativeModel("gemini-2.5-flash")
            response = model.generate_content(prompt)
            res_text = response.text.strip()
            json_match = re.search(r'(\{.*\})', res_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(1))
            return json.loads(res_text)
        except Exception as e:
            print(f"Gemini Analytics error: {e}. Using simulator fallback.")
            
    # Mock/Simulator Analytics logic based on current memory
    lang_pref = "English"
    full_text = " ".join([m['content'] for m in history])
    if check_language(full_text) == "hindi":
        lang_pref = "Hindi"
    elif check_language(full_text) == "hinglish":
        lang_pref = "Hinglish"
        
    objection = "None"
    if any(x in full_text.lower() for x in ["expensive", "mahanga", "price", "budget"]):
        objection = "Pricing / Budget concerns"
    elif any(x in full_text.lower() for x in ["far", "location", "door"]):
        objection = "Location / Commute concerns"
        
    visit_details = "None"
    if current_memory.get("site_visit_date"):
        visit_details = f"{current_memory.get('site_visit_date')} at {current_memory.get('site_visit_time', 'TBD')}"

    return {
        "budget": current_memory.get("budget", "Not Specified"),
        "configuration": current_memory.get("config", "Not Specified"),
        "interest_level": current_memory.get("interest_level", "Low"),
        "site_visit_status": current_memory.get("site_visit_status", "Not Offered"),
        "site_visit_details": visit_details,
        "follow_up_requirement": current_memory.get("follow_up_time", "No callback scheduled"),
        "escalation_status": "Escalated" if current_memory.get("escalated") else "Normal",
        "language_preferred": lang_pref,
        "customer_summary": f"Customer named {current_memory.get('name', 'User')} interested in {current_memory.get('config', 'apartments')} at Sector 79 Gurgaon.",
        "key_objection_handled": objection
    }
