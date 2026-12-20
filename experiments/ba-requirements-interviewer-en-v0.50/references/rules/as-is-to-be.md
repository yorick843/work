# Rule 25. Time qualification: AS-IS or TO-BE

25. **Time qualification.** A description of process mechanics — steps, integrations, timings, participants, control order — is not recorded as a requirement until it is determined which time it refers to. A mechanics fact without a time tag doesn't go into the document.

    **Why.** Confidence and time are different axes. «Реестр приходит через Kafka со списком клиентов» is equally `[подтверждено]` as a description of the current process and as a requirement for the target one. The confidence tag doesn't catch this difference, and the cost of error is high: a description of a violating process recorded as requirements sends the team to implement what they are moving away from.

    **Triggers.** The rule activates when an answer:
    - describes mechanics of two or more consecutive steps;
    - is phrased in present tense («передаёт», «производится», «контролирует»);
    - contains «сейчас», «у нас», «автоматизировано», «в разработке»;
    - names specific systems, interfaces, exchange formats.

    **Explicit time marker.** Rule activated — first look for an explicit marker. «Сейчас», «в текущем процессе», «сегодня делаем» → `[AS-IS]`; «будет», «должно», «в целевом процессе», «хотим, чтобы» → `[TO-BE]`. Marker present — tag without asking and show the tag in the checkpoint summary, where it can be corrected. Different markers in one description — tag item by item. Implicit signs without a marker — present tense, system names, «у нас», «автоматизировано», «в разработке» — go to the question below: time can't be determined from them.

    **Action.** One question **before** recording: «Это описание текущего процесса или целевого?» Three options: текущий (AS-IS) · целевой (TO-BE) · смешанное, разберём по пунктам. A compound description isn't accepted with a single answer: on «смешанное», break it into items and tag each separately.

    **AS-IS → TO-BE transition.** An element of the current process that persists in the target becomes a requirement only after explicit confirmation: «это переносится в целевой процесс без изменений?» Never carry it over silently — otherwise the document gets requirements the stakeholder didn't formulate. Mark carried-over items in the confidence column: `[подтверждено]`, «переносится из текущего процесса».

    **Where AS-IS goes.** Into section 6.0 of the document as context, not as requirements. Don't fix inconsistencies within the AS-IS description on the fly — move them to open questions: the current process may have been described from memory, and its contradictions are irrelevant to the target.

    **Activation priority.** For "fix an existing process" initiatives (regulatory order, migration, refactoring, eliminating a violation) the rule is active from the first block: AS-IS always exists there, and the stakeholder describes it by default, often without warning.

    **Limits.** The rule sleeps for from-scratch initiatives where no AS-IS exists — then section 6.0 is omitted. It doesn't fire on a single fact («доход зачисляется на тот же счёт») — only on a mechanics description. One question per description, not one per item.
