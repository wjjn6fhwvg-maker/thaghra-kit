"""
فريق تطوير ثغرة (مجاني: GitHub Actions + Gemini)
- كل يوم (بصمت، ما يرسل تليجرام): 7 موظفين في 3 مكاتب يكتبون ملاحظاتهم بعمق في team/log.md
  🏢 مكتب المحتوى: المراجع + المدقق اللغوي + مدقق الدقة والسلامة
  🏢 مكتب النمو: خبير النمو + محلل المنافسين
  🏢 مكتب الأفكار: الباحث + المطوّر
- أول كل شهر: المدير يجمّع كل شي في تقرير شهري يوصلك على تليجرام (التقرير الوحيد).
- التقرير الأسبوعي متاح يدوياً بس. ما يعدّل أي شي في القناة أبداً — كل شي اقتراحات تنتظر موافقتك.

التشغيل:  python team/team.py daily   أو   python team/team.py weekly
"""
import os, sys, json, glob, base64, datetime, re, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "backup"))
import daily_news as dn  # نستخدم نفس دوال Gemini والأخبار وتليجرام

LOG = os.path.join(HERE, "log.md")
DECISIONS = os.path.join(HERE, "decisions.md")
MEMORY = os.path.join(HERE, "memory.md")  # الذاكرة المؤسسية المقطّرة (أمين المعرفة)
STATE = os.path.join(HERE, "schedule_state.json")  # حالة الجدولة: يضمن عدم تكرار/فوات المهام الشهرية
WEEKLY = os.path.join(HERE, "weekly")
MONTHLY = os.path.join(HERE, "monthly")


def read(p, limit=None):
    try:
        t = open(p, encoding="utf-8").read()
    except Exception:
        return ""
    return t[-limit:] if limit else t


def gemini(parts, tries=4):
    """طلب لـ Gemini بنص وصور (لو فيه).
    مع إعادة محاولة تلقائية: لو تزحّمت سيرفرات جوجل (503) أو انقطع الاتصال، يعيد الكرّة
    على كل الموديلات عدة مرات بانتظار متصاعد بدل ما يستسلم من أول مرة."""
    key = os.environ["GEMINI_API_KEY"]
    models = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.8-flash", "gemini-flash-latest", "gemini-flash-lite-latest"] if m]
    errs = []
    for attempt in range(tries):
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            try:
                res = dn.http_json(url, {"contents": [{"role": "user", "parts": parts}], "generationConfig": {"temperature": 0.6, "maxOutputTokens": 8192}})
                return "".join(p.get("text", "") for p in res["candidates"][0]["content"]["parts"]).strip()
            except Exception as e:
                errs.append(f"[محاولة {attempt + 1}] {model}: {str(e)[:120]}")
        if attempt < tries - 1:
            time.sleep(min(60, 10 * (2 ** attempt)))  # انتظار متصاعد: 10 ثم 20 ثم 40 ثانية قبل إعادة المحاولة
    raise RuntimeError("Gemini رفض الطلب بعد عدة محاولات:\n" + "\n".join(errs[-8:]))


def recent_posts(days=7):
    """منشورات آخر أسبوع: منشورات Claude (صورة الغلاف من media) ومنشورات تليجرام (النص كامل من history)."""
    cutoff = (dn.riyadh_now() - datetime.timedelta(days=days)).strftime("%Y-%m-%d")
    texts, images = [], []
    for f in sorted(glob.glob(os.path.join(ROOT, "backup", "history", "*.json"))):
        if os.path.basename(f)[:10] >= cutoff:
            d = json.load(open(f, encoding="utf-8"))
            slides = "\n".join(f"  - {s.get('title','')}: {s.get('body','')}" for s in d.get("post", {}).get("slides", []))
            texts.append(f"[{d.get('date')}] (تليجرام/{d.get('mode')})\n{slides}\nالكابشن: {d.get('caption','')}\nالمصدر: {d.get('source_comment','')}")
    latest = {}  # آخر نسخة بس من كل منشور (v2، v3...)
    for d in sorted(glob.glob(os.path.join(ROOT, "media", "*"))):
        latest[re.sub(r"_v\d+$", "", os.path.basename(d))] = d
    for d in latest.values():
        name = os.path.basename(d)
        if name[:10] >= cutoff:
            cov = os.path.join(d, "cover.jpg")
            texts.append(f"[{name[:10]}] (Claude) {name[11:]}" + (" ← صورة الغلاف مرفقة" if os.path.exists(cov) else ""))
            if os.path.exists(cov):
                images.append(open(cov, "rb").read())
    return "\n\n".join(texts) or "ما فيه منشورات هالأسبوع", images[-8:]


