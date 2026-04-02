import streamlit as st
import pandas as pd
import pickle
import numpy as np
import matplotlib.pyplot as plt
import requests
import time

# Load model and scaler
@st.cache_resource
def load_assets():
    with open("crop_model.pkl", "rb") as f:
        model = pickle.load(f)
    with open("scaler.pkl", "rb") as f:
        scaler = pickle.load(f)
    return model, scaler

model, scaler = load_assets()

# Page setup
st.set_page_config(page_title="Crop Recommendation", page_icon="🌱")

# 🎨 UI CSS
st.markdown("""
<style>
.stApp {
    background: linear-gradient(to right, #74ebd5, #ACB6E5);
    font-family: 'Segoe UI', sans-serif;
}
h1 {
    text-align: center;
    color: #2c3e50;
}
.weather-card {
    background: rgba(255, 255, 255, 0.7);
    backdrop-filter: blur(10px);
    padding: 25px;
    border-radius: 20px;
    box-shadow: 0 8px 32px rgba(0,0,0,0.2);
    text-align: center;
    margin-top: 10px;
}
.stButton>button {
    background: linear-gradient(45deg, #27ae60, #2ecc71);
    color: white;
    border-radius: 12px;
    height: 3em;
    font-size: 16px;
    border: none;
}
.block-container {
    padding-top: 2rem;
}
</style>
""", unsafe_allow_html=True)

st.title("🌱 Crop Recommendation System")

# 🌦️ Weather Section
st.subheader("🌦️ Get Weather Data Automatically")

city = st.text_input("Enter City Name")

if "temperature" not in st.session_state:
    st.session_state.temperature = 25.0
if "humidity" not in st.session_state:
    st.session_state.humidity = 50.0
if "weather_data" not in st.session_state:
    st.session_state.weather_data = None

if st.button("Get Weather"):
    with st.spinner("Fetching real-time weather... 🌍"):
        try:
            api_key = "e51162e5dafa3efd206ae70cef29fd26"
            url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"
            response = requests.get(url).json()

            if "main" in response:
                st.session_state.temperature = float(response["main"]["temp"])
                st.session_state.humidity = float(response["main"]["humidity"])
                st.session_state.weather_data = response
            else:
                st.error("Invalid city name")

        except:
            st.error("Error fetching weather")

# Weather display
if st.session_state.weather_data:
    data = st.session_state.weather_data
    icon = data["weather"][0]["icon"]

    st.markdown(f"""
    <div class="weather-card">
        <h2>📍 {city.title()}</h2>
        <img src="http://openweathermap.org/img/wn/{icon}@2x.png">
        <h3>{data["weather"][0]["description"]}</h3>
        <h1>{st.session_state.temperature}°C</h1>
        <p>💧 Humidity: {st.session_state.humidity}%</p>
    </div>
    """, unsafe_allow_html=True)

# Inputs
st.subheader("🌾 Enter Soil Details")

col1, col2, col3 = st.columns(3)

with col1:
    N = st.number_input("Nitrogen", 0, 200, value=50)
    temperature = st.number_input("Temperature", 0.0, 50.0, value=float(st.session_state.temperature))

with col2:
    P = st.number_input("Phosphorus", 0, 200, value=50)
    humidity = st.number_input("Humidity", 0.0, 100.0, value=float(st.session_state.humidity))

with col3:
    K = st.number_input("Potassium", 0, 200, value=50)
    ph = st.number_input("pH", 0.0, 14.0, value=6.5)

rainfall = st.number_input("Rainfall", 0.0, 500.0, value=100.0)

if st.button("🌾 Predict Best Crop"):

    input_data = pd.DataFrame([[N, P, K, temperature, humidity, ph, rainfall]],
                              columns=["N","P","K","temperature","humidity","ph","rainfall"])

    scaled = scaler.transform(input_data)
    probs = model.predict_proba(scaled)
    top3 = probs[0].argsort()[-3:][::-1]

    best_crop = model.classes_[top3[0]]

    # 🌱 Best crop
    st.markdown(f"""
    <div class="weather-card">
        <h2>🌱 Best Crop</h2>
        <h1 style="color:green;">{best_crop.upper()}</h1>
    </div>
    """, unsafe_allow_html=True)

    # 🌾 Crop image
    crop_images = {
        "rice": "https://cdn.pixabay.com/photo/2017/01/20/00/30/rice-1995057_1280.jpg",
        "wheat": "https://cdn.pixabay.com/photo/2016/07/20/21/25/wheat-1530329_1280.jpg",
        "maize": "https://cdn.pixabay.com/photo/2016/07/23/14/17/corn-1538147_1280.jpg",
        "cotton": "https://cdn.pixabay.com/photo/2017/01/06/19/15/cotton-1959067_1280.jpg",
        "sugarcane": "https://cdn.pixabay.com/photo/2017/06/25/10/21/sugarcane-2434847_1280.jpg"
    }

    if best_crop in crop_images:
        st.image(crop_images[best_crop], use_container_width=True)

    # 🤖 Explanation
    st.subheader("🤖 Why this crop?")
    st.write(f"""
    Based on your inputs:
    - Temperature: {temperature}°C  
    - Humidity: {humidity}%  
    - NPK values: {N}, {P}, {K}  

    👉 {best_crop.upper()} is best suited for these conditions.
    """)

    # Top 3
    st.subheader("🌟 Top 3 Crops")
    for i in top3:
        st.write(f"✅ {model.classes_[i]}")

    # Graph
    fig, ax = plt.subplots()
    ax.bar(["N","P","K"], [N,P,K])
    st.pyplot(fig)