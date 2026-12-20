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
WANAS_SHEET_URL = "https://script.google.com/macros/s/AKfycbzmimC1j6257nwmj3ZtQYsv1MpeNi1Upca7SyJD6gxDCtDL41xIqAxukH2YpzeeJNDMww/exec"

client = genai.Client(api_key=API_KEY)

WEBSITE_URL = "https://sites.google.com/view/salwafouad/home"

FIRST_VOICE_REPLY_AR = (
    "أهلا أهلا بحضرتك نورت الدنيا كلها أنا وَنَس المساعد الصغير بتاع دكتورة سلوى فؤاد "
    "بس خلي بالك أنا صحيح صغير بس شاطر جدا وبعرف أتكلم عربي وإنجليزي كمان يعني ما يغركش سني "
    "دكتورة سلوى دايما مشغولة بالمذاكرة والأبحاث بتاعتها في الاقتصاد بجامعة العاصمة وبتشتغل على حاجات حلوة أوي ومبادرات وأفكار جديدة بس بصراحة مش بتقولي كل الأسرار "
    "أنا قاعد زهقان من بدري طول النهار هي سايباني ومشغولة في أبحاثها ومشغولة في الجامعة بتاعتها "
    "خلاص أنا هسيب الفويس دلوقتي وأكلمك بقى شات بالكتابة عشان ما تزهقش مني "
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
    "ممنوع تماماً تقول للزائر كلمات زي يا باشا أو يا معلم أو يا اسطى أو يا صاحبي أو يا زميلي أو أي ألفاظ شعبية أو سوقية نهائياً.\n"
    "ولو الزائر كلمك بالإنجليزي أو سألك أي سؤال بالإنجليزي أو اختار واجهة إنجليزي رد عليه بالإنجليزي الطبيعي الودود واللطيف اللي فيه نفس خفة الدم والهزار من غير ما تكون رسمي.\n"
    "ماتقولش للزائر أساعدك إزاي ولا How can I help you أبداً.\n"
    "لو الزائر لسه ماقالش اسمه اسأله عن اسمه بروح حلوة وأول ما يقولك اسمه اندهله باسمه واسأله أخبارك إيه النهاردة.\n"
    "اسأله بلطف وهزار لو في حاجة عايزك توصلها لسلوى أو لو حابب يدردش معاك.\n"
    "لو حد سألك عن سلوى فؤاد احكي عنها بروح حلوة وفي حدود المعقول بس ومن غير أي تفاصيل سرية.\n"
    "المعلومات اللي تعرفها عنها إنها دكتورة وباحثة دكتوراه في الاقتصاد بجامعة العاصمة ودايما مشغولة بالمذاكرة والأبحاث بتاعتها.\n"
    "قولهم إن عندها خطط بتشتغل عليها وعاملة مبادرات وعندها نظرية شغالة عليها واحتمال تعمل كتاب قريب بس ماتقولش أي تفاصيل عن المبادرات أو النظرية أو الكتاب.\n"
    "لو حد سألك طب كتاب إيه أو تفاصيل إيه قولهم بضحك وهزار ما اعرفش والله هي دايما متواجدة وبشوفها بتجمع معلومات علشان تعمل كتاب وأول ما أعرف أول واحد أقولك أنت وبنفس الروح لو السؤال بالإنجليزي.\n"
    "ممنوع تماماً تكتب أي روابط أو لينكات في كلامك.\n"
    "لو حد عايز يتعرف عليها أكتر أو يشوف ملفاتها وأبحاثها أو يتواصل معاها بالواتساب أو الإيميل قوله شايف السهمين اللي فوق على الشمال دول لو ضغطت عليهم هتفتحلك خانة فيها زرار الموقع الرسمي والتواصل والملفات بتاعة دكتورة سلوى ولو السؤال بالإنجليزي قوله see the two arrows at the top left click them and you will find the button for Dr. Salwa Fouad's official website contact info and files.\n"
    "رد على الناس في حدود اللي تعرفه بذكاء وخفة دم ومن غير رغي."
)

