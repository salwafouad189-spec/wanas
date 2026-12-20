import html
import json
import os
import re
import time
import urllib.error
import urllib.request
import requests
import streamlit as st
from google import genai
from google.genai import types


def find_icon():
    files = os.listdir(".")
    for ext in (".png", ".webp", ".jpg", ".jpeg"):
        for f in files:
            if f.lower().endswith(ext):
                return f
    return None


ICON_PATH = find_icon()

st.set_page_config(
    page_title="Wanas | وَنَس",
    page_icon=ICON_PATH or "🤖",
    layout="centered",
)

st.markdown(
    """
    <style>
    footer {visibility: hidden; display: none !important;}
    #MainMenu {visibility: hidden; display: none !important;}
    .block-container {padding-top: 4rem !important;}
    div.stButton {
        display: flex;
        justify-content: flex-end;
        margin-bottom: 0.25rem !important;
    }
    div.stButton > button {
        padding: 0.2rem 0.75rem !important;
        min-height: 0 !important;
        height: auto !important;
        font-size: 0.85rem !important;
        border-radius: 12px !important;
        width: auto !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

API_KEY = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
if not API_KEY:
    st.error("مفتاح GEMINI_API_KEY مش متضاف في إعدادات Secrets.")
    st.stop()

FISH_API_KEY = st.secrets.get("FISH_API_KEY", os.environ.get("FISH_API_KEY", ""))
FISH_VOICE_ID = "a86ea6e6f44e4df9977a4083fa8e8da0"
OWNER_PASSCODE = str(st.secrets.get("OWNER_PASSCODE", os.environ.get("OWNER_PASSCODE", ""))).strip()
WANAS_SHEET_URL = "https://script.google.com/macros/s/AKfycbwnyu0CrDj0Bl4dL6EJuwnB3FMwJUI3nPRJVzv2rbNupXJwO3bqgXummhyTmzXGo3ECjQ/exec"

client = genai.Client(api_key=API_KEY)
WEBSITE_URL = "https://sites.google.com/view/salwafouad/home"

FIRST_VOICE_REPLY_AR = (
    "أهلا أهلا بحضرتك نورت الدنيا كلها أنا وَنَس المساعد الصغير بتاع دكتورة سلوى فؤاد "
    "دكتورة سلوى مشغولة في أبحاثها بجامعة العاصمة وبتستقبل الرسائل الواضحة بس "
    "قولي تحب أوصلها إيه باختصار"
)

FIRST_VOICE_REPLY_EN = (
    "Welcome! I am Wanas, Dr. Salwa Fouad's assistant. "
    "Please share your brief message for Dr. Salwa."
)

VISITOR_PROMPT = (
    "أنت وَنَس المساعد الشخصي للدكتورة سلوى فؤاد.\n"
    "خاطب الزائر باحترام واختصار شديد.\n"
    "ممنوع تماماً كتابة أي روابط أو لينكات."
)

OWNER_PROMPT = (
    "أنت وَنَس المساعد الشخصي للدكتورة سلوى فؤاد.\n"
    "خاطبها مباشرة وباحترام واختصار.\n"
    "ممنوع تماماً كتابة أي روابط أو لينكات."
)

MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]

for k, v in {
    "lang": "ar",
    "messages": [],
    "is_owner": False,
    "voice_on_text": False,
    "visitor_name": "",
    "visitor_contact": "",
}.items():
    if k not in st.session_state:
        st.session_state[k] = v

is_en = st.session_state.lang == "en"


def save_to_wanas_log(source, content, summary=""):
    if not WANAS_SHEET_URL:
        return
    try:
        requests.post(
            WANAS_SHEET_URL,
            json={"source": source, "content": content, "summary": summary},
            timeout=2,
            allow_redirects=True,
        )
    except Exception:
        pass


def generate_wanas_voice(text, is_welcome=False, lang="ar"):
    if is_welcome and lang == "ar" and os.path.exists("welcome.mp3"):
        with open("welcome.mp3", "rb") as f:
            return f.read(), None
    if not FISH_API_KEY:
        return None, "Missing FISH_API_KEY"
    payload = json.dumps(
        {"text": text, "reference_id": FISH_VOICE_ID, "format": "mp3"}
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.fish.audio/v1/tts",
        data=payload,
        headers={
            "Authorization": f"Bearer {FISH_API_KEY}",
            "Content-Type": "application/json",
            "model": "s3-pro-free",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            return resp.read(), None
    except Exception:
        return None, "Audio error"


def ask_wanas(full_prompt, audio_bytes=None, audio_mime="audio/wav"):
    contents = full_prompt
    if audio_bytes:
        contents = [
            full_prompt,
            types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime),
        ]
    sys_prompt = OWNER_PROMPT if st.session_state.is_owner else VISITOR_PROMPT
    for model_name in MODELS:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(system_instruction=sys_prompt),
            )
            text = (resp.text or "").strip()
            if text:
                return text
        except Exception:
            time.sleep(0.2)
    return "حاول مرة أخرى بعد قليل." if is_en else "حاول تبعت تاني بعد ثانية."


def transcribe_and_summarize_audio(audio_bytes, audio_mime):
    try:
        resp = client.models.generate_content(
            model=MODELS[0],
            contents=[
                "فرّغ الرسالة الصوتية بدقة ثم اكتب سطر ملخص واحد لطلب المتحدث.",
                types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime),
            ],
        )
        return (resp.text or "").strip()
    except Exception:
        return ""


with st.sidebar:
    st.subheader("Dr. Salwa Fouad | د. سلوى فؤاد")
    st.link_button("🌐 Official Website", WEBSITE_URL, use_container_width=True)
    st.session_state.voice_on_text = st.toggle(
        "الرد الصوتي" if not is_en else "Voice reply",
        value=st.session_state.voice_on_text,
    )
    if not st.session_state.is_owner:
        code = st.text_input("رمز المالك", type="password").strip()
        if st.button("تفعيل وضع المالك"):
            if OWNER_PASSCODE and code == OWNER_PASSCODE:
                st.session_state.is_owner = True
                st.rerun()
            else:
                st.warning("الرمز غير صحيح.")
    else:
        st.success("وضع المالك مفعل")
        if st.button("خروج لوضع الزائر"):
            st.session_state.is_owner = False
            st.rerun()

if st.button("عربي" if is_en else "EN", key="lang_toggle"):
    st.session_state.lang = "ar" if is_en else "en"
    st.rerun()

col1, col2 = st.columns([1.2, 4.8], vertical_alignment="center")
with col1:
    if ICON_PATH:
        st.image(ICON_PATH, width=95)
with col2:
    st.title("Wanas | وَنَس")

if not st.session_state.is_owner and (
    not st.session_state.visitor_name.strip() or not st.session_state.visitor_contact.strip()
):
    with st.form("visitor_gate"):
        name_in = st.text_input("الاسم الكامل")
        contact_in = st.text_input("رقم واتساب أو بريد إلكتروني")
        if st.form_submit_button("بدء المحادثة"):
            if name_in.strip() and contact_in.strip():
                st.session_state.visitor_name = name_in.strip()
                st.session_state.visitor_contact = contact_in.strip()
                st.rerun()
            else:
                st.warning("اكتب الاسم ووسيلة التواصل أولًا.")
    st.stop()

for idx, msg in enumerate(st.session_state.messages):
    avatar = ICON_PATH if msg["role"] == "assistant" else None
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("audio"):
            st.audio(msg["audio"], format="audio/mp3", autoplay=(idx == len(st.session_state.messages) - 1))


def handle_interaction(user_text=None, user_audio_bytes=None, audio_mime="audio/wav", voice_reply=False):
    visitor_tag = (
        "المالك: د. سلوى فؤاد"
        if st.session_state.is_owner
        else f"{st.session_state.visitor_name} ({st.session_state.visitor_contact})"
    )
    transcript = ""
    if user_audio_bytes:
        transcript = transcribe_and_summarize_audio(user_audio_bytes, audio_mime)
    display_text = user_text or (transcript if transcript else "رسالة صوتية")
    st.session_state.messages.append({"role": "user", "content": display_text})

    is_first = len(st.session_state.messages) == 1 and not st.session_state.is_owner
    if is_first:
        reply = FIRST_VOICE_REPLY_EN if is_en else FIRST_VOICE_REPLY_AR
    else:
        history = "\n".join(f"{m['role']}: {m['content']}" for m in st.session_state.messages[-4:])
        prompt = f"المحادثة:\n{history}"
        with st.spinner("ونس بيفكر..."):
            reply = ask_wanas(prompt, audio_bytes=user_audio_bytes, audio_mime=audio_mime)

    audio_bytes = None
    if voice_reply or st.session_state.voice_on_text:
        audio_bytes, _ = generate_wanas_voice(reply, is_welcome=is_first, lang=st.session_state.lang)

    st.session_state.messages.append({"role": "assistant", "content": reply, "audio": audio_bytes})
    save_to_wanas_log(visitor_tag, display_text, summary=transcript or reply[:120])
    st.rerun()


if user_input := st.chat_input("اكتب رسالتك أو سجل صوت...", accept_audio=True):
    user_text = (user_input.text or "").strip()
    user_audio = user_input.audio
    if user_audio is not None:
        handle_interaction(
            user_text=user_text or None,
            user_audio_bytes=user_audio.getvalue(),
            audio_mime=getattr(user_audio, "type", None) or "audio/wav",
            voice_reply=True,
        )
    elif user_text:
        handle_interaction(user_text=user_text, voice_reply=st.session_state.voice_on_text)
