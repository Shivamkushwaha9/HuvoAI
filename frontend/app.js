// Global States
let sessionId = "";
let isChatEnded = false;
let isReplaying = false;

// DOM Elements
const chatMessages = document.getElementById("chatMessages");
const userInput = document.getElementById("userInput");
const sendBtn = document.getElementById("sendBtn");
const resetBtn = document.getElementById("resetBtn");
const endChatBtn = document.getElementById("endChatBtn");
const bookingFailureToggle = document.getElementById("bookingFailureToggle");
const apiBadge = document.getElementById("apiBadge");
const apiBadgeText = document.getElementById("apiBadgeText");

// Memory Dashboard Elements
const memName = document.getElementById("memName");
const memPhone = document.getElementById("memPhone");
const memConfig = document.getElementById("memConfig");
const memBudget = document.getElementById("memBudget");
const memStatus = document.getElementById("memStatus");
const memVisitDetails = document.getElementById("memVisitDetails");

// Analytics Modal Elements
const analyticsModal = document.getElementById("analyticsModal");
const closeModalBtn = document.getElementById("closeModalBtn");
const modalOkBtn = document.getElementById("modalOkBtn");
const analyticLanguage = document.getElementById("analyticLanguage");
const analyticBudget = document.getElementById("analyticBudget");
const analyticConfig = document.getElementById("analyticConfig");
const analyticInterest = document.getElementById("analyticInterest");
const analyticVisit = document.getElementById("analyticVisit");
const analyticFollowup = document.getElementById("analyticFollowup");
const analyticEscalated = document.getElementById("analyticEscalated");
const analyticObjection = document.getElementById("analyticObjection");
const analyticSummary = document.getElementById("analyticSummary");

// Predefined Scenario Replays
const scenarios = {
    a: [
        "Hi Alia, tell me about Northstar One configurations and prices.",
        "I am looking for a 3 BHK and my budget is around 2 Crore.",
        "My name is Rohit Sharma and my number is 9876543210.",
        "Can we schedule a site visit for Sunday morning at 11 am?"
    ],
    b: [
        "Hello! I am looking for a 2 BHK layout.",
        "But ₹1.35 Cr is too expensive. Is there any discount available?",
        "Hmm, Gurugram Sector 79 is a bit far from Delhi, but I want to see the project. My name is Anil and my number is 9988776655. Can we book a visit for tomorrow morning at 10 AM?",
        "Oh, that slot is fully booked? Then please call me back tomorrow evening."
    ],
    c: [
        "Hi, is this Northstar Homes?",
        "Please stop messaging me and remove my number from your database immediately."
    ],
    d: [
        "Hi, I want to see the exact floor plan layouts for Northstar One and check if there are payment plans.",
        "No, I don't want to talk to an AI. Let me speak to a human manager right now."
    ]
};

// Initialize Application
function init() {
    sessionId = generateUUID();
    setupEventListeners();
    resetUI();
    checkApiStatus();
}

// Check if Gemini API key is configured on the backend
async function checkApiStatus() {
    try {
        const response = await fetch("/api/status");
        const data = await response.json();
        if (data.is_gemini_active) {
            apiBadge.classList.add("gemini-active");
            apiBadgeText.textContent = "Gemini 2.5 Active";
        } else {
            apiBadge.classList.remove("gemini-active");
            apiBadgeText.textContent = "Simulating Agent";
        }
    } catch (e) {
        console.error("Failed to fetch API status:", e);
    }
}

// Generate unique session ID
function generateUUID() {
    return 'session_' + Math.random().toString(36).substring(2, 15) + Math.random().toString(36).substring(2, 15);
}

// Setup Event Listeners
function setupEventListeners() {
    sendBtn.addEventListener("click", handleSendMessage);
    userInput.addEventListener("keypress", (e) => {
        if (e.key === "Enter") handleSendMessage();
    });
    resetBtn.addEventListener("click", handleReset);
    endChatBtn.addEventListener("click", handleEndChatAndAnalytics);
    closeModalBtn.addEventListener("click", () => analyticsModal.classList.remove("open"));
    modalOkBtn.addEventListener("click", () => analyticsModal.classList.remove("open"));
    
    // Quick chips event delegation
    document.querySelector(".quick-chips").addEventListener("click", (e) => {
        if (e.target.classList.contains("chip") && !isReplaying) {
            userInput.value = e.target.getAttribute("data-msg");
            handleSendMessage();
        }
    });

    // Run scenario buttons
    document.querySelectorAll(".run-scenario-btn").forEach(btn => {
        btn.addEventListener("click", async () => {
            if (isReplaying) return;
            const scenarioKey = btn.getAttribute("data-scenario");
            await runScenarioReplay(scenarioKey);
        });
    });
}

