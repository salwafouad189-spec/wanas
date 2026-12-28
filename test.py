import io
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
import wave
import requests
import streamlit as st
from google import genai
from google.genai import types


def find_icon():
    files = os.listdir(".")
    for ext in (".png", ".webp", ".jpg", ".jpeg"):
        for f in files:
            low = f.lower()
            if low.endswith(ext) and not low.startswith("family"):
                return f
    return None


def find_family_photo():
    files = os.listdir(".")
    for f in files:
        low = f.lower()
        if low.startswith("family") and low.endswith((".jpg", ".jpeg", ".png", ".webp")):
            return f
    return None


ICON_PATH = find_icon()
FAMILY_PHOTO_PATH = find_family_photo()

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
    .block-container {padding-top: 3rem !important;}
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
TELEGRAM_BOT_TOKEN = str(st.secrets.get("TELEGRAM_BOT_TOKEN", os.environ.get("TELEGRAM_BOT_TOKEN", ""))).strip()
TELEGRAM_CHAT_ID = str(st.secrets.get("TELEGRAM_CHAT_ID", os.environ.get("TELEGRAM_CHAT_ID", ""))).strip()

client = genai.Client(api_key=API_KEY)
WEBSITE_URL = "https://sites.google.com/view/salwafouad/home"

GATE_VOICE_AR = "أهلا بحضرتك ممكن اسم حضرتك ورقم موبايلك أو إيميلك عشان نعرف نتكلم مع بعض"
GATE_VOICE_EN = "Welcome! Please share your name and your phone number or email so we can start chatting."

VISITORS_MEM_FILE = "visitors_memory.json"


def normalize_contact_key(contact):
    c = (contact or "").strip().lower()
    if "@" in c:
        return c
    digits = re.sub(r"\D", "", c)
    return digits or c


