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

API_KEY = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
if not API_KEY:
    st.error("مفتاح GEMINI_API_KEY مش متضاف في إعدادات Secrets.")
    st.stop()

FISH_API_KEY = st.secrets.get("FISH_API_KEY", os.environ.get("FISH_API_KEY", ""))
FISH_VOICE_ID = "340b7432a9f64685b4c6366d0c4272a8"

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

def get_first_voice_audio():
    if os.path.exists("welcome.mp3"):
        with open("welcome.mp3", "rb") as f:
            return f.read(), None
    if not FISH_API_KEY:
        return None, "مفتاح FISH_API_KEY مش متضاف في إعدادات Secrets في Streamlit"
    payload = json.dumps({
        "text": FIRST_VOICE_REPLY,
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

def ask_wanas(full_prompt):
    last_err = ""
    for model_name in MODELS:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=full_prompt,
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

col1, col2 = st.columns([1, 4], vertical_alignment="center")
with col1:
    if ICON_PATH:
        st.image(ICON_PATH, width=110)
with col2:
    st.title("Wanas | وَنَس")
    st.caption("مساعد د. سلوى فؤاد")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    avatar = ICON_PATH if msg["role"] == "assistant" else None
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("audio"):
            st.audio(msg["audio"], format="audio/mp3")

if prompt := st.chat_input("اكتب رسالتك هنا..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    avatar = ICON_PATH
    is_first_reply = len(st.session_state.messages) == 1

    with st.chat_message("assistant", avatar=avatar):
        if is_first_reply:
            with st.spinner("ونس بيرد عليك..."):
                audio_bytes, audio_err = get_first_voice_audio()
                st.markdown(FIRST_VOICE_REPLY)
                if audio_bytes:
                    st.audio(audio_bytes, format="audio/mp3", autoplay=True)
                elif audio_err:
                    st.warning(audio_err)
            st.session_state.messages.append({"role": "assistant", "content": FIRST_VOICE_REPLY, "audio": audio_bytes})
        else:
            url_ctx = fetch_urls_context(prompt)
            history_text = "\n".join(f"{'الزائر' if m['role'] == 'user' else 'ونس'}: {m['content']}" for m in st.session_state.messages[-8:])
            full_prompt = f"{url_ctx}\n\nالمحادثة:\n{history_text}" if url_ctx else f"المحادثة:\n{history_text}"
            with st.spinner("ونس بيفكر..."):
                reply = ask_wanas(full_prompt)
                st.markdown(reply)
            st.session_state.messages.append({"role": "assistant", "content": reply})