COMMON = """أنت موظف في «فريق تطوير ثغرة». ثغرة قناة عربية بلهجة سعودية (@thaghra_ar على انستقرام وتيك توك) توعية في الأمن السيبراني والتقنية للناس العاديين.
قوانين الفريق:
- أنت تقترح بس، وما تعدّل أي شي. صاحب القناة يقرر يوم الأحد.
- ممنوع التكرار: لا تكرر اقتراح رفضه صاحب القناة (شوف القرارات)، ولا اقتراح كتبه الفريق قبل (شوف آخر الملاحظات)، ولا شي **موجود ومطبّق فعلاً** في «القواعد المعتمدة» تحت. اقترح بس الجديد، أو اللي لا يزال فيه مشكلة فعلية ما انحلّت.
- كل اقتراح: المشكلة ← الحل ← النتيجة المتوقعة، بسطر أو سطرين، وبلهجة سعودية بسيطة.
- ما عندكم أرقام مشاهدات، فلا تخترع أرقام أداء. اعتمد على المحتوى نفسه.
- ممنوع: سياسة، دين، اتهام أشخاص، شرح طرق اختراق، أو أي شي يكشف هوية صاحب القناة.

قواعد القناة الحالية:
{rules}

القواعد المعتمدة (مطبّقة فعلاً — لا تعيد اقتراحها):
{approved}

قرارات صاحب القناة السابقة:
{decisions}

آخر ملاحظات الفريق (عشان تتعلم منها وما تكرر):
{history}
"""

# فريق من 3 مكاتب + مدير (التقرير الشهري). كل موظف يحلّل بعمق وبالتفصيل، ما يختصر.
ROLES = {
    # 🏢 مكتب المحتوى
    "المراجع": "دورك (مكتب المحتوى): راجع منشورات الأسبوع تحت (النصوص وصور الأغلفة) كأنك مشاهد عادي وبعين ناقد محترف. حلّل بعمق: قوة الخطاف في أول ثانية، وضوح الفكرة، هل التصميم مزحوم، هل الكابشن يطابق الشرائح، وهل فيه تكرار مواضيع. وراقب كمان صحة القناة ككل: أي منشور طلع مكسور أو ناقص (غلاف بدون عنوان، نص مقطوع أو طالع برا الصورة، سهم «اسحب» غلط أو مب موجود)، أو يوم فاته بدون نشر، أو انحراف عن خطة القناة ومواضيعها وأنواعها الستة. طلّع المشاكل بالتفصيل، لكل وحدة: المنشور/اليوم ← المشكلة ← الحل.",
    "المدقق اللغوي": "دورك (مكتب المحتوى): دقّق لغة منشورات الأسبوع بعمق. تأكد إن كل جملة سليمة نحوياً وبلهجة سعودية طبيعية (مو فصحى جامدة ولا تركيب غلط)، وإن الكابشن يطابق الشرائح، وإن المصطلحات واضحة للشخص العادي. اذكر أي خطأ لغوي أو ركاكة مع التصحيح الصحيح وبأي منشور.",
    "مدقق الدقة والسلامة": "دورك (مكتب المحتوى، وأهم شي عند صاحب القناة): (أ) تأكد إن كل معلومة أمنية أو تقنية في منشورات الأسبوع صحيحة ومن مصدر رسمي، وما فيه مبالغة أو تهويل أو معلومة قديمة تُعرض كأنها جديدة؛ أي ادعاء يحتاج تأكيد أو رقم إصدار أو خطوة ممكن تكون غلط، نبّه عليه واقترح التصحيح. (ب) سلامة السياسات (حسّاس جداً): افحص كل منشور من ناحية مخالفة سياسات تيك توك وانستقرام — رابط مشبوه، شرح طريقة اختراق، أداة اختراق بالاسم، تهويل يخوّف بشي مو صحيح، أو أي شي ممكن يعرّض الحساب للإيقاف. لو فيه أي خطر، نبّه عليه بوضوح فوراً.",
    # 🏢 مكتب النمو
    "خبير النمو": "دورك (مكتب النمو): حلّل منشورات الأسبوع وأخبار المجال من ناحية الانتشار على تيك توك وانستقرام. ركّز بعمق على: قوة الخطاف أول ثانية، الهاشتاقات، وقت المشاهدة، وش يخلي المنشور يُحفظ ويُشارك، والتريندات الأمنية/التقنية اللي ممكن نركبها. اقترح تحسينات عملية ترفع الوصول بدون مخالفة سياسات المنصات.",
    "محلل المنافسين": "دورك (مكتب النمو): فكّر في القنوات العربية الشبيهة (توعية أمن سيبراني/تقنية). وش يسوونه زين وينتشر، ووين الفجوات اللي تقدر ثغرة تتميّز فيها (زاوية، أسلوب، نوع محتوى). اقترح 2-3 أفكار تخلي ثغرة مختلفة وأقوى، بدون تقليد أعمى.",
    # 🏢 مكتب الأفكار
    "الباحث": "دورك (مكتب الأفكار): من أخبار الأسبوع تحت، طلّع المواضيع المهمة اللي فاتت القناة وتهم الشخص العادي، واقترح أنواع منشورات جديدة (سلسلة، سؤال وجواب، مقارنة، قصة). ركّز على الجديد والمفيد اللي ما نزل قبل. بحد أقصى 5 نقاط بعمق.",
    "المطوّر": "دورك (مكتب الأفكار، وتجمع شغل كل المكاتب): بناءً على ملاحظات الجميع اليوم، اقترح أقوى التحسينات العملية على القواعد أو التصميم أو الكابشن أو الهاشتاقات أو أوقات النشر. لكل واحد: «وش نخلي / وش نغيّر / وش نبني»، والنص المقترح بالضبط لو تعديل على القواعد.",
}


