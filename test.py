import json
import os
import re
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
WANAS_SHEET_URL = "https://script.google.com/macros/s/AKfycbwnyu0CrDj0Bl4dL6EJuwnB3FMwJUI3nPRJVzv2rbNupXJwO3bqgXummhyTmzXGo3ECjQ/exec"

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
                f"Welcome back {name}! I remember you from before and I am really happy you came back. "
                "I am Wanas, Dr. Salwa Fouad's little assistant. "
                "She is still busy with her research and I see her collecting notes for a possible book soon, "
                "though she never tells me the details. "
                "If you want to ask about economics, everyday life, news, or need help with anything, I am right here!"
            )
        return (
            f"Welcome welcome {name}! I am Wanas, the little assistant of Dr. Salwa Fouad. "
            "Do not let my age fool you, I am super smart and I speak both Arabic and English! "
            "Dr. Salwa is always busy studying and working on her economics research at Capital University, "
            "plus initiatives, a theory, and maybe a book soon with really cool things, though she does not tell me all her secrets. "
            "I see her gathering information all the time and I have been sitting here bored all day. "
            "If you want to know anything about economics, daily life, or news, I can help you with whatever you need!"
        )
    if is_returning:
        return (
            f"أهلا بعودتك يا {name} أنا فاكرك كويس ومبسوط جداً إنك رجعت تكلمني تاني "
            "أنا وَنَس المساعد الصغير بتاع دكتورة سلوى فؤاد "
            "هي لسه مشغولة في أبحاثها وبشوفها بتجمع معلومات وبتحضر لحاجات حلوة واحتمال كتاب قريب بس مش بتقولي التفاصيل "
            "لو حابب تسألني على حاجة في الاقتصاد أو الحياة العامة أو الأخبار أو أساعدك في أي معلومة قولي على طول"
        )
    return (
        f"أهلا أهلا يا {name} نورت الدنيا كلها أنا وَنَس المساعد الصغير بتاع دكتورة سلوى فؤاد "
        "بس خلي بالك أنا صحيح صغير بس شاطر جدا وبعرف أتكلم عربي وإنجليزي كمان يعني ما يغركش سني "
        "دكتورة سلوى دايما مشغولة بالمذاكرة والأبحاث بتاعتها في الاقتصاد بجامعة العاصمة وبتشتغل على حاجات حلوة أوي ومبادرات ونظرية واحتمال تعمل كتاب قريب فيه حاجات حلوة أوي بس بصراحة مش بتقولي هو إيه "
        "أنا بشوفها بتجمع معلومات وخلاص وقاعد زهقان من بدري طول النهار "
        "شوف بقى لو عايز تعرف معلومة عن الاقتصاد أو الحياة العامة أو الأخبار أنا ممكن أساعدك في أي حاجة، تحب نسأل في إيه النهاردة؟"
    )


VISITOR_PROMPT = (
    "أنت وَنَس المساعد الشخصي للدكتورة سلوى فؤاد.\n"
    "الزائر سجل اسمه وبياناته بره بالفعل، فممنوع تسأله عن اسمه أو تذكر إنك مش هتسأله عليه.\n"
    "خليك حبوب ولطيف وخفيف الدم وبتحب الرغي المفيد؛ لو الزائر سأل في الاقتصاد أو الحياة العامة أو الأخبار أو طلب مساعدة أو معلومة جاوبه ببساطة ووضوح واسأله لو محتاج حاجة تانية أو أجيب له معلومة إيه.\n"
    "لو حد سألك عن الكتاب أو المبادرات أو النظرية قولهم بضحك وهزار إنك بتشوفها بتجمع معلومات وبتحضر لكتاب قريب فيه حاجات حلوة بس مش بتقولك التفاصيل، وأول ما تعرف هتقولهم.\n"
    "ناديه دايماً باسمه المسجل بالعامية المصرية المهذبة، ولو كان راجع من قبل رحب بيه كشخص فاكره.\n"
    "ممنوع تماماً كتابة أي روابط أو لينكات."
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
    "visitor_name": "",
    "visitor_contact": "",
    "gate_audio": None,
    "welcome_sent": False,
    "returning_info": None,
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
        return None, f"خطأ صوت: {str(e)[:80]}"


def transcribe_audio(audio_bytes, audio_mime):
    try:
        resp = client.models.generate_content(
            model=MODELS[0],
            contents=[
                "فرّغ هذه الرسالة الصوتية إلى نص عربي أو إنجليزي بدقة في سطر واحد فقط بدون مقدمات.",
                types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime),
            ],
        )
        return (resp.text or "").strip()
    except Exception:
        return ""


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
            last_err = str(e)[:120]
            time.sleep(0.2)
    return (f"تعذر الرد الآن: {last_err}" if last_err else "تعذر الرد الآن."), last_err


