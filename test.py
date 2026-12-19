import html
import json
import os
import re
import time
import urllib.error
import urllib.request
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

st.set_page_config(page_title="Wanas | وَنَس", page_icon=ICON_PATH or "🤖", layout="centered")

st.markdown(
    """
    <style>
    footer {visibility: hidden; display: none !important;}
    #MainMenu {visibility: hidden; display: none !important;}

    div[data-testid="stAudioInput"] {
        background-color: #FFFFFF !important;
        border: 1.5px solid #E2E8F0 !important;
        border-radius: 24px !important;
        padding: 12px 18px !important;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.08) !important;
        margin-top: 12px !important;
        margin-bottom: 12px !important;
    }

    div[data-testid="stAudioInput"] label {
        color: #1E293B !important;
        font-weight: 600 !important;
        font-size: 14px !important;
    }

    div[data-testid="stAudioInput"] button {
        background-color: #FFFFFF !important;
        color: #DC2626 !important;
        border: 2px solid #DC2626 !important;
        border-radius: 50% !important;
        box-shadow: 0 3px 10px rgba(220, 38, 38, 0.2) !important;
    }

    div[data-testid="stChatInput"] {
        background-color: #FFFFFF !important;
        border: 1.5px solid #E2E8F0 !important;
        border-radius: 24px !important;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.08) !important;
        padding: 4px 8px !important;
    }

    div[data-testid="stChatInput"] textarea {
        color: #0F172A !important;
    }

    div[data-testid="stChatInput"] button {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border: 1.5px solid #CBD5E1 !important;
        border-radius: 50% !important;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.12) !important;
    }

    div[data-testid="stChatInput"] button:hover {
        background-color: #F8FAFC !important;
        border-color: #0F172A !important;
    }
    </style>
    """,
    unsafe_allow_html=True
)

API_KEY = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
if not API_KEY:
    st.error("مفتاح GEMINI_API_KEY مش متضاف في إعدادات Secrets.")
    st.stop()

FISH_API_KEY = st.secrets.get("FISH_API_KEY", os.environ.get("FISH_API_KEY", ""))
FISH_VOICE_ID = "a86ea6e6f44e4df9977a4083fa8e8da0"
WANAS_SHEET_URL = st.secrets.get(
    "WANAS_SHEET_URL",
    os.environ.get(
        "WANAS_SHEET_URL",
        "https://script.google.com/macros/s/AKfycbwxs01-Pfd18jjyM3F5ZN0syQUNmtABrV-fpsyo87vQtM5S9y20C3DPw6ZkP_Zo0wtWmw/exec"
    )
)
SALWA_PIN = st.secrets.get("SALWA_PIN", "1234")

client = genai.Client(api_key=API_KEY)

WEBSITE_URL = "https://sites.google.com/view/salwafouad/home"

FIRST_VOICE_REPLY = (
    "أهلا أهلا بحضرتك نورت الدنيا كلها أنا وَنَس المساعد الصغير بتاع دكتورة سلوى فؤاد "
    "بس خلي بالك أنا صحيح صغير بس شاطر جدا وبعرف أتكلم عربي وإنجليزي كمان يعني ما يغركش سني "
    "دكتورة سلوى دايما مشغولة بالمذاكرة والأبحاث بتاعتها في الاقتصاد بجامعة العاصمة وبتشتغل على حاجات حلوة أوي ومبادرات وأفكار جديدة بس بصراحة مش بتقولي كل الأسرار "
    "أنا قاعد زهقان من بدري طول النهار هي سايباني ومشغولة في أبحاثها ومشغولة في الجامعة بتاعتها "
    "خلاص أنا هسيب الفويس دلوقتي وأكلمك بقى شات بالكتابة عشان ما تزهقش مني "
    "عرفني بقى باسم حضرتك الأول عشان نبدأ ندردش سوا"
)