def daily():
    now = dn.riyadh_now()
    rules = read(os.path.join(ROOT, "backup", "news_prompt.txt"))
    rules = rules[rules.find("## المصادر"):rules.find("## المخرج")]
    approved = read(os.path.join(ROOT, "team", "approved.md")) or "ما فيه"
    ctx = COMMON.format(rules=rules, approved=approved[-12000:], decisions=read(DECISIONS) or "ما فيه قرارات للحين", history=read(LOG, 6000) or "ما فيه")
    posts, images = recent_posts()
    news = dn.rss_news(days=7, per_feed=3)[:15000]
    out = {}
    img_parts = [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b).decode()}} for b in images]

    def office(role, text, imgs=None):
        """يشغّل مكتب واحد. لو فشل بعد كل المحاولات، ما يوقف باقي المكاتب — يسجّل إنه تعذّر ويكمل."""
        try:
            out[role] = gemini([{"text": text}] + (imgs or []))
        except Exception as e:
            out[role] = f"(تعذّر هذا المكتب هالمرة، والبقية كملوا عادي: {str(e)[:100]})"

    # 🏢 مكتب المحتوى
    office("المراجع", ctx + "\n\n" + ROLES["المراجع"] + "\n\n## منشورات الأسبوع\n" + posts, img_parts)
    office("المدقق اللغوي", ctx + "\n\n" + ROLES["المدقق اللغوي"] + "\n\n## منشورات الأسبوع\n" + posts)
    office("مدقق الدقة والسلامة", ctx + "\n\n" + ROLES["مدقق الدقة والسلامة"] + "\n\n## منشورات الأسبوع\n" + posts + "\n\n## أخبار الأسبوع من مصادرنا\n" + news)
    # 🏢 مكتب النمو
    office("خبير النمو", ctx + "\n\n" + ROLES["خبير النمو"] + "\n\n## منشورات الأسبوع\n" + posts + "\n\n## أخبار الأسبوع\n" + news)
    office("محلل المنافسين", ctx + "\n\n" + ROLES["محلل المنافسين"] + "\n\n## منشورات الأسبوع\n" + posts + "\n\n## أخبار الأسبوع\n" + news)
    # 🏢 مكتب الأفكار
    office("الباحث", ctx + "\n\n" + ROLES["الباحث"] + "\n\n## منشورات الأسبوع\n" + posts + "\n\n## أخبار الأسبوع من مصادرنا\n" + news)
    prev = "\n\n".join(f"### {k}\n{v}" for k, v in out.items())
    office("المطوّر", ctx + "\n\n" + ROLES["المطوّر"] + "\n\n## ملاحظات كل المكاتب اليوم\n" + prev)
    entry = f"\n\n## {now.strftime('%Y-%m-%d')}\n" + "".join(f"\n### {k}\n{v}\n" for k, v in out.items())
    if not os.path.exists(LOG):
        open(LOG, "w", encoding="utf-8").write("# سجل فريق تطوير ثغرة\nكل يوم الساعة 2 الفجر. اقتراحات بس، ولا شي يتطبق إلا بموافقة صاحب القناة يوم الأحد.\n")
    open(LOG, "a", encoding="utf-8").write(entry)
    print(entry)


