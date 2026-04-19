import streamlit as st
import pandas as pd
import pickle
import matplotlib.pyplot as plt
import requests
import re  
from json import dumps
from deep_translator import GoogleTranslator

# --- 1. DATABASE CONNECTION & UTILS ---
def validate_password(password):
    errors = []
    if len(password) < 8:
        errors.append("• Be at least **8 characters** long")
    if not re.search(r"[a-zA-Z]", password):
        errors.append("• Contain at least one **Alphabet** (a-z, A-Z)")
    if not re.search(r"\d", password):
        errors.append("• Contain at least one **Numeric digit** (0-9)")
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        errors.append("• Contain at least one **Special character** (e.g., @, #, $, %)")
    if not errors: return True, ""
    
    full_msg = "**Please make your password stronger! It must:**\n\n" + "\n".join(errors)
    return False, full_msg

def supabase_request(endpoint, data):
    try:
        url = f"{st.secrets['SUPABASE_URL']}/auth/v1/{endpoint}"
        headers = {
            "apikey": st.secrets["SUPABASE_KEY"],
            "Authorization": f"Bearer {st.secrets['SUPABASE_KEY']}",
            "Content-Type": "application/json",
            "X-Client-Info": "supabase-js-python"
        }
        response = requests.post(url, headers=headers, data=dumps(data), timeout=10)
        return response
    except Exception as e:
        st.error(f"Connection Error: {e}")
        return None

# --- NEW: INSERT DATA INTO crop_history TABLE ---
def insert_crop_history(data):
    try:
        url = f"{st.secrets['SUPABASE_URL']}/rest/v1/crop_history"
        headers = {
            "apikey": st.secrets["SUPABASE_KEY"],
            "Authorization": f"Bearer {st.secrets['SUPABASE_KEY']}",
            "Content-Type": "application/json",
            "Prefer": "return=minimal"
        }
        requests.post(url, headers=headers, data=dumps(data))
    except Exception as e:
        st.error(f"Database Error: {e}")

# --- 2. LOGIN / SESSION STATE ---
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "user_email" not in st.session_state:
    st.session_state.user_email = ""

if "temperature" not in st.session_state: st.session_state.temperature = 25.0
if "humidity" not in st.session_state: st.session_state.humidity = 50.0
if "weather_details" not in st.session_state: st.session_state.weather_details = None

# --- YOUR DEPLOYED APP URL ---
APP_URL = "https://crop-recommendation-system2-ebmynga3yum9tusjf5hm2v.streamlit.app"

# --- 3. LOGIN & REGISTER UI ---
if not st.session_state.logged_in:
    st.title("🔐 Crop System Login")
    tab1, tab2 = st.tabs(["Login", "Register"])
    
    with tab1:
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_pass")
        
        if st.button("Log In", use_container_width=True):
            payload = {"email": email, "password": password}
            res = supabase_request("token?grant_type=password", payload)
            if res and res.status_code == 200:
                st.session_state.logged_in = True
                st.session_state.user_email = email
                st.rerun()
            else: st.error("Invalid login.")
        
    with tab2:
        reg_email = st.text_input("New Email", key="reg_email")
        reg_password = st.text_input("New Password", type="password", key="reg_pass")
        if st.button("Create Account"):
            is_valid, err = validate_password(reg_password)
            if not is_valid: st.warning(err)
            else:
                # ✅ FIXED: Added emailRedirectTo so confirmation email
                # points to deployed app instead of localhost:3000
                res = supabase_request("signup", {
                    "email": reg_email,
                    "password": reg_password,
                    "options": {
                        "emailRedirectTo": APP_URL
                    }
                })
                if res and res.status_code in [200, 201]:
                    st.success("✅ Account created! Please check your email to confirm your account.")
                else:
                    st.error("Registration failed.")
    st.stop() 

# --- 4. MAIN APP INTERFACE ---
languages = {
    "English": "en", "Hindi": "hi", "Marathi": "mr", "Gujarati": "gu",
    "Punjabi": "pa", "Tamil": "ta", "Telugu": "te", "Kannada": "kn",
    "Malayalam": "ml", "Bengali": "bn", "Urdu": "ur", "Odia": "or"
}

st.sidebar.write(f"👤 {st.session_state.user_email}")
if st.sidebar.button("Logout"):
    st.session_state.logged_in = False
    st.session_state.user_email = ""
    st.rerun()

selected_lang = st.sidebar.selectbox("🌐 Select Language", list(languages.keys()))
lang_code = languages[selected_lang]

def auto_translate(text):
    if lang_code == "en": return text
    try: return GoogleTranslator(source='auto', target=lang_code).translate(text)
    except: return text

