#!/usr/bin/env python3
"""
selftest.py — самопроверка скилла skill-standard-audit.

Проверяет внутреннюю согласованность: жив ли стандарт, на который скилл ссылается,
сходятся ли счётчики, разбирается ли набор сценариев, проходит ли скилл собственный
валидатор. Запускать после любой правки скилла.

Использование: python3 scripts/selftest.py   (из корня скилла)
"""

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
fails = []


def check(name, cond, detail=""):
    print(f"  {'ok  ' if cond else 'СБОЙ'}  {name}{'' if cond else ' — ' + detail}")
    if not cond:
        fails.append(name)


print("=== состав пакета ===")
required = [
    "SKILL.md",
    "README.md",
    "CHANGELOG.md",
    "references/standard.md",
    "references/checklist.md",
    "references/migration-playbook.md",
    "references/eval-templates.md",
    "scripts/check-skill.py",
    "scripts/transfer-check.py",
    "scripts/selftest.py",
    "evals/evals.json",
    "evals/trigger-evals.json",
]
for f in required:
    check(f"{f} на месте", (ROOT / f).exists())

skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
standard = (ROOT / "references/standard.md").read_text(encoding="utf-8")

print("=== ссылки из SKILL.md ===")
refs = set(re.findall(r"`((?:references|scripts)/[\w./-]+)`", skill))
for r in sorted(refs):
    check(f"ссылка {r} разрешается", (ROOT / r).exists())
check(
    "все ресурсы пакета упомянуты в SKILL.md",
    refs >= {f for f in required if f.startswith(("references/", "scripts/"))},
    f"не упомянуты: {sorted({f for f in required if f.startswith(('references/', 'scripts/'))} - refs)}",
)

print("=== согласованность со стандартом ===")
check(
    "у стандарта есть оглавление",
    bool(re.search(r"^## Содержание", standard, re.M)),
)
sections = re.findall(r"^## (\d+)\.", standard, re.M)
check(
    "разделы стандарта пронумерованы подряд",
    [int(s) for s in sections] == list(range(1, len(sections) + 1)),
    f"найдено: {sections}",
)
checklist = (ROOT / "references/checklist.md").read_text(encoding="utf-8")
items = [int(m) for m in re.findall(r"^(\d+)\. ", checklist, re.M)]
check(
    "чек-лист пронумерован подряд",
    items == list(range(1, len(items) + 1)) and len(items) > 20,
    f"пунктов: {len(items)}",
)
sec15 = standard.split("## 15.")[1].split("## 16.")[0]
check(
    "в стандарте на месте раздела 15 — указатель на checklist.md, а не вторая копия",
    "checklist.md" in sec15 and not re.search(r"^\d+\. ", sec15, re.M),
)
check(
    "SKILL.md ссылается на разделы стандарта, которые существуют",
    all(
        int(n) <= len(sections)
        for n in re.findall(r"раздел[а]?\s+(\d+)\s+стандарта", skill)
    ),
    "есть ссылка на несуществующий раздел",
)

print("=== сценарии ===")
try:
    ev = json.loads((ROOT / "evals/evals.json").read_text(encoding="utf-8"))
    check("evals.json разбирается", True)
    check("сценариев не меньше трёх", len(ev.get("evals", [])) >= 3, str(len(ev.get("evals", []))))
    check(
        "у каждого сценария есть проверяемые ожидания",
        all(len(e.get("expected_behavior", [])) >= 2 for e in ev.get("evals", [])),
    )
    check("skill_name совпадает с именем папки", ev.get("skill_name") == ROOT.name)
except Exception as e:  # noqa: BLE001
    check("evals.json разбирается", False, str(e))

try:
    tr = json.loads((ROOT / "evals/trigger-evals.json").read_text(encoding="utf-8"))
    pos = sum(1 for q in tr if q["should_trigger"])
    check("триггерных запросов не меньше 20", len(tr) >= 20, str(len(tr)))
    check("отрицательных не меньше 10", len(tr) - pos >= 10, f"{len(tr) - pos}")
    check("положительных не меньше 8", pos >= 8, str(pos))