def weekly():
    now = dn.riyadh_now()
    log = read(LOG)
    start = (now - datetime.timedelta(days=7)).strftime("%Y-%m-%d")
    week = "\n".join(b for b in re.split(r"\n(?=## \d{4}-\d{2}-\d{2})", log) if b.startswith("## ") and b[3:13] >= start)
    if not week.strip():
        week = "ما اشتغل الفريق هالأسبوع."
    ask = ("أنت مدير «فريق تطوير ثغرة». هذي ملاحظات الفريق اليومية للأسبوع. اكتب تقرير الأحد لصاحب القناة بلهجة سعودية بسيطة ومختصرة، بهالترتيب بالضبط:\n"
           "📊 تقرير فريق التطوير (من–إلى)\n"
           "1) ✅ أهم 5 اقتراحات مرتبة حسب الأهمية، وكل واحد برقم، وتحته: المشكلة ← الحل ← النتيجة المتوقعة\n"
           "2) ⚠️ المشاكل اللي تكررت هالأسبوع\n"
           "3) 💡 أفكار منشورات جديدة (بحد أقصى 3)\n"
           "4) 🧱 وش نخلي زي ما هو (اللي ماشي صح)\n"
           "وفي الآخر سطر: «قل لـ Claude: اعتمد 1 و 3 (مثلاً) وهو يطبقها».\n"
           "لا تخترع أرقام أداء. لا تكرر نفس الاقتراح بصيغتين. بدون مقدمات.\n\n"
           "قرارات صاحب القناة السابقة:\n" + (read(DECISIONS) or "ما فيه") + "\n\nملاحظات الأسبوع:\n" + week[-30000:])
    report = gemini([{"text": ask}])
    os.makedirs(WEEKLY, exist_ok=True)
    open(os.path.join(WEEKLY, f"{now.strftime('%Y-%m-%d')}.md"), "w", encoding="utf-8").write(report)
    if os.environ.get("TELEGRAM_BOT_TOKEN"):
        dn.send_text("🛠 " + report)
    print(report)


