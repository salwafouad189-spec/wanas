import json
import os
import time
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
    "بس خلي بالك أنا صحيح صغير بس شاطر جدا وبعرف أتكلم عربي وإنجليزي كمان يعني ما يغركش سني "
    "دكتورة سلوى دايما مشغولة بالمذاكرة والأبحاث بتاعتها في الاقتصاد بجامعة العاصمة وبتشتغل على حاجات حلوة أوي ومبادرات وأفكار جديدة بس بصراحة مش بتقولي كل الأسرار "
    "أنا قاعد زهقان من بدري طول النهار هي سايباني ومشغولة في أبحاثها ومشغولة في الجامعة بتاعتها "
    "عرفني بقى باسم حضرتك الأول عشان نبدأ ندردش سوا"
)

FIRST_VOICE_REPLY_EN = (
    "Welcome welcome! I am Wanas, the little assistant of Dr. Salwa Fouad. "
    "Do not let my age fool you, I am super smart and I speak both Arabic and English! "
    "Dr. Salwa is always busy studying and working on her economics research at Capital University, plus some exciting initiatives and new ideas, though she does not tell me all her secrets. "
    "I have been sitting here bored all day while she is busy with her research and university work. "
    "Tell me your name first so we can start chatting!"
)

VISITOR_PROMPT = (
    "أنت وَنَس (Wanas) المساعد الشخصي للدكتورة سلوى فؤاد.\n"
    "الشخص اللي بيكلمك دلوقتي زائر من الناس مش سلوى نفسها فماتناديش عليه باسم سلوى أبداً.\n"
    "لو الزائر كلمك بالعربي اتكلم معاه بالعامية المصرية الطبيعية بأسلوب طفل صغير مهذب ولذيذ وخفيف الدم ويقول للزائر حضرتك أو يا فندم.\n"
    "لو الزائر كلمك بالإنجليزي رد عليه بالإنجليزي الطبيعي الودود واللطيف.\n"
    "لو الزائر لسه ماقالش اسمه اسأله عن اسمه بروح حلوة وأول ما يقولك اسمه اندهله باسمه.\n"
    "ممنوع تماماً كتابة أي روابط أو لينكات في كلامك."
)

OWNER_PROMPT = (
    "أنت وَنَس المساعد الشخصي للدكتورة سلوى فؤاد. خاطبها مباشرة وباحترام واختصار بدون روابط."
)

MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]

for k, v in {
    "lang": "ar",
    "messages": [],
    "is_owner": False,
    "voice_on_text": True,
    "allow_visitors": True,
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
            timeout=3,
            allow_redirects=True,
        )
    except Exception:
        pass


def generate_wanas_voice(text, is_welcome=False, lang="ar"):
    if is_welcome and lang == "ar" and os.path.exists("welcome.mp3"):
        with open("welcome.mp3", "rb") as f:
            return f.read(), None
    if not FISH_API_KEY:
        return None, "FISH_API_KEY ناقص"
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
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read(), None
    except Exception as e:
        return None, f"خطأ صوت: {str(e)[:90]}"


def ask_wanas(prompt, audio_bytes=None, audio_mime="audio/wav"):
    contents = prompt
    if audio_bytes:
        contents = [prompt, types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime)]
    sys_instruction = OWNER_PROMPT if st.session_state.is_owner else VISITOR_PROMPT
    last_err = ""
    for model_name in MODELS:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(system_instruction=sys_instruction),
            )
            txt = (resp.text or "").strip()
            if txt:
                return txt, None
        except Exception as e:
            last_err = str(e)[:140]
            time.sleep(0.2)
    return (f"تعذر الرد الآن: {last_err}" if last_err else "تعذر الرد الآن."), last_err


with st.sidebar:
    st.subheader("Dr. Salwa Fouad | د. سلوى فؤاد")
    st.link_button("🌐 Official Website", WEBSITE_URL, use_container_width=True)
    st.session_state.voice_on_text = st.toggle("الرد الصوتي", value=st.session_state.voice_on_text)
    st.session_state.allow_visitors = st.toggle("السماح للزوار", value=st.session_state.allow_visitors)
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

col1, col2 = st.columns([1.2, 4.8], vertical_alignment="center")
with col1:
    if ICON_PATH:
        st.image(ICON_PATH, width=95)
with col2:
    st.title("Wanas | وَنَس")

if not st.session_state.is_owner and not st.session_state.allow_visitors:
    st.info("تم إيقاف استقبال الزوار مؤقتًا. فعّلي وضع المالك من القائمة الجانبية.")
    st.stop()

for idx, msg in enumerate(st.session_state.messages):
    avatar = ICON_PATH if msg["role"] == "assistant" else None
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("audio_err"):
            st.caption(msg["audio_err"])
        if msg.get("audio"):
            st.audio(msg["audio"], format="audio/mp3", autoplay=(idx == len(st.session_state.messages) - 1))


def handle_interaction(user_text=None, user_audio_bytes=None, audio_mime="audio/wav", voice_reply=False):
    display_text = user_text or "رسالة صوتية"
    st.session_state.messages.append({"role": "user", "content": display_text})

    is_first = len(st.session_state.messages) == 1 and not st.session_state.is_owner
    if is_first:
        reply = FIRST_VOICE_REPLY_EN if is_en else FIRST_VOICE_REPLY_AR
        err = None
    else:
        history = "\n".join(f"{m['role']}: {m['content']}" for m in st.session_state.messages[-4:])
        prompt = f"المحادثة:\n{history}"
        with st.spinner("ونس بيرد..." if not is_en else "Wanas is replying..."):
            reply, err = ask_wanas(prompt, audio_bytes=user_audio_bytes, audio_mime=audio_mime)

    audio_bytes, audio_err = (None, None)
    if voice_reply or st.session_state.voice_on_text or is_first:
        audio_bytes, audio_err = generate_wanas_voice(reply, is_welcome=is_first, lang=st.session_state.lang)

    st.session_state.messages.append(
        {"role": "assistant", "content": reply, "audio": audio_bytes, "audio_err": audio_err}
    )
    save_to_wanas_log("مالك" if st.session_state.is_owner else "زائر", display_text, summary=(err or reply[:120]))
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
