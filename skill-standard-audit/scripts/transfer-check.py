#!/usr/bin/env python3
"""
transfer-check.py — проверка переноса: не потерялось ли содержание старых скиллов в новом.

Правило «перенос без редактуры» само себя не проверяет: при слиянии и разбиении строки
теряются молча, а сценарии выдачи этого не видят. Скрипт отвечает на два вопроса:

  1. сохранность — каждая содержательная строка старых скиллов есть в новом;
  2. маршрутизация (с --own) — она лежит в файлах своей ветки, а не только в чужой.

Использование:
    python3 transfer-check.py --old <старый> [<старый> ...] --new <новый>
                              [--own <путь-в-новом> ...] [--alias <имя> ...] [--all] [--json]

  --old    папки исходных скиллов (при разбиении — прежняя версия того же скилла)
  --new    папка нового скилла
  --own    файлы и папки нового скилла, которые читает одна ветка; SKILL.md добавляется сам.
           Задаётся, когда проверяется один старый скилл против его ветки в новом
  --alias  дополнительные имена, которые при переносе законно заменены (старые имена
           скиллов берутся из --old автоматически)
  --all    печатать все несовпавшие строки, а не первые 40 на скилл
  --strict строки, которых нет ни в одном старом скилле («добавлено»), тоже требуют просмотра
           и дают код 1. Для разбиения, где редактуры быть не должно, — обязательно
  --json   вывод в JSON

Сравнение строчное и дословное после нормализации: регистр, разметка markdown, пробелы,
имена старых скиллов и пути файлов пакета не учитываются. Несовпавшая строка — не всегда
потеря; скрипт делит их на «изменена» (в новом есть близкая строка) и «не найдена»,
но решение по каждой принимает человек.

Только стандартная библиотека. Код возврата: 0 — всё найдено дословно и в своей ветке,
1 — есть строки для просмотра, 2 — неверный вызов или нет файлов.
"""

import argparse
import difflib
import json
import pathlib
import re
import sys

# Короче 25 знаков после нормализации — заголовки таблиц, маркеры, отдельные слова:
# они совпадают случайно и о сохранности содержания ничего не говорят.
MIN_LEN = 25
# Близкая строка: изменено не больше пятой части. Ниже — это уже другой текст.
CHANGED_RATIO = 0.8
# Длина общего куска, по которому ищутся кандидаты в близкие строки. Изменённая строка
# почти всегда сохраняет хотя бы один кусок в 12 знаков; короче — слишком много кандидатов.
GRAM = 12
SHOW = 40
SKIP_NAMES = {"README.md", "CHANGELOG.md"}  # для человека и история: в перенос не входят
PUNCT_RE = re.compile(r"[\s`*_>|#\-—–«»\"“”„.,:;()\[\]]+")
PATH_RE = re.compile(r"(?:references|scripts|assets)/[\w./-]+")
FRONT_RE = re.compile(r"\A---\n.*?\n---\n", re.S)
# Номер пункта и маркер списка при переносе меняются законно: шаги перенумеровываются.
MARKER_RE = re.compile(r"^\s*(?:\d+[.)]|[-*+])\s+")


def fail(msg):
    print(f"[ОШИБКА] {msg}", file=sys.stderr)
    sys.exit(2)


def make_norm(names):
    name_re = re.compile("`?/?(?:" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + ")`?") \
        if names else None

    def norm(s):
        s = s.lower()
        if name_re:
            s = name_re.sub("§", s)      # обращение к старому скиллу законно заменено веткой
        s = PATH_RE.sub("¶", s)          # путь файла при переносе меняется
        return PUNCT_RE.sub("", s)
    return norm


def md_files(root):
    return sorted(f for f in root.rglob("*.md")
                  if "evals" not in f.relative_to(root).parts and f.name not in SKIP_NAMES)


