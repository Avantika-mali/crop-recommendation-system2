import pickle
import re
import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components
from deep_translator import GoogleTranslator


# =========================================================
# PAGE CONFIG
# =========================================================
st.set_page_config(
    page_title="Crop Recommendation System",
    page_icon=":seedling:",
    layout="wide",
)


# =========================================================
# APP SETTINGS
# =========================================================
APP_URL = "https://crop-recommendation-system2-ebmynga3yum9tusjf5hm2v.streamlit.app"

LANGUAGES = {
    "English": "en",
    "Hindi": "hi",
    "Marathi": "mr",
    "Gujarati": "gu",
    "Punjabi": "pa",
    "Tamil": "ta",
    "Telugu": "te",
    "Kannada": "kn",
    "Malayalam": "ml",
    "Bengali": "bn",
    "Urdu": "ur",
    "Odia": "or",
}


# =========================================================
# SESSION STATES
# =========================================================
DEFAULT_SESSION_STATE = {
    "logged_in": False,
    "user_email": "",
    "access_token": "",
    "temperature": 25.0,
    "humidity": 50.0,
    "weather_details": None,
    "selected_language": "English",
    "show_login_popup": False,
    "show_register_popup": False,
    "show_verified_popup": False,
    "show_logout_popup": False,
    "pending_verification_email": "",
    "register_popup_message": "",
}

for key, value in DEFAULT_SESSION_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value


