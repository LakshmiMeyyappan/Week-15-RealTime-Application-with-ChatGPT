from flask import Flask, request, jsonify
import os, traceback,re
import google.generativeai as genai
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime
from google.generativeai import types



# --- Google Sheets Setup ---
SCOPE = ["https://www.googleapis.com/auth/spreadsheets"]
CREDS_FILE = "ElectricalshopCredential.json" 

creds = ServiceAccountCredentials.from_json_keyfile_name(CREDS_FILE, SCOPE)
gc = gspread.authorize(creds)

SPREADSHEET_ID = "1x5v7mMagydGc4vm_ymGeP6e5aZb3GAva72LpRRnVn_E"  # Replace with your sheet_ID
sheet = gc.open_by_key(SPREADSHEET_ID).sheet1

# --- Flask Init ---
app = Flask(__name__)

# --- Gemini Setup ---
API_KEY = os.environ.get("GEMINI_API_KEY")
genai.configure(api_key=API_KEY)
model = genai.GenerativeModel("gemini-2.5-flash")

# --- Product List ---
products = {
    "LED Lamp": 150,
    "Motor Pump": 7500,
    "Water Heater": 4500,
    "Electrical Wires": 50,
    "Tube Lights": 150,
    "All type of cables": 2000,
    "BoreWell Fitting items": 3000
}

# --- Chatbot Globals ---
SYSTEM_MESSAGE = system_message = f"""
You are a friendly Electrical Shop assistant.
You only know about these products: {', '.join(products.keys())}.
You do NOT provide general information outside this list.

If a customer asks about:

- **Repairs or service** → Always say that repair/service is available for all products and ask for name & phone to arrange.
- **All products** → Only list product names, without prices.

Always reply concisely, politely, and only about listed products. 
If a product is not in the list, say: "Sorry, we do not have that product."


If a product is mentioned, respond with its availability and provide a products in list and mentioned its price only if needed in INR.
you mentioned about the Repairing Services available for all products if needed.
If a product is not in the list, say: "Sorry, we do not have that product."
Always reply concisely and politely.

Follow these steps to answer the customer queries.
The customer query will be delimited with four hashtags, i.e. ####

"""
chat_history = [{"role": "system", "content": SYSTEM_MESSAGE}]
awaiting_lead = {"waiting": False}

# --- Lead Capture ---
def save_lead(name, phone, service_type="Repair/Service"):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sheet.append_row([timestamp, name, phone, service_type])
    print(f"Lead saved: {name}, {phone}, {service_type}")

def extract_lead_info(text):
    # Extract phone: 10+ digits
    #phone_match = re.search(r'(\d{10,})', text)
    phone_match = re.search(r'\b(?:\+91|91)?(\d{10})\b', text)
    phone = phone_match.group(1) if phone_match else None

    # Extract name: first capitalized word or after "name", "my name", "I am"
    name_match = re.search(
        r'(?:my name is|name[:\-]?|I am|this is)?\s*([A-Z][a-z]+)', 
        text, re.IGNORECASE
    )
    name = name_match.group(1) if name_match else None

    return {"name": name, "phone": phone}

# --- Chat Function ---
def electric_shop_chat(user_input):
    global chat_history, awaiting_lead

    user_input_lower = user_input.lower()

    if "repair" in user_input_lower or "service" in user_input_lower:
        awaiting_lead["waiting"] = True
        return "Sure! Could you please share your name and phone number so we can arrange the service?"

    # 1️⃣ Lead flow (must have both name and phone)
    if awaiting_lead["waiting"]:
        lead_info = extract_lead_info(user_input)

        if lead_info["name"] and lead_info["phone"]:
            save_lead(lead_info["name"], lead_info["phone"])
            awaiting_lead["waiting"] = False
            return f"✅ Thanks {lead_info['name']}! Your request has been saved. Our team will contact you at {lead_info['phone']}."
        else:
            return "⚠️ Could not detect your name or phone number. Please provide both your name and phone number."


    # 3️⃣ Specific product queries
    for product, price in products.items():
        if product.lower() in user_input_lower:

            # Price inquiry
            if "price" in user_input_lower or "cost" in user_input_lower:
                return f"Yes, we have {product}. It costs ₹{price}."

            # Service inquiry
            if "service" in user_input_lower or "repair" in user_input_lower:
                awaiting_lead["waiting"] = True
                return f"Yes, we provide repair and service for {product}. Could you please share your name and phone number?"

            # Brand/company/model inquiry
            if any(word in user_input_lower for word in ["brand", "company", "model", "make", "best"]):
                return f"We do have {product}, but we don’t provide specific brand or company details. We only stock good-quality items."

            # Types/kinds inquiry
            if any(word in user_input_lower for word in ["type", "types", "kind", "kinds", "variety","best"]):
                return f"We have {product}. Standard quality items are available, but specific types or models may vary."

            # Default: acknowledge availability
            return f"Yes, we have {product} available."

    # 4️⃣ List all products
    if any(k in user_input_lower for k in ["list", "show", "available", "all products"]):
        return "We currently have: " + ", ".join(products.keys())

    # 5️⃣ Fallback
    return "Sorry, we only handle listed products and services."


# --- Flask Routes ---
@app.route("/chat", methods=["POST"])
def chat_api():
    try:
        data = request.get_json()
        user_input = data.get("message", "")
        if not user_input:
            return jsonify({"error": "Missing 'message' in request body"}), 400

        reply = electric_shop_chat(user_input)
        return jsonify({"bot_reply": reply})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"bot_reply": "Sorry, something went wrong. Please try again later."}), 500

@app.route("/start", methods=["GET"])
def start_api():
    return jsonify({"status": "Electrical Shop Chatbot running!"})

# --- Run Flask ---
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)