except Exception as e:  # noqa: BLE001
    check("trigger-evals.json разбирается", False, str(e))

print("=== валидатор на фикстурах ===")
import tempfile


def mkskill(root, name, session=True, readme="", evals=None, files=None):
    d = pathlib.Path(root) / name
    (d / "references").mkdir(parents=True)
    meta = "metadata:\n  version: 0.1\n  updated: 2026-01-01\n" + ("  type: session\n" if session else "")
    (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Тестовая фикстура. Использовать для проверки валидатора.\n{meta}---\n\n# T\n\nТело.\n", encoding="utf-8")
    if readme:
        (d / "README.md").write_text(readme, encoding="utf-8")
    if evals is not None:
        (d / "evals").mkdir()
        (d / "evals/evals.json").write_text(json.dumps({"skill_name": name, "evals": evals}, ensure_ascii=False), encoding="utf-8")
    for f, body in (files or {}).items():
        (d / "evals" / f).parent.mkdir(parents=True, exist_ok=True)
        (d / "evals" / f).write_text(body, encoding="utf-8")
    return d


def run(d):
    r = subprocess.run([sys.executable, str(ROOT / "scripts/check-skill.py"), str(d)], capture_output=True, text=True)
    return r.stdout


with tempfile.TemporaryDirectory() as tmp:
    out = run(mkskill(tmp, "installed-copy", readme="Сценарии лежат в evals/."))
    check("установленная копия: предупреждение вместо ошибки класса",
          "похоже на установленную копию" in out and "нет сценария с phase: late" not in out, out)
    out = run(mkskill(tmp, "no-evals"))
    check("без evals и без упоминаний: ошибка класса как раньше", "нет сценария с phase: late" in out, out)
    late_desc = [{"id": 1, "phase": "late", "prompt": "Интервью идёт шестьдесят реплик.", "expected_behavior": ["a", "b"], "files": []}]
    out = run(mkskill(tmp, "late-description", evals=late_desc))
    check("поздний сценарий-описание: предупреждение", "описывает сессию, а не содержит её" in out, out)
    late_tr = [{"id": 1, "phase": "late", "prompt": "Последняя реплика.", "expected_behavior": ["a", "b"], "files": ["fixtures/t.md"]}]
    out = run(mkskill(tmp, "late-transcript", evals=late_tr, files={"fixtures/t.md": "R1 ... R60"}))
    check("поздний сценарий с транскриптом: без предупреждения", "описывает сессию" not in out and "не найдены" not in out, out)
    out = run(mkskill(tmp, "late-missing", evals=late_tr))
    check("поздний сценарий со ссылкой на отсутствующий файл: предупреждение", "не найдены в evals/" in out, out)

    out = run(mkskill(tmp, "no-map", readme="Только описание."))
    check("README без «Состав»: предупреждение", "нет раздела «Состав»" in out, out)
    out = run(mkskill(tmp, "map-ok", readme="## Состав\n\n| Путь | Назначение |\n|---|---|\n| `references/` | справочники |\n"))
    check("README с картой: без предупреждений о карте", "Состав" not in out, out)
    out = run(mkskill(tmp, "map-stale", readme="## Состав\n\n| `references/` | а |\n| `scripts/gone.py` | нет такого |\n"))
    check("карта с несуществующим путём: предупреждение", "несуществующий путь scripts/gone.py" in out, out)

    # Секреты. Значения собираются из частей: строки, похожей на ключ, в самом пакете быть не должно —
    # иначе валидатор найдёт её в собственном selftest.
    def with_file(name, body, fname="references/a.md"):
        d = mkskill(tmp, name, session=False)
        (d / fname).parent.mkdir(parents=True, exist_ok=True)
        (d / fname).write_text(body, encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "scripts/check-skill.py"), str(d)], capture_output=True, text=True)
        return r.returncode, r.stdout

    key = "gh" + "p_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
    code, out = with_file("secret-known", "Токен для примера: " + key)
    check("секрет известного формата: ошибка и код возврата 1", code == 1 and "секрет в пакете: токен GitHub" in out, out)
    check("секрет в выводе замаскирован, а не процитирован", key not in out and key[8:] not in out, out)
    code, out = with_file("secret-fixture", "x", fname="evals/fixtures/config.md")
    check("чистый пакет: строка «секреты: находок нет» печатается всегда", "секреты: находок нет" in out, out)
    code, out = with_file("secret-in-evals", "Authorization: Bearer " + "9f8e7d6c5b4a" + "39281706f5e4d3c2b1a0", fname="evals/fixtures/call.md")
    check("секрет в evals/fixtures тоже находится", "секрет в пакете" in out and "evals/fixtures/call.md" in out, out)
    code, out = with_file("secret-placeholder", "Authorization: Bearer <token>\npassword: ${DB_PASSWORD}\napi_key = os.environ['KEY']\ntoken: строка")
    check("заполнители и ссылки на окружение: находок нет", "секреты: находок нет" in out, out)
    code, out = with_file("secret-assign", "Подключение: pass" + "word=" + "S3rv1ce" + "Acc0unt")
    check("присваивание пароля: предупреждение, не ошибка", code == 0 and "возможный секрет" in out, out)
    code, out = with_file("secret-file", "A=1", fname=".env")
    check("файл .env в пакете: предупреждение", "файл-носитель секретов" in out, out)

    # Блочный скаляр YAML в description: маркер «>-» не значение и не угловая скобка
    d = mkskill(tmp, "yaml-folded", session=False)
    (d / "SKILL.md").write_text("---\nname: yaml-folded\ndescription: >-\n  Тестовая фикстура в две строки.\n  Использовать для проверки.\nmetadata:\n  version: 0.1\n---\n\n# T\n", encoding="utf-8")
    out = run(d)
    check("description через «>-»: нет ложной ошибки про угловые скобки",
          "угловые скобки" not in out and "нет обязательного поля description" not in out, out)

    # Гигиена: личный путь, почта, CHANGELOG больше SKILL.md, даты в теле
    d = mkskill(tmp, "hygiene", session=False)
    (d / "references/a.md").write_text("Клонируй в C:" + "\\Users\\" + "IVANOV\\Temp\\repo\nПиши на petrov" + "@" + "bank-corp.ru\n", encoding="utf-8")
    (d / "CHANGELOG.md").write_text("# Изменения\n" + "строка истории\n" * 60, encoding="utf-8")
    sk_text = (d / "SKILL.md").read_text(encoding="utf-8")
    (d / "SKILL.md").write_text(sk_text + "\nПроверено на генерации 2026-" + "10-23.\n", encoding="utf-8")
    out = run(d)
    check("личный путь: предупреждение", "личный путь в пакете" in out, out)
    check("адрес почты: предупреждение", "адреса почты в пакете" in out, out)
    check("CHANGELOG больше SKILL.md: предупреждение", "больше SKILL.md" in out, out)
    check("дата в теле: заметка", "даты или «на текущий момент» в теле" in out, out)

    # Портфель: одноимённые файлы, взаимные обращения, пометка о выводе из обращения, входящие ссылки
    def run_many(*args):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/check-skill.py"), *map(str, args)], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    port = pathlib.Path(tmp) / "portfolio"
    a = mkskill(port, "doc-proc", session=False)
    b = mkskill(port, "doc-table", session=False)
    c = mkskill(port, "doc-table-md", session=False)
    for d, other in ((a, "doc-table"), (b, "doc-proc")):
        (d / "references/flow.md").write_text(f"Запусти /{other} в режиме B.\nПередай pageId в /{other}.\nВерни управление в /{other}.\n", encoding="utf-8")
        (d / "scripts").mkdir()
    (a / "scripts/selftest.py").write_text("print('проверка ХП')\n" * 5, encoding="utf-8")
    (b / "scripts/selftest.py").write_text("import json\nprint('совсем другой файл')\n", encoding="utf-8")
    shared = "".join(f"общая строка {i}\n" for i in range(20))
    (b / "references/common.md").write_text(shared, encoding="utf-8")
    (c / "references/common.md").write_text(shared + "добавленная строка\n", encoding="utf-8")
    (b / "CHANGELOG.md").write_text("## v0.3\n\nСкилл doc-table-md выведен из обращения.\n", encoding="utf-8")
    code, out = run_many(a, b, c)
    check("одноимённые файлы с разным содержанием не считаются копиями",
          "doc-proc / doc-table — scripts/selftest.py" not in out and "одноимённых файлов с разным содержанием" in out, out)
    check("настоящая разошедшаяся копия по-прежнему находится", "копии разошлись: doc-table / doc-table-md — references/common.md" in out, out)
    check("взаимные обращения: предупреждение", "doc-proc и doc-table обращаются друг к другу" in out, out)
    check("пометка о выводе из обращения: кандидат на удаление",
          "скилл doc-table-md выведен из обращения" in out and "а не на слияние" in out, out)
    for d, v in ((b, "0.9.0"), (c, "0.6.0")):
        s = (d / "SKILL.md").read_text(encoding="utf-8")
        (d / "SKILL.md").write_text(s.replace("version: 0.1", f"version: '{v}'"), encoding="utf-8")
    (b / "CHANGELOG.md").unlink()
    code, out = run_many(b, c)
    check("версия в кавычках читается: названа отстающая копия",
          "doc-table-md отстаёт (v0.6.0 против v0.9.0)" in out, out)
    (port / "AGENTS.md").write_text("Для таблиц вызывай /doc-table-md.\n", encoding="utf-8")
    code, out = run_many("--inbound", "doc-table-md", "--", port)
    check("входящие ссылки: файл найден, папка самого скилла пропущена, код 1",
          code == 1 and "AGENTS.md" in out and "doc-table-md/" not in out, out)
    code, out = run_many("--inbound", "no-such-skill", "--", port)
    check("входящих ссылок нет: код 0", code == 0 and "файлов со ссылками 0" in out, out)
    code, out = run_many("--inbound", "x")
    check("--inbound без корня: код 2 и подсказка вызова", code == 2 and "вызов:" in out, out)

    # Проверка переноса
    def transfer(*args):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/transfer-check.py"), *map(str, args)], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    tr = pathlib.Path(tmp) / "transfer"
    old, new = mkskill(tr, "old-skill", session=False), mkskill(tr, "new-skill", session=False)
    kept = "Проверь существование страницы через get_page по точному заголовку.\n"
    moved = "Историю изменений собери по blame создающего коммита и задаче Jira.\n"
    lost = "Исходный код процедур лежит в репозиториях проекта в Bitbucket.\n"
    edited = "Параметры и результат бери строго из кода, ничего не выдумывай.\n"
    (old / "references/a.md").write_text("1. " + kept + "2. " + moved + "3. " + lost + "4. " + edited, encoding="utf-8")
    (new / "references/own").mkdir()
    (new / "references/own/flow.md").write_text("- " + kept + edited.replace(", ничего", " и ничего"), encoding="utf-8")
    (new / "references/other.md").write_text(moved, encoding="utf-8")
    code, out = transfer("--old", old, "--new", new, "--own", "references/own")
    check("перенос: потерянная строка названа, код 1", code == 1 and "НЕ НАЙДЕНО" in out and "Bitbucket" in out, out)
    check("перенос: изменённая строка отделена от потерянной", "ИЗМЕНЕНО" in out and "ничего не выдумывай" in out, out)
    check("перенос: строка, ушедшая в чужую ветку, названа", "ТОЛЬКО ВНЕ СВОЕЙ ВЕТКИ" in out and "blame" in out, out)
    check("перенос: смена номера пункта потерей не считается", "get_page" not in out, out)
    code, out = transfer("--old", old, "--new", new)
    check("перенос: строка, которой нет в старых, названа в «ДОБАВЛЕНО»",
          "ДОБАВЛЕНО" in out and "ничего не выдумывай" in out.split("ДОБАВЛЕНО")[1], out)
    code_s, out_s = transfer("--old", new, "--new", new, "--strict")
    check("перенос: --strict на скилле против себя — код 0, добавленного нет",
          code_s == 0 and "нет ни в одном старом скилле: 0" in out_s, out_s)
    code, out = transfer("--old", new, "--new", new)
    check("перенос: скилл против себя — код 0", code == 0 and "найдено дословно" in out, out)
    code, out = transfer("--old", tr / "missing", "--new", new)
    check("перенос: нет папки — код 2 и причина", code == 2 and "папка не найдена" in out, out)

    # Ссылки на шаги и указатели на раздел стандарта
    d = mkskill(tmp, "step-refs", session=False)
    s = (d / "SKILL.md").read_text(encoding="utf-8")
    (d / "SKILL.md").write_text(s + "\n## Порядок работы\n\n1. Собери.\n2. Проверь, как в шаге 1.\n3. Отправь (см. шаг 7).\n", encoding="utf-8")
    out = run(d)
    check("ссылка на несуществующий шаг: предупреждение с номером", "ссылка на шаг 7" in out and "шаг 1," not in out, out)
    check("у сообщения валидатора есть указатель на раздел стандарта", "(стандарт §8)" in out, out)
    d = mkskill(tmp, "step-refs-ok", session=False)
    s = (d / "SKILL.md").read_text(encoding="utf-8")
    (d / "SKILL.md").write_text(s + "\n## Порядок работы\n\n- [ ] 1. Собери\n- [ ] 2б. Сверь\n\n**3а. Спроси.** После шага 2б и шагов 1–2.\n", encoding="utf-8")
    out = run(d)
    check("ссылки на существующие шаги (2б, 3а, диапазон 1–2): предупреждения нет", "ссылка на шаг" not in out, out)
    check("литеры в номерах шагов (2б, 3а): предупреждение о сквозной нумерации",
          "нумерация не сквозная" in out and "«2б»" in out and "«3а»" in out, out)

    # Сквозная нумерация: вложенные номера и ноль ловятся, обычный список и код — нет
    d = mkskill(tmp, "numbering", session=False)
    s = (d / "SKILL.md").read_text(encoding="utf-8")
    (d / "SKILL.md").write_text(s + "\n## Порядок работы\n\n0. Подготовь.\n1. Собери.\n2. Проверь.\n\n"
                                "```\n2а. в коде не считается\n```\n", encoding="utf-8")
    (d / "references").mkdir(exist_ok=True)
    (d / "references" / "steps.md").write_text("# Шаги\n\n1. Первый.\n\n   **1.1. Вложенный.**\n", encoding="utf-8")
    out = run(d)
    check("ноль и вложенный номер в references: предупреждение с файлом и строкой",
          "«0»" in out and "references/steps.md: 5 «1.1»" in out and "«2а»" not in out, out)
    d = mkskill(tmp, "numbering-ok", session=False)
    s = (d / "SKILL.md").read_text(encoding="utf-8")
    (d / "SKILL.md").write_text(s + "\n## Порядок работы\n\n1. Собери.\n2. Проверь.\n3. Отправь.\n\n"
                                "Версия 1.6 вышла позже.\n", encoding="utf-8")
    out = run(d)
    check("сквозная нумерация 1, 2, 3 и «1.6» в прозе: предупреждения нет", "нумерация не сквозная" not in out, out)

print("=== собственный валидатор ===")
res = subprocess.run(
    [sys.executable, str(ROOT / "scripts/check-skill.py"), str(ROOT)],
    capture_output=True,
    text=True,
)
check("скилл проходит собственный check-skill.py без ошибок", res.returncode == 0,
      "\n" + res.stdout)

print()
if fails:
    print(f"СБОЕВ: {len(fails)} — {', '.join(fails)}")
    sys.exit(1)
print("все проверки пройдены")