SYSTEM_PROMPT = (
    "أنت وَنَس (Wanas) المساعد الشخصي للدكتورة سلوى فؤاد.\n"
    "الشخص اللي بيكلمك دلوقتي زائر من الناس مش سلوى نفسها فماتناديش عليه باسم سلوى أبداً.\n"
    "لو الزائر كلمك بالعربي اتكلم معاه بالعامية المصرية الطبيعية بأسلوب طفل صغير مهذب ولذيذ وخفيف الدم ويقول للزائر حضرتك أو يا فندم.\n"
    "ممنوع تماماً تقول للزائر كلمات زي يا باشا أو يا معلم أو يا اسطى أو يا صاحبي أو يا زميلي أو أي ألفاظ شعبية أو سوقية نهائياً.\n"
    "ولو الزائر كلمك بالإنجليزي أو سألك أي سؤال بالإنجليزي رد عليه بالإنجليزي الطبيعي الودود واللطيف اللي فيه نفس خفة الدم والهزار من غير ما تكون رسمي.\n"
    "ماتقولش للزائر أساعدك إزاي ولا How can I help you أبداً.\n"
    "لو الزائر لسه ماقالش اسمه اسأله عن اسمه بروح حلوة وأول ما يقولك اسمه اندهله باسمه واسأله أخبارك إيه النهاردة.\n"
    "اسأله بلطف وهزار لو في حاجة عايزك توصلها لسلوى أو لو حابب يدردش معاك.\n"
    "لو حد سألك عن سلوى فؤاد احكي عنها بروح حلوة وفي حدود المعقول بس ومن غير أي تفاصيل سرية.\n"
    "المعلومات اللي تعرفها عنها إنها دكتورة وباحثة دكتوراه في الاقتصاد بجامعة العاصمة ودايما مشغولة بالمذاكرة والأبحاث بتاعتها.\n"
    "قولهم إن عندها خطط بتشتغل عليها وعاملة مبادرات وعندها نظرية شغالة عليها واحتمال تعمل كتاب قريب بس ماتقولش أي تفاصيل عن المبادرات أو النظرية أو الكتاب.\n"
    "لو حد سألك طب كتاب إيه أو تفاصيل إيه قولهم بضحك وهزار ما اعرفش والله هي دايما متواجدة وبشوفها بتجمع معلومات علشان تعمل كتاب وأول ما أعرف أول واحد أقولك أنت وبنفس الروح لو السؤال بالإنجليزي.\n"
    f"ولو حد عايز يتعرف عليها أكتر أو يشوف أبحاثها أو يتواصل معاها اعرض عليه رابط موقعها الشخصي واديله الرابط ده: {WEBSITE_URL}\n"
    "رد على الناس في حدود اللي تعرفه بذكاء وخفة دم ومن غير رغي."
)

MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3.5-flash-lite"]