def load_styles():
    css_path = Path("ui/styles.css")
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def render_hero(title, subtitle):
    st.markdown(
        f"""
        <div class="hero-shell" tabindex="-1" contenteditable="false">
            <h1 class="hero-title">{title}</h1>
            <p class="hero-sub">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_intro(title, subtitle):
    st.markdown(
        f"""
        <div class="section-shell" tabindex="-1" contenteditable="false">
            <p class="section-title">{title}</p>
            <p class="section-sub">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_signal_row(item1, item2, item3):
    st.markdown(
        f"""
        <div class="signal-row" tabindex="-1" contenteditable="false">
            <div class="signal-item"><span class="signal-dot"></span>{item1}</div>
            <div class="signal-item"><span class="signal-dot"></span>{item2}</div>
            <div class="signal-item"><span class="signal-dot"></span>{item3}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# =========================================================
# LANGUAGE HELPERS
# =========================================================
def get_lang_code():
    return LANGUAGES.get(st.session_state.selected_language, "en")


@st.cache_data(show_spinner=False)
def translate_cached(text, target_language):
    if target_language == "en":
        return text

    try:
        return GoogleTranslator(source="auto", target=target_language).translate(text)
    except Exception:
        return text


def tr(text):
    return translate_cached(text, get_lang_code())


load_styles()


# =========================================================
# POPUP HELPERS
# =========================================================
def show_popup(title, message, button_label="OK", link_label=None, link_url=None):
    if hasattr(st, "dialog"):

        @st.dialog(title)
        def popup():
            st.write(message)
            if link_label and link_url:
                st.link_button(link_label, link_url, use_container_width=True)
            if st.button(button_label, use_container_width=True):
                st.rerun()

        popup()
    else:
        # Fallback for Streamlit versions/environments where dialog is unreliable.
        alert_text = f"{title}\n\n{message}"
        components.html(
            f"<script>window.alert({json.dumps(alert_text)});</script>",
            height=0,
        )
        st.success(f"{title}: {message}")
        if link_label and link_url:
            st.link_button(link_label, link_url, use_container_width=True)


def auth_redirect_detected():
    if not hasattr(st, "query_params"):
        return False
    auth_keys = {"code", "access_token", "refresh_token", "token_hash", "type"}
    return bool(auth_keys.intersection(set(st.query_params.keys())))


def is_signup_verification_redirect():
    if not hasattr(st, "query_params"):
        return False
    redirect_type = str(st.query_params.get("type", "")).lower()
    has_verification_token = bool(
        st.query_params.get("code", "") or st.query_params.get("token_hash", "")
    )
    return redirect_type in {"signup", "email"} and has_verification_token


def clear_query_parameters():
    if hasattr(st, "query_params") and hasattr(st.query_params, "clear"):
        st.query_params.clear()
    elif hasattr(st, "experimental_set_query_params"):
        st.experimental_set_query_params()


if auth_redirect_detected() and not st.session_state.logged_in:
    if is_signup_verification_redirect() and st.session_state.pending_verification_email:
        st.session_state.show_verified_popup = True
        st.session_state.pending_verification_email = ""
    clear_query_parameters()


# =========================================================
# PASSWORD VALIDATION
# =========================================================
def validate_password(password):
    errors = []

    if len(password) < 8:
        errors.append("- Be at least 8 characters long")

    if not re.search(r"[a-zA-Z]", password):
        errors.append("- Contain at least one alphabet")

    if not re.search(r"\d", password):
        errors.append("- Contain at least one numeric digit")

    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        errors.append("- Contain at least one special character")

    if not errors:
        return True, ""

    return False, "Please make your password stronger!\n\n" + "\n".join(errors)


def validate_email(email):
    if not email:
        return False

    pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
    return bool(re.match(pattern, email.strip()))


# =========================================================
# SUPABASE HELPERS
# =========================================================
def supabase_headers(access_token=None):
    token = access_token or st.secrets["SUPABASE_KEY"]
    return {
        "apikey": st.secrets["SUPABASE_KEY"],
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Client-Info": "crop-recommendation-streamlit",
    }


def supabase_request(endpoint, data):
    try:
        url = f"{st.secrets['SUPABASE_URL']}/auth/v1/{endpoint}"
        return requests.post(
            url,
            headers=supabase_headers(),
            json=data,
            timeout=10,
        )
    except Exception as e:
        st.error(tr(f"Connection Error: {e}"))
        return None


def insert_user(email, access_token=None):
    try:
        url = f"{st.secrets['SUPABASE_URL']}/rest/v1/users"
        headers = {
            **supabase_headers(access_token),
            "Prefer": "resolution=merge-duplicates,return=minimal",
        }
        data = {
            "username": email,
            "role": "user",
        }
        requests.post(url, headers=headers, json=data, timeout=10)
    except Exception as e:
        st.error(tr(f"Database Error: {e}"))


def insert_crop_history(data):
    try:
        url = f"{st.secrets['SUPABASE_URL']}/rest/v1/crop_history"
        headers = {
            **supabase_headers(),
            "Prefer": "return=minimal",
        }
        requests.post(url, headers=headers, json=data, timeout=10)
    except Exception as e:
        st.error(tr(f"Database Error: {e}"))


def get_error_message(response, fallback):
    if response is None:
        return fallback

    try:
        body = response.json()
    except Exception:
        return fallback

    return body.get("msg") or body.get("message") or body.get("error_description") or fallback


def is_email_confirmed(auth_response):
    try:
        user = auth_response.json().get("user", {})
    except Exception:
        return False

    return bool(user.get("email_confirmed_at") or user.get("confirmed_at"))


def get_access_token(auth_response):
    try:
        return auth_response.json().get("access_token", "")
    except Exception:
        return ""


def signup_account_exists(signup_response):
    try:
        body = signup_response.json()
    except Exception:
        return False

    user = body.get("user") or {}
    return user.get("identities") == []


# =========================================================
# LOGIN / REGISTER
# =========================================================
if not st.session_state.logged_in:
    language = st.sidebar.selectbox(
        tr("Select Language"),
        list(LANGUAGES.keys()),
        index=list(LANGUAGES.keys()).index(st.session_state.selected_language),
    )
    st.session_state.selected_language = language

    if st.session_state.show_logout_popup:
        st.session_state.show_logout_popup = False
        show_popup(
            tr("Logged Out"),
            tr("You have logged out successfully."),
            tr("Close"),
        )

    if st.session_state.show_verified_popup:
        st.session_state.show_verified_popup = False
        show_popup(
            tr("Email Verified"),
            tr("Your email has been verified. Please visit our website and log in to continue."),
            tr("Close"),
            tr("Visit Website"),
            APP_URL,
        )

    if st.session_state.show_register_popup:
        st.session_state.show_register_popup = False
        popup_message = st.session_state.register_popup_message or (
            "Account created successfully. Please verify your email, then visit our website to log in."
        )
        st.session_state.register_popup_message = ""
        show_popup(
            tr("Check Your Email"),
            tr(popup_message),
            tr("Close"),
            tr("Visit Website"),
            APP_URL,
        )

    render_hero(
        tr("Crop Recommendation System"),
        tr("Smart, sustainable crop planning with weather-aware recommendations."),
    )
    render_signal_row(
        tr("Nature-First Intelligence"),
        tr("Secure Email Verification"),
        tr("Multilingual Experience"),
    )

    render_section_intro(
        tr("Account Access"),
        tr("Register once, verify by email, then login to continue."),
    )

    tab1, tab2 = st.tabs([tr("Login"), tr("Register")])

    with tab1:
        email = st.text_input(tr("Email"), key="login_email")
        password = st.text_input(tr("Password"), type="password", key="login_pass")

        if st.button(tr("Log In"), use_container_width=True):
            email = email.strip().lower()

            if not email or not password:
                st.warning(tr("Please enter both email and password."))
            elif not validate_email(email):
                st.warning(tr("Please enter a valid email address."))
            else:
                response = supabase_request(
                    "token?grant_type=password",
                    {
                        "email": email,
                        "password": password,
                    },
                )

                if response is not None and response.status_code == 200:
                    if is_email_confirmed(response):
                        st.session_state.logged_in = True
                        st.session_state.user_email = email
                        st.session_state.access_token = get_access_token(response)
                        st.session_state.pending_verification_email = ""
                        insert_user(email, st.session_state.access_token)
                        st.session_state.show_login_popup = True
                        st.rerun()
                    else:
                        st.warning(tr("Please verify your email before logging in."))
                else:
                    message = get_error_message(response, "Invalid email or password.")
                    if "confirm" in message.lower() or "verify" in message.lower():
                        st.warning(tr("Please verify your email before logging in."))
                    else:
                        st.error(tr(message))

    with tab2:
        reg_email = st.text_input(tr("New Email"), key="reg_email")
        reg_password = st.text_input(tr("New Password"), type="password", key="reg_pass")
        confirm_password = st.text_input(
            tr("Confirm Password"),
            type="password",
            key="reg_confirm_pass",
        )

        if st.button(tr("Create Account"), use_container_width=True):
            reg_email = reg_email.strip().lower()
            is_valid, error = validate_password(reg_password)

            if not reg_email or not reg_password or not confirm_password:
                st.warning(tr("Please enter email, password, and confirm password."))
            elif not validate_email(reg_email):
                st.warning(tr("Please enter a valid email address."))
            elif reg_password != confirm_password:
                st.warning(tr("Passwords do not match."))
            elif not is_valid:
                st.warning(tr(error))
            else:
                response = supabase_request(
                    "signup",
                    {
                        "email": reg_email,
                        "password": reg_password,
                        "options": {
                            "emailRedirectTo": APP_URL,
                        },
                    },
                )

                if response is not None and response.status_code in [200, 201]:
                    if signup_account_exists(response):
                        st.session_state.pending_verification_email = ""
                        st.warning(
                            tr(
                                "This email is already registered. Please verify your email if needed, then log in."
                            )
                        )
                    else:
                        st.session_state.pending_verification_email = reg_email
                        st.session_state.register_popup_message = (
                            "Account created successfully. Please verify your email from your inbox, then log in."
                        )
                        st.session_state.show_register_popup = True
                        st.rerun()
                else:
                    st.error(tr(get_error_message(response, "Registration failed.")))

    st.stop()


# =========================================================
# LANGUAGE SETTINGS AFTER LOGIN
# =========================================================
selected_lang = st.sidebar.selectbox(
    tr("Select Language"),
    list(LANGUAGES.keys()),
    index=list(LANGUAGES.keys()).index(st.session_state.selected_language),
)

st.session_state.selected_language = selected_lang


if st.session_state.show_login_popup:
    st.session_state.show_login_popup = False
    show_popup(
        tr("Login Successful"),
        tr("Welcome back. You are now logged in."),
        tr("Continue"),
    )


# =========================================================
# SIDEBAR
# =========================================================
st.sidebar.write(f"{tr('User')}: {st.session_state.user_email}")

if st.sidebar.button(tr("Logout")):
    st.session_state.logged_in = False
    st.session_state.user_email = ""
    st.session_state.access_token = ""
    st.session_state.show_logout_popup = True
    st.rerun()


# =========================================================
# LOAD MODEL
# =========================================================
@st.cache_resource
def load_assets():
    with open("crop_model.pkl", "rb") as f:
        model = pickle.load(f)

    with open("scaler.pkl", "rb") as f:
        scaler = pickle.load(f)

    return model, scaler


try:
    model, scaler = load_assets()
except Exception as e:
    st.error(tr(f"Model loading error: {e}"))
    st.stop()


# =========================================================
# MAIN TITLE
# =========================================================
render_hero(
    tr("Crop Recommendation System"),
    tr("Promoting greener farming through data-driven crop recommendations."),
)
render_signal_row(
    tr("Eco-Positive Decisions"),
    tr("Live Weather Sync"),
    tr("Model-Driven Insights"),
)


# =========================================================
# WEATHER SECTION
# =========================================================
render_section_intro(
    tr("Weather Intelligence"),
    tr("Fetch live weather for your location to prefill temperature and humidity."),
)


@st.cache_data
def get_states():
    try:
        url = "https://countriesnow.space/api/v0.1/countries/states"
        response = requests.post(url, json={"country": "India"}, timeout=15).json()
        return sorted([state["name"] for state in response["data"]["states"]])
    except Exception:
        return ["Maharashtra", "Karnataka", "Tamil Nadu", "Uttar Pradesh", "Gujarat"]


@st.cache_data
def get_cities(state):
    try:
        url = "https://countriesnow.space/api/v0.1/countries/state/cities"
        response = requests.post(
            url,
            json={
                "country": "India",
                "state": state,
            },
            timeout=15,
        ).json()
        return sorted(response["data"])
    except Exception:
        return []


states = get_states()

weather_col1, weather_col2 = st.columns(2)
with weather_col1:
    selected_state = st.selectbox(tr("Select State"), states)
with weather_col2:
    cities = get_cities(selected_state)
    city_options = cities if cities else [selected_state]
    selected_city = st.selectbox(tr("Select City"), city_options)

city = selected_city


# =========================================================
# GET WEATHER
# =========================================================
if st.button(tr("Get Weather")):
    try:
        lookup_city = city
        if not cities:
            st.info(tr("Using selected state as city fallback for weather lookup."))
            lookup_city = selected_state

        api_key = st.secrets.get("OPENWEATHER_API_KEY", "")

        if not api_key:
            st.warning(
                tr(
                    "Weather API key is missing. Add OPENWEATHER_API_KEY in Streamlit secrets."
                )
            )
        else:
            weather_url = (
                "https://api.openweathermap.org/data/2.5/weather?"
                f"q={lookup_city},IN&appid={api_key}&units=metric"
            )

            with st.spinner(tr("Fetching weather details...")):
                response = requests.get(weather_url, timeout=15).json()

            if response.get("cod") == 200:
                st.session_state.temperature = response["main"]["temp"]
                st.session_state.humidity = response["main"]["humidity"]
                st.session_state.weather_details = {
                    "temp": response["main"]["temp"],
                    "hum": response["main"]["humidity"],
                    "pressure": response["main"]["pressure"],
                    "wind": response["wind"]["speed"],
                    "desc": response["weather"][0]["description"],
                    "city": response["name"],
                }
                st.success(tr(f"Weather for {lookup_city} updated!"))
            else:
                st.error(tr(f"Weather not found for {lookup_city}."))

    except Exception as e:
        st.error(tr(f"Weather Error: {e}"))


# =========================================================
# SHOW WEATHER
# =========================================================
if st.session_state.weather_details:
    weather_details = st.session_state.weather_details

    st.info(f"{weather_details['city']}: {tr(weather_details['desc'].title())}")

    w_col1, w_col2, w_col3 = st.columns(3)

    w_col1.metric(tr("Temperature"), f"{weather_details['temp']} C")
    w_col2.metric(tr("Humidity"), f"{weather_details['hum']}%")
    w_col3.metric(tr("Wind"), f"{weather_details['wind']} m/s")

    st.write(f"{tr('Pressure')}: {weather_details['pressure']} hPa")


# =========================================================
# SOIL DETAILS
# =========================================================
render_section_intro(
    tr("Soil Profile"),
    tr("Provide nutrient and rainfall inputs for an accurate crop suitability forecast."),
)

col1, col2, col3 = st.columns(3)

with col1:
    N = st.number_input(tr("Nitrogen"), 0, 200, value=50)
    temp_input = st.number_input(
        tr("Temperature"),
        0.0,
        50.0,
        value=float(st.session_state.temperature),
    )

with col2:
    P = st.number_input(tr("Phosphorus"), 0, 200, value=50)
    hum_input = st.number_input(
        tr("Humidity"),
        0.0,
        100.0,
        value=float(st.session_state.humidity),
    )

with col3:
    K = st.number_input(tr("Potassium"), 0, 200, value=50)
    ph = st.number_input(tr("pH value"), 0.0, 14.0, value=6.5)

rainfall = st.number_input(tr("Rainfall"), 0.0, 500.0, value=100.0)


# =========================================================
# PREDICT BUTTON
# =========================================================
if st.button(tr("Predict Best Crop")):
    with st.spinner(tr("Running crop recommendation...")):
        input_data = pd.DataFrame(
            [[N, P, K, temp_input, hum_input, ph, rainfall]],
            columns=["N", "P", "K", "temperature", "humidity", "ph", "rainfall"],
        )

        scaled = scaler.transform(input_data)
        probabilities = model.predict_proba(scaled)
        top3_idx = probabilities[0].argsort()[-3:][::-1]

    render_section_intro(
        tr("Recommendation Results"),
        tr("Your top matches are ranked by model confidence and local conditions."),
    )
    st.subheader(tr("Best Crop"))
    st.success(tr(model.classes_[top3_idx[0]].upper()))

    st.subheader(tr("Top 3 Crops"))

    for index in top3_idx:
        st.write(f"- {tr(model.classes_[index])}")

    st.info(
        tr(
            f"Summary: Based on your Nitrogen ({N}), Temperature ({temp_input} C), "
            f"and Rainfall ({rainfall} mm), these crops are most likely to thrive."
        )
    )

    st.markdown('<div class="chart-shell">', unsafe_allow_html=True)
    fig, ax = plt.subplots()
    ax.bar(["N", "P", "K"], [N, P, K], color=["#4CAF50", "#2196F3", "#FFC107"])
    ax.set_title(tr("Soil Nutrient Levels"))
    ax.set_ylabel(tr("Value"))
    st.pyplot(fig)
    st.markdown("</div>", unsafe_allow_html=True)

    history = {
        "user_email": st.session_state.user_email,
        "nitrogen": int(N),
        "phosphorus": int(P),
        "potassium": int(K),
        "temperature": float(temp_input),
        "humidity": float(hum_input),
        "ph": float(ph),
        "rainfall": float(rainfall),
        "predicted_crop": str(model.classes_[top3_idx[0]]),
    }

    insert_crop_history(history)
