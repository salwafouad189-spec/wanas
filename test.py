import html
import os
import re
import urllib.request
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="Wanas - ونس", page_icon="wanas.jpg" if os.path.exists("wanas.jpg") else "🤖", layout="centered")

API_KEY = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
if not API_KEY:
    st.error("مفتاح GEMINI_API_KEY مش متضاف في إعدادات Secrets.")
    st.stop()

client = genai.Client(api_key=API_KEY)

SYSTEM_PROMPT = (
    "أنت الوكيل الشخصي الذكي لسلوى واسمك وَنَس (Wanas).\n"
    "تتكلم بالعامية المصرية الطبيعية بأسلوب ذكي وودود وخفيف الظل.\n"
    "لو سلوى أو أي زائر كلمك بالإنجليزي أو في مواضيع الدراسة والاقتصاد، رد بوضوح ودقة.\n"
    "خليك مباشر وعملي ومن غير رغي، ولو في رابط مرفق في الرسالة اقرأ محتواه المرفق ورد منه بدقة."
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
                blocks.append(f"[محتوى الموقع {url}]:\n{cleaned[:4000]}")
        except Exception as e:
            blocks.append(f"[تعذر فتح الموقع {url}: {str(e)[:80]}]")
    return "\n\n".join(blocks)

st.title("Wanas | وَنَس")
st.caption("المساعد الشخصي الذكي")

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "أهلاً بك! أنا وَنَس، أقدر أساعدك في إيه النهاردة؟"}
    ]

for msg in st.session_state.messages:
    avatar = "wanas.jpg" if msg["role"] == "assistant" and os.path.exists("wanas.jpg") else None
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])

if prompt := st.chat_input("اكتب رسالتك هنا..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    url_ctx = fetch_urls_context(prompt)
    full_prompt = f"{url_ctx}\n\nالرسالة: {prompt}" if url_ctx else prompt

    avatar = "wanas.jpg" if os.path.exists("wanas.jpg") else None
    with st.chat_message("assistant", avatar=avatar):
        with st.spinner("ونس بيفكر..."):
            try:
                resp = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=full_prompt,
                    config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT)
                )
                reply = (resp.text or "").strip() or "حصل خطأ بسيط، جرب تاني."
            except Exception as e:
                reply = f"حصل خطأ في الاتصال: {str(e)[:120]}"
            st.markdown(reply)

    st.session_state.messages.append({"role": "assistant", "content": reply})