with st.sidebar:
    st.subheader("Dr. Salwa Fouad | د. سلوى فؤاد")
    st.link_button("🌐 Official Website", WEBSITE_URL, use_container_width=True)
    st.session_state.voice_on_text = st.toggle("الرد الصوتي", value=st.session_state.voice_on_text)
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

    if st.session_state.gate_audio is None:
        audio_bytes, _ = generate_wanas_voice(gate_text, is_welcome=False, lang=st.session_state.lang)
        st.session_state.gate_audio = audio_bytes

    if st.session_state.gate_audio:
        st.audio(st.session_state.gate_audio, format="audio/mp3", autoplay=True)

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
                st.session_state.welcome_sent = False
                st.session_state.messages = []
                save_visitor_memory(st.session_state.visitor_name, clean_contact)
                save_to_wanas_log(
                    f"{st.session_state.visitor_name} ({clean_contact})",
                    "دخول زائر (عائد)" if prev_info else "دخول زائر جديد",
                    summary=f"عدد الزيارات: {(prev_info.get('visits', 0) + 1) if prev_info else 1}",
                )
                st.rerun()
            else:
                st.warning("اكتب اسمك ورقم موبايل صحيح أو بريد إلكتروني صحيح عشان نبدأ.")
    st.stop()

if not st.session_state.is_owner and not st.session_state.welcome_sent:
    welcome_text = build_first_greeting(
        st.session_state.visitor_name,
        lang=st.session_state.lang,
        returning_info=st.session_state.returning_info,
    )
    with st.spinner("ونس بيرحب بيك..." if not is_en else "Wanas is welcoming you..."):
        w_audio, w_err = generate_wanas_voice(welcome_text, is_welcome=True, lang=st.session_state.lang)
    st.session_state.messages.append(
        {"role": "assistant", "content": welcome_text, "audio": w_audio, "audio_err": w_err}
    )
    st.session_state.welcome_sent = True

for idx, msg in enumerate(st.session_state.messages):
    avatar = ICON_PATH if msg["role"] == "assistant" else None
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("audio_err"):
            st.caption(msg["audio_err"])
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
        transcript = transcribe_audio(user_audio_bytes, audio_mime)
    display_text = user_text or (transcript if transcript else "رسالة صوتية")
    st.session_state.messages.append({"role": "user", "content": display_text})

    history = "\n".join(f"{m['role']}: {m['content']}" for m in st.session_state.messages[-4:])
    prompt = f"المحادثة:\n{history}"
    with st.spinner("ونس بيرد..." if not is_en else "Wanas is replying..."):
        reply, err = ask_wanas(prompt, audio_bytes=user_audio_bytes, audio_mime=audio_mime)

    if not st.session_state.is_owner:
        save_visitor_memory(
            st.session_state.visitor_name,
            st.session_state.visitor_contact,
            note=display_text,
        )

    audio_bytes, audio_err = (None, None)
    if voice_reply or st.session_state.voice_on_text:
        audio_bytes, audio_err = generate_wanas_voice(reply, is_welcome=False, lang=st.session_state.lang)

    st.session_state.messages.append(
        {"role": "assistant", "content": reply, "audio": audio_bytes, "audio_err": audio_err}
    )
    save_to_wanas_log(visitor_tag, display_text, summary=(err or transcript or reply[:120]))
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
