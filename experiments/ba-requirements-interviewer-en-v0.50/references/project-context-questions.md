# Starting project questions

These are not BA questions, but their answers determine project attribution and go into the header of the output document.

**When to ask.** PQ-1 and PQ-2 — in block 1, after the participant-map questions (1.5–1.7; for a small feature — 1.5), once it is known whose units and which teams are involved. PQ-3 — in step 6, before the document is issued. Do not open the session with administrative questions and do not ask about attribution before the map is collected: before it, the stakeholder answers from their own affiliation or by habit, not from the project's affiliation. An error here is invisible in the moment and surfaces later, when the header is already in the draft.

If the pitch or pre-read already names the legal entity or KPI — do not ask again: prefill and present for confirmation together with the participant map.

Format: each question is presented as a list of options + free input («другое: …»). If the environment allows interactive options (buttons) — use them; if not — show a numbered list and ask to pick a number or enter their own option.

---

## PQ-1. Legal entity

**Question:** В рамках какого юрлица выполняется проект?

Options:
1. Красное юрлицо
2. Фиолетовое юрлицо
3. Оба (Красное + Фиолетовое юрлицо)
4. Другое: {свободный ввод}

**Logic:** the answer determines the option set in PQ-2. If the answer is «оба» — ask PQ-2 separately for each legal entity. The answer goes into the document header, field «Юрлицо».

## PQ-2. Corporate KPI / regulation

**Question:** На выполнение каких корпоративных KPI или регуляторных требований направлен проект? (можно выбрать несколько)

Options for **Красного юрлица**:
1. Чистая прибыль
2. AUM
3. Активные клиенты
4. Регуляторное требование: {указать нормативный источник}
5. Другое: {свободный ввод}

Options for **Фиолетового юрлица**:
1. AUM
2. Опер-доход core
3. Опер-доход OTC
4. Регуляторное требование: {указать нормативный источник}
5. Другое: {свободный ввод}

**Logic:** multiple choice. If regulation is chosen — clarify the source and deadline, mark `[требует валидации: комплаенс]` if the stakeholder did not name the exact act. The answer goes into the header, field «Целевые KPI / регуляторика», and must be consistent with block 1 of the question bank (goals and metrics) — on mismatch, record the contradiction.

## Attribution check against the participant map («Проверка атрибуции по карте участников»)

Before recording the answer, check it against the map: the sponsor, approvers and delivery teams must belong to the named legal entity. Present a mismatch immediately, in one line: «проект записан на {X}, но решение по налогу принимало {Y} — какое юрлицо ставим в шапку?»

Changing the legal entity after it is recorded is not a minor edit: revise the PQ-2 option set, check already collected requirements for traceability to the previous entity's KPI, add a line to the version log.

## PQ-3. PPM budget code and КР subsection

**Question (two-part, ask sequentially):**
1. Какой код бюджета PPM у проекта?
   - {свободный ввод}
   - «Кода ещё нет / не знаю» → record an open question with an owner (usually the project manager / financial controller) and mark the document «атрибуция не завершена».
2. К какому подразделу КР (ключевой результат) относится проект?
   - {свободный ввод}
   - «Не определён» → open question likewise.

**Logic:** both values go into the document header (fields «Код бюджета PPM», «Подраздел КР») and into the commit name when saving to git.

---

## Transition rule («Правило перехода»)

The interview starts with block 1; attribution is closed within it, after the participant-map questions and **before the first interim draft** (rule 23). A draft with an empty «Юрлицо» field may be issued, with a wrong one — not: an empty field is visible, a wrong one is not. Either an answer or a recorded open question is enough. PQ-3 never blocks the interview: it is asked before issuing, «не знаю» = open question + mark «атрибуция не завершена».