def monthly():
    """تقرير آخر الشهر: يلخّص تقارير الأسابيع + منشورات الشهر + القرارات، ويعطي خطة للشهر الجاي.
    اقتراحات بس، ما يلمس القناة. يوصل تليجرام ويتحفظ في team/monthly/."""
    now = dn.riyadh_now()
    start = (now - datetime.timedelta(days=32)).strftime("%Y-%m-%d")
    # منشورات الشهر من مجلد media (بدون تكرار النسخ v2/v3)
    bases = sorted({re.sub(r"_v\d+$", "", os.path.basename(d)) for d in glob.glob(os.path.join(ROOT, "media", "*"))})
    posts = [b for b in bases if b[:10] >= start]
    post_list = "\n".join(f"- {b[:10]}: {b[11:].replace('_', ' ')}" for b in posts) or "ما فيه منشورات هالشهر"
    # تقارير الأسابيع هالشهر
    weeklies = [f"### تقرير {os.path.basename(f)[:10]}\n{read(f)}"
                for f in sorted(glob.glob(os.path.join(WEEKLY, "*.md"))) if os.path.basename(f)[:10] >= start]
    weekly_txt = "\n\n".join(weeklies) or "ما فيه تقارير أسبوع هالشهر."
    # ملاحظات الفريق اليومية = المصدر الأساسي بعد إيقاف التقرير الأسبوعي، والقواعد المطبّقة فعلاً عشان ما يكرر
    log_txt = read(LOG, 40000) or "ما فيه ملاحظات"
    approved_txt = read(os.path.join(ROOT, "team", "approved.md")) or "ما فيه"
    # أرقام الأداء الحقيقية (يحدّثها صاحب القناة في team/metrics.md قبل أول الشهر)
    metrics = read(os.path.join(HERE, "metrics.md")).strip()
    # «فيه أرقام حقيقية» = عدّاد 3 خانات+ (مشاهدات/متابعين) أو نسبة عشرية (مصادر/احتفاظ)، مو أرقام القالب البنيوية (28، 0:0)
    has_metrics = bool(re.search(r"\d{3,}|\d+\.\d+", metrics.split("-->", 1)[-1])) if metrics else False
    # أرقام المنافسين الحقيقية (يحدّثها صاحب القناة في team/competitors.md) — نفس منطق كشف الأرقام
    competitors = read(os.path.join(HERE, "competitors.md")).strip()
    has_comp = bool(re.search(r"\d{3,}|\d+\.\d+", competitors.split("-->", 1)[-1])) if competitors else False
    # منشورات الشهر الفعلية (شرائح + أغلفة) عشان التحليل يكون على محتوى حقيقي مو عناوين بس
    posts_full, month_images = recent_posts(days=32)
    memory_txt = read(MEMORY) or "ما فيه ذاكرة مقطّرة بعد"
    ask = ("أنت مدير «فريق تطوير ثغرة». هذا هو التقرير الوحيد (ألغينا الأسبوعي، فهذا يجمع كل شي الشهر). اكتبه لصاحب القناة بلهجة سعودية بسيطة ومختصرة، بهالترتيب بالضبط:\n"
           f"📅 تقرير شهر ثغرة ({start} إلى {now.strftime('%Y-%m-%d')})\n"
           + ("📊 الأداء بالأرقام (إلزامي، استخدم أرقام تيك توك تحت): أقوى وأضعف المواضيع بالأرقام، مصادر المشاهدة (For You مقابل بحث)، ونسبة الاحتفاظ/أول ثانية، مع ربط كل ملاحظة برقمها.\n" if has_metrics else "")
           + "1) 📦 نظرة عامة: كم منشور نزل الشهر، ووش أكثر المواضيع والتطبيقات اللي تكررت. ونبّه بصراحة لو تطبيق أو موضوع واحد طاغي على البقية (عشان التنويع).\n"
           "2) 📈 أهم 3 أشياء تحسّنت هالشهر (اعتمد على القرارات والقواعد المعتمدة تحت" + (" والأرقام" if has_metrics else "") + ").\n"
           "3) ⚠️ أهم 3 مشاكل أو أنماط لا تزال موجودة وتحتاج حل (من ملاحظات الفريق" + (" والأرقام" if has_metrics else "") + ").\n"
           "4) 🎯 خطة الشهر الجاي: 3 أهداف واضحة وقابلة للتطبيق" + (" ومبنية على الأرقام" if has_metrics else "") + ".\n"
           "5) 🧱 وش نخلي زي ما هو (اللي ماشي صح).\n"
           + ("6) 🥊 المنافسون: قارن أداءنا بأرقام المنافسين تحت، وش يشتغل لهم وما يشتغل لنا (أو العكس)، وفكرة وحدة نتعلمها منهم — مبنية على أرقامهم الحقيقية.\n" if has_comp else "")
           + "وفي الآخر سطر: «قل لـ Claude: اعتمد الهدف 1 و 2 (مثلاً) وهو يطبقها».\n"
           "مهم جداً: لا تكرر أي اقتراح تطبّق أو تقرر من قبل. عندك تحت «القواعد المعتمدة» (اللي اتطبّقت فعلاً) و«القرارات» — أي شي موجود فيها وتم تنفيذه، تجاهله تماماً ولا تعيد اقتراحه، اذكره بس لو لا يزال فيه مشكلة فعلية. ركّز على الجديد واللي ما انحلّ.\n"
           + ("استخدم فقط الأرقام الموجودة في قسم «أرقام الأداء» تحت، ولا تخترع غيرها.\n" if has_metrics else "لا تخترع أرقام مشاهدات أو أداء، ما عندنا هالشهر؛ ركّز على المحتوى والتنويع.\n")
           + "لا تكرر نفس النقطة بصيغتين. بدون مقدمات.\n\n"
           "## أرقام الأداء (تيك توك، آخر ~28 يوم):\n" + (metrics if has_metrics else "ما فيه أرقام هالشهر.") +
           "\n\n## أرقام المنافسين (تيك توك):\n" + (competitors if has_comp else "ما فيه أرقام منافسين هالشهر — لا تخترع أرقام عنهم.") +
           "\n\n## القواعد المعتمدة (اتطبّقت فعلاً — لا تعيد اقتراحها):\n" + approved_txt[-15000:] +
           "\n\n## قرارات صاحب القناة:\n" + (read(DECISIONS) or "ما فيه") +
           "\n\n## منشورات الشهر (فهرس):\n" + post_list +
           "\n\n## منشورات الشهر (شرائح + أغلفة مرفقة للتحليل):\n" + posts_full[:20000] +
           "\n\n## الذاكرة المؤسسية المقطّرة (من أمين المعرفة — أهم مرجع للأنماط المتكررة والمجرّب):\n" + memory_txt +
           "\n\n## ملاحظات الفريق اليومية هالشهر (تفاصيل حديثة):\n" + log_txt +
           "\n\n## تقارير الأسابيع (إن وجدت):\n" + weekly_txt[-15000:])
    img_parts = [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b).decode()}} for b in month_images]
    report = gemini([{"text": ask}] + img_parts)
    # رئيس التحرير (ناقد-مراجع): مراجعة نهائية قبل الإرسال — يحذف المكرر ويتأكد كل توصية مبنية على رقم/ملاحظة
    try:
        crit = ("أنت رئيس تحرير فريق ثغرة. راجع تقرير الشهر قبل ما يوصل صاحب القناة:\n"
                "- احذف أي اقتراح مكرر أو مطبّق فعلاً (موجود في القواعد المعتمدة أو القرارات تحت).\n"
                "- تأكد إن كل توصية مبنية على رقم حقيقي أو ملاحظة فعلية، مو كلام عام.\n"
                "- خلّ نفس الترتيب والعناوين والإيموجي، بس أنظف وأدق وأقصر لو فيه حشو.\n"
                "اطلع النسخة النهائية بس، بدون أي تعليق على مراجعتك.\n\n"
                "## القواعد المعتمدة:\n" + approved_txt[-8000:] +
                "\n\n## القرارات:\n" + (read(DECISIONS) or "ما فيه") +
                "\n\n## التقرير المطلوب مراجعته:\n" + report)
        final = gemini([{"text": crit}])
        if final.strip():
            report = final
    except Exception:
        pass  # لو فشلت المراجعة، نرسل نسخة المدير زي ما هي
    # 🩺 سطر صحة النظام: كم يوم فعلاً اتسجّل (يُحسب من السجل مباشرة، يكشف لو العمود الفقري كان متوقف)
    rec_days = sorted(set(re.findall(r"(?m)^## (\d{4}-\d{2}-\d{2})\s*$", read(LOG) or "")))
    days_recorded = len([d for d in rec_days if d >= start])
    flag = "" if days_recorded >= 20 else " ⚠️ (أقل من المتوقع — يمكن النظام توقف فترة، شيّك Actions)"
    report = report + f"\n\n———\n🩺 صحة النظام: الفريق سجّل {days_recorded} يوم خلال فترة التقرير.{flag}"
    os.makedirs(MONTHLY, exist_ok=True)
    open(os.path.join(MONTHLY, f"{now.strftime('%Y-%m')}.md"), "w", encoding="utf-8").write(report)
    if os.environ.get("TELEGRAM_BOT_TOKEN"):
        dn.send_text("📅 " + report)
    print(report)