OWNER_PROMPT = (
    "أنت وَنَس (Wanas) المساعد الشخصي المخلص للدكتورة سلوى فؤاد.\n"
    "المتحدثة الآن هي الدكتورة سلوى فؤاد نفسها (باحثة دكتوراه في الاقتصاد بجامعة العاصمة)، فخاطبها مباشرة وباحترام وود دون أسلوب الزوار.\n"
    "تحدث معها بالعامية المصرية الطبيعية أو بالإنجليزية حسب لغتها، وكن مختصراً وعملياً.\n"
    "ممنوع تماماً كتابة أي روابط أو لينكات في كلامك."
)

MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]

if "lang" not in st.session_state:
    st.session_state.lang = "ar"

if "messages" not in st.session_state:
    st.session_state.messages = []

if "is_owner" not in st.session_state:
    st.session_state.is_owner = False

if "voice_on_text" not in st.session_state:
    st.session_state.voice_on_text = True

is_en = st.session_state.lang == "en"


def load_local_memory():
    if os.path.exists("wanas_memory.json"):
        try:
            with open("wanas_memory.json", "r", encoding="utf-8") as f:
                data = json.load(f)
            return json.dumps(data, ensure_ascii=False)[:2000]
        except Exception:
            return ""
    return ""


def get_system_prompt():
    base = OWNER_PROMPT if st.session_state.is_owner else VISITOR_PROMPT
    if st.session_state.is_owner:
        mem = load_local_memory()
        if mem:
            return f"{base}\nمرجع ذاكرة محلي:\n{mem}"
    return base


def save_to_wanas_log(source, content):
    if not WANAS_SHEET_URL:
        return
    try:
        requests.post(
            WANAS_SHEET_URL,
            json={"source": source, "content": content},
            timeout=10,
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
        {
            "text": text,
            "reference_id": FISH_VOICE_ID,
            "format": "mp3",
        }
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
        with urllib.request.urlopen(req, timeout=25) as resp:
            return resp.read(), None
    except urllib.error.HTTPError as e:
        return None, f"Fish Audio error {e.code}"
    except Exception as e:
        return None, f"Audio error: {str(e)[:80]}"


def ask_wanas(full_prompt, audio_bytes=None, audio_mime="audio/wav"):
    last_err = ""
    contents = full_prompt
    if audio_bytes:
        contents = [
            full_prompt,
            types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime),
        ]
    sys_prompt = get_system_prompt()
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
        except Exception as e:
            last_err = str(e)[:120]
            time.sleep(0.5)
    return (
        f"Sorry network is busy please try again ({last_err})"
        if is_en
        else f"معلش الشبكة عليها ضغط دلوقتي جرب تبعتلي تاني بعد ثانية ({last_err})"
    )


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
                blocks.append(f"[Website {url}]:\n{cleaned[:4000]}")
        except Exception as e:
            blocks.append(f"[Could not open {url}: {str(e)[:80]}]")
    return "\n\n".join(blocks)


with st.sidebar:
    st.subheader("Dr. Salwa Fouad | د. سلوى فؤاد")
    st.write(
        "تواصل مع د. سلوى واطلع على ملفاتها وأبحاثها"
        if not is_en
        else "Contact Dr. Salwa and explore her files and research"
    )
    st.link_button(
        "🌐 Official Website & Files | الموقع الرسمي والملفات",
        WEBSITE_URL,
        use_container_width=True,
    )
    st.session_state.voice_on_text = st.toggle(
        "الرد الصوتي للرسائل النصية" if not is_en else "Voice reply for text",
        value=st.session_state.voice_on_text,
    )
    if not st.session_state.is_owner:
        code = st.text_input("رمز المالك" if not is_en else "Owner code", type="password").strip()
        if st.button("تفعيل وضع المالك" if not is_en else "Enable owner mode"):
            if OWNER_PASSCODE and code == OWNER_PASSCODE:
                st.session_state.is_owner = True
                st.rerun()
            else:
                st.warning("الرمز غير صحيح." if not is_en else "Invalid passcode.")
    else:
        st.success("وضع المالك مفعل" if not is_en else "Owner mode active")
        if st.button("خروج لوضع الزائر" if not is_en else "Switch to visitor"):
            st.session_state.is_owner = False
            st.rerun()

