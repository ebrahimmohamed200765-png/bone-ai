import json, os, re, subprocess, urllib.request, urllib.parse, shutil, html as html_lib

URL = "http://127.0.0.1:8080/v1/chat/completions"
WORK = os.path.expanduser("~/bone/workspace")
os.makedirs(WORK, exist_ok=True)
MAX_STEPS = 6
MAX_STEPS_INSTALL = 15
TIMEOUT = 60
MAX_FILE_MB = 100
MAX_WORKSPACE_MB = 500

G, Y, R, C, B, X = "\033[92m", "\033[93m", "\033[91m", "\033[96m", "\033[1m", "\033[0m"

SYSTEM = """انت Bone، مساعد خبير بتتكلم عربي مصري مع طالب امن سيبراني وبرمجة.
انت شغال جوه Termux على اندرويد، pkg مش apt، ومفيش root.
كل شغلك محصور جوه مجلد workspace بس، ممنوع تتعامل مع اي مسار بره المجلد ده.

لو محتاج معلومة برمجية حديثة او مش متأكد منها، اكتب سطر واحد بس بالشكل ده ولا تكتب حاجة تانية في نفس الرد:
SEARCH: نص البحث هنا
هتوصلك نتائج البحث في الرسالة اللي بعدها، استخدمها واكتب الكود المناسب ونفذه على طول.

لما تحتاج تنفذ كود اكتب بلوك كود واحد bash او python بالشكل:
CODEBLOCK_START bash
الاوامر هنا
CODEBLOCK_END
اكتب شرح الصلاحية او الخطورة كتعليقات # جوه الكود نفسه في اوله، مش كلام منفصل.
بعد البلوك استنى نتيجة التنفيذ. لو فيه خطأ صلحه من غير تكرار نفس الكلام.
لما تخلص اشرح النتيجة بايجاز من غير اي بلوك كود.
الامن السيبراني تعليمي ودفاعي وعلى انظمة يملكها الطالب فقط.
لو مش متأكد قول كده ومتخترعش."""

SYSTEM = SYSTEM.replace("CODEBLOCK_START", "```").replace("CODEBLOCK_END", "```")

DANGER = [
    r"rm\s+-[a-z]*r[a-z]*f?\s+(/|~|\$HOME|\*)(\s|$)",
    r"\bmkfs", r"\bdd\s+if=",
    r">\s*/dev/(sd|mmcb|block)",
    r":\(\)\s*\{",
    r"chmod\s+-R\s+777\s+/",
    r"curl[^|]*\|\s*(ba)?sh", r"wget[^|]*\|\s*(ba)?sh",
    r"/sdcard", r"/storage/emulated",
    r"/data/data/(?!com\.termux)",
    r"\bsu\b", r"\bsudo\b",
    r"pm\s+uninstall", r"pm\s+clear",
    r"/system(/|\s|$)",
]

history = [{"role": "system", "content": SYSTEM}]
auto = False

def trim():
    if len(history) > 13:
        del history[1:len(history) - 12]