def read(f):
    t = f.read_text(encoding="utf-8", errors="replace")
    if f.name == "SKILL.md":
        t = FRONT_RE.sub("", t)          # frontmatter при слиянии переписывается осознанно
    return t


def content_lines(root, norm):
    out = []
    for f in md_files(root):
        for i, line in enumerate(read(f).splitlines(), 1):
            n = norm(MARKER_RE.sub("", line))
            if len(n) >= MIN_LEN:
                out.append((f.relative_to(root).as_posix(), i, line.strip(), n))
    return out


def closest(n, new_lines, index):
    """Самая близкая строка нового скилла или None."""
    votes = {}
    for k in range(0, max(1, len(n) - GRAM + 1), 4):
        for idx in index.get(n[k:k + GRAM], ()):
            votes[idx] = votes.get(idx, 0) + 1
    best, best_r = None, 0.0
    for idx in sorted(votes, key=votes.get, reverse=True)[:8]:
        r = difflib.SequenceMatcher(None, n, new_lines[idx][3], autojunk=False).ratio()
        if r > best_r:
            best, best_r = new_lines[idx], r
    return (best, best_r) if best_r >= CHANGED_RATIO else (None, best_r)


def other_files(old, new):
    """Скрипты и прочие не-markdown файлы: совпали побайтово, изменены или не перенесены."""
    res = []
    new_by_name = {}
    for f in new.rglob("*"):
        if f.is_file() and "evals" not in f.relative_to(new).parts and "__pycache__" not in f.parts:
            new_by_name.setdefault(f.name, []).append(f)
    for f in sorted(old.rglob("*")):
        rel = f.relative_to(old)
        if (not f.is_file() or f.suffix == ".md" or "evals" in rel.parts or "__pycache__" in f.parts
                or f.suffix == ".pyc" or f.name in (".gitignore", ".DS_Store")):
            continue
        cands = new_by_name.get(f.name, [])
        if not cands:
            res.append((rel.as_posix(), "не перенесён"))
        elif any(c.read_bytes() == f.read_bytes() for c in cands):
            res.append((rel.as_posix(), "побайтово совпадает"))
        else:
            res.append((rel.as_posix(), "изменён"))
    return res