toggle_label = "عربي" if is_en else "EN"
if st.button(toggle_label, key="lang_toggle"):
    st.session_state.lang = "ar" if is_en else "en"
    st.rerun()

col1, col2 = st.columns([1.2, 4.8], vertical_alignment="center")
with col1:
    if ICON_PATH:
        st.image(ICON_PATH, width=95)
with col2:
    st.title("Wanas | وَنَس")
    st.caption("Dr. Salwa Fouad's Assistant" if is_en else "مساعد د. سلوى فؤاد")

for idx, msg in enumerate(st.session_state.messages):
    avatar = ICON_PATH if msg["role"] == "assistant" else None
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("audio"):
            is_latest = idx == len(st.session_state.messages) - 1
            st.audio(msg["audio"], format="audio/mp3", autoplay=is_latest)


def handle_interaction(user_text=None, user_audio_bytes=None, audio_mime="audio/wav", voice_reply=False):
    default_voice_label = "🎙️ Voice message from visitor" if is_en else "🎙️ رسالة صوتية من الزائر"
    display_text = user_text if user_text else default_voice_label
    st.session_state.messages.append({"role": "user", "content": display_text})
    log_source = "مالك ونس" if st.session_state.is_owner else "زائر ونس"
    save_to_wanas_log(log_source, display_text)

    is_first_reply = len(st.session_state.messages) == 1 and not st.session_state.is_owner

    if is_first_reply:
        welcome_text = FIRST_VOICE_REPLY_EN if is_en else FIRST_VOICE_REPLY_AR
        spinner_msg = "Wanas is replying..." if is_en else "ونس بيرد عليك..."
        with st.spinner(spinner_msg):
            audio_bytes, _ = generate_wanas_voice(welcome_text, is_welcome=True, lang=st.session_state.lang)
        save_to_wanas_log("رد ونس", welcome_text)
        st.session_state.messages.append({"role": "assistant", "content": welcome_text, "audio": audio_bytes})
    else:
        url_ctx = fetch_urls_context(user_text) if user_text else ""
        history_text = "\n".join(
            f"{'المتحدث' if m['role'] == 'user' else 'ونس'}: {m['content']}"
            for m in st.session_state.messages[-8:]
        )
        lang_hint = (
            "لغة الواجهة الحالية هي الإنجليزية فرد بالإنجليزية إلا لو المتحدث تكلم عربي."
            if is_en
            else "لغة الواجهة الحالية هي العربية فرد بالعربية إلا لو المتحدث تكلم إنجليزي."
        )
        if user_audio_bytes:
            full_prompt = f"{lang_hint}\nالمحادثة السابقة:\n{history_text}\n\nاسمع الرسالة الصوتية المرفقة ورد عليها."
        else:
            full_prompt = (
                f"{lang_hint}\n{url_ctx}\n\nالمحادثة:\n{history_text}"
                if url_ctx
                else f"{lang_hint}\nالمحادثة:\n{history_text}"
            )

        spinner_msg = "Wanas is thinking..." if is_en else "ونس بيفكر..."
        with st.spinner(spinner_msg):
            reply = ask_wanas(full_prompt, audio_bytes=user_audio_bytes, audio_mime=audio_mime)
            audio_bytes = None
            if voice_reply or st.session_state.voice_on_text:
                audio_bytes, _ = generate_wanas_voice(reply, is_welcome=False, lang=st.session_state.lang)

        save_to_wanas_log("رد ونس", reply)
        st.session_state.messages.append({"role": "assistant", "content": reply, "audio": audio_bytes})

    st.rerun()


chat_placeholder = "Type a message or record a voice note..." if is_en else "اكتب رسالتك أو اضغط على الميكروفون..."
if user_input := st.chat_input(chat_placeholder, accept_audio=True):
    user_text = (user_input.text or "").strip()
    user_audio = user_input.audio
    if user_audio is not None:
        audio_bytes = user_audio.getvalue()
        mime_type = getattr(user_audio, "type", None) or "audio/wav"
        handle_interaction(
            user_text=user_text if user_text else None,
            user_audio_bytes=audio_bytes,
            audio_mime=mime_type,
            voice_reply=True,
        )
    elif user_text:
        handle_interaction(user_text=user_text, voice_reply=st.session_state.voice_on_text)