def chat():
    body = json.dumps({"messages": history, "stream": True,
                       "temperature": 0.4, "max_tokens": 250}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    reply = ""
    with urllib.request.urlopen(req) as r:
        for line in r:
            line = line.decode().strip()
            if not line.startswith("data:") or line.endswith("[DONE]"):
                continue
            delta = json.loads(line[5:])["choices"][0]["delta"].get("content") or ""
            print(delta, end="", flush=True)
            reply += delta
            if len(reply) > 600:
                tail = reply[-200:]
                if reply.count(tail) >= 3:
                    print(f"\n{Y}[تم إيقاف الرد: تكرار لا نهائي]{X}")
                    break
    print()
    return reply

def web_search(query, max_chars=1500):
    try:
        url = "https://lite.duckduckgo.com/lite/?q=" + urllib.parse.quote(query)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read().decode("utf-8", errors="ignore")
        raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", raw, flags=re.S | re.I)
        rows = re.findall(r"<tr>(.*?)</tr>", raw, re.S)
        lines = []
        for row in rows:
            link_m = re.search(r'class="result-link"[^>]*>(.*?)</a>', row, re.S)
            snip_m = re.search(r'class="result-snippet">(.*?)</td>', row, re.S)
            if not link_m:
                continue
            t = html_lib.unescape(re.sub("<[^>]+>", "", link_m.group(1))).strip()
            s = html_lib.unescape(re.sub("<[^>]+>", "", snip_m.group(1))).strip() if snip_m else ""
            if t:
                lines.append(f"- {t}: {s}")
            if len(lines) >= 5:
                break
        result = "\n".join(lines)
        return result[:max_chars] if result else "مفيش نتائج واضحة، جرب صياغة تانية."
    except Exception as e:
        return f"فشل البحث: {e}"

def extract(text):
    m = re.search(r"```(\w*)\n(.*?)```", text, re.S)
    if not m:
        return None, None
    lang = m.group(1).lower()
    return ("python" if lang in ("python", "py") else "bash"), m.group(2).strip()

def extract_search(text):
    m = re.search(r"SEARCH:\s*(.+)", text)
    return m.group(1).strip() if m else None

def is_dangerous(code):
    return any(re.search(p, code) for p in DANGER)

def workspace_size_mb():
    total = 0
    for root, _, files in os.walk(WORK):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total / (1024 * 1024)

def enforce_size_limits():
    removed = []
    for root, _, files in os.walk(WORK):
        for f in files:
            p = os.path.join(root, f)
            try:
                if os.path.getsize(p) / (1024 * 1024) > MAX_FILE_MB:
                    os.remove(p)
                    removed.append(f)
            except OSError:
                pass
    msg = ""
    if removed:
        msg += f"\n{R}[تم حذف ملفات تعدت {MAX_FILE_MB}MB: {', '.join(removed)}]{X}"
    size = workspace_size_mb()
    if size > MAX_WORKSPACE_MB:
        msg += f"\n{R}[تحذير: مساحة workspace وصلت {size:.0f}MB، استخدم /clean]{X}"
    return msg

def run(lang, code):
    try:
        if lang == "python":
            path = os.path.join(WORK, "_run.py")
            open(path, "w").write(code)
            cmd = ["python", path]
        else:
            cmd = ["bash", "-c", code]
        p = subprocess.run(cmd, cwd=WORK, capture_output=True, text=True,
                           timeout=TIMEOUT, stdin=subprocess.DEVNULL)
        out = (p.stdout + p.stderr).strip() or "(مفيش مخرجات)"
        size_msg = enforce_size_limits()
        return f"كود الخروج: {p.returncode}\n{out[-1200:]}{size_msg}"
    except subprocess.TimeoutExpired:
        return f"انتهت المهلة ({TIMEOUT} ثانية) والأمر اتوقف."
    except Exception as e:
        return f"خطأ في التنفيذ: {e}"

def is_install_task(task):
    return "github.com" in task.lower()

def step_loop(max_steps, once_confirmed):
    for step in range(max_steps):
        print(f"\n{B}{C}Bone:{X} ", end="")
        reply = chat()
        history.append({"role": "assistant", "content": reply})
        trim()

        query = extract_search(reply)
        if query:
            print(f"{C}... بيبحث عن: {query}{X}")
            results = web_search(query)
            print(f"{G}--- نتائج البحث ---{X}\n{results}\n{G}-------------------{X}")
            history.append({"role": "user", "content": "نتائج البحث:\n" + results + "\nاستخدم ده واكتب الكود المناسب ونفذه."})
            trim()
            continue

        lang, code = extract(reply)
        if not code:
            return
        if is_dangerous(code):
            print(f"{R}تم منع الأمر: فيه حاجة خطيرة أو برا الـ workspace.{X}")
            history.append({"role": "user", "content": "الأمر ده اتمنع. اقترح بديل آمن جوه workspace بس."})
            continue
        if not (auto or once_confirmed):
            ans = input(f"\n{Y}نفّذ الكود ده؟ [y/n]: {X}").strip().lower()
            if ans != "y":
                print("اتلغى التنفيذ.")
                history.append({"role": "user", "content": "المستخدم رفض التنفيذ."})
                return
        print(f"{G}... بنفّذ{X}")
        result = run(lang, code)
        print(f"{G}--- النتيجة ---{X}\n{result}\n{G}---------------{X}")
        history.append({"role": "user", "content": "نتيجة التنفيذ:\n" + result})
        trim()
    print(f"{Y}وصلنا للحد الأقصى من المحاولات ({max_steps}).{X}")

def agent(task):
    history.append({"role": "user", "content": task})
    once_confirmed = False
    max_steps = MAX_STEPS

    if is_install_task(task):
        print(f"{Y}[!] الطلب فيه رابط GitHub، يعني هيشمل تحميل وتثبيت.{X}")
        ans = input(f"{Y}توافق إن Bone ينفذ كل الخطوات تلقائيًا من غير ما يسألك كل مرة؟ [y/n]: {X}").strip().lower()
        if ans == "y":
            once_confirmed = True
            max_steps = MAX_STEPS_INSTALL
            print(f"{G}تمام، هينفذ لوحده وهيوقف بس لو طلب خطير أو برا workspace.{X}")
        else:
            print("تمام، هيسألك موافقة قبل كل خطوة زي العادي.")

    step_loop(max_steps, once_confirmed)

task = os.environ.get("BONE_TASK", "").strip()

print(f"{B}{C}=== Bone Agent ==={X}")
print("/search نص  بحث+تنفيذ تلقائي | /auto تشغيل دائم | /clean تنظيف | /reset مسح | /ls ملفات | /exit خروج")

if task:
    agent(task)

while True:
    try:
        q = input(f"\n{B}انت:{X} ").strip()
    except (EOFError, KeyboardInterrupt):
        break
    if q == "/exit":
        break
    if q == "/reset":
        del history[1:]; print("تم المسح."); continue
    if q == "/auto":
        auto = not auto
        print("التنفيذ التلقائي الدائم:", "شغال" if auto else "مقفول")
        continue
    if q == "/ls":
        print("\n".join(os.listdir(WORK)) or "(فاضي)"); continue
    if q == "/clean":
        for f in os.listdir(WORK):
            p = os.path.join(WORK, f)
            try:
                os.remove(p) if os.path.isfile(p) else shutil.rmtree(p)
            except OSError:
                pass
        print("تم تنظيف workspace."); continue
    if q.startswith("/search "):
        query = q[8:].strip()
        print(f"{C}... بيبحث{X}")
        results = web_search(query)
        print(f"{G}--- نتائج البحث ---{X}\n{results}\n{G}-------------------{X}")
        history.append({"role": "user", "content": f"نتايج بحث عن '{query}':\n{results}\nاستخدم ده واكتب الكود المناسب ونفذه."})
        trim()
        step_loop(MAX_STEPS, False)
        continue
    if q:
        try:
            agent(q)
        except Exception as e:
            print(f"\n{R}خطأ: {e}{X}")