// Reset UI state
function resetUI() {
    chatMessages.innerHTML = `
        <div class="message system-message">
            <div class="msg-content">
                <p>Conversation reset. Hi! I am Alia from Northstar Homes. Welcome! Ask me anything about our premium project, Northstar One, located in Sector 79, Gurugram.</p>
            </div>
            <span class="msg-time">Just now</span>
        </div>
    `;
    userInput.value = "";
    isChatEnded = false;
    
    // Reset Memory Display
    updateMemoryDisplay({
        name: null,
        phone: null,
        config: null,
        budget: null,
        site_visit_status: "Not Offered",
        site_visit_date: null,
        site_visit_time: null,
        interest_level: "Low",
        follow_up_time: null,
        dnd: false,
        escalated: false,
        ended: false
    });
}

// Update Memory Panel
function updateMemoryDisplay(mem) {
    const formatVal = (val) => val ? val : "-";
    
    const updateWithHighlight = (element, newVal) => {
        const oldVal = element.textContent;
        element.textContent = newVal;
        if (oldVal !== newVal && oldVal !== "-") {
            const card = element.closest(".memory-card");
            card.classList.remove("highlight-flash");
            // trigger reflow
            void card.offsetWidth;
            card.classList.add("highlight-flash");
        }
    };
    
    updateWithHighlight(memName, formatVal(mem.name));
    updateWithHighlight(memPhone, formatVal(mem.phone));
    updateWithHighlight(memConfig, formatVal(mem.config));
    updateWithHighlight(memBudget, formatVal(mem.budget));
    
    // Status Badge classes
    memStatus.textContent = mem.site_visit_status;
    memStatus.className = "card-val status-badge";
    const statusClass = mem.site_visit_status.toLowerCase().replace(" ", "-");
    memStatus.classList.add(statusClass);
    
    // Visit date / time
    let visitInfo = "-";
    if (mem.site_visit_date) {
        visitInfo = mem.site_visit_date;
        if (mem.site_visit_time) visitInfo += ` at ${mem.site_visit_time}`;
    }
    updateWithHighlight(memVisitDetails, visitInfo);
}