ui = {
    "title": {"en":"🌱 Crop Recommendation System","hi":"🌱 फसल अनुशंसा प्रणाली","mr":"🌱 पीक शिफारस प्रणाली"},
    "weather": {"en":"🌦️ Get Weather Data Automatically","hi":"🌦️ मौसम डेटा प्राप्त करें","mr":"🌦️ हवामान माहिती मिळवा"},
    "get_weather": {"en":"Get Weather","hi":"मौसम प्राप्त करें","mr":"हवामान मिळवा"},
    "soil": {"en":"🌾 Enter Soil Details","hi":"🌾 मिट्टी का विवरण दर्ज करें","mr":"🌾 मातीची माहिती भरा"},
    "predict": {"en":"🌾 Predict Best Crop","hi":"🌾 सर्वश्रेष्ठ फसल चुनें","mr":"🌾 सर्वोत्तम पीक निवडा"},
    "best": {"en":"🌱 Best Crop","hi":"🌱 सर्वश्रेष्ठ फसल","mr":"🌱 सर्वोत्तम पीक"},
    "top3": {"en":"🌟 Top 3 Crops","hi":"🌟 शीर्ष 3 फसलें","mr":"🌟 टॉप 3 पिके"}
}

def t(key):
    if key in ui and lang_code in ui[key]: return ui[key][lang_code]
    return auto_translate(ui[key]["en"]) if key in ui else key

@st.cache_resource
def load_assets():
    with open("crop_model.pkl", "rb") as f: model = pickle.load(f)
    with open("scaler.pkl", "rb") as f: scaler = pickle.load(f)
    return model, scaler

try: model, scaler = load_assets()
except: st.error("Model files missing!"); st.stop()

st.title(t("title"))

st.subheader(t("weather"))

@st.cache_data
def get_states():
    url = "https://countriesnow.space/api/v0.1/countries/states"
    res = requests.post(url, json={"country": "India"}).json()
    return sorted([s["name"] for s in res["data"]["states"]])

@st.cache_data
def get_cities(state):
    url = "https://countriesnow.space/api/v0.1/countries/state/cities"
    res = requests.post(url, json={"country": "India", "state": state}).json()
    return sorted(res["data"])

states = get_states()
selected_state = st.selectbox("Select State", states)

cities = get_cities(selected_state)
selected_city = st.selectbox("Select City", cities)

city = selected_city

if st.button(t("get_weather")):
    try:
        api_key = "e51162e5dafa3efd206ae70cef29fd26"
        w_url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"
        response = requests.get(w_url).json()
        if "main" in response:
            st.session_state.temperature = response["main"]["temp"]
            st.session_state.humidity = response["main"]["humidity"]
            st.session_state.weather_details = {
                "temp": response["main"]["temp"],
                "hum": response["main"]["humidity"],
                "pressure": response["main"]["pressure"],
                "wind": response["wind"]["speed"],
                "desc": response["weather"][0]["description"],
                "city": response["name"]
            }
            st.success(f"Weather for {city} updated!")
        else:
            st.error("Invalid city name")
    except:
        st.error("Error fetching weather")

if st.session_state.weather_details:
    wd = st.session_state.weather_details
    st.info(f"📍 **{wd['city']}**: {wd['desc'].title()}")
    w_col1, w_col2, w_col3 = st.columns(3)
    w_col1.metric("🌡️ Temp", f"{wd['temp']}°C")
    w_col2.metric("💧 Humidity", f"{wd['hum']}%")
    w_col3.metric("💨 Wind", f"{wd['wind']} m/s")
    st.write(f"⏲️ **Pressure**: {wd['pressure']} hPa")

st.subheader(t("soil"))
col1, col2, col3 = st.columns(3)

with col1:
    N = st.number_input("Nitrogen", 0, 200, value=50)
    temp_input = st.number_input("Temperature", 0.0, 50.0, value=float(st.session_state.temperature))

with col2:
    P = st.number_input("Phosphorus", 0, 200, value=50)
    hum_input = st.number_input("Humidity", 0.0, 100.0, value=float(st.session_state.humidity))

with col3:
    K = st.number_input("Potassium", 0, 200, value=50)
    ph = st.number_input("pH value", 0.0, 14.0, value=6.5)

rainfall = st.number_input("Rainfall", 0.0, 500.0, value=100.0)

if st.button(t("predict")):
    input_data = pd.DataFrame([[N, P, K, temp_input, hum_input, ph, rainfall]],
                              columns=["N","P","K","temperature","humidity","ph","rainfall"])
    scaled = scaler.transform(input_data)
    probs = model.predict_proba(scaled)
    top3_idx = probs[0].argsort()[-3:][::-1]

    st.subheader(t("best"))
    st.success(auto_translate(model.classes_[top3_idx[0]].upper()))

    st.subheader(t("top3"))
    for i in top3_idx:
        st.write(f"✅ {auto_translate(model.classes_[i])}")

    st.info(f"Summary: Based on your Nitrogen ({N}), Temperature ({temp_input}°C), and Rainfall ({rainfall}mm), these crops are most likely to thrive.")

    fig, ax = plt.subplots()
    ax.bar(["N","P","K"], [N,P,K], color=['#4CAF50', '#2196F3', '#FFC107'])
    st.pyplot(fig)

    # --- SAVE DATA TO DATABASE ---
    data = {
        "user_email": st.session_state.user_email,
        "nitrogen": int(N),
        "phosphorus": int(P),
        "potassium": int(K),
        "temperature": float(temp_input),
        "humidity": float(hum_input),
        "ph": float(ph),
        "rainfall": float(rainfall),
        "predicted_crop": str(model.classes_[top3_idx[0]])
    }

    insert_crop_history(data)
    insert_crop_history(data)