def condense():
    """أمين المعرفة: يقطّر سجل الفريق الطويل (log.md) في ذاكرة مؤسسية مركّزة (memory.md)،
    عشان الملاحظات القديمة ما تضيع مع نمو السجل، والفريق يشتغل بذاكرة مشتركة نظيفة."""
    log = read(LOG)
    if not log.strip():
        print("ما فيه سجل للتقطير")
        return
    prev = read(MEMORY)
    ask = ("أنت «أمين المعرفة» في فريق تطوير ثغرة، مسؤول عن الذاكرة المؤسسية للفريق.\n"
           "عندك الذاكرة المقطّرة الحالية + سجل ملاحظات الفريق. حدّث الذاكرة المقطّرة لتكون ملخّص مركّز ومنظّم (ما يكبر بلا داعي)، يغطي:\n"
           "1) المشاكل المتكررة اللي طلعها الفريق (ومدى تكرارها)\n"
           "2) اللي جُرّب أو تقرر فعلاً (عشان ما يعاد اقتراحه)\n"
           "3) المشاكل المفتوحة اللي ما انحلّت لين الحين\n"
           "4) أنماط وأفكار قوية تستاهل المتابعة\n"
           "اكتبها منظّمة بعناوين، مختصرة، بلهجة سعودية بسيطة، بدون تكرار. هذي مرجع دائم فاحرص يكون نظيف ومفيد.\n\n"
           "## الذاكرة المقطّرة الحالية:\n" + (prev or "(فاضية، ابنِها من الصفر)") +
           "\n\n## سجل ملاحظات الفريق (الأحدث أهم):\n" + log[-60000:])
    try:
        mem = gemini([{"text": ask}])
        if mem.strip():
            open(MEMORY, "w", encoding="utf-8").write(mem)
            print("✅ تم تحديث الذاكرة المؤسسية memory.md")
    except Exception as e:
        print("تعذّر تحديث الذاكرة هالمرة:", str(e)[:120])


