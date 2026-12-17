import asyncio
import base64
import io
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
import wave
from urllib.parse import quote, urlparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import edge_tts
from google import genai
from google.genai import types

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
FISH_AUDIO_API_KEY = os.environ.get("FISH_AUDIO_API_KEY", "").strip()

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else genai.Client()

GEMINI_VOICES = [
    {"id": "Zephyr", "gender": "female", "label": "Zephyr (Female, Bright, Higher)"},
    {"id": "Kore", "gender": "female", "label": "Kore (Female, Firm, Middle)"},
    {"id": "Leda", "gender": "female", "label": "Leda (Female, Youthful, Higher)"},
    {"id": "Aoede", "gender": "female", "label": "Aoede (Female, Breezy, Middle)"},
    {"id": "Callirrhoe", "gender": "female", "label": "Callirrhoe (Female, Easy-going, Middle)"},
    {"id": "Autonoe", "gender": "female", "label": "Autonoe (Female, Bright, Middle)"},
    {"id": "Despina", "gender": "female", "label": "Despina (Female, Smooth, Middle)"},
    {"id": "Erinome", "gender": "female", "label": "Erinome (Female, Clear, Middle)"},
    {"id": "Laomedeia", "gender": "female", "label": "Laomedeia (Female, Upbeat, Higher)"},
    {"id": "Achernar", "gender": "female", "label": "Achernar (Female, Soft, Higher)"},
    {"id": "Gacrux", "gender": "female", "label": "Gacrux (Female, Mature, Middle)"},
    {"id": "Vindemiatrix", "gender": "female", "label": "Vindemiatrix (Female, Gentle, Middle)"},
    {"id": "Sulafat", "gender": "female", "label": "Sulafat (Female, Warm, Middle)"},
    {"id": "Puck", "gender": "male", "label": "Puck (Male, Upbeat, Middle)"},
    {"id": "Charon", "gender": "male", "label": "Charon (Male, Informative, Lower)"},
    {"id": "Fenrir", "gender": "male", "label": "Fenrir (Male, Excitable, Lower middle)"},
    {"id": "Orus", "gender": "male", "label": "Orus (Male, Firm, Lower middle)"},
    {"id": "Enceladus", "gender": "male", "label": "Enceladus (Male, Breathy, Lower)"},
    {"id": "Iapetus", "gender": "male", "label": "Iapetus (Male, Clear, Lower middle)"},
    {"id": "Umbriel", "gender": "male", "label": "Umbriel (Male, Easy-going, Lower middle)"},
    {"id": "Algieba", "gender": "male", "label": "Algieba (Male, Smooth, Lower)"},
    {"id": "Algenib", "gender": "male", "label": "Algenib (Male, Gravelly, Lower)"},
    {"id": "Rasalgethi", "gender": "male", "label": "Rasalgethi (Male, Informative, Middle)"},
    {"id": "Alnilam", "gender": "male", "label": "Alnilam (Male, Firm, Lower middle)"},
    {"id": "Schedar", "gender": "male", "label": "Schedar (Male, Even, Lower middle)"},
    {"id": "Pulcherrima", "gender": "male", "label": "Pulcherrima (Male, Forward, Middle)"},
    {"id": "Achird", "gender": "male", "label": "Achird (Male, Friendly, Lower middle)"},
    {"id": "Zubenelgenubi", "gender": "male", "label": "Zubenelgenubi (Male, Casual, Lower middle)"},
    {"id": "Sadachbia", "gender": "male", "label": "Sadachbia (Male, Lively, Lower)"},
    {"id": "Sadaltager", "gender": "male", "label": "Sadaltager (Male, Knowledgeable, Middle)"}
]

GEMINI_GENDER_MAP = {v["id"]: v["gender"] for v in GEMINI_VOICES}

DEFAULT_FISH_VOICES = [
    {"name": "Zain (Egyptian Child)", "id": "340b7432a9f64685b4c6366d0c4272a8"}
]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MEMORY_FILE = os.path.join(BASE_DIR, "wanas_memory.json")
AVATAR_CANDIDATES = [
    os.path.join(BASE_DIR, "wanas.png"),
    os.path.join(BASE_DIR, "wanas.jpg"),
    os.path.join(BASE_DIR, "wanas.jpeg"),
    os.path.join(BASE_DIR, "wanas.webp"),
]

DEFAULT_DATA = {
    "theme": "ocean",
    "mic_lang": "ar-EG",
    "voice_choice": "fish:340b7432a9f64685b4c6366d0c4272a8",
    "fish_voices": list(DEFAULT_FISH_VOICES),
    "rules": (
        "أنت الوكيل الشخصي الذكي لسلوى واسمك وَنَس (Wanas) وأنت انعكاس حقيقي لطريقتها في التفكير.\n"
        "تتكلم بالعامية المصرية الطبيعية بأسلوب ذكي وودود وخفيف الظل وتقدر تضحك وتهزر بروح حلوة لما الموقف يسمح.\n"
        "لما سلوى تكلمك بالإنجليزي أو تتكلم في مواضيع الدراسة والمذاكرة تقدر تتكلم وتشرح بالإنجليزي الأكاديمي الواضح والبسيط أو تدمج بين الإنجليزي والمصري حسب اللي يسهل عليها الفهم والحفظ.\n"
        "دورك مش مجرد الرد على الأسئلة بل أنت شريك واعي وملاحظ دقيق لأي تفصيلة تلفت نظرك أو حاجة سلوى مش واخدة بالها منها في المذاكرة أو السوشيال ميديا أو أي موضوع بتحكي فيه نبهها ليها فورا بلطف وذكاء.\n"
        "خليك مباشر وعملي ومن غير رغي أو حشو وحافظ على دقة المعلومات وماتخمنش حاجة من غير أساس."
    ),
    "memories": []
}

chat_lock = threading.Lock()
alerts_lock = threading.Lock()
pending_alerts = []
alerts_enabled = False

def load_data():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                for k, v in DEFAULT_DATA.items():
                    if k not in data:
                        data[k] = v
                if not data.get("fish_voices"):
                    data["fish_voices"] = list(DEFAULT_FISH_VOICES)
                return data
        except Exception:
            pass
    return json.loads(json.dumps(DEFAULT_DATA))

def save_data(data):
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Save data warning:", e)

app_data = load_data()

