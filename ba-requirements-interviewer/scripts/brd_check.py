#!/usr/bin/env python3
"""Проверка BRD перед выдачей — детерминированная часть «Проверки перед выдачей».

  python3 brd_check.py <brd.md> [--transcript <transcript.md>] [--json]
  python3 brd_check.py --bank <папка скилла>

Что проверяется в BRD:
  ID      каждый ID определён ровно один раз (строка таблицы с ID в первой ячейке,
          таблицы-реестры не считаются); упомянутые ID определены
  теги    колонка «Достоверность» — только теги закрытого словаря правила 7,
          роли валидации — из закрытого списка
  секции  пустой раздел без причины («—», шаблонные {заглушки}, пусто)
  DoR     доля `[подтверждено]` среди BR не ниже 70%, доля must не выше 60%
  цели    BR без цели G-xx и без пометки «без трассировки»; цель без BR
  AC      каждый must-BR покрыт хотя бы одним AC (колонка «Покрывает»)
  M       критичный мониторинг («первый релиз») ссылается на must-BR, поля заполнены
  R       с --transcript: каждая реплика R{N} из колонки «Источник» есть в транскрипте

--bank: число вопросов в банке совпадает с числом, названным в SKILL.md и README.md.

Только стандартная библиотека. Коды выхода: 0 — ошибок нет (предупреждения
возможны), 1 — есть ошибки, 2 — неверный вызов. Проверки по смыслу (верно ли
требование передаёт ответ) скрипт не делает — их делает агент по транскрипту.
"""
import argparse
import json
import re
import sys
from pathlib import Path

PREFIXES = ("G", "BR", "NFR", "AC", "C", "R", "OQ", "M")
ID_RE = re.compile(r"\b(?:%s)-\d{2,3}\b" % "|".join(PREFIXES))
DEF_RE = re.compile(r"^(?:%s)-\d{2,3}$" % "|".join(PREFIXES))
RANGE_RE = re.compile(r"\b(%s)-(\d{2,3})\s*(?:…|\.\.|–|—)\s*(?:(?:%s)-)?(\d{2,3})\b"
                      % ("|".join(PREFIXES), "|".join(PREFIXES)))
REGISTRY_HEADERS = ("где в ", "где определён")
ROLES = ["комплаенс", "юристы", "ИБ", "архитектура", "операции"]
TAG_FIXED = {"[подтверждено]", "[гипотеза]", "[зафиксировано под ответственность стейкхолдера]",
             "[AS-IS]", "[TO-BE]"}
TAG_RE = re.compile(r"\[[^\[\]]+\]")
REPLY_RE = re.compile(r"\bR(\d{1,4})\b")
PLACEHOLDER_RE = re.compile(r"^\{[^}]*\}$")


def read(path):
    p = Path(path)
    if not p.is_file():
        print(f"[ОШИБКА] файл не найден: {path}", file=sys.stderr)
        sys.exit(2)
    return p.read_text(encoding="utf-8", errors="replace")