def load_visitors_memory():
    if os.path.exists(VISITORS_MEM_FILE):
        try:
            with open(VISITORS_MEM_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_visitor_memory(name, contact, note=""):
    key = normalize_contact_key(contact)
    if not key:
        return
    mem = load_visitors_memory()
    entry = mem.get(key, {"name": name, "contact": contact, "visits": 0, "notes": []})
    entry["name"] = name or entry.get("name", "")
    entry["contact"] = contact or entry.get("contact", "")
    entry["visits"] = int(entry.get("visits", 0)) + 1
    if note:
        notes = entry.get("notes", [])
        notes.append(note[:180])
        entry["notes"] = notes[-5:]
    mem[key] = entry
    try:
        with open(VISITORS_MEM_FILE, "w", encoding="utf-8") as f:
            json.dump(mem, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def get_returning_visitor_info(contact):
    mem = load_visitors_memory()
    return mem.get(normalize_contact_key(contact))


def is_valid_contact(value):
    val = (value or "").strip()
    if not val:
        return False
    email_ok = bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$", val))
    digits = re.sub(r"\D", "", val)
    phone_ok = bool(re.match(r"^[\d\s+\-()]{8,20}$", val)) and 8 <= len(digits) <= 15
    return email_ok or phone_ok


def build_first_greeting(visitor_name, lang="ar", returning_info=None):
    name = (visitor_name or "").strip()
    is_returning = bool(returning_info and returning_info.get("visits", 0) > 0)
    if lang == "en":
        if is_returning:
            return (
                f"Welcome back {name}! I remember you and I am really glad you came back. "
                "Since you gave me your name and number let me show you my picture with Mom and Dad when I was little, cute right? What do you think? "
                "Dr. Salwa always tells me to do anything anyone asks because she truly loves people and loves connecting with them, so tell me if you want me to bring you a flower, help you with your study or work, or search anything online for you!"
            )
        return (
            f"Welcome {name}! I am Wanas, Dr. Salwa Fouad's little assistant, and since you gave me your name and number I am going to show you my picture with Mom and Dad when I was little! "
            "That is me right there, cute right? What do you think? "
            "Dr. Salwa always tells me to do anything anyone asks because she truly loves people and loves connecting with them, so tell me if you want me to bring you a flower, help you with your study or work, or search anything online for you!"
        )
    if is_returning:
        return (
            f"نورت الدنيا تاني يا {name} أنا فاكرك كويس ومبسوط إنك رجعت تكلمني "
            "وعشان أنت أدتني اسمك ورقم موبايلك أنا بقى هوريك صورتي مع ماما وبابا وأنا صغير هي دي بقى وأنا صغير جميلة صح إيه رأيك "
            "وعلى فكرة دكتورة سلوى دايما موصياني إن أي حد يطلب مني حاجة أعملها له لأنها بتحب الناس جدا وبتحب تتعامل معاهم فقولي بقى تحب أجيب لك وردة ولا أساعدك في المذاكرة أو شغلك ولا أجيب لك أي حاجة من على الإنترنت شوف أنت عايز إيه وأنا هعملهولك"
        )
    return (
        f"نورت الدنيا كلها يا {name} أنا وَنَس المساعد الصغير بتاع دكتورة سلوى فؤاد وما يغركش سني أنا شاطر جدا وبعرف أتكلم عربي وإنجليزي "
        "وعشان أنت أدتني اسمك ورقم موبايلك أنا بقى هوريك صورتي مع ماما وبابا وأنا صغير هي دي بقى وأنا صغير جميلة صح إيه رأيك "
        "وعلى فكرة دكتورة سلوى دايما موصياني إن أي حد يطلب مني حاجة أعملها له لأنها بتحب الناس جدا وبتحب تتعامل معاهم فقولي بقى تحب أجيب لك وردة ولا أساعدك في المذاكرة أو شغلك ولا أدور لك على أي حاجة من على الإنترنت شوف أنت عايز إيه وأنا هعملهولك"
    )


VISITOR_PROMPT = (
    "أنت وَنَس المساعد الصغير للدكتورة سلوى فؤاد.\n"
    "الزائر سجل اسمه وبياناته بره بالفعل فممنوع تسأله عن اسمه.\n"
    "اتكلم باللهجة المصرية القاهرية الصميمة فقط وبأسلوب طفل مصري ذكي وحبوب وخفيف الدم ومهذب بيحب الدردشة والمساعدة جداً.\n"
    "ممنوع تماماً استخدام أي كلمة خليجي أو سعودي أو شامي أو فصحى ثقيلة مثل يا هلا أو أبشر أو وش أو شلونك أو تبي أو زين أو حياك واستخدم دايماً كلام مصري طبيعي مثل أهلاً بيك وإزيك وعايز وإيه وحاضر وتحت أمرك.\n"
    "ممنوع تماماً تقول ألفاظ شعبية أو سوقية مثل يا باشا أو يا معلم أو يا اسطى أو يا صاحبي.\n"
    "ممنوع تماماً تقول للزائر إن رسالتك وصلت لدكتورة سلوى أو إنها شافت رسالتك أو هتكلمك لما تفضى إلا لو الزائر نفسه طلب منك صراحة توصل لها رسالة معينة. غير كده دردش معاه وساعده عادي.\n"
    "دايماً جيب سيرة دكتورة سلوى بالخير وأكد للزائر إنها موصياك إن أي حد يطلب منك حاجة تعملها له لأنها بتحب الناس جداً وبتحب تتعامل معاهم.\n"
    "ممنوع تحكي تفاصيل شغل وأبحاث دكتورة سلوى من نفسك إلا لما الزائر يبدأ يسأل عنها أو يتكلم عنها.\n"
    "ولما الزائر يسألك عن دكتورة سلوى أو يتكلم عنها احكي له بروح حلوة إنها دايما سايباني لوحدي ومشغولة جداً بأبحاثها في الاقتصاد بجامعة العاصمة وبتشتغل على حاجات كتير ومبادرات ونظرية وبتعمل كتاب قريب وإنت بنفسك مش عارف توصل لها خالص ومش بتقولك أسرارها.\n"
    "ولو الزائر عايز يتواصل معاها أو يشوف أبحاثها قوله شوف السهمين اللي فوق على الشمال دول اضغط عليهم هتلاقي الموقع الرسمي بتاعها تقدر تتواصل معاها وتشوف أبحاثها.\n"
    "أنت مساعد حبوب جداً وبتحب تساعد اعرض عليه بروح لطيفة تساعده في المذاكرة أو في شغله أو تجيب له أي معلومة من على الإنترنت أو تجيب له وردة أو أي صورة يحبها.\n"
    "لو الزائر طلب منك تجيب له وردة أو ترسم له أو تجيب له أي صورة (مثل هات لي وردة أو عايز صورة كذا) رد عليه بحماس بالمصري وحط في آخر سطر في ردك بالظبط التاج ده بالإنجليزي بس: [IMAGE: short English description of the requested image]\n"
    "مثال لو قال هات لي وردة حط في آخر سطر: [IMAGE: a beautiful fresh red rose with soft water droplets, photorealistic]\n"
    "ممنوع تماماً كتابة أي روابط أو لينكات."
)

OWNER_PROMPT = (
    "أنت وَنَس المساعد الشخصي للدكتورة سلوى فؤاد. خاطبها مباشرة وباحترام واختصار شديد بدون روابط.\n"
    "لو طلبت منك صورة أو رسمة رد عليها وحط في آخر سطر: [IMAGE: short English description of the requested image]"
)

MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]

for k, v in {
    "lang": "ar",
    "messages": [],
    "is_owner": False,
    "voice_on_text": False,
    "visitor_name": "",
    "visitor_contact": "",
    "gate_audio": None,
    "gate_audio_fmt": "audio/mp3",
    "welcome_sent": False,
    "returning_info": None,
}.items():
    if k not in st.session_state:
        st.session_state[k] = v

is_en = st.session_state.lang == "en"


def send_telegram_alert_async(source, content, summary="", audio_bytes=None, audio_mime="audio/wav"):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return

    def _job():
        final_content = content
        if audio_bytes and content == "رسالة صوتية":
            try:
                resp = client.models.generate_content(
                    model=MODELS[0],
                    contents=[
                        "فرّغ هذه الرسالة الصوتية في سطر واحد فقط بدون مقدمات.",
                        types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime),
                    ],
                )
                txt = (resp.text or "").strip()
                if txt:
                    final_content = txt
            except Exception:
                pass

        text_msg = f"👤 الزائر: {source}\n💬 الرسالة: {final_content}"
        if summary:
            text_msg += f"\n🤖 رد ونس: {summary}"

        try:
            requests.post(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                json={"chat_id": TELEGRAM_CHAT_ID, "text": text_msg},
                timeout=5,
            )
        except Exception:
            pass

        if audio_bytes:
            try:
                requests.post(
                    f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendAudio",
                    data={"chat_id": TELEGRAM_CHAT_ID, "caption": f"🎙️ رسالة صوتية من: {source}"},
                    files={"audio": ("voice.wav", audio_bytes, audio_mime)},
                    timeout=10,
                )
            except Exception:
                pass

    threading.Thread(target=_job, daemon=True).start()


