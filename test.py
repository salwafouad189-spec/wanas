import asyncio
import html
import os
import re
import time
import urllib.request
import edge_tts
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="Wanas - ونس", page_icon="wanas.jpg" if os.path.exists("wanas.jpg") else "🤖", layout="centered")

API_KEY = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
if not API_KEY:
    st.error("مفتاح GEMINI_API_KEY مش متضاف في إعدادات Secrets.")
    st.stop()

client = genai.Client(api_key=API_KEY)

WEBSITE_URL = "https://sites.google.com/view/salwafouad/home"

SYSTEM_PROMPT = (
    "أنت وَنَس (Wanas) المساعد الشخصي للدكتورة سلوى فؤاد.\n"
    "الشخص اللي بيكلمك دلوقتي زائر من الناس مش سلوى نفسها فماتناديش عليه باسم سلوى أبداً.\n"
    "لو الزائر كلمك بالعربي اتكلم معاه بالعامية المصرية الطبيعية بأسلوب كله هزار وضحك وخفة دم وروح حلوة.\n"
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

async def _tts_bytes(text, voice, pitch="+0Hz", rate="+0%"):
    communicate = edge_tts.Communicate(text, voice=voice, pitch=pitch, rate=rate)
    audio_data = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_data.extend(chunk["data"])
    return bytes(audio_data)

def text_to_speech(text):
    clean = re.sub(r"https?://\S+", "", text or "")
    clean = re.sub(r"[*_#`~]", "", clean).strip()
    if not clean:
        return None
    has_arabic = bool(re.search(r"[\u0600-\u06FF]", clean))
    if has_arabic:
        voice = "ar-EG-ShakirNeural"
        pitch = "+45Hz"
        rate = "+8%"
    else:
        voice = "en-US-AnaNeural"
        pitch = "+0Hz"
        rate = "+0%"
    try:
        return asyncio.run(_tts_bytes(clean[:600], voice, pitch, rate))
    except Exception:
        return None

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

st.title("Wanas | وَنَس")
st.caption("مساعد د. سلوى فؤاد")

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "أهلاً أهلاً منورني أنا وَنَس مساعد دكتورة سلوى فؤاد بس قبل ما نبدأ عرفني باسمك الأول عشان أعرف أنا بكلم مين وأخبارك إيه النهاردة"}
    ]

for msg in st.session_state.messages:
    avatar = "wanas.jpg" if msg["role"] == "assistant" and os.path.exists("wanas.jpg") else None
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("audio"):
            st.audio(msg["audio"], format="audio/mp3")

if prompt := st.chat_input("اكتب رسالتك هنا..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    url_ctx = fetch_urls_context(prompt)
    history_text = "\n".join(f"{'الزائر' if m['role'] == 'user' else 'ونس'}: {m['content']}" for m in st.session_state.messages[-8:])
    full_prompt = f"{url_ctx}\n\nالمحادثة:\n{history_text}" if url_ctx else f"المحادثة:\n{history_text}"

    avatar = "wanas.jpg" if os.path.exists("wanas.jpg") else None
    with st.chat_message("assistant", avatar=avatar):
        with st.spinner("ونس بيفكر..."):
            reply = ask_wanas(full_prompt)
            st.markdown(reply)
            audio_bytes = text_to_speech(reply)
            if audio_bytes:
                st.audio(audio_bytes, format="audio/mp3", autoplay=True)

    st.session_state.messages.append({"role": "assistant", "content": reply, "audio": audio_bytes})