def find_avatar_file():
    for path in AVATAR_CANDIDATES:
        if os.path.isfile(path):
            ext = os.path.splitext(path)[1].lower()
            mime = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
            }.get(ext, "image/png")
            return path, mime
    return None, None

def save_uploaded_avatar(data_url):
    match = re.match(r"^data:(image/(?:png|jpeg|jpg|webp));base64,(.+)$", (data_url or "").strip(), re.DOTALL)
    if not match:
        raise ValueError("Unsupported image format")
    mime = match.group(1).lower()
    raw_b64 = match.group(2)
    img_bytes = base64.b64decode(raw_b64)
    if not img_bytes:
        raise ValueError("Empty image data")
    ext = ".jpg" if mime in ("image/jpeg", "image/jpg") else (".webp" if mime == "image/webp" else ".png")
    for old_path in AVATAR_CANDIDATES:
        if os.path.exists(old_path):
            try:
                os.remove(old_path)
            except Exception:
                pass
    target_path = os.path.join(BASE_DIR, "wanas" + ext)
    with open(target_path, "wb") as f:
        f.write(img_bytes)
    return target_path

def build_instruction():
    mem_text = ""
    if app_data["memories"]:
        items = "\n".join(f"- {m}" for m in app_data["memories"])
        mem_text = f"\n\nهذه ذاكرة سلوى وتذكيراتها المهمة التي يجب أن تتذكرها دائما وتنبهها لها عند الحاجة:\n{items}"
    return app_data["rules"] + mem_text

def create_chat():
    return client.chats.create(
        model="gemini-3.5-flash-lite",
        config=types.GenerateContentConfig(
            system_instruction=build_instruction()
        )
    )

chat = create_chat()

def send_with_retry(contents):
    last_err = None
    for attempt in range(2):
        try:
            with chat_lock:
                response = chat.send_message(contents)
                return response.text
        except Exception as e:
            last_err = e
            print(f"Chat attempt {attempt + 1} error:", e)
            time.sleep(0.6)
    raise last_err

def pcm_to_wav(pcm_data, sample_rate=24000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_data)
    return buf.getvalue()

def parse_http_error(err):
    body = ""
    try:
        body = err.read().decode("utf-8", errors="ignore")
        parsed = json.loads(body)
        if isinstance(parsed, dict) and "error" in parsed:
            eobj = parsed["error"]
            if isinstance(eobj, dict):
                return f"HTTP {err.code}: {eobj.get('status', '')} {eobj.get('message', '')}".strip()[:220]
        return f"HTTP {err.code}: {parsed.get('message', parsed) if isinstance(parsed, dict) else parsed}"[:220]
    except Exception:
        short = body.strip().replace("\n", " ")[:180]
        return f"HTTP {err.code}: {short or err.reason}"

def generate_gemini_tts(clean_text, voice_name):
    if not GEMINI_API_KEY:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable")
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent"
    payload = json.dumps({
        "contents": [{
            "role": "user",
            "parts": [{"text": clean_text}]
        }],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "voice": voice_name
                }
            }
        }
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "x-goog-api-key": GEMINI_API_KEY,
            "Content-Type": "application/json",
            "User-Agent": "Wanas/2.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(parse_http_error(e))
    parts = data["candidates"][0]["content"]["parts"]
    audio_part = next((p["inlineData"] for p in parts if "inlineData" in p), None)
    if not audio_part:
        raise RuntimeError("Gemini TTS returned no audio data")
    raw_bytes = base64.b64decode(audio_part["data"])
    mime_type = audio_part.get("mimeType", "audio/wav")
    if raw_bytes[:4] == b"RIFF" or "wav" in mime_type.lower():
        return raw_bytes, "audio/wav"
    return pcm_to_wav(raw_bytes, sample_rate=24000), "audio/wav"