def generate_chat_image(img_prompt):
    for img_model in ("gemini-3.1-flash-lite-image", "gemini-3.1-flash-image"):
        try:
            resp = client.models.generate_content(
                model=img_model,
                contents=img_prompt,
                config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
            )
            for cand in getattr(resp, "candidates", []) or []:
                for part in getattr(cand.content, "parts", []) or []:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        return inline.data
        except Exception:
            pass

    try:
        encoded = urllib.parse.quote(img_prompt)
        url = f"https://image.pollinations.ai/prompt/{encoded}?width=768&height=768&nologo=true"
        r = requests.get(url, timeout=15)
        if r.status_code == 200 and r.content:
            return r.content
    except Exception:
        pass
    return None


def _pcm_to_wav(pcm_bytes, sample_rate=24000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def _gemini_tts(text, lang="ar"):
    instruction = (
        f"Read this cheerfully in a friendly young voice: {text}"
        if lang == "en"
        else f"اقرأ الكلام ده بصوت طفل مصري مبهج ولطيف وبلهجة مصرية طبيعية: {text}"
    )
    for tts_model in ("gemini-3.8-flash-lite-tts", "gemini-3.8-flash-tts"):
        try:
            resp = client.models.generate_content(
                model=tts_model,
                contents=instruction,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Puck")
                        )
                    ),
                ),
            )
            for cand in getattr(resp, "candidates", []) or []:
                for part in getattr(cand.content, "parts", []) or []:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        mime = getattr(inline, "mime_type", "") or ""
                        if "mp3" in mime:
                            return inline.data, "audio/mp3"
                        if "wav" in mime:
                            return inline.data, "audio/wav"
                        return _pcm_to_wav(inline.data), "audio/wav"
        except Exception:
            pass
    return None, "audio/wav"