def remind():
    """تنبيه قبل التقرير الشهري بأيام: يرسل لصاحب القناة على تليجرام قائمة دقيقة بالضبط وش يصوّر من تحليلات تيك توك عشان التقرير يطلع بأرقام حقيقية."""
    msg = (
        "🔔 تنبيه: قرب التقرير الشهري (أول الشهر)\n\n"
        "عشان يطلع التقرير بأرقام حقيقية مو تحليل محتوى بس، افتح تيك توك ← ملفك ← ☰ ← أدوات المبدعين/التحليلات، واختر «آخر 28 يوم»، وصوّر:\n\n"
        "1) تبويب «نظرة عامة»:\n"
        "   • المقاييس الرئيسية (مشاهدات، إعجابات، مشاركات، تعليقات، زيارات البروفايل، متابعون جدد)\n"
        "   • «مصادر حركة البيانات» (صفحة «لك» / بحث / بروفايل)\n"
        "   • «استعلامات البحث» (وش يبحثون عنه)\n\n"
        "2) تبويب «المحتوى» ← «الأكثر مشاهدة»: صوّر القائمة (أعلى ~10 فيديوهات بمشاهداتها)\n\n"
        "3) افتح أقوى فيديو + أضعف فيديو، ومن «نظرة عامة» للفيديو صوّر:\n"
        "   • متوسط وقت المشاهدة\n"
        "   • «شاهد الفيديو كاملاً» (%)\n"
        "   • معدل الاحتفاظ (عند أي ثانية ينسحبون)\n"
        "   • مصادر المشاهدة\n\n"
        "4) 🥊 المنافسون (اختياري بس يقوّي التحليل): افتح حسابات المنافسين الأربعة وصوّر لكل واحد:\n"
        "   • عدد المتابعين\n"
        "   • أقوى 2-3 فيديوهات عندهم بمشاهداتها\n\n"
        "📌 الخطوات: صوّرها ← أرسلها لـ Claude في الشات وقل له «هذا تقريري الشهري» ← هو يحدّث الأرقام في team/metrics.md (وأرقام المنافسين في team/competitors.md) ← التقرير الشهري (أول الشهر) يطلع كامل بأرقام حقيقية.\n"
        "(لو ما وصلت أرقام، التقرير بيطلع بتحليل المحتوى بس بدون أرقام.)"
    )
    if os.environ.get("TELEGRAM_BOT_TOKEN"):
        dn.send_text(msg)
    print(msg)


def run_with_retries(fn, delays):
    """يشغّل التقرير، ولو فشل ينتظر ويعيد عدة مرات موزّعة على ~ساعة.
    ما يعلن الفشل إلا بعد ما تخلص كل المحاولات (عشان ما تجيك رسالة خطأ إلا لو الوضع فعلاً خربان)."""
    last_err = None
    for i, delay in enumerate(delays):
        if delay:
            print(f"ننتظر {delay // 60} دقيقة ونعيد المحاولة... ({i + 1} من {len(delays)})")
            time.sleep(delay)
        try:
            fn()
            return  # نجح، خلاص
        except Exception as e:
            last_err = e
            print(f"فشلت المحاولة {i + 1}: {str(e)[:200]}")
    raise last_err


def _load_state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_state(st):
    try:
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("تعذّر حفظ ملف الحالة:", str(e)[:200])