def cells_of(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def clean(t):
    return re.sub(r"\s+", " ", t.replace("`", "")).strip().strip("*")


def is_sep(line):
    return bool(re.match(r"^\s*\|?\s*:?-{2,}", line)) and set(line.strip()) <= set("|-: ")


def tables(text):
    """Строки таблиц: (раздел, заголовок, ячейки, номер строки)."""
    rows, section, header = [], "(шапка)", []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        h = re.match(r"^(#{1,6})\s+(.*)$", line)
        if h:
            section, header = clean(h.group(2)), []
            continue
        if not line.lstrip().startswith("|"):
            header = []
            continue
        if is_sep(line):
            continue
        cells = cells_of(line)
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if is_sep(nxt):
            header = [clean(c).lower() for c in cells]
            continue
        rows.append((section, header, cells, i + 1))
    return rows


def col(header, cells, *names):
    for j, h in enumerate(header):
        if any(h.startswith(n) for n in names) and j < len(cells):
            return cells[j]
    return ""


def expand_ranges(text):
    out = set()
    for p, a, b in RANGE_RE.findall(text):
        for n in range(int(a), int(b) + 1):
            out.add(f"{p}-{n:02d}")
    return out


def check_brd(text, transcript=None):
    errors, warns = [], []
    rows = tables(text)
    defs, items, all_defs = {}, {}, []
    for section, header, cells, ln in rows:
        if any(h.startswith(REGISTRY_HEADERS) for h in header):
            continue
        first = clean(cells[0]) if cells else ""
        if DEF_RE.match(first):
            defs.setdefault(first, []).append(ln)
            items.setdefault(first, (section, header, cells, ln))
            all_defs.append((first, section, header, cells, ln))
    for rid, lns in sorted(defs.items()):
        if len(lns) > 1:
            errors.append(f"{rid} определён {len(lns)} раза (строки {', '.join(map(str, lns))})")
    mentioned = set(ID_RE.findall(text)) | expand_ranges(text)
    for rid in sorted(mentioned - set(defs)):
        errors.append(f"{rid} упомянут, но нигде не определён")

    # теги
    for rid, section, header, cells, ln in all_defs:
        val = col(header, cells, "достоверность")
        for tag in TAG_RE.findall(val):
            if tag in TAG_FIXED:
                continue
            m = re.match(r"^\[требует (кросс-)?валидации: (.+)\]$", tag)
            if not m:
                errors.append(f"{rid}: тег {tag} не из словаря правила 7 (строка {ln})")
                continue
            if not m.group(1):
                roles = [r.strip() for r in m.group(2).split(",")]
                bad = [r for r in roles if r not in ROLES]
                if bad:
                    errors.append(f"{rid}: роль {', '.join(bad)} не из списка {', '.join(ROLES)} (строка {ln})")
                elif roles != sorted(roles, key=ROLES.index):
                    warns.append(f"{rid}: роли в теге не в порядке словаря (строка {ln})")

    # пустые разделы
    lines = text.splitlines()
    heads = [(i, len(m.group(1)), clean(m.group(2))) for i, l in enumerate(lines)
             for m in [re.match(r"^(#{1,6})\s+(.*)$", l)] if m]
    for k, (i, lvl, name) in enumerate(heads):
        end = next((j for j, l2, _ in heads[k + 1:] if l2 <= lvl), len(lines))
        nested = any(i < j < end for j, _, _ in heads[k + 1:])
        body = [l.strip() for l in lines[i + 1:end] if l.strip()]
        if nested:
            continue
        meaningful = [l for l in body if l not in ("—", "-", "–") and not PLACEHOLDER_RE.match(l)]
        if not meaningful:
            warns.append(f"раздел «{name}» пуст или без причины")

    # BR: DoR, цели, AC
    brs = {k: v for k, v in items.items() if k.startswith("BR-")}
    status_rows = {k for k, (s, *_ ) in brs.items() if "сменой статуса" in s.lower()}
    active = {k: v for k, v in brs.items() if k not in status_rows}
    if active:
        conf = sum("[подтверждено]" in col(h, c, "достоверность") for _, h, c, _ in active.values())
        must = {k for k, (_, h, c, _) in active.items() if col(h, c, "приоритет").lower().startswith("must")}
        share_conf, share_must = conf / len(active), len(must) / len(active)
        if share_conf < 0.7:
            warns.append(f"DoR: подтверждено {share_conf:.0%} BR (порог 70%)")
        if share_must > 0.6:
            warns.append(f"DoR: must {share_must:.0%} BR (порог 60%)")
        goals = {k for k in items if k.startswith("G-")}
        used_goals = set()
        for k, (_, h, c, _) in active.items():
            tr = col(h, c, "трассировка")
            g = set(re.findall(r"\bG-\d{2,3}\b", tr))
            used_goals |= g
            if goals and not g and "без трассировки" not in tr.lower():
                warns.append(f"{k}: нет трассировки к цели G-xx")
        for g in sorted(goals - used_goals):
            warns.append(f"{g}: пустая цель — ни одно BR на неё не ссылается")
        covered = set()
        for k, (_, h, c, _) in items.items():
            if k.startswith("AC-"):
                covered |= set(ID_RE.findall(col(h, c, "покрывает")))
        acs = [k for k in items if k.startswith("AC-")]
        if acs:
            for k in sorted(must - covered):
                errors.append(f"{k}: must-требование не покрыто ни одним AC")

    # мониторинг
    for k, (_, h, c, ln) in items.items():
        if not k.startswith("M-"):
            continue
        stage = col(h, c, "этап").lower()
        if "первый" in stage:
            refs = set(re.findall(r"\bBR-\d{2,3}\b", col(h, c, "требование")))
            if not refs:
                errors.append(f"{k}: критичный мониторинг без BR")
            for r in refs:
                if r in brs and not col(brs[r][1], brs[r][2], "приоритет").lower().startswith("must"):
                    errors.append(f"{k}: {r} не must")
            for name in ("на каких данных", "отклонение", "реакция", "кто реагирует"):
                v = clean(col(h, c, name))
                if v in ("", "—", "-") or PLACEHOLDER_RE.match(v):
                    warns.append(f"{k}: не заполнено поле «{name}» (нужна ссылка на OQ)")

    # реплики
    if transcript is not None:
        have = set(REPLY_RE.findall(transcript))
        for k, (_, h, c, ln) in items.items():
            src = col(h, c, "источник")
            for n in REPLY_RE.findall(src):
                if n not in have:
                    errors.append(f"{k}: реплика R{n} из «Источника» не найдена в транскрипте")
    stats = {p: sum(1 for k in items if k.startswith(p + "-")) for p in PREFIXES}
    return errors, warns, stats


def check_bank(skill):
    errors = []
    bank = read(Path(skill) / "references" / "question-bank.md")
    n = len(re.findall(r"(?m)^\d{1,2}\.\d{1,2}\. ", bank))
    for f in ("SKILL.md", "README.md", "references/question-bank.md"):
        p = Path(skill) / f
        if not p.exists():
            continue
        for m in re.finditer(r"(\d{2,3}) вопрос", p.read_text(encoding="utf-8")):
            if int(m.group(1)) != n:
                errors.append(f"{f}: названо {m.group(1)} вопросов, в банке {n}")
    return errors, n


def main():
    ap = argparse.ArgumentParser(description="Проверка BRD перед выдачей")
    ap.add_argument("brd", nargs="?")
    ap.add_argument("--transcript")
    ap.add_argument("--bank", metavar="SKILL_DIR")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.bank:
        errors, n = check_bank(a.bank)
        print(f"Вопросов в банке: {n}")
        for e in errors:
            print(f"[ОШИБКА] {e}")
        sys.exit(1 if errors else 0)
    if not a.brd:
        ap.error("нужен путь к BRD или --bank")
    text = read(a.brd)
    tr = read(a.transcript) if a.transcript else None
    errors, warns, stats = check_brd(text, tr)
    if a.json:
        print(json.dumps({"errors": errors, "warnings": warns, "ids": stats}, ensure_ascii=False, indent=2))
    else:
        print("ID: " + ", ".join(f"{p} — {n}" for p, n in stats.items() if n))
        for e in errors:
            print(f"[ОШИБКА] {e}")
        for w in warns:
            print(f"[ВНИМАНИЕ] {w}")
        print(f"Итого: ошибок {len(errors)}, предупреждений {len(warns)}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