def main():
    ap = argparse.ArgumentParser(description="Проверка переноса содержания старых скиллов в новый.")
    ap.add_argument("--old", nargs="+", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--own", nargs="*", default=[])
    ap.add_argument("--alias", nargs="*", default=[])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true")
    try:
        a = ap.parse_args()
    except SystemExit:
        sys.exit(2)

    olds = [pathlib.Path(p).resolve() for p in a.old]
    new = pathlib.Path(a.new).resolve()
    for d in [*olds, new]:
        if not d.is_dir():
            fail(f"папка не найдена: {d}")
        if not (d / "SKILL.md").exists():
            fail(f"в {d} нет SKILL.md — это не папка скилла")
    if a.own and len(olds) != 1:
        fail("--own задаётся для одного старого скилла: у каждого старого скилла своя ветка, "
             "проверь их отдельными запусками")

    norm = make_norm({d.name for d in olds} | set(a.alias))
    new_lines = content_lines(new, norm)
    if not new_lines:
        fail(f"в {new} нет содержательных строк markdown")
    new_blob = norm("\n".join(read(f) for f in md_files(new)))
    index = {}
    for idx, (_, _, _, n) in enumerate(new_lines):
        for k in range(len(n) - GRAM + 1):
            index.setdefault(n[k:k + GRAM], set()).add(idx)

    own_blob, own_rel = None, set()
    if a.own:
        own_files = [new / "SKILL.md"]
        for rel in a.own:
            p = new / rel
            if p.is_dir():
                own_files += md_files(p) if p != new else []
            elif p.is_file():
                own_files.append(p)
            else:
                fail(f"--own: в новом скилле нет пути {rel}")
        own_blob = norm("\n".join(read(f) for f in own_files))
        own_rel = {f.relative_to(new).as_posix() for f in own_files}

    report, need_review = [], 0
    for old in olds:
        lines = content_lines(old, norm)
        changed, lost, stray = [], [], []
        for rel, i, text, n in lines:
            if n in new_blob:
                if own_blob is not None and n not in own_blob:
                    stray.append({"file": rel, "line": i, "text": text})
                continue
            best, r = closest(n, new_lines, index)
            if best:
                changed.append({"file": rel, "line": i, "text": text,
                                "now": f"{best[0]}:{best[1]}", "ratio": round(r, 2)})
                if own_blob is not None and best[0] not in own_rel:
                    stray.append({"file": rel, "line": i, "text": text})
            else:
                lost.append({"file": rel, "line": i, "text": text})
        report.append({"old": old.name, "lines": len(lines), "changed": changed, "lost": lost,
                       "stray": stray, "files": other_files(old, new)})
        need_review += len({(x["file"], x["line"]) for x in changed + lost + stray})

    # обратное направление: что появилось в новом и чего не было ни в одном старом.
    # Правило «перенос без редактуры» нарушается именно так — текст переехал и заодно изменился.
    old_blob = "\n".join(norm("\n".join(read(f) for f in md_files(o))) for o in olds)
    added = [{"file": f, "line": i, "text": tx} for f, i, tx, n in new_lines if n not in old_blob]
    if a.strict:
        need_review += len(added)

    if a.json:
        print(json.dumps({"new": new.name, "skills": report, "added": added}, ensure_ascii=False, indent=1))
        sys.exit(1 if need_review else 0)

    for r in report:
        found = r["lines"] - len(r["changed"]) - len(r["lost"])
        pct = 100 * found / max(1, r["lines"])
        print("=" * 72)
        print(f"{r['old']} → {new.name}")
        print(f"  содержательных строк: {r['lines']} | найдено дословно: {found} ({pct:.1f}%) | "
              f"изменено: {len(r['changed'])} | не найдено: {len(r['lost'])}"
              + (f" | только вне своей ветки: {len(r['stray'])}" if own_blob is not None else ""))
        for title, key in (("НЕ НАЙДЕНО — потеря или осознанное удаление, решает человек", "lost"),
                           ("ИЗМЕНЕНО — в новом есть близкая строка", "changed"),
                           ("ТОЛЬКО ВНЕ СВОЕЙ ВЕТКИ — ветка этого не прочитает", "stray")):
            items = r[key]
            if not items:
                continue
            print(f"  {title}: {len(items)}")
            for x in items if a.all else items[:SHOW]:
                tail = f"  → {x['now']} ({x['ratio']:.0%})" if key == "changed" else ""
                print(f"    {x['file']}:{x['line']}: {x['text'][:110]}{tail}")
            if not a.all and len(items) > SHOW:
                print(f"    … и ещё {len(items) - SHOW}; полный список — с ключом --all")
        for rel, status in r["files"]:
            if status != "побайтово совпадает":
                print(f"  файл {rel}: {status}")
        same = sum(1 for _, s in r["files"] if s == "побайтово совпадает")
        if r["files"]:
            print(f"  не-markdown файлов: {len(r['files'])}, побайтово совпало: {same}")
    print("=" * 72)
    print(f"ДОБАВЛЕНО в {new.name} — нет ни в одном старом скилле: {len(added)}"
          + ("" if a.strict else " (без --strict на код возврата не влияет)"))
    for x in added if a.all else added[:SHOW]:
        print(f"    {x['file']}:{x['line']}: {x['text'][:110]}")
    if not a.all and len(added) > SHOW:
        print(f"    … и ещё {len(added) - SHOW}; полный список — с ключом --all")
    print("=" * 72)
    print(f"ИТОГО: строк для просмотра {need_review}"
          + ("" if need_review else " — всё содержание найдено дословно"))
    sys.exit(1 if need_review else 0)


if __name__ == "__main__":
    main()