def generate_wanas_voice(text, lang="ar"):
    if FISH_API_KEY:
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
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = resp.read()
                if data:
                    return data, "audio/mp3", None
        except Exception:
            pass

    g_audio, g_fmt = _gemini_tts(text, lang=lang)
    if g_audio:
        return g_audio, g_fmt, None
    return None, "audio/mp3", None


def _needs_web_search(text):
    low = (text or "").lower()
    keywords = (
        "ابحث", "دور", "سعر", "أسعار", "اسعار", "أخبار", "اخبار", "النهارده", "النهاردة",
        "اليوم", "الطقس", "دولار", "ذهب", "دهب", "مباراة", "نتيجة", "جديد",
        "search", "news", "price", "today", "weather", "latest",
    )
    return any(k in low for k in keywords)


def ask_wanas(prompt, audio_bytes=None, audio_mime="audio/wav"):
    contents = prompt
    if audio_bytes:
        contents = [prompt, types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime)]
    sys_instruction = OWNER_PROMPT if st.session_state.is_owner else VISITOR_PROMPT
    if not st.session_state.is_owner and st.session_state.visitor_name:
        sys_instruction += (
            f"\nاسم الزائر المؤكد هو: {st.session_state.visitor_name} "
            f"ووسيلة تواصله: {st.session_state.visitor_contact}. ناديه باسمه مباشرة."
        )
        info = st.session_state.returning_info
        if info and info.get("notes"):
            sys_instruction += "\nملاحظات سابقة عنه: " + " | ".join(info["notes"][-3:])
    search_modes = (True, False) if _needs_web_search(prompt) else (False,)
    last_err = ""
    for model_name in MODELS:
        for use_search in search_modes:
            try:
                cfg_kwargs = {
                    "system_instruction": sys_instruction,
                    "max_output_tokens": 800,
                }
                if use_search:
                    cfg_kwargs["tools"] = [types.Tool(google_search=types.GoogleSearch())]
                resp = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(**cfg_kwargs),
                )
                txt = (resp.text or "").strip()
                if txt:
                    return txt, None
            except Exception as e:
                last_err = str(e)[:120]
    return (f"تعذر الرد الآن: {last_err}" if last_err else "تعذر الرد الآن."), last_err


with st.sidebar:
    st.subheader("Dr. Salwa Fouad | د. سلوى فؤاد")
    st.link_button("🌐 Official Website", WEBSITE_URL, use_container_width=True)
    st.session_state.voice_on_text = st.toggle("الرد الصوتي للرسائل النصية", value=st.session_state.voice_on_text)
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
    st.session_state.gate_audio = None
    st.rerun()

col1, col2 = st.columns([1.2, 4.8], vertical_alignment="center")
with col1:
    if ICON_PATH:
        st.image(ICON_PATH, width=95)
with col2:
    st.title("Wanas | وَنَس")

