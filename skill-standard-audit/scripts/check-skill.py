#!/usr/bin/env python3
"""
check-skill.py — проверка скилла на соответствие стандарту.

Проверяет только то, что проверяется механически: формат frontmatter,
бюджеты контекста, связность ссылок, гигиену пакета, секреты известных
форматов. Содержательные
требования стандарта (качество description, степени свободы, наличие
"почему") проверяются человеком по чек-листу.

Использование:
    python3 check-skill.py <путь-к-скиллу> [<ещё-скилл> ...]
    python3 check-skill.py --inbound <старое-имя> [<старое-имя> ...] -- <корень> [<корень> ...]

Несколько путей включают сравнение скиллов между собой: конкуренция описаний, разошедшиеся
копии, обращения скиллов друг к другу, пометки о выводе из обращения.

Режим --inbound ищет входящие ссылки на имена скиллов, которые переименованы, слиты или
удалены: какие файлы под корнем их ещё упоминают.

Код возврата: 0 — ошибок нет (в режиме --inbound — ссылок нет), 1 — есть, 2 — неверный вызов.
"""

import json
import re
import sys
import pathlib
import difflib

SPEC_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
SERVICE_FILES = {"README.md", "CHANGELOG.md", "LICENSE", "LICENSE.md", ".gitignore"}
JUNK = {"__pycache__", ".DS_Store", ".ipynb_checkpoints", ".writetest"}

BODY_LINES_LIMIT = 500
BODY_TOKENS_LIMIT = 5000          # одноразовый скилл
BODY_TOKENS_LIMIT_SESSION = 8000  # сессионный: тело амортизируется по длинной сессии
TOC_LINES_THRESHOLD = 100
# Поздний сценарий должен содержать сессию, а не описание: транскрипт в files или промпт
# такой длины, какой не бывает у описания. 1500 символов — примерно пять-шесть реплик;
# описание «интервью идёт шестьдесят реплик» укладывается в 200–400.
LATE_PROMPT_MIN = 1500
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