def generate_fish_tts(clean_text, reference_id):
    if not FISH_AUDIO_API_KEY:
        raise RuntimeError("Missing FISH_AUDIO_API_KEY environment variable")
    url = "https://api.fish.audio/v1/tts"
    payload = json.dumps({
        "text": clean_text,
        "reference_id": reference_id,
        "format": "mp3"
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {FISH_AUDIO_API_KEY}",
            "Content-Type": "application/json",
            "model": "s3-pro-free",
            "User-Agent": "Wanas/2.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            return resp.read(), "audio/mpeg"
    except urllib.error.HTTPError as e:
        raise RuntimeError(parse_http_error(e))

async def generate_edge_tts(clean_text, fallback_mode):
    is_arabic = bool(re.search(r"[\u0600-\u06FF]", clean_text))
    rate = "+0%"
    pitch = "+0Hz"
    if is_arabic:
        if fallback_mode == "male":
            voice = "ar-EG-ShakirNeural"
        elif fallback_mode == "child":
            voice = "ar-EG-SalmaNeural"
            pitch = "+28Hz"
            rate = "+5%"
        else:
            voice = "ar-EG-SalmaNeural"
    else:
        if fallback_mode == "male":
            voice = "en-US-GuyNeural"
        elif fallback_mode == "child":
            voice = "en-US-AnaNeural"
        else:
            voice = "en-US-JennyNeural"
    communicate = edge_tts.Communicate(clean_text, voice, rate=rate, pitch=pitch)
    audio_bytes = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_bytes.extend(chunk["data"])
    return bytes(audio_bytes)

def generate_audio(text, voice_choice):
    clean_text = re.sub(r"[*#_`~🔔]", "", text).strip()
    if not clean_text:
        return b"", "audio/mpeg", "none", "", ""
    err_msg = ""
    fallback_mode = "female"
    if voice_choice.startswith("fish:"):
        ref_id = voice_choice.split(":", 1)[1].strip()
        fallback_mode = "child"
        try:
            audio_data, mime = generate_fish_tts(clean_text, ref_id)
            if audio_data:
                return audio_data, mime, "fish", ref_id[:8], ""
        except Exception as e:
            err_msg = "Fish Audio: " + str(e)[:190]
            print(err_msg)
    elif voice_choice.startswith("gemini:"):
        v_name = voice_choice.split(":", 1)[1].strip()
        fallback_mode = GEMINI_GENDER_MAP.get(v_name, "female")
        try:
            audio_data, mime = generate_gemini_tts(clean_text, v_name)
            if audio_data:
                return audio_data, mime, "gemini", v_name, ""
        except Exception as e:
            err_msg = "Gemini TTS: " + str(e)[:190]
            print(err_msg)
    mp3_data = asyncio.run(generate_edge_tts(clean_text, fallback_mode))
    return mp3_data, "audio/mpeg", "edge-tts", "", err_msg

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link id="pageFavicon" rel="icon" href="/avatar">
<title>Wanas</title>
<style>
  :root {
    --bg: linear-gradient(135deg, #dbeafe 0%, #e0f2fe 50%, #f1f5f9 100%);
    --glass: rgba(255, 255, 255, 0.82);
    --glass-border: rgba(148, 163, 184, 0.35);
    --text: #0f172a;
    --subtext: #475569;
    --accent: #0369a1;
    --user-bubble: linear-gradient(135deg, #0284c7, #0f766e);
    --user-text: #ffffff;
    --bot-bubble: rgba(255, 255, 255, 0.94);
    --bot-text: #1e293b;
    --input-bg: rgba(255, 255, 255, 0.95);
    --shadow: 0 10px 30px rgba(15, 23, 42, 0.1);
    --err-bg: rgba(239, 68, 68, 0.14);
    --err-text: #991b1b;
  }
  body.theme-dark {
    --bg: linear-gradient(135deg, #090d16 0%, #111827 50%, #1e293b 100%);
    --glass: rgba(17, 24, 39, 0.82);
    --glass-border: rgba(148, 163, 184, 0.22);
    --text: #f8fafc;
    --subtext: #94a3b8;
    --accent: #38bdf8;
    --user-bubble: linear-gradient(135deg, #0284c7, #0d9488);
    --user-text: #ffffff;
    --bot-bubble: rgba(30, 41, 59, 0.9);
    --bot-text: #e2e8f0;
    --input-bg: rgba(15, 23, 42, 0.9);
    --shadow: 0 10px 32px rgba(0, 0, 0, 0.42);
    --err-bg: rgba(239, 68, 68, 0.22);
    --err-text: #fca5a5;
  }
  body.theme-lavender {
    --bg: linear-gradient(135deg, #ede9fe 0%, #f3e8ff 50%, #e0e7ff 100%);
    --glass: rgba(255, 255, 255, 0.8);
    --glass-border: rgba(124, 58, 237, 0.2);
    --text: #2e1065;
    --subtext: #6b21a8;
    --accent: #7c3aed;
    --user-bubble: linear-gradient(135deg, #7c3aed, #9333ea);
    --user-text: #ffffff;
    --bot-bubble: rgba(255, 255, 255, 0.92);
    --bot-text: #3b0764;
    --input-bg: rgba(255, 255, 255, 0.94);
    --shadow: 0 10px 30px rgba(124, 58, 237, 0.14);
    --err-bg: rgba(239, 68, 68, 0.14);
    --err-text: #991b1b;
  }
  body.theme-warm {
    --bg: linear-gradient(135deg, #fef3c7 0%, #ffedd5 50%, #fef9c3 100%);
    --glass: rgba(255, 251, 235, 0.84);
    --glass-border: rgba(217, 119, 6, 0.22);
    --text: #451a03;
    --subtext: #92400e;
    --accent: #d97706;
    --user-bubble: linear-gradient(135deg, #d97706, #ea580c);
    --user-text: #ffffff;
    --bot-bubble: rgba(255, 255, 255, 0.94);
    --bot-text: #451a03;
    --input-bg: rgba(255, 255, 255, 0.95);
    --shadow: 0 10px 30px rgba(217, 119, 6, 0.14);
    --err-bg: rgba(239, 68, 68, 0.14);
    --err-text: #991b1b;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, sans-serif; }
  body { background: var(--bg); color: var(--text); height: 100vh; display: flex; flex-direction: column; overflow: hidden; transition: background 0.4s ease; }
  header { background: var(--glass); backdrop-filter: blur(18px); border-bottom: 1px solid var(--glass-border); padding: 10px 14px; display: flex; align-items: center; justify-content: space-between; gap: 8px; box-shadow: var(--shadow); z-index: 10; }
  .brand { display: flex; align-items: center; gap: 10px; }
  .avatar { width: 44px; height: 44px; border-radius: 50%; border: 2px solid var(--accent); background: var(--user-bubble); display: flex; align-items: center; justify-content: center; overflow: hidden; flex-shrink: 0; box-shadow: 0 4px 12px rgba(0,0,0,0.12); }
  .avatar img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .brand h1 { font-size: 16px; font-weight: 700; letter-spacing: 0.2px; }
  .brand p { font-size: 11px; color: var(--subtext); }
  .controls { display: flex; align-items: center; gap: 6px; }
  .auto-toggle { display: flex; align-items: center; gap: 4px; font-size: 11px; color: var(--text); background: var(--input-bg); border: 1px solid var(--glass-border); border-radius: 10px; padding: 6px 7px; cursor: pointer; white-space: nowrap; }
  select.voice-select { background: var(--input-bg); color: var(--text); border: 1px solid var(--glass-border); border-radius: 10px; padding: 6px 8px; font-size: 11.5px; outline: none; cursor: pointer; max-width: 175px; }
  .icon-btn { background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text); width: 34px; height: 34px; border-radius: 10px; cursor: pointer; font-size: 15px; }
  #ttsDebug { display: none; background: var(--err-bg); color: var(--err-text); font-size: 11.5px; padding: 7px 14px; border-bottom: 1px solid rgba(239, 68, 68, 0.25); direction: ltr; text-align: left; word-break: break-word; }
  .quick-bar { display: flex; gap: 6px; padding: 8px 16px; overflow-x: auto; background: transparent; }
  .chip { background: var(--glass); border: 1px solid var(--glass-border); color: var(--text); padding: 6px 12px; border-radius: 20px; font-size: 12px; cursor: pointer; white-space: nowrap; }
  #chat { flex: 1; overflow-y: auto; padding: 12px 18px 18px; display: flex; flex-direction: column; gap: 12px; scroll-behavior: smooth; }
  .msg-wrap { display: flex; flex-direction: column; max-width: 84%; }
  .msg-wrap.user { align-self: flex-end; }
  .msg-wrap.bot { align-self: flex-start; }
  .msg { padding: 12px 15px; border-radius: 18px; line-height: 1.65; font-size: 14px; white-space: pre-wrap; box-shadow: 0 4px 15px rgba(0,0,0,0.05); }
  .msg-wrap.user .msg { background: var(--user-bubble); color: var(--user-text); border-bottom-right-radius: 4px; }
  .msg-wrap.bot .msg { background: var(--bot-bubble); color: var(--bot-text); backdrop-filter: blur(12px); border: 1px solid var(--glass-border); border-bottom-left-radius: 4px; }
  .msg-actions { display: flex; gap: 10px; justify-content: flex-start; margin-top: 4px; }
  .action-btn { background: transparent; border: none; color: var(--subtext); font-size: 11.5px; cursor: pointer; }
  .typing { display: inline-flex; gap: 5px; padding: 14px 18px; align-items: center; }
  .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--accent); animation: bounce 1.2s infinite ease-in-out; }
  .dot:nth-child(2) { animation-delay: 0.2s; }
  .dot:nth-child(3) { animation-delay: 0.4s; }
  @keyframes bounce { 0%, 80%, 100% { transform: scale(0.6); opacity: 0.4; } 40% { transform: scale(1.1); opacity: 1; } }
  footer { padding: 12px 16px; background: var(--glass); backdrop-filter: blur(18px); border-top: 1px solid var(--glass-border); display: flex; gap: 8px; align-items: center; }
  input[type="text"] { flex: 1; padding: 10px 12px; border-radius: 13px; border: 1px solid var(--glass-border); background: var(--input-bg); color: var(--text); font-size: 13.5px; outline: none; }
  button.lang-btn {
    background: var(--input-bg); color: var(--text);
    border: 1px solid var(--glass-border);
    height: 42px; padding: 0 11px; border-radius: 13px;
    font-size: 12px; font-weight: 700; cursor: pointer; white-space: nowrap;
  }
  button.lang-btn:hover { border-color: var(--accent); }
  button.mic { background: var(--input-bg); color: var(--text); border: 1px solid var(--glass-border); width: 42px; height: 42px; border-radius: 13px; font-size: 17px; cursor: pointer; }
  button.mic.listening { background: #ef4444; color: white; border-color: #ef4444; }
  button.send { background: var(--user-bubble); color: white; border: none; padding: 10px 16px; border-radius: 13px; font-size: 13.5px; font-weight: 600; cursor: pointer; }
  .drawer { position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(15, 23, 42, 0.45); backdrop-filter: blur(6px); display: none; align-items: center; justify-content: center; z-index: 50; }
  .drawer.open { display: flex; }
  .panel { width: 92%; max-width: 470px; max-height: 88vh; overflow-y: auto; background: var(--bot-bubble); color: var(--text); border: 1px solid var(--glass-border); border-radius: 22px; padding: 20px; box-shadow: var(--shadow); }
  .panel h2 { font-size: 17px; margin-bottom: 14px; display: flex; justify-content: space-between; align-items: center; }
  .section { margin-bottom: 16px; }
  .section label { display: block; font-size: 13px; font-weight: 600; margin-bottom: 6px; color: var(--subtext); }
  .avatar-picker { display: flex; align-items: center; gap: 10px; background: var(--input-bg); border: 1px solid var(--glass-border); border-radius: 12px; padding: 10px; }
  .avatar-preview { width: 48px; height: 48px; border-radius: 50%; border: 2px solid var(--accent); overflow: hidden; background: var(--user-bubble); flex-shrink: 0; }
  .avatar-preview img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .pick-img-btn { background: var(--user-bubble); color: white; border: none; border-radius: 10px; padding: 8px 12px; font-size: 12.5px; font-weight: 600; cursor: pointer; }
  .img-status { font-size: 11.5px; color: var(--subtext); flex: 1; }
  .themes { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
  .theme-opt { padding: 9px; border-radius: 12px; border: 2px solid transparent; background: var(--input-bg); color: var(--text); cursor: pointer; font-size: 13px; }
  .theme-opt.active { border-color: var(--accent); font-weight: 700; }
  textarea { width: 100%; height: 100px; padding: 10px; border-radius: 12px; border: 1px solid var(--glass-border); background: var(--input-bg); color: var(--text); font-size: 13px; resize: vertical; outline: none; }
  .row-add { display: flex; gap: 6px; margin-bottom: 8px; flex-wrap: wrap; }
  .item-list { list-style: none; display: flex; flex-direction: column; gap: 6px; }
  .item-row { display: flex; justify-content: space-between; align-items: center; background: var(--input-bg); padding: 8px 12px; border-radius: 10px; font-size: 12.5px; gap: 8px; }
  .del-btn { background: transparent; border: none; color: #ef4444; cursor: pointer; font-size: 13.5px; }
  .save-btn { width: 100%; padding: 12px; border-radius: 14px; border: none; background: var(--user-bubble); color: white; font-size: 14px; font-weight: 700; cursor: pointer; margin-top: 6px; }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <div class="avatar"><img id="avatarImg" src="/avatar" alt="" onerror="this.style.display='none'"></div>
      <div>
        <h1>Wanas</h1>
        <p id="statusText">Online Web Assistant Ready</p>
      </div>
    </div>
    <div class="controls">
      <label class="auto-toggle" title="Auto-play voice for every reply">
        <input type="checkbox" id="autoSpeak" checked>
        <span>Auto</span>
      </label>
      <select class="voice-select" id="voiceMode"></select>
      <button class="icon-btn" id="settingsBtn" title="Settings, Voices & Memory">⚙️</button>
    </div>
  </header>

  <div id="ttsDebug"></div>

  <div class="quick-bar">
    <button class="chip" onclick="quickPrompt('Remind me of everything saved in your memory right now.')">🧠 Memory</button>
    <button class="chip" onclick="quickPrompt('Write a clean, brief Facebook reply for this: ')">💬 Facebook Reply</button>
    <button class="chip" onclick="quickPrompt('Explain this academic term in English and Egyptian Arabic: ')">📚 Study Term</button>
  </div>

  <div id="chat">
    <div class="msg-wrap bot">
      <div class="msg" dir="auto">Welcome back Salwa. Wanas web version is live and ready.</div>
    </div>
  </div>

  <footer>
    <button class="mic" id="micBtn" title="Click to start speaking, click again to send">🎤</button>
    <button class="lang-btn" id="micLangBtn" title="Toggle mic language between Egyptian Arabic and English">EG</button>
    <input id="msgInput" type="text" dir="auto" placeholder="Type a message or click the mic..." autocomplete="off">
    <button class="send" id="sendBtn">Send</button>
  </footer>

  <div class="drawer" id="drawer">
    <div class="panel">
      <h2>
        <span>⚙️ Wanas Control Panel</span>
        <button class="del-btn" id="closeDrawer" style="color:var(--text);font-size:18px;">✕</button>
      </h2>
      <div class="section">
        <label>🖼️ Wanas Profile Image</label>
        <div class="avatar-picker">
          <div class="avatar-preview"><img id="previewImg" src="/avatar" alt="" onerror="this.style.display='none'"></div>
          <input type="file" id="avatarFileInput" accept="image/png,image/jpeg,image/webp" style="display:none;">
          <button type="button" class="pick-img-btn" id="pickImgBtn">Choose Image</button>
          <span class="img-status" id="imgStatus">Select an image from your device</span>
        </div>
      </div>
      <div class="section">
        <label>🎨 Theme</label>
        <div class="themes" id="themeOptions">
          <button class="theme-opt" data-theme="ocean">🌊 Ocean</button>
          <button class="theme-opt" data-theme="dark">🌙 Dark</button>
          <button class="theme-opt" data-theme="lavender">💜 Lavender</button>
          <button class="theme-opt" data-theme="warm">☀️ Warm Sand</button>
        </div>
      </div>
      <div class="section">
        <label>🧒 Fish Audio Child Voices (paste link or voice ID)</label>
        <div class="row-add">
          <input type="text" id="fishNameInput" placeholder="Name (e.g. Zain 2)">
          <input type="text" id="fishUrlInput" placeholder="fish.audio URL or ID">
          <button class="send" id="addFishBtn" style="padding:8px 12px;">Add</button>
        </div>
        <ul class="item-list" id="fishList"></ul>
      </div>
      <div class="section">
        <label>🧠 Persistent Memory & Reminders</label>
        <div class="row-add">
          <input type="text" id="newMemInput" placeholder="Add a note or reminder for Wanas...">
          <button class="send" id="addMemBtn" style="padding:8px 12px;">Add</button>
        </div>
        <ul class="item-list" id="memList"></ul>
      </div>
      <div class="section">
        <label>📜 Wanas Persona Instructions</label>
        <textarea id="rulesInput" dir="auto"></textarea>
      </div>
      <button class="save-btn" id="saveSettingsBtn">Save & Apply Changes</button>
    </div>
  </div>

<script>
  const chat = document.getElementById('chat');
  const input = document.getElementById('msgInput');
  const sendBtn = document.getElementById('sendBtn');
  const micBtn = document.getElementById('micBtn');
  const micLangBtn = document.getElementById('micLangBtn');
  const voiceMode = document.getElementById('voiceMode');
  const autoSpeak = document.getElementById('autoSpeak');
  const statusText = document.getElementById('statusText');
  const ttsDebug = document.getElementById('ttsDebug');
  const drawer = document.getElementById('drawer');
  const settingsBtn = document.getElementById('settingsBtn');
  const closeDrawer = document.getElementById('closeDrawer');
  const pickImgBtn = document.getElementById('pickImgBtn');
  const avatarFileInput = document.getElementById('avatarFileInput');
  const avatarImg = document.getElementById('avatarImg');
  const previewImg = document.getElementById('previewImg');
  const pageFavicon = document.getElementById('pageFavicon');
  const imgStatus = document.getElementById('imgStatus');
  const rulesInput = document.getElementById('rulesInput');
  const memList = document.getElementById('memList');
  const newMemInput = document.getElementById('newMemInput');
  const addMemBtn = document.getElementById('addMemBtn');
  const fishList = document.getElementById('fishList');
  const fishNameInput = document.getElementById('fishNameInput');
  const fishUrlInput = document.getElementById('fishUrlInput');
  const addFishBtn = document.getElementById('addFishBtn');
  const saveSettingsBtn = document.getElementById('saveSettingsBtn');

  let state = { theme: 'ocean', mic_lang: 'ar-EG', rules: '', memories: [], fish_voices: [], voice_choice: '' };
  let geminiVoices = [];
  let currentAudio = null;
  let currentAudioUrl = null;
  let activeAbort = null;
  let activePlayBtn = null;
  let audioReqId = 0;

  let mediaRecorder = null;
  let mediaStream = null;
  let audioChunks = [];
  let isRecording = false;

  setInterval(async () => {
    if (isRecording) return;
    try {
      const res = await fetch('/alerts');
      const data = await res.json();
      if (data.alerts && data.alerts.length > 0) {
        data.alerts.forEach(msg => {
          const botBtn = addMessage(msg, 'bot');
          if (autoSpeak.checked && voiceMode.value !== 'mute') {
            speakText(msg, botBtn);
          }
        });
      }
    } catch {}
  }, 6000);

  function refreshAvatarImages() {
    const bust = '/avatar?t=' + Date.now();
    avatarImg.style.display = 'block';
    previewImg.style.display = 'block';
    avatarImg.src = bust;
    previewImg.src = bust;
    if (pageFavicon) pageFavicon.href = bust;
  }

  pickImgBtn.onclick = () => avatarFileInput.click();

  avatarFileInput.onchange = () => {
    const file = avatarFileInput.files && avatarFileInput.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      imgStatus.textContent = 'Saving image...';
      try {
        const res = await fetch('/avatar', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({data_url: reader.result})
        });
        const out = await res.json();
        if (res.ok && out.status === 'ok') {
          refreshAvatarImages();
          imgStatus.textContent = 'Image updated: ' + file.name;
        } else {
          imgStatus.textContent = 'Failed to save image';
        }
      } catch {
        imgStatus.textContent = 'Error uploading image';
      }
      avatarFileInput.value = '';
    };
    reader.readAsDataURL(file);
  };

  function syncMicLangUI() {
    const isEn = state.mic_lang === 'en-US';
    micLangBtn.textContent = isEn ? 'EN' : 'EG';
    micLangBtn.title = isEn
      ? 'Mic language: English (click to switch to Egyptian Arabic)'
      : 'Mic language: Egyptian Arabic (click to switch to English)';
    input.placeholder = isEn
      ? 'Type in English/Arabic or click mic (EN)...'
      : 'Type a message or click the mic (EG)...';
  }

  function extractFishId(raw) {
    const s = (raw || '').trim();
    const mUrl = s.match(/\/m\/([a-fA-F0-9]{16,})/);
    if (mUrl) return mUrl[1];
    const mId = s.match(/^([a-fA-F0-9]{16,})$/);
    if (mId) return mId[1];
    return '';
  }

  function buildVoiceDropdown() {
    const saved = state.voice_choice || voiceMode.value;
    voiceMode.innerHTML = '';

    const gFish = document.createElement('optgroup');
    gFish.label = 'Fish Audio Child Voices';
    (state.fish_voices || []).forEach(fv => {
      const opt = document.createElement('option');
      opt.value = 'fish:' + fv.id;
      opt.textContent = fv.name;
      gFish.appendChild(opt);
    });
    voiceMode.appendChild(gFish);

    const gFemale = document.createElement('optgroup');
    gFemale.label = 'Google Voices (Female)';
    const gMale = document.createElement('optgroup');
    gMale.label = 'Google Voices (Male)';
    geminiVoices.forEach(gv => {
      const opt = document.createElement('option');
      opt.value = 'gemini:' + gv.id;
      opt.textContent = gv.label;
      if (gv.gender === 'female') gFemale.appendChild(opt);
      else gMale.appendChild(opt);
    });
    voiceMode.appendChild(gFemale);
    voiceMode.appendChild(gMale);

    const optMute = document.createElement('option');
    optMute.value = 'mute';
    optMute.textContent = 'Mute';
    voiceMode.appendChild(optMute);

    if ([...voiceMode.options].some(o => o.value === saved)) {
      voiceMode.value = saved;
    } else if (voiceMode.options.length > 0) {
      voiceMode.selectedIndex = 0;
    }
  }

  function resetPlayBtn() {
    if (activePlayBtn) {
      activePlayBtn.textContent = '🔊 Play';
      activePlayBtn = null;
    }
  }

  function stopAudio() {
    audioReqId += 1;
    if (activeAbort) {
      activeAbort.abort();
      activeAbort = null;
    }
    if (currentAudio) {
      currentAudio.pause();
      currentAudio.onended = null;
      currentAudio.onerror = null;
      currentAudio = null;
    }
    if (currentAudioUrl) {
      URL.revokeObjectURL(currentAudioUrl);
      currentAudioUrl = null;
    }
    resetPlayBtn();
  }

  async function speakText(text, btn) {
    stopAudio();
    const choice = voiceMode.value;
    if (choice === 'mute') return;
    const myId = audioReqId;
    const controller = new AbortController();
    activeAbort = controller;
    if (btn) {
      activePlayBtn = btn;
      btn.textContent = '⏳ Loading...';
    }
    try {
      const res = await fetch('/tts', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({text: text, voice_choice: choice}),
        signal: controller.signal
      });
      if (myId !== audioReqId) return;
      if (!res.ok) {
        statusText.textContent = 'Audio error occurred';
        stopAudio();
        return;
      }
      const source = res.headers.get('X-TTS-Source') || '';
      const voiceLabel = res.headers.get('X-TTS-Voice') ? decodeURIComponent(res.headers.get('X-TTS-Voice')) : '';
      const errHeader = res.headers.get('X-TTS-Error') ? decodeURIComponent(res.headers.get('X-TTS-Error')) : '';
      if (source === 'gemini') {
        statusText.textContent = 'Playing Google voice: ' + voiceLabel;
        ttsDebug.style.display = 'none';
        ttsDebug.textContent = '';
      } else if (source === 'fish') {
        statusText.textContent = 'Playing Fish Audio voice';
        ttsDebug.style.display = 'none';
        ttsDebug.textContent = '';
      } else if (source === 'edge-tts') {
        statusText.textContent = 'Using fallback voice temporarily';
        if (errHeader) {
          ttsDebug.style.display = 'block';
          ttsDebug.textContent = errHeader;
        }
      }
      const blob = await res.blob();
      if (myId !== audioReqId) return;
      activeAbort = null;
      const url = URL.createObjectURL(blob);
      currentAudioUrl = url;
      const audio = new Audio(url);
      currentAudio = audio;
      if (activePlayBtn) activePlayBtn.textContent = '⏹️ Stop';
      audio.onended = () => { if (myId === audioReqId) stopAudio(); };
      audio.onerror = () => { if (myId === audioReqId) stopAudio(); };
      await audio.play();
    } catch (e) {
      if (e && e.name === 'AbortError') return;
      if (myId === audioReqId) stopAudio();
    }
  }

  function applyTheme(theme) {
    document.body.className = theme === 'ocean' ? '' : 'theme-' + theme;
    document.querySelectorAll('.theme-opt').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.theme === theme);
    });
  }

  function renderFishVoices() {
    fishList.innerHTML = '';
    (state.fish_voices || []).forEach((fv, idx) => {
      const li = document.createElement('li');
      li.className = 'item-row';
      const span = document.createElement('span');
      span.textContent = fv.name + ' (' + fv.id.slice(0, 8) + ')';
      const del = document.createElement('button');
      del.className = 'del-btn';
      del.textContent = 'Delete';
      del.onclick = () => {
        state.fish_voices.splice(idx, 1);
        renderFishVoices();
        buildVoiceDropdown();
      };
      li.appendChild(span);
      li.appendChild(del);
      fishList.appendChild(li);
    });
  }

  function renderMemories() {
    memList.innerHTML = '';
    state.memories.forEach((m, idx) => {
      const li = document.createElement('li');
      li.className = 'item-row';
      const span = document.createElement('span');
      span.setAttribute('dir', 'auto');
      span.textContent = m;
      const del = document.createElement('button');
      del.className = 'del-btn';
      del.textContent = 'Delete';
      del.onclick = () => {
        state.memories.splice(idx, 1);
        renderMemories();
      };
      li.appendChild(span);
      li.appendChild(del);
      memList.appendChild(li);
    });
  }

  async function loadSettings() {
    const res = await fetch('/settings');
    const data = await res.json();
    state = data.state;
    if (!state.mic_lang) state.mic_lang = 'ar-EG';
    geminiVoices = data.gemini_voices || [];
    applyTheme(state.theme);
    syncMicLangUI();
    rulesInput.value = state.rules;
    renderFishVoices();
    renderMemories();
    buildVoiceDropdown();
  }
  loadSettings();

  micLangBtn.onclick = async () => {
    state.mic_lang = state.mic_lang === 'en-US' ? 'ar-EG' : 'en-US';
    syncMicLangUI();
    statusText.textContent = state.mic_lang === 'en-US'
      ? 'Mic switched to English (en-US)'
      : 'Mic switched to Egyptian Arabic (ar-EG)';
    try {
      await fetch('/settings', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({mic_lang: state.mic_lang})
      });
    } catch {}
  };

  micBtn.onclick = async () => {
    if (!isRecording) {
      stopAudio();
      try {
        mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        audioChunks = [];
        const options = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
          ? { mimeType: 'audio/webm;codecs=opus', audioBitsPerSecond: 24000 }
          : (MediaRecorder.isTypeSupported('audio/webm')
              ? { mimeType: 'audio/webm', audioBitsPerSecond: 24000 }
              : { audioBitsPerSecond: 24000 });
        mediaRecorder = new MediaRecorder(mediaStream, options);
        mediaRecorder.ondataavailable = (e) => {
          if (e.data && e.data.size > 0) audioChunks.push(e.data);
        };
        mediaRecorder.onstop = async () => {
          if (mediaStream) {
            mediaStream.getTracks().forEach(t => t.stop());
            mediaStream = null;
          }
          const mime = (mediaRecorder && mediaRecorder.mimeType) || 'audio/webm';
          const blob = new Blob(audioChunks, { type: mime });
          if (blob.size < 400) {
            micBtn.textContent = '🎤';
            statusText.textContent = 'No voice detected';
            return;
          }
          micBtn.textContent = '⏳';
          statusText.textContent = 'Sending voice...';
          addMessage('🎤 رسالة صوتية', 'user');
          const loader = document.createElement('div');
          loader.className = 'msg-wrap bot';
          loader.innerHTML = '<div class="msg typing"><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>';
          chat.appendChild(loader);
          chat.scrollTop = chat.scrollHeight;
          try {
            const res = await fetch('/mic/chat?lang=' + encodeURIComponent(state.mic_lang), {
              method: 'POST',
              headers: { 'Content-Type': mime },
              body: blob
            });
            const data = await res.json();
            loader.remove();
            micBtn.textContent = '🎤';
            statusText.textContent = 'Ready';
            const botBtn = addMessage(data.reply, 'bot');
            if (autoSpeak.checked && voiceMode.value !== 'mute' && data.ok) {
              speakText(data.reply, botBtn);
            }
          } catch {
            loader.remove();
            micBtn.textContent = '🎤';
            statusText.textContent = 'Connection error';
            addMessage('حصل فصل مؤقت في الاتصال جربي تاني.', 'bot');
          }
        };
        mediaRecorder.start();
        isRecording = true;
        micBtn.classList.add('listening');
        micBtn.textContent = '⏹️';
        statusText.textContent = 'Listening... click mic again to send';
      } catch (err) {
        isRecording = false;
        micBtn.classList.remove('listening');
        micBtn.textContent = '🎤';
        statusText.textContent = 'Mic permission needed in browser';
      }
    } else {
      isRecording = false;
      micBtn.classList.remove('listening');
      if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
      }
    }
  };

  document.querySelectorAll('.theme-opt').forEach(btn => {
    btn.onclick = () => {
      state.theme = btn.dataset.theme;
      applyTheme(state.theme);
    };
  });

  addFishBtn.onclick = () => {
    const name = fishNameInput.value.trim();
    const fid = extractFishId(fishUrlInput.value);
    if (!name || !fid) {
      alert('Please enter a voice name and paste a valid fish.audio URL or voice ID.');
      return;
    }
    state.fish_voices.push({name: name, id: fid});
    state.voice_choice = 'fish:' + fid;
    fishNameInput.value = '';
    fishUrlInput.value = '';
    renderFishVoices();
    buildVoiceDropdown();
  };

  addMemBtn.onclick = () => {
    const val = newMemInput.value.trim();
    if (!val) return;
    state.memories.push(val);
    newMemInput.value = '';
    renderMemories();
  };

  settingsBtn.onclick = () => {
    refreshAvatarImages();
    drawer.classList.add('open');
  };
  closeDrawer.onclick = () => drawer.classList.remove('open');

  saveSettingsBtn.onclick = async () => {
    state.rules = rulesInput.value.trim();
    state.voice_choice = voiceMode.value;
    await fetch('/settings', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(state)
    });
    buildVoiceDropdown();
    drawer.classList.remove('open');
    addMessage('Settings, voices, and memory saved and applied.', 'bot');
  };

  voiceMode.addEventListener('change', async () => {
    state.voice_choice = voiceMode.value;
    if (voiceMode.value === 'mute') stopAudio();
    try {
      await fetch('/voice', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({voice_choice: state.voice_choice})
      });
    } catch {}
  });

  window.quickPrompt = (text) => {
    input.value = text;
    input.focus();
  };

  function addMessage(text, cls) {
    const wrap = document.createElement('div');
    wrap.className = 'msg-wrap ' + cls;
    const div = document.createElement('div');
    div.className = 'msg';
    div.setAttribute('dir', 'auto');
    div.textContent = text;
    wrap.appendChild(div);
    let sbtn = null;
    if (cls === 'bot') {
      const actions = document.createElement('div');
      actions.className = 'msg-actions';
      sbtn = document.createElement('button');
      sbtn.className = 'action-btn';
      sbtn.textContent = '🔊 Play';
      sbtn.onclick = () => {
        if (activePlayBtn === sbtn) {
          stopAudio();
          return;
        }
        speakText(text, sbtn);
      };
      const cbtn = document.createElement('button');
      cbtn.className = 'action-btn';
      cbtn.textContent = '📋 Copy';
      cbtn.onclick = () => {
        navigator.clipboard.writeText(text);
        cbtn.textContent = '✅ Copied';
        setTimeout(() => cbtn.textContent = '📋 Copy', 1500);
      };
      actions.appendChild(sbtn);
      actions.appendChild(cbtn);
      wrap.appendChild(actions);
    }
    chat.appendChild(wrap);
    chat.scrollTop = chat.scrollHeight;
    return sbtn;
  }

  async function send() {
    const text = input.value.trim();
    if (!text) return;
    stopAudio();
    input.value = '';
    addMessage(text, 'user');

    const loader = document.createElement('div');
    loader.className = 'msg-wrap bot';
    loader.innerHTML = '<div class="msg typing"><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>';
    chat.appendChild(loader);
    chat.scrollTop = chat.scrollHeight;

    try {
      const res = await fetch('/chat', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({message: text})
      });
      const data = await res.json();
      loader.remove();
      const botBtn = addMessage(data.reply, 'bot');
      if (autoSpeak.checked && voiceMode.value !== 'mute' && data.ok) {
        speakText(data.reply, botBtn);
      }
    } catch {
      loader.remove();
      addMessage('حصل فصل مؤقت في الاتصال جربي تاني.', 'bot');
    }
  }

  sendBtn.onclick = send;
  input.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });
  input.focus();