// Append chat messages
function appendMessage(role, text) {
    const msgDiv = document.createElement("div");
    msgDiv.className = `message ${role}`;
    
    const contentDiv = document.createElement("div").appendChild(document.createElement("div"));
    contentDiv.className = "msg-content";
    
    const p = document.createElement("p");
    p.textContent = text;
    contentDiv.appendChild(p);
    
    msgDiv.appendChild(contentDiv);
    
    const timeSpan = document.createElement("span");
    timeSpan.className = "msg-time";
    timeSpan.textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    msgDiv.appendChild(timeSpan);
    
    chatMessages.appendChild(msgDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Handle sending message
async function handleSendMessage() {
    const text = userInput.value.trim();
    if (!text || isChatEnded) return;
    
    userInput.value = "";
    appendMessage("user", text);
    
    // Add typing indicator
    const typingId = showTypingIndicator();
    
    try {
        const payload = {
            session_id: sessionId,
            message: text,
            simulate_booking_failure: bookingFailureToggle.checked
        };
        
        const response = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        
        removeTypingIndicator(typingId);
        appendMessage("model", data.reply);
        updateMemoryDisplay(data.memory);
        
        // Show indicator if Gemini API key is loaded
        if (data.is_gemini_active) {
            apiBadge.classList.add("gemini-active");
            apiBadgeText.textContent = "Gemini 2.5 Active";
        } else {
            apiBadge.classList.remove("gemini-active");
            apiBadgeText.textContent = "Simulating Agent";
        }
        
        // End conversation state checks
        if (data.memory.ended || data.memory.dnd) {
            isChatEnded = true;
            appendSystemMessage("Conversation Ended by Agent.");
            // Wait slightly and auto open analytics
            setTimeout(handleEndChatAndAnalytics, 2000);
        }
        
    } catch (e) {
        removeTypingIndicator(typingId);
        appendMessage("model", "I'm having trouble connecting to the server. Please try again.");
        console.error(e);
    }
}

// Show Typing Indicator
function showTypingIndicator() {
    const indicatorDiv = document.createElement("div");
    indicatorDiv.className = "message model typing-indicator-msg";
    indicatorDiv.id = "typing_" + Date.now();
    
    const contentDiv = document.createElement("div");
    contentDiv.className = "msg-content";
    contentDiv.innerHTML = '<i class="fa-solid fa-ellipsis fa-bounce" style="color: var(--text-muted)"></i>';
    
    indicatorDiv.appendChild(contentDiv);
    chatMessages.appendChild(indicatorDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    
    return indicatorDiv.id;
}

function removeTypingIndicator(id) {
    const ind = document.getElementById(id);
    if (ind) ind.remove();
}

function appendSystemMessage(text) {
    const msgDiv = document.createElement("div");
    msgDiv.className = "message system-message";
    msgDiv.innerHTML = `
        <div class="msg-content">
            <p>${text}</p>
        </div>
        <span class="msg-time">System notification</span>
    `;
    chatMessages.appendChild(msgDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Reset chat
async function handleReset() {
    if (isReplaying) return;
    try {
        await fetch("/api/reset", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ session_id: sessionId })
        });
        resetUI();
    } catch (e) {
        console.error(e);
    }
}

// End Chat & Show Analytics
async function handleEndChatAndAnalytics() {
    try {
        const response = await fetch("/api/analytics", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ session_id: sessionId })
        });
        
        const data = await response.json();
        displayAnalyticsModal(data.analytics);
    } catch (e) {
        console.error("Failed to generate analytics", e);
        alert("Analytics could not be generated. Please make sure you have started a conversation first.");
    }
}

// Populate and show analytics modal
function displayAnalyticsModal(analytics) {
    analyticLanguage.textContent = analytics.language_preferred || "English";
    analyticBudget.textContent = analytics.budget || "Not Specified";
    analyticConfig.textContent = analytics.configuration || "Not Specified";
    
    // Interest level
    analyticInterest.textContent = analytics.interest_level || "Low";
    analyticInterest.className = "interest-badge";
    analyticInterest.classList.add(analytics.interest_level ? analytics.interest_level.toLowerCase() : "low");
    
    // Site visit status
    analyticVisit.textContent = analytics.site_visit_status || "Not Offered";
    analyticVisit.className = "status-badge";
    const statusClass = analytics.site_visit_status.toLowerCase().replace(" ", "-");
    analyticVisit.classList.add(statusClass);
    
    analyticFollowup.textContent = analytics.follow_up_requirement || "No callback requested";
    analyticEscalated.textContent = analytics.escalation_status || "Normal";
    analyticObjection.textContent = analytics.key_objection_handled || "None";
    analyticSummary.textContent = analytics.customer_summary || "No conversation history to summarize.";
    
    analyticsModal.classList.add("open");
}

// Run scenario replay automatically
async function runScenarioReplay(key) {
    if (isReplaying) return;
    isReplaying = true;
    
    // Reset conversation first
    await handleReset();
    appendSystemMessage(`Starting Scenario ${key.toUpperCase()} Replay...`);
    
    // Adjust Booking simulation toggle for Scenario B (Failure)
    if (key === 'b') {
        bookingFailureToggle.checked = true;
    } else {
        bookingFailureToggle.checked = false;
    }
    
    const messages = scenarios[key];
    for (const msg of messages) {
        await sleep(1500); // pause before user "types"
        userInput.value = msg;
        await sleep(500);
        await handleSendMessage();
        await sleep(2500); // wait after agent replies
    }
    
    isReplaying = false;
    appendSystemMessage(`Scenario ${key.toUpperCase()} Replay Completed.`);
}

function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

// Run initialization
window.addEventListener("DOMContentLoaded", init);
