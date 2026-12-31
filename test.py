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
    '("s3-pro", "s2.1-pro-free")',
)
speed = '"prosody": {"speed": 1.2}'
code = code.replace(
    '"mp3"}',
    '"mp3", ' + speed + '}',
)
code = code.replace(
    'json={"text": text,',
    'json={"text": text.replace("ونس", "وَنَس"),',
)
code = code.replace("MODELS = [", EXTRA + "MODELS = [", 1)

exec(compile(code, "wanas_patched", "exec"))