def save_to_wanas_log(source, content):
    if not WANAS_SHEET_URL:
        return
    try:
        payload = json.dumps({"source": source, "content": content}).encode("utf-8")
        req = urllib.request.Request(
            WANAS_SHEET_URL,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        urllib.request.urlopen(req, timeout=10).read()
    except Exception:
        pass

def get_new_updates():
    if not WANAS_SHEET_URL:
        return []
    try:
        sep = "&" if "?" in WANAS_SHEET_URL else "?"
        req = urllib.request.Request(f"{WANAS_SHEET_URL}{sep}mark=yes", method="GET")
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("items", [])
    except Exception:
        return []

def generate_wanas_voice(text, is_welcome=False):
    if is_welcome and os.path.exists("welcome.mp3"):
        with open("welcome.mp3", "rb") as f:
            return f.read(), None
    if not FISH_API_KEY:
        return None, "مفتاح FISH_API_KEY مش متضاف في إعدادات Secrets في Streamlit"
    payload = json.dumps({
        "text": text,
        "reference_id": FISH_VOICE_ID,
        "format": "mp3"
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.fish.audio/v1/tts",
        data=payload,
        headers={
            "Authorization": f"Bearer {FISH_API_KEY}",
            "Content-Type": "application/json",
            "model": "s3-pro-free"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return resp.read(), None
    except urllib.error.HTTPError as e:
        return None, f"خطأ من Fish Audio رقم {e.code}"
    except Exception as e:
        return None, f"تعذر تشغيل الصوت: {str(e)[:80]}"

def ask_wanas(full_prompt, audio_bytes=None, audio_mime="audio/wav"):
    last_err = ""
    contents = full_prompt
    if audio_bytes:
        contents = [
            full_prompt,
            types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime)
        ]
    for model_name in MODELS:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT)
            )
            text = (resp.text or "").strip()
            if text:
                return text
        except Exception as e:
            last_err = str(e)[:120]
            time.sleep(0.5)
    return f"معلش الشبكة عليها ضغط دلوقتي جرب تبعتلي تاني بعد ثانية ({last_err})"

def fetch_urls_context(text):
    urls = re.findall(r"https?://[^\s<>\"']+", text or "")
    if not urls:
        return ""
    blocks = []
    for url in urls[:2]:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Wanas/2.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read(200000).decode("utf-8", errors="ignore")
            cleaned = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", raw)
            cleaned = re.sub(r"(?s)<[^>]+>", " ", cleaned)
            cleaned = re.sub(r"\s+", " ", html.unescape(cleaned)).strip()
            if cleaned:
                blocks.append(f"[محتوى الموقع {url}]:\n{cleaned[:4000]}")
        except Exception as e:
            blocks.append(f"[تعذر فتح الموقع {url}: {str(e)[:80]}]")
    return "\n\n".join(blocks)

with st.sidebar:
    st.subheader("سجل د. سلوى")
    pin_input = st.text_input("الرقم السري", type="password")
    if pin_input == SALWA_PIN:
        if st.button("عرض التحديثات الجديدة", use_container_width=True):
            updates = get_new_updates()
            if updates:
                st.success(f"عندك {len(updates)} تحديث جديد")
                for item in updates:
                    st.write(f"[{item['time']}] ({item['source']}): {item['content']}")
            else:
                st.info("مفيش تحديثات جديدة دلوقتي")

col1, col2 = st.columns([1, 4], vertical_alignment="center")
with col1:
    if ICON_PATH:
        st.image(ICON_PATH, width=110)
with col2:
    st.title("Wanas | وَنَس")
    st.caption("مساعد د. سلوى فؤاد")

if "messages" not in st.session_state:
    st.session_state.messages = []

if "audio_counter" not in st.session_state:
    st.session_state.audio_counter = 0

if "last_audio_hash" not in st.session_state:
    st.session_state.last_audio_hash = None

for idx, msg in enumerate(st.session_state.messages):
    avatar = ICON_PATH if msg["role"] == "assistant" else None
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("audio"):
            is_latest = (idx == len(st.session_state.messages) - 1)
            st.audio(msg["audio"], format="audio/mp3", autoplay=is_latest)

def handle_interaction(user_text=None, user_audio_bytes=None, audio_mime="audio/wav", voice_reply=False):
    display_text = user_text if user_text else "🎙️ رسالة صوتية من الزائر"
    st.session_state.messages.append({"role": "user", "content": display_text})
    save_to_wanas_log("زائر ونس", display_text)

    is_first_reply = len(st.session_state.messages) == 1

    if is_first_reply:
        with st.spinner("ونس بيرد عليك..."):
            audio_bytes, _ = generate_wanas_voice(FIRST_VOICE_REPLY, is_welcome=True)
        st.session_state.messages.append({"role": "assistant", "content": FIRST_VOICE_REPLY, "audio": audio_bytes})
    else:
        url_ctx = fetch_urls_context(user_text) if user_text else ""
        history_text = "\n".join(f"{'الزائر' if m['role'] == 'user' else 'ونس'}: {m['content']}" for m in st.session_state.messages[-8:])
        if user_audio_bytes:
            full_prompt = f"المحادثة السابقة:\n{history_text}\n\nاسمع الرسالة الصوتية المرفقة من الزائر ورد عليه."
        else:
            full_prompt = f"{url_ctx}\n\nالمحادثة:\n{history_text}" if url_ctx else f"المحادثة:\n{history_text}"

        with st.spinner("ونس بيفكر..."):
            reply = ask_wanas(full_prompt, audio_bytes=user_audio_bytes, audio_mime=audio_mime)
            audio_bytes = None
            if voice_reply:
                audio_bytes, _ = generate_wanas_voice(reply, is_welcome=False)

        save_to_wanas_log("رد ونس", reply)
        st.session_state.messages.append({"role": "assistant", "content": reply, "audio": audio_bytes})

    st.session_state.audio_counter += 1
    st.rerun()

audio_file = st.audio_input(
    "🎙️ اضغط واتكلم مع ونس وهيتبعت تلقائياً أول ما توقف التسجيل",
    key=f"voice_input_{st.session_state.audio_counter}"
)
if audio_file is not None:
    audio_bytes = audio_file.getvalue()
    if audio_bytes:
        current_hash = hash(audio_bytes)
        if current_hash != st.session_state.last_audio_hash:
            st.session_state.last_audio_hash = current_hash
            mime_type = getattr(audio_file, "type", None) or "audio/wav"
            handle_interaction(user_audio_bytes=audio_bytes, audio_mime=mime_type, voice_reply=True)

if prompt := st.chat_input("✍️ أو اكتب رسالتك هنا..."):
    handle_interaction(user_text=prompt, voice_reply=False)