# --- секреты. Пакет переносится целиком и читается моделью: ключ, попавший в любой файл
# (включая evals/, README и CHANGELOG), уходит всем получателям и в контекст вендора.
# Форматы с узнаваемым префиксом — ошибка; присваивание «пароль = значение» — предупреждение,
# потому что без префикса секрет неотличим от примера.
SECRET_PATTERNS = [
    ("закрытый ключ", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
    ("ключ доступа AWS", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("токен GitHub", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("токен GitLab", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}")),
    ("токен Slack", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("ключ API вида sk-", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}")),
    ("ключ Google API", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("токен Atlassian", re.compile(r"\bATATT3[A-Za-z0-9_=-]{20,}")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("вебхук с токеном", re.compile(r"hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]{10,}")),
    ("логин и пароль в URL", re.compile(r"[a-z][a-z0-9+.-]*://[^\s/:@'\"<>{}$]+:([^\s/@'\"<>{}$]{3,})@[\w.-]")),
    ("заголовок авторизации", re.compile(
        r"(?i)(?:authorization|x-api-key|private-token|x-auth-token)[\"']?\s*[:=]\s*[\"']?"
        r"(?:bearer\s+|basic\s+)?([^\s\"'<>{}$,;]{16,})")),
    ("токен Bearer", re.compile(r"\bBearer\s+([A-Za-z0-9_\-.=+/]{20,})")),
]
SECRET_ASSIGN = re.compile(
    r"(?i)([\w.-]*(?:password|passwd|pwd|пароль|secret|token|api[_-]?key|apikey|access[_-]?key|"
    r"client[_-]?secret|private[_-]?key|auth[_-]?key))[\"']?\s*[:=]\s*([\"']?)([^\s\"',;<>{}`|)\]]{6,})")
# Значения, которые секретом не являются: заполнители, названия типов, ссылки на окружение.
SECRET_PLACEHOLDER = re.compile(
    r"(?i)^(?:x{3,}|\*{3,}|\.{3,}|none|null|true|false|string|str|uuid|required|optional|строка|"
    r"(?:secret|password|passw0rd|qwerty|abc|test|demo|foo|bar)[\w-]{0,6}|"
    r"changeme|change[_-]me|example.*|sample.*|dummy.*|placeholder.*|redacted|hidden|masked|"
    r"your[_-].*|my[_-].*|ваш.*|значение.*|os\..*|env\..*|process\.env.*|.*environ.*|.*getenv.*|"
    r"self\..*|args\..*|config\..*|settings\..*|\$.*|%.*)$")
# Файлы, которые существуют ради хранения секретов; образцы (.env.example) не считаются.
SECRET_FILE_RE = re.compile(
    r"(?i)(?:^|/)(?:\.env(?:\.(?!example|sample|template)[\w-]+)?|\.netrc|id_(?:rsa|dsa|ecdsa|ed25519)|"
    r"credentials(?:\.json)?|[^/]*\.(?:pem|key|pfx|p12|jks|keystore))$")
# --- гигиена, которую раньше ловили только глазами
# Путь с именем учётной записи работает на одной машине. Имена сред исполнения — не личные.
PERSONAL_PATH_RE = re.compile(
    r"(?:[A-Za-z]:\\Users\\(?!Public\b|<)[^\\\s<>\"'`]+"
    r"|/(?:Users|home)/(?!claude\b|user\b|ubuntu\b|runner\b|root\b|Shared\b)[A-Za-z][\w.-]*)")
EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
EMAIL_SKIP_RE = re.compile(
    r"(?i)^(?:no-?reply|git|user|name|email|you|your|me|john|jane|foo|test|admin|support|info)[\w.+-]*@"
    r"|@(?:example|domain|company|email|test|localhost|acme|mail|yourcompany|x|y)\b|\.(?:png|jpg|svg|md|py)$")
# Даты в основном тексте устаревают молча (раздел 14 стандарта). Проверяется только тело
# SKILL.md вне блоков кода и раздела «Что здесь может устареть»: там дате и место.
DATE_RE = re.compile(
    r"\b20\d\d-\d\d-\d\d\b|\b\d{1,2}\.\d{1,2}\.20\d\d\b"
    r"|\b(?:январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр)\w*\s+20\d\d\b"
    r"|на (?:текущий|сегодняшний) (?:момент|день)", re.I)
# --- портфель
# Копии общего файла в основном совпадают. Ниже половины общих строк — это два разных файла
# с одним именем (evals.json, selftest.py у каждого скилла свои), а не разошедшиеся копии.
NAMESAKE_RATIO = 0.5
# Одно-два упоминания соседа — обычно разделительная фраза границы в теле и в «когда не
# применять». От трёх — уже связь, которую надо учесть при слиянии и переименовании.
MUTUAL_MENTIONS_MIN = 3
ONEWAY_MENTIONS_MIN = 3
RETIRED_RE = re.compile(
    r"(?i)выведен\w*\s+из\s+(?:обращения|эксплуатации)|deprecated|больше\s+не\s+поддерживается"
    r"|подлежит\s+удалению|удаляется\s+как")
LICENSE_RE = re.compile(r"(?i)(?:^|/)(?:licen[cs]e|notice|copying)[^/]*$|-OFL\.txt$")
INBOUND_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
# Куда смотреть по каждому сообщению: раздел стандарта или процедура playbook. Там цена
# нарушения и способ починки, поэтому аудитору не нужно читать стандарт целиком. Порядок важен:
# первое совпадение выигрывает.
REFS = [
    (r"секрет|носитель секретов|мусор в пакете|личный путь|адреса почты|CHANGELOG\.md \(|metadata\.status", "стандарт §13"),
    (r"выведен из обращения|копии разошлись|направление расхождения|обращаются друг к другу|опирается на|два скилла с одним именем", "playbook B"),
    (r"описания .* схожи", "стандарт §9, playbook D"),
    (r"description", "стандарт §9"),
    (r"класс session|поздний сценарий|тело SKILL\.md|в пределах порога сессионного", "стандарт §3"),
    (r"evals", "стандарт §12"),
    (r"README|«Состав»", "стандарт §6"),
    (r"капслочных", "стандарт §8"), (r"нумерация не сквозная", "стандарт §8"),
    (r"ссылка на шаг", "стандарт §8"),
    (r"несуществующ\w+ (файл|папк)|вложенная ссылка|не упомянут в SKILL|без оглавления", "стандарт §5"),
    (r"даты или", "стандарт §14"),
    (r"frontmatter|name|metadata|compatibility|обратными слэшами", "стандарт §2"),
]
REF_RES = [(re.compile(rx), where) for rx, where in REFS]


def ref(msg: str) -> str:
    """Сообщение с указателем, куда смотреть; без совпадения — как есть."""
    for rx, where in REF_RES:
        if rx.search(msg):
            return f"{msg} ({where})"
    return msg


# Шаги порядка работы: «1.», «2б.», «**3а.**», «- [ ] 4.», «**5–6.**». Ссылка «шаг N» на номер,
# которого среди них нет, ведёт модель в пустоту — дефект прошлых аудитов (раздел 8 стандарта).
STEP_DEF_RE = re.compile(r"^\s*(?:-\s*\[ \]\s*|\*\*)?(\d+[а-яё]?)(?:[–-](\d+))?[.)]", re.M)
# Пункт нумерованного списка или шаг с литерой, вложенным номером или нулём: «2б.», «**3а.**», «2.1.», «0.»
NUM_ODD_RE = re.compile(r"^\s*(?:[-*]\s*\[[ x]\]\s*|\*\*)?(\d+[а-яё](?=[.)\s*])|\d+\.\d+(?=[.)\s*])|0(?=[.)]))[.)]?(?:\*\*)?\s+\S")
STEP_REF_RE = re.compile(r"\bшаг(?:а|у|ом|е|и|ов|ам|ах)?\s+(\d+[а-яё]?)(?:\s*[–-]\s*(\d+))?", re.I)

SECRET_SCAN_MAX = 2_000_000  # байт: скилл-файл крупнее — уже не текст для чтения, а данные


def text_files(path: pathlib.Path):
    """(относительный путь, текст) по текстовым файлам пакета; мусор и бинарные пропускаются."""
    for p in sorted(x for x in path.rglob("*") if x.is_file()):
        if any(j in p.parts for j in JUNK) or p.suffix == ".pyc":
            continue
        data = p.read_bytes()
        if b"\0" in data[:4096] or len(data) > SECRET_SCAN_MAX:
            continue
        yield p.relative_to(path).as_posix(), data.decode("utf-8", errors="replace")


def mask(value: str) -> str:
    """Находка называется, но не цитируется: вывод валидатора уходит в чат и в отчёт."""
    return f"«{value[:4]}…», {len(value)} симв."


def scan_secrets(path: pathlib.Path):
    """(ошибки, предупреждения, просмотрено текстовых, непросмотренные файлы)."""
    errs, warns, seen, skipped = [], [], 0, []
    for p in sorted(x for x in path.rglob("*") if x.is_file()):
        rel = p.relative_to(path).as_posix()
        if any(j in p.parts for j in JUNK) or p.suffix == ".pyc":
            continue
        if SECRET_FILE_RE.search(rel):
            warns.append(f"файл-носитель секретов в пакете: {rel} — такие файлы в скилл не кладутся")
        data = p.read_bytes()
        if b"\0" in data[:4096] or len(data) > SECRET_SCAN_MAX:
            skipped.append(rel)
            continue
        seen += 1
        for n, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            hit = False
            for kind, rx in SECRET_PATTERNS:
                m = rx.search(line)
                if not m:
                    continue
                val = m.group(m.lastindex) if m.lastindex else m.group(0)
                if SECRET_PLACEHOLDER.match(val):
                    continue
                errs.append(f"секрет в пакете: {kind} — {rel}:{n} ({mask(val)}); "
                            "удалить из файла мало — ключ отозвать и выпустить заново")
                hit = True
                break
            if hit:
                continue
            m = SECRET_ASSIGN.search(line)
            if m:
                key, quote, val = m.group(1), m.group(2), m.group(3)
                literal = bool(quote) or p.suffix.lower() not in (".py", ".js", ".ts", ".sh")
                strong = len(val) >= 16 or (re.search(r"\d", val) and re.search(r"[^\W\d_]", val))
                if literal and strong and not SECRET_PLACEHOLDER.match(val):
                    warns.append(f"возможный секрет: «{key}» со значением — {rel}:{n} ({mask(val)}); "
                                 "проверь глазами: настоящее значение или пример")
    return errs, warns, seen, skipped


def est_tokens(text: str) -> int:
    """Грубая оценка: кириллица дороже латиницы примерно вдвое."""
    cyr = sum(1 for c in text if "\u0400" <= c <= "\u04ff")
    return int(cyr / 2.2 + (len(text) - cyr) / 4)


def skill_version(path: pathlib.Path):
    """Версия скилла: metadata.version, иначе верхняя запись CHANGELOG. (источник, строка, кортеж)."""
    sk = path / "SKILL.md"
    if sk.exists():
        fm, _ = parse_front(sk.read_text(encoding="utf-8", errors="replace"))
        if fm and "metadata" in fm:
            m = re.search(r"version:\s*['\"]?([0-9][0-9.]*)", fm["metadata"])  # версия бывает в кавычках
            if m:
                return "metadata", m.group(1), tuple(int(x) for x in m.group(1).split("."))
    ch = path / "CHANGELOG.md"
    if ch.exists():
        m = re.search(r"^##\s*v?([0-9][0-9.]*)", ch.read_text(encoding="utf-8", errors="replace"), re.M)
        if m:
            return "CHANGELOG", m.group(1), tuple(int(x) for x in m.group(1).split("."))
    return None, None, None


def parse_front(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None, text
    raw = m.group(1)
    fm, key = {}, None
    for line in raw.split("\n"):
        km = re.match(r"^([A-Za-z][A-Za-z0-9_-]*):\s*(.*)$", line)
        if km:
            key = km.group(1)
            val = km.group(2).strip()
            # «description: >-» и «|» — маркеры блочного скаляра YAML: текст идёт со следующей
            # строки, а сам маркер значением не является. Раньше «>» из маркера давал ложную
            # ошибку «угловые скобки в description».
            if re.fullmatch(r"[>|][+-]?\d?", val):
                val = ""
            elif len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'" and key in ("name", "description"):
                val = val[1:-1]
            fm[key] = val.strip('"\'') if key == "name" else val
        elif key and line.strip():
            fm[key] = (fm[key] + " " + line.strip()).strip()
    return fm, text[m.end():]


def links_in(text):
    """Ссылки на файлы пакета: markdown-ссылки и голые пути."""
    out = set()
    for m in re.finditer(r"\]\(([^)\s#]+)\)", text):
        out.add(m.group(1))
    for m in re.finditer(r"(?<![\w/.])((?:references|scripts|assets|evals)/[\w./-]+\.\w+)", text):
        out.add(m.group(1))
    return {p for p in out if not p.startswith(("http://", "https://", "mailto:"))}


def check(path: pathlib.Path):
    err, warn, info = [], [], []
    E, W, I = err.append, warn.append, info.append

    sk = path / "SKILL.md"
    if not sk.exists():
        E(f"нет SKILL.md в корне {path}")
        return err, warn, info, {}

    raw = sk.read_text(encoding="utf-8", errors="replace")
    if not raw.startswith("---"):
        E("frontmatter не начинается с первого байта файла")
    fm, body = parse_front(raw)
    if fm is None:
        E("frontmatter не разобран (нет закрывающего ---)")
        fm, body = {}, raw

    # --- frontmatter
    name = fm.get("name", "")
    if not name:
        E("нет обязательного поля name")
    else:
        if len(name) > 64:
            E(f"name длиннее 64 символов ({len(name)})")
        if not NAME_RE.match(name):
            E(f"name '{name}' нарушает формат: только a-z, 0-9 и дефис, без крайних дефисов")
        if name != path.name:
            E(f"name '{name}' не совпадает с именем папки '{path.name}' — скилл не загрузится")
        if any(w in name.lower() for w in ("anthropic", "claude")):
            E(f"name '{name}' содержит зарезервированное слово")

    desc = fm.get("description", "")
    if not desc:
        E("нет обязательного поля description")
    else:
        if len(desc) > 1024:
            E(f"description длиннее 1024 символов ({len(desc)})")
        elif len(desc) > 900:
            W(f"description {len(desc)} симв. — близко к лимиту 1024, запас на правку мал")
        if "<" in desc or ">" in desc:
            E("в description есть угловые скобки — риск инъекции в системный промпт")
        if re.search(r"\b(я могу|я помогу|вы можете|I can|I will|you can)\b", desc, re.I):
            W("description написан от первого/второго лица — нужен третий")

    for k in fm:
        if k not in SPEC_KEYS:
            W(f"поле frontmatter '{k}' вне спецификации — часть рантаймов отвергнет скилл")
    if "compatibility" in fm and len(fm["compatibility"]) > 500:
        E("compatibility длиннее 500 символов")
    if "metadata" not in fm:
        W("нет metadata — версия скилла не читается машинно")
    elif "version" not in fm["metadata"]:
        W("в metadata нет version — непонятно, какая версия скилла установлена")

    # --- класс скилла и бюджет тела
    cls = "oneshot"
    if "metadata" in fm and re.search(r"type:\s*session", fm["metadata"]):
        cls = "session"

    late = False
    ev_path = path / "evals" / "evals.json"
    # Установленная копия: упаковщик (package_skill) исключает evals/ из .skill, поэтому у
    # установленного скилла evals нет, даже если в исходниках они есть. Признак — README или
    # CHANGELOG их упоминают. Без этой проверки аудит установленной копии сообщает ложные ошибки.
    installed_copy = not (path / "evals").exists() and any(
        (path / f).exists() and "evals" in (path / f).read_text(encoding="utf-8", errors="replace")
        for f in ("README.md", "CHANGELOG.md"))
    if ev_path.exists():
        try:
            evs = json.loads(ev_path.read_text(encoding="utf-8")).get("evals", [])
            late_evs = [e for e in evs if e.get("phase") == "late"]
            late = bool(late_evs)
            for e in late_evs:
                files = e.get("files") or []
                missing = [f for f in files if not (path / "evals" / f).exists()]
                if missing:
                    W(f"поздний сценарий {e.get('id')}: файлы из files не найдены в evals/: {', '.join(missing)}")
                elif not files and len(e.get("prompt", "")) < LATE_PROMPT_MIN:
                    W(f"поздний сценарий {e.get('id')} описывает сессию, а не содержит её (нет files, "
                      f"промпт {len(e.get('prompt', ''))} симв.) — разбавление внимания не воспроизводится, "
                      "класс session подтверждён формально; нужен транскрипт в files")
        except Exception:  # noqa: BLE001
            E("evals/evals.json не разбирается")

    limit = BODY_TOKENS_LIMIT
    if cls == "session":
        if late:
            limit = BODY_TOKENS_LIMIT_SESSION
        elif installed_copy:
            limit = BODY_TOKENS_LIMIT_SESSION  # класс не проверить; итог — в предупреждении ниже
        else:
            E("класс session объявлен, но нет сценария с phase: late — освобождение от порога "
              f"{BODY_TOKENS_LIMIT} не подтверждено: длинное тело проверяется только прогоном "
              "на конце длинной сессии")

    lines, toks = body.count("\n"), est_tokens(body)
    if lines > BODY_LINES_LIMIT:
        W(f"тело SKILL.md {lines} строк (порог {BODY_LINES_LIMIT})")
    if toks > limit:
        E(f"тело SKILL.md ~{toks} токенов (порог {limit}, класс {cls}) — грузится целиком при каждом срабатывании")
    elif cls == "session" and toks > BODY_TOKENS_LIMIT:
        I(f"тело ~{toks} токенов — в пределах порога сессионного класса, но ветки из тела всё равно выносятся")
    if "\\" in re.sub(r"`[^`]*`", "", body) and re.search(r"\w\\\w+\.(md|py|css|json)", body):
        E("пути с обратными слэшами — сломаются вне Windows")

    # capslock-императивы: маркер требования без объяснённой причины
    caps = re.findall(r"\b(ВСЕГДА|НИКОГДА|ОБЯЗАТЕЛЬНО|ЗАПРЕЩЕНО|ALWAYS|NEVER|MUST)\b", body)
    if len(caps) > 3:
        W(f"капслочных императивов: {len(caps)} (порог 3) — вероятно, причина требования не сформулирована")

    # --- связность
    all_files = {
        p.relative_to(path).as_posix()
        for p in path.rglob("*")
        if p.is_file() and not any(j in p.parts for j in JUNK)
    }
    lvl1 = links_in(body)
    for ref in sorted(lvl1):
        if ref.endswith("/"):
            if not (path / ref).is_dir():
                E(f"SKILL.md ссылается на несуществующую папку {ref}")
        elif ref not in all_files:
            E(f"SKILL.md ссылается на несуществующий файл {ref}")

    lvl2 = set()
    for ref in lvl1:
        f = path / ref
        if f.is_file() and f.suffix == ".md":
            for r in links_in(f.read_text(encoding="utf-8", errors="replace")):
                # evals/ моделью в работе не читается — упоминание в справочнике не дефект
                if r.startswith("evals/"):
                    continue
                if r in all_files and r not in lvl1:
                    lvl2.add((ref, r))
    for src, dst in sorted(lvl2):
        W(f"вложенная ссылка: {dst} доступен только через {src} — читается частично")

    reachable = lvl1 | {d for _, d in lvl2}
    for f in sorted(all_files):
        top = f.split("/")[0]
        if f == "SKILL.md" or f in SERVICE_FILES or top == "evals":
            continue
        if f not in reachable:
            W(f"файл {f} не упомянут в SKILL.md — модель его не найдёт")

    # --- оглавления
    for f in sorted(all_files):
        if not f.startswith("references/") or not f.endswith(".md"):
            continue
        t = (path / f).read_text(encoding="utf-8", errors="replace")
        if t.count("\n") > TOC_LINES_THRESHOLD:
            head = "\n".join(t.split("\n")[:25])
            if not re.search(r"(Содержание|Оглавление|Contents|^\s*[-*]\s*\[)", head, re.M):
                W(f"{f}: {t.count(chr(10))} строк без оглавления в начале")

    # --- карта состава в README: набор файлов и описание в README расходятся молча,
    # поэтому сверяем их механически (предупреждение, не ошибка: README — для человека)
    readme = path / "README.md"
    if readme.exists():
        rt = readme.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"^##\s+(Состав|Структура)[^\n]*\n(.*?)(?=^##\s|\Z)", rt, re.M | re.S)
        if not m:
            W("в README нет раздела «Состав» с картой файлов пакета")
        else:
            listed = set(re.findall(r"`([\w./-]+)`", m.group(2)))
            dirs = {x for x in listed if x.endswith("/")}
            for f in sorted(all_files):
                if f in SERVICE_FILES or f == "SKILL.md":
                    continue
                if f in listed or any(f.startswith(d) for d in dirs):
                    continue
                W(f"файл {f} не описан в разделе «Состав» README")
            for x in sorted(listed):
                if "/" not in x:
                    continue  # голое имя или расширение в тексте, не путь пакета
                if x.startswith("evals/") and not (path / "evals").exists():
                    continue  # установленная копия без evals
                if not (path / x).exists():
                    W(f"README «Состав» называет несуществующий путь {x}")

    # --- проверяемость и гигиена
    if installed_copy:
        W("нет evals/, но README или CHANGELOG их упоминают — похоже на установленную копию: "
          "упаковщик исключает evals/ из .skill. Evals и класс не проверить, порог тела взят по "
          "объявленному классу. Аудит — по исходникам")
    elif not (path / "evals").exists():
        W("нет evals/ — соответствие стандарту не проверяется прогонами")
    for p in path.rglob("*"):
        if any(j in p.parts for j in JUNK) or p.name in JUNK:
            W(f"мусор в пакете: {p.relative_to(path)}")
            break

    # --- личные пути и адреса почты: одна строка на вид находки, чтобы отчёт не разбухал
    paths_hit, mails_hit = [], []
    for rel, text in text_files(path):
        if rel == "CHANGELOG.md" or LICENSE_RE.search(rel):
            continue  # история и тексты лицензий: путь или адрес там названы не как рабочие
        for n, line in enumerate(text.splitlines(), 1):
            if PERSONAL_PATH_RE.search(line):
                paths_hit.append(f"{rel}:{n}")
            for m in EMAIL_RE.findall(line):
                if not EMAIL_SKIP_RE.search(m):
                    mails_hit.append(f"{rel}:{n}")
    if paths_hit:
        W(f"личный путь в пакете ({len(paths_hit)}): {', '.join(paths_hit[:3])}"
          f"{' и ещё' if len(paths_hit) > 3 else ''} — на другой машине его нет; "
          "замени на временную директорию среды или параметр")
    if mails_hit:
        W(f"адреса почты в пакете ({len(mails_hit)}): {', '.join(mails_hit[:3])}"
          f"{' и ещё' if len(mails_hit) > 3 else ''} — персональные данные; проверь, чьи они, "
          "и убери или обезличь")

    # --- даты в основном тексте: заметка, потому что дата в примере формата — не дефект
    main = re.sub(r"^## Что здесь может устареть.*?(?=^## |\Z)", "", body, flags=re.M | re.S)
    main = re.sub(r"```.*?```", lambda m: "\n" * m.group(0).count("\n"), main, flags=re.S)
    main = re.sub(r"`[^`\n]*`", "", main)
    dated = [str(n) for n, line in enumerate(main.splitlines(), 1) if DATE_RE.search(line)]
    if dated:
        I(f"даты или «на текущий момент» в теле SKILL.md, строки тела {', '.join(dated[:5])}"
          f"{' и ещё' if len(dated) > 5 else ''} — проверь, не устареет ли утверждение молча")

    # --- CHANGELOG больше SKILL.md: историю перестают читать (раздел 13 стандарта)
    ch = path / "CHANGELOG.md"
    if ch.exists() and ch.stat().st_size > sk.stat().st_size:
        W(f"CHANGELOG.md ({ch.stat().st_size // 1024} КБ) больше SKILL.md ({sk.stat().st_size // 1024} КБ) — "
          "старые записи пора свернуть в сводку")

    # --- статус: машинно-читаемая пометка о выводе из обращения
    if "metadata" in fm and re.search(r"status:\s*['\"]?(deprecated|retired)", fm["metadata"]):
        rb = re.search(r"replaced-by:\s*['\"]?([a-z0-9-]+)", fm["metadata"])
        W("скилл помечен metadata.status как выведенный из обращения"
          + (f", замена — {rb.group(1)}" if rb else "")
          + ": это кандидат на удаление, а не на правку или слияние")

    # --- ссылки на шаги порядка работы внутри тела
    m = re.search(r"^## [^\n]*(?:Порядок работы|Шаги|Процесс)[^\n]*\n(.*?)(?=^## |\Z)", body, re.M | re.S)
    if m:
        defined = set()
        for a_, b_ in STEP_DEF_RE.findall(m.group(1)):
            defined.add(a_)
            if b_:
                defined.update(str(k) for k in range(int(re.match(r"\d+", a_).group()), int(b_) + 1))
        defined_nums = {re.match(r"\d+", d).group() for d in defined}
        prose = re.sub(r"```.*?```", "", body, flags=re.S)
        bad = []
        for a_, b_ in STEP_REF_RE.findall(prose):
            for n in [a_] + ([b_] if b_ else []):
                if n not in defined and not (n.isdigit() and n in defined_nums) and n not in bad:
                    bad.append(n)
        if defined and bad:
            W(f"ссылка на шаг {', '.join(bad)}, а такого шага в порядке работы нет — "
              f"модель пойдёт искать его наугад; есть шаги: {', '.join(sorted(defined, key=lambda s: (int(re.match(r'\d+', s).group()), s)))}")

    # --- сквозная нумерация: без литер, вложенных номеров и нуля (раздел 8 стандарта)
    odd = {}
    for f in ["SKILL.md"] + sorted(str(p.relative_to(path)) for p in (path / "references").rglob("*.md")
                                   if (path / "references").is_dir()):
        txt = (path / f).read_text(encoding="utf-8", errors="ignore")
        if f == "SKILL.md":  # frontmatter гасится, номера строк — по файлу
            txt = re.sub(r"\A---\n.*?\n---\n", lambda m_: "\n" * m_.group(0).count("\n"), txt, flags=re.S)
        txt = re.sub(r"```.*?```", lambda m_: "\n" * m_.group(0).count("\n"), txt, flags=re.S)
        for n_, line in enumerate(txt.splitlines(), 1):
            mm = NUM_ODD_RE.match(line)
            if mm:
                odd.setdefault(f, []).append(f"{n_} «{mm.group(1)}»")
    if odd:
        parts = [f"{f}: {', '.join(v[:3])}{f' и ещё {len(v) - 3}' if len(v) > 3 else ''}" for f, v in odd.items()]
        W("нумерация не сквозная — литеры, вложенные номера или ноль: " + "; ".join(parts)
          + ". Шаг с литерой выпадает из копируемого чек-листа, ссылки на него пересчитываются при "
          "каждой вставке — перенумеруй 1, 2, 3…; идентификаторы каталога («вопрос 1.3») — исключение")

    # --- секреты: по всем файлам пакета, а не только по тем, что читает модель
    s_err, s_warn, s_seen, s_skipped = scan_secrets(path)
    err.extend(s_err)
    warn.extend(s_warn)

    stats = {
        "name": name,
        "class": cls,
        "desc": len(desc),
        "lines": lines,
        "tokens": toks,
        "files": len(all_files),
        "bytes": sum((path / f).stat().st_size for f in all_files),
        "description": desc,
        "secrets": len(s_err) + len(s_warn),
        "secrets_seen": s_seen,
        "secrets_skipped": s_skipped,
    }
    return err, warn, info, stats


def mentions(src: pathlib.Path, name: str):
    """Сколько раз скилл src называет скилл name в теле, справочниках и скриптах.
    Description не считается: разделительная фраза с соседом там обязательна."""
    if "-" in name:
        rx = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
    else:  # имя из одного слова совпадает с обычным словом (docs, pdf): только явное обращение
        rx = re.compile(rf"`/?{re.escape(name)}`|(?<![\w/.-])/{re.escape(name)}(?![\w/.-])"
                        rf"|(?:скилл\w*|skill)\s+{re.escape(name)}(?![\w-])", re.I)
    total, where = 0, []
    for rel, text in text_files(src):
        if rel in SERVICE_FILES or rel.split("/")[0] == "evals":
            continue
        if rel == "SKILL.md":
            text = parse_front(text)[1]
        n = len(rx.findall(text))
        if n:
            total += n
            where.append(rel)
    return total, where


def retired_by(src: pathlib.Path, name: str):
    """Файл скилла src, в котором скилл name назван выведенным из обращения, или None."""
    rx = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
    for rel in ("CHANGELOG.md", "README.md", "SKILL.md"):
        f = src / rel
        if f.exists():
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                if rx.search(line) and RETIRED_RE.search(line):
                    return rel
    return None


def is_copy(a: bytes, b: bytes) -> bool:
    """Разошедшаяся копия или два разных файла с одним именем."""
    try:
        la, lb = a.decode("utf-8").splitlines(), b.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return True  # бинарные файлы с одним именем и путём сравнить по строкам нельзя
    return difflib.SequenceMatcher(None, la, lb, autojunk=False).ratio() >= NAMESAKE_RATIO


def cross_check(paths, stats):
    """Сравнение скиллов между собой. Возвращает список (уровень, сообщение)."""
    out, namesakes = [], 0
    W = lambda m: out.append(("ВНИМАНИЕ", m))  # noqa: E731
    N = lambda m: out.append(("заметка", m))   # noqa: E731
    for i in range(len(paths)):
        for j in range(i + 1, len(paths)):
            a, b = paths[i], paths[j]
            sa, sb = stats.get(a, {}), stats.get(b, {})
            da, db = sa.get("description", ""), sb.get("description", "")
            if da and db:
                sim = difflib.SequenceMatcher(None, da, db).ratio()
                if sim > 0.6:
                    W(f"описания {a.name} и {b.name} схожи на {sim:.0%} — скиллы будут конкурировать за срабатывание")
            fa = {p.relative_to(a).as_posix() for p in a.rglob("*") if p.is_file()}
            fb = {p.relative_to(b).as_posix() for p in b.rglob("*") if p.is_file()}
            common = sorted(f for f in (fa & fb) - {"SKILL.md", "README.md", "CHANGELOG.md", ".gitignore"}
                            if not LICENSE_RE.search(f))
            drift = []
            for f in common:
                xa, xb = (a / f).read_bytes(), (b / f).read_bytes()
                if xa == xb:
                    continue
                if is_copy(xa, xb):
                    drift.append(f)
                else:
                    namesakes += 1
            if drift:
                W(f"копии разошлись: {a.name} / {b.name} — {', '.join(drift)}")
                (sa_src, sa_v, sa_t), (sb_src, sb_v, sb_t) = skill_version(a), skill_version(b)
                if sa_t and sb_t and sa_t != sb_t:
                    if sa_t > sb_t:
                        old_p, old_v, new_p, new_v = b, sb_v, a, sa_v
                    else:
                        old_p, old_v, new_p, new_v = a, sa_v, b, sb_v
                    W(f"направление расхождения: {old_p.name} отстаёт (v{old_v} против v{new_v}) — "
                      f"базой берётся {new_p.name}; источник версии: {sa_src or sb_src}")
                elif not (sa_t and sb_t):
                    W("направление расхождения не определить: нет metadata.version и разбираемого CHANGELOG — "
                      "какая копия свежее, придётся выяснять вручную")
            # обращения друг к другу: схожесть описаний не видит ни конвейер, ни взаимный вызов
            if a.name == b.name:
                W(f"два скилла с одним именем {a.name}: {a.parent} и {b.parent} — загрузится один из них")
                continue
            (nab, wab), (nba, wba) = mentions(a, b.name), mentions(b, a.name)
            if nab >= MUTUAL_MENTIONS_MIN and nba >= MUTUAL_MENTIONS_MIN:
                W(f"{a.name} и {b.name} обращаются друг к другу (обращений: {nab} и {nba}) — "
                  "проверь тип связи: взаимный вызов сводится в один скилл с внутренним переходом")
            else:
                for x, y, n, w in ((a, b, nab, wab), (b, a, nba, wba)):
                    if n >= ONEWAY_MENTIONS_MIN:
                        N(f"{x.name} опирается на {y.name} (обращений: {n}; {', '.join(w[:3])}) — "
                          f"стадии конвейера или граница; при переименовании {y.name} править {x.name}")
            for x, y in ((a, b), (b, a)):
                rel = retired_by(x, y.name)
                if rel:
                    W(f"по записи в {rel} скилла {x.name} скилл {y.name} выведен из обращения — "
                      "кандидат на удаление, а не на слияние; решение за владельцем")
    if namesakes:
        N(f"одноимённых файлов с разным содержанием: {namesakes} — копиями не считаются")
    return out


def inbound(names, roots):
    """Входящие ссылки на имена скиллов под корнями. Папки самих этих скиллов пропускаются:
    они удаляются вместе со скиллом."""
    rxs = {n: re.compile(rf"(?<![\w-]){re.escape(n)}(?![\w-])") for n in names}
    hits = []
    for root in roots:
        if not root.is_dir():
            print(f"[ОШИБКА] корень не найден или не папка: {root}", file=sys.stderr)
            return 2
        for p in sorted(root.rglob("*")):
            parts = set(p.relative_to(root).parts)
            if not p.is_file() or parts & INBOUND_SKIP_DIRS or parts & set(names):
                continue
            data = p.read_bytes()
            if b"\0" in data[:4096] or len(data) > SECRET_SCAN_MAX:
                continue
            text = data.decode("utf-8", errors="replace")
            found = {n: len(rx.findall(text)) for n, rx in rxs.items()}
            found = {n: c for n, c in found.items() if c}
            if found:
                hits.append((p.relative_to(root).as_posix(), found))
    print("=" * 72)
    print(f"ВХОДЯЩИЕ ССЫЛКИ на: {', '.join(names)}")
    for rel, found in hits:
        print(f"  {rel} — " + ", ".join(f"{n}: {c}" for n, c in found.items()))
    print("=" * 72)
    print(f"ИТОГО: файлов со ссылками {len(hits)}")
    return 1 if hits else 0


def main(argv):
    if argv and argv[0] == "--inbound":
        if "--" not in argv or argv.index("--") < 2 or argv.index("--") == len(argv) - 1:
            print("[ОШИБКА] вызов: check-skill.py --inbound <имя> [<имя> ...] -- <корень> [<корень> ...]",
                  file=sys.stderr)
            return 2
        k = argv.index("--")
        return inbound(argv[1:k], [pathlib.Path(p).resolve() for p in argv[k + 1:]])
    paths = [pathlib.Path(p).resolve() for p in argv] or [pathlib.Path(".").resolve()]
    total_err = 0
    stats_all = {}
    for p in paths:
        err, warn, info, st = check(p)
        stats_all[p] = st
        total_err += len(err)
        print("=" * 72)
        print(f"{p.name}")
        if st:
            print(f"  класс: {st['class']} | тело: {st['lines']} строк / ~{st['tokens']} токенов | "
                  f"description: {st['desc']} симв. | файлов: {st['files']} | {st['bytes'] // 1024} КБ")
        if st:
            sk = st["secrets_skipped"]
            tail = (f"; не просмотрено (бинарные или крупные): {', '.join(sk[:3])}"
                    + (f" и ещё {len(sk) - 3}" if len(sk) > 3 else "")) if sk else ""
            print(f"  секреты: {'находок ' + str(st['secrets']) if st['secrets'] else 'находок нет'} — "
                  f"просмотрено файлов: {st['secrets_seen']}{tail}")
        for m in err:
            print(f"  [ОШИБКА]  {ref(m)}")
        for m in warn:
            print(f"  [ВНИМАНИЕ] {ref(m)}")
        for m in info:
            print(f"  [заметка] {ref(m)}")
        if not err and not warn:
            print("  соответствует механической части стандарта")
    if len(paths) > 1:
        cross = cross_check(paths, stats_all)
        if cross:
            print("=" * 72)
            print("МЕЖДУ СКИЛЛАМИ")
            for level, m in cross:
                print(f"  [{level}] {ref(m)}")
    print("=" * 72)
    print(f"ИТОГО: ошибок {total_err}")
    return 1 if total_err else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
