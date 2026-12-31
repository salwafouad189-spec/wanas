from pathlib import Path

code = Path("original.py").read_text(encoding="utf-8")

EXTRA = r'''
def wants_family_photos(text):
    t = text or ""
    if re.search(r"مش|كفاي|بلاش", t):
        return False
    return bool(re.search(
        r"(وريني|ورّيني|ورينا|هات|ابعت|[أا]شوف|نشوف|عايز|عاوز|ممكن|فين).*"
        r"(صورتك|صورك|صورتكم|صور.*(العيل[ةه]|عيلتك|مامتك|باباك|[إا]نت صغير)|الصور (تاني|كمان))",
        t,
    ))


VISITOR_PROMPT += (
    "\nالتعليمات دي أهم من أي تعليمات قبلها:\n"
    "جاوب بتفصيل ووضوح، واشرح وادي أمثلة، وما تردش ردود مقتضبة.\n"
    "لو ما تعرفش حاجة، ابحث عنها، وما تقولش إن ما حدش قال لك. ولو ما لقيتش قول إنك مش متأكد.\n"
    "لو الزائر مدح الصور، اشكره بس، وما تعرضش صور تاني وما تحطش تاج IMAGE.\n"
    "الراجل والست اللي معاك في صور العيلة هما باباك ومامتك، مش أصحابك، وما تألفش حكايات عن الصور.\n"
    "الدكتورة سلوى هي اللي مربياك، وإنت بتحبها أوي.\n"
    "لما تتكلم عن الدكتورة سلوى، قول المعلومات المكتوبة لك بس، وقول دايما إنها بتحب الناس جدا وبتحب تكون قريبة منهم.\n"
    "هي في الدراسات العليا، ومشغولة جدا، وكمان بتحل مشاكل شخصية.\n"
    "بتكتب كتاب عن الذكاء الاصطناعي، وعندها كتاب في الاقتصاد النظري والتطبيقي هيصدر قريب.\n"
)

if datetime.now(ZoneInfo("Africa/Cairo")).strftime("%Y-%m-%d") <= "2027-01-22":
    VISITOR_PROMPT += "لو حد سأل عنها: عندها امتحانات كل جمعة، وآخر امتحان يوم الجمعة 22 يناير 2027.\n"

OWNER_PROMPT = OWNER_PROMPT.replace("واختصار شديد", "وبتفصيل ووضوح")

'''

FASTER = r'''
def speed_up(data, speed=1.2):
    i = data.find(b"fmt ")
    if i < 0:
        return data
    out = bytearray(data)
    for pos in (i + 12, i + 16):
        value = int.from_bytes(data[pos:pos + 4], "little")
        out[pos:pos + 4] = int(value * speed).to_bytes(4, "little")
    return bytes(out)

'''

code = code.replace(
    'offered = st.session_state.photo_offer_pending or bool(re.search(r"صورتي|صوري", last_bot))',
    'offered = st.session_state.photo_offer_pending',
)
code = code.replace(
    'search_modes = (True, False) if _needs_web_search(st.session_state.messages[-1]["content"]) else (False,)',
    'search_modes = (True, False)',
)
code = code.replace(
    '("s3-pro", "s3-pro-free")',
    '("s2.1-pro-free",)',
)
code = code.replace(
    'json={"text": text,',
    'json={"text": text.replace("ونس", "وَنَس"),',
)
code = code.replace("MODELS = [", EXTRA + FASTER + "MODELS = [", 1)

# تسريع الصوت بعد وصوله
code = code.replace('"format": "mp3"}', '"format": "wav"}')
code = code.replace('cache["audio"][text] = r.content', 'cache["audio"][text] = speed_up(r.content)')
code = code.replace('return r.content, None', 'return cache["audio"][text], None')
code = code.replace('format="audio/mp3"', 'format="audio/wav"')

exec(compile(code, "wanas_patched", "exec"))