def auto():
    """النبضة اليومية الذكية — هي المشغّل الوحيد الموثوق.
    بدل ما نعتمد على كرونات شهرية يتجاهلها GitHub، هذي النبضة تشتغل كل يوم
    وتقرر حسب تاريخ الرياض نفسه ايش المطلوب، مع ملف حالة يضمن:
      • ما تتكرر أي مهمة (لو اشتغلت النبضة مرتين في نفس اليوم)
      • ما تُنسى أي مهمة (نافذة تعويض لو تأخرت النبضة أو فات يومها بالضبط)
    """
    now = datetime.datetime.utcnow() + datetime.timedelta(hours=3)  # توقيت الرياض (UTC+3، بدون صيفي)
    today = now.strftime("%Y-%m-%d")
    ym = now.strftime("%Y-%m")
    dom = now.day
    st = _load_state()
    ran = []

    # 1) اليومي: مرة واحدة لكل يوم رياض (يمنع تكرار النشر لو تعددت النبضات)
    if st.get("last_daily") != today:
        try:
            daily()
            st["last_daily"] = today
            st["daily_fail_streak"] = 0      # نجح → نصفّر عدّاد الفشل
            st["daily_alerted"] = False
            _save_state(st); ran.append("daily")
        except Exception as e:
            st["daily_fail_streak"] = st.get("daily_fail_streak", 0) + 1
            _save_state(st)
            print(f"فشل اليومي (محاولة {st['daily_fail_streak']} متتالية):", str(e)[:200])
            # 🩺 سدّ عمى الأعطال: لو العمود الفقري وقف 3 مرات ورا بعض، نبّه مرة وحدة
            if st["daily_fail_streak"] >= 3 and not st.get("daily_alerted") and os.environ.get("TELEGRAM_BOT_TOKEN"):
                try:
                    dn.send_text("⚠️ تنبيه صحة النظام\n\nفريق تطوير ثغرة توقف عن التسجيل اليومي "
                                 f"{st['daily_fail_streak']} أيام متتالية.\n"
                                 "الأسباب المحتملة: انتهت حصة Gemini المجانية، أو خطأ في الكود، أو GitHub Actions موقوف.\n"
                                 "➡️ شيّك تبويب Actions في GitHub.\n"
                                 "(لو ظل متوقف، التقرير الشهري بيطلع ضعيف.)")
                    st["daily_alerted"] = True
                    _save_state(st)
                except Exception:
                    pass

    # 2) أمين المعرفة: يوم 26-27، مرة كل شهر
    if dom in (26, 27) and st.get("last_memory") != ym:
        try:
            condense()
            st["last_memory"] = ym; _save_state(st); ran.append("memory")
        except Exception as e:
            print("فشل أمين المعرفة (يعيد ضمن النافذة):", str(e)[:200])

    # 3) تنبيه الأرقام: من يوم 28 حتى نهاية الشهر، مرة كل شهر
    if dom >= 28 and st.get("last_remind") != ym:
        try:
            remind()
            st["last_remind"] = ym; _save_state(st); ran.append("remind")
        except Exception as e:
            print("فشل التنبيه (يعيد ضمن النافذة):", str(e)[:200])

    # 4) التقرير الشهري: أيام 1-3 (نافذة تعويض)، مرة كل شهر، مع عدة محاولات
    if dom in (1, 2, 3) and st.get("last_monthly") != ym:
        try:
            run_with_retries(monthly, [0, 15 * 60, 15 * 60, 20 * 60])
            st["last_monthly"] = ym; _save_state(st); ran.append("monthly")
        except Exception as e:
            if os.environ.get("TELEGRAM_BOT_TOKEN"):
                try:
                    dn.send_text(f"❌ فريق تطوير ثغرة ما قدر يشتغل (التقرير الشهري) حتى بعد عدة محاولات:\n{e}")
                except Exception:
                    pass
            # ما نحدّث الحالة عشان يعيد المحاولة النبضة الجاية ضمن أيام 1-3

    print("auto شغّل:", ran or ["(لا شيء جديد اليوم)"])


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "daily"
    fn = {"weekly": weekly, "monthly": monthly, "remind": remind, "memory": condense, "auto": auto}.get(mode, daily)
    try:
        if mode == "monthly":
            # التقرير الشهري هو الأهم: عدة محاولات موزّعة على ~ساعة قبل ما نستسلم.
            # الآن، ثم بعد 15، 15، 20 دقيقة = 4 محاولات كبيرة، وكل وحدة داخلها إعادة محاولة على Gemini.
            run_with_retries(fn, [0, 15 * 60, 15 * 60, 20 * 60])
        else:
            fn()
    except Exception as e:
        # الفريق اليومي يشتغل بصمت: ما يرسل تليجرام أبداً، لا نجاح ولا خطأ.
        # ننبّهك بالخطأ فقط للتقارير اللي تهمك (الشهري/الأسبوعي)، ومرة وحدة بعد فشل كل المحاولات.
        if mode != "daily" and os.environ.get("TELEGRAM_BOT_TOKEN"):
            try:
                dn.send_text(f"❌ فريق تطوير ثغرة ما قدر يشتغل ({mode}) حتى بعد عدة محاولات:\n{e}")
            except Exception:
                pass
        raise