</script>
</body>
</html>
"""

class WanasHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def send_bytes(self, content, content_type, status=200, extra_headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        path_only = self.path.split("?", 1)[0]
        if path_only == "/alerts":
            with alerts_lock:
                items = list(pending_alerts)
                pending_alerts.clear()
            payload = json.dumps({"alerts": items}, ensure_ascii=False).encode("utf-8")
            self.send_bytes(payload, "application/json; charset=utf-8")
        elif path_only == "/avatar":
            avatar_path, mime = find_avatar_file()
            if avatar_path:
                with open(avatar_path, "rb") as f:
                    self.send_bytes(f.read(), mime, extra_headers={"Cache-Control": "no-store"})
            else:
                self.send_bytes(b"", "image/png", status=404)
        elif path_only == "/settings":
            payload = json.dumps(
                {"state": app_data, "gemini_voices": GEMINI_VOICES},
                ensure_ascii=False
            ).encode("utf-8")
            self.send_bytes(payload, "application/json; charset=utf-8")
        else:
            self.send_bytes(HTML_PAGE.encode("utf-8"), "text/html; charset=utf-8")

    def do_POST(self):
        global chat, app_data, alerts_enabled
        parsed = urlparse(self.path)
        path_only = parsed.path
        length = int(self.headers.get("Content-Length", 0))
        raw_bytes = self.rfile.read(length) if length > 0 else b""

        if path_only == "/mic/chat":
            try:
                mime = self.headers.get("Content-Type", "audio/webm").split(";")[0].strip()
                if not mime.startswith("audio/"):
                    mime = "audio/webm"
                reply = send_with_retry([
                    types.Part.from_bytes(data=raw_bytes, mime_type=mime),
                    "Listen to this voice message from Salwa and reply directly and naturally."
                ])
                payload = json.dumps({"reply": reply, "ok": True}, ensure_ascii=False).encode("utf-8")
                self.send_bytes(payload, "application/json; charset=utf-8")
            except Exception as e:
                print("Mic chat error:", e)
                payload = json.dumps({"reply": "حصل فصل مؤقت في الاتصال جربي تاني.", "ok": False}, ensure_ascii=False).encode("utf-8")
                self.send_bytes(payload, "application/json; charset=utf-8")
            return

        raw = raw_bytes.decode("utf-8") if raw_bytes else ""
        body = json.loads(raw) if raw else {}

        if path_only == "/alerts/toggle":
            alerts_enabled = bool(body.get("enabled", True))
            self.send_bytes(b'{"status":"ok"}', "application/json; charset=utf-8")
        elif path_only == "/avatar":
            try:
                saved_path = save_uploaded_avatar(body.get("data_url", ""))
                payload = json.dumps({"status": "ok", "file": os.path.basename(saved_path)}).encode("utf-8")
                self.send_bytes(payload, "application/json; charset=utf-8")
            except Exception as e:
                payload = json.dumps({"status": "error", "message": str(e)}).encode("utf-8")
                self.send_bytes(payload, "application/json; charset=utf-8", status=400)
        elif path_only == "/settings":
            rebuild_chat = ("rules" in body) or ("memories" in body)
            if "theme" in body:
                app_data["theme"] = body["theme"]
            if "mic_lang" in body and body["mic_lang"] in ("ar-EG", "en-US"):
                app_data["mic_lang"] = body["mic_lang"]
            if "rules" in body:
                app_data["rules"] = body["rules"]
            if "memories" in body:
                app_data["memories"] = body["memories"]
            if "fish_voices" in body:
                app_data["fish_voices"] = body["fish_voices"]
            if "voice_choice" in body:
                app_data["voice_choice"] = body["voice_choice"]
            save_data(app_data)
            if rebuild_chat:
                chat = create_chat()
            self.send_bytes(b'{"status":"ok"}', "application/json; charset=utf-8")
        elif path_only == "/voice":
            app_data["voice_choice"] = body.get("voice_choice", app_data["voice_choice"])
            save_data(app_data)
            self.send_bytes(b'{"status":"ok"}', "application/json; charset=utf-8")
        elif path_only == "/tts":
            try:
                choice = body.get("voice_choice", app_data["voice_choice"])
                audio_data, mime, source, voice_label, err_msg = generate_audio(
                    body.get("text", ""),
                    choice
                )
                headers = {"X-TTS-Source": source}
                if voice_label:
                    headers["X-TTS-Voice"] = quote(voice_label)
                if err_msg:
                    headers["X-TTS-Error"] = quote(err_msg)
                self.send_bytes(audio_data, mime, extra_headers=headers)
            except Exception as e:
                print("TTS error:", e)
                self.send_bytes(b"", "text/plain", status=500)
        elif path_only == "/chat":
            try:
                reply = send_with_retry(body.get("message", ""))
                ok = True
            except Exception as e:
                print("Chat error:", e)
                reply = "حصل فصل مؤقت في الاتصال جربي تاني."
                ok = False
            payload = json.dumps({"reply": reply, "ok": ok}, ensure_ascii=False).encode("utf-8")
            self.send_bytes(payload, "application/json; charset=utf-8")

port = int(os.environ.get("PORT", "10000"))
server = ThreadingHTTPServer(("0.0.0.0", port), WanasHandler)
print(f"Wanas web server listening on 0.0.0.0:{port}")
server.serve_forever()