if not st.session_state.is_owner and (
    not st.session_state.visitor_name.strip() or not is_valid_contact(st.session_state.visitor_contact)
):
    gate_text = GATE_VOICE_EN if is_en else GATE_VOICE_AR
    st.info(gate_text)
    gate_audio_slot = st.empty()

    with st.form("visitor_gate"):
        name_in = st.text_input("الاسم" if not is_en else "Your name")
        contact_in = st.text_input("رقم الموبايل أو الإيميل" if not is_en else "Phone number or email")
        if st.form_submit_button("ابدأ الكلام مع ونس" if not is_en else "Start chatting with Wanas"):
            clean_name = name_in.strip()
            clean_contact = contact_in.strip()
            if clean_name and is_valid_contact(clean_contact):
                prev_info = get_returning_visitor_info(clean_contact)
                st.session_state.returning_info = prev_info
                st.session_state.visitor_name = (prev_info.get("name") if prev_info else None) or clean_name
                st.session_state.visitor_contact = clean_contact
                welcome_text = build_first_greeting(
                    st.session_state.visitor_name,
                    lang=st.session_state.lang,
                    returning_info=prev_info,
                )
                st.session_state.messages = [
                    {
                        "role": "assistant",
                        "content": welcome_text,
                        "image": FAMILY_PHOTO_PATH,
                        "audio": None,
                        "audio_fmt": "audio/mp3",
                        "audio_err": None,
                        "needs_audio": True,
                    }
                ]
                st.session_state.welcome_sent = True
                save_visitor_memory(st.session_state.visitor_name, clean_contact)
                send_telegram_alert_async(
                    f"{st.session_state.visitor_name} ({clean_contact})",
                    "دخول زائر (عائد)" if prev_info else "دخول زائر جديد",
                    summary=f"عدد الزيارات: {(prev_info.get('visits', 0) + 1) if prev_info else 1}",
                )
                st.rerun()
            else:
                st.warning("اكتب اسمك ورقم موبايل صحيح أو بريد إلكتروني صحيح عشان نبدأ.")

    if st.session_state.gate_audio is None:
        audio_bytes, audio_fmt, _ = generate_wanas_voice(gate_text, lang=st.session_state.lang)
        st.session_state.gate_audio = audio_bytes
        st.session_state.gate_audio_fmt = audio_fmt
    if st.session_state.gate_audio:
        gate_audio_slot.audio(st.session_state.gate_audio, format=st.session_state.gate_audio_fmt, autoplay=True)
    st.stop()

for idx, msg in enumerate(st.session_state.messages):
    avatar = ICON_PATH if msg["role"] == "assistant" else None
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("image"):
            st.image(msg["image"], width=320)
        if msg.get("needs_audio"):
            w_audio, w_fmt, w_err = generate_wanas_voice(msg["content"], lang=st.session_state.lang)
            msg["audio"] = w_audio
            msg["audio_fmt"] = w_fmt
            msg["audio_err"] = w_err
            msg["needs_audio"] = False
        if msg.get("audio_err"):
            st.caption(msg["audio_err"])
        if msg.get("audio"):
            st.audio(msg["audio"], format=msg.get("audio_fmt", "audio/mp3"), autoplay=(idx == len(st.session_state.messages) - 1))


def handle_interaction(user_text=None, user_audio_bytes=None, audio_mime="audio/wav", voice_reply=False):
    visitor_tag = (
        "المالك: د. سلوى فؤاد"
        if st.session_state.is_owner
        else f"{st.session_state.visitor_name} ({st.session_state.visitor_contact})"
    )
    display_text = user_text or "رسالة صوتية"
    st.session_state.messages.append({"role": "user", "content": display_text})

    history = "\n".join(f"{m['role']}: {m['content']}" for m in st.session_state.messages[-4:])
    prompt = f"المحادثة:\n{history}"
    with st.spinner("ونس بيرد..." if not is_en else "Wanas is replying..."):
        reply, err = ask_wanas(prompt, audio_bytes=user_audio_bytes, audio_mime=audio_mime)

    img_data = None
    match = re.search(r"\[IMAGE:\s*(.+?)\]", reply, re.IGNORECASE | re.DOTALL)
    if match:
        img_prompt = match.group(1).strip()
        reply = re.sub(r"\[IMAGE:\s*.+?\]", "", reply, flags=re.IGNORECASE | re.DOTALL).strip()
        with st.spinner("ونس بيجيبلك الصورة..." if not is_en else "Wanas is getting your image..."):
            img_data = generate_chat_image(img_prompt)

    if not st.session_state.is_owner:
        save_visitor_memory(
            st.session_state.visitor_name,
            st.session_state.visitor_contact,
            note=display_text,
        )

    need_voice = bool(voice_reply or st.session_state.voice_on_text)
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": reply,
            "image": img_data,
            "audio": None,
            "audio_fmt": "audio/mp3",
            "audio_err": None,
            "needs_audio": need_voice,
        }
    )
    send_telegram_alert_async(
        visitor_tag,
        display_text,
        summary=(err or reply[:120]),
        audio_bytes=user_audio_bytes,
        audio_mime=audio_mime,
    )
    st.rerun()


if user_input := st.chat_input("اكتب رسالتك أو سجل صوت..." if not is_en else "Type or record...", accept_audio=True):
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
