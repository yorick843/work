# Rule 26. ID registry and identifier integrity

26. **ID integrity.** Every issued requirement ID appears in the final document exactly once, with an explicit status. A requirement that changed status doesn't disappear from the document — it is shown with the new status.

    **Why.** IDs are issued during the interview, and the document is assembled at the end. In between, requirements are reclassified to AS-IS, move to constraints, go out of scope, are withdrawn by the stakeholder. Without a registry the fate of such an ID is restored from the agent's memory — and the longer the session, the more often it isn't. The defect grows where the document is already more complex.

    **Registry.** Keep it from the first issued ID in the transcript's «Состояние сессии» section, update at every checkpoint, include in the draft (rule 23):

    | ID | Блок | Статус | Где в финальном документе |
    |---|---|---|---|
    | BR-12 | 2 | действует | секция 6.2 |
    | BR-29 | 5 | вне периметра | секция 6.5 |
    | BR-33 | 7 | перенесён в ограничение | C-05 |
    | BR-18…BR-24 | 3–4 | переквалифицированы в AS-IS | секция 6.0 |

    **Allowed statuses:** `действует` · `переквалифицировано в AS-IS` · `перенесено в ограничение C-xx` · `перенесено в NFR-xx` · `вне периметра` · `отозвано стейкхолдером`.

    **Numbering.** Format — prefix and two-digit number: `G-01`, `BR-01`, `NFR-01`, `AC-01`, `C-01`, `R-01`, `OQ-01`, `M-01`; after 99 — three digits. Transcript turns are numbered without a hyphen (`R1`, `R23`) — the hyphen distinguishes risk `R-23` from a turn. Freed numbers are not reused. A gap in numbering is safer than two different requirements under one ID in different document versions: the document outlives the session and is read by people who weren't at the interview.

    **Requirement or constraint.** An external condition the product doesn't change or implement — a law, a contract, someone else's system, another team's decision — is a constraint `C-xx`. Behavior or property of the product itself, even if it stems from such a condition, is a requirement `BR-xx`: «ПИФы показываем только по согласию клиента» — BR, «договор с УК не разрешает показ паёв без согласия» — C, and the BR references the C. A new rule gets an ID in the same turn it was stated, not at assembly.

    **A status change is presented.** Reclassification, move and withdrawal are recorded as a line in the version log and shown at the consolidated review as a separate block below the main table. The stakeholder must see the status change at review, not discover it at proofreading.

    **Definition and reference.** An ID's definition is the table row where it sits in the first cell: G — in the goals table of section 2, BR — in the tables of section 6, NFR — in section 11, AC and M — in section 13 (M — in the monitoring subsection), C and R — in section 12, OQ — in section 15. A requirement with a status change is defined in the «Требования со сменой статуса» table of section 6, and its new location only references the former ID. A registry row, a mention in text and the «Покрывает» column are references. The brd-digest-* digest script uses the same sign: an ID in the first cell of two tables counts as a duplicate definition.

    **Check at assembly.** Reconciling the registry with the document is part of the step 6 self-check. A mismatch is an assembly defect, not a reason to reassign the number: find where the item ended up and put in a reference.

    **Limits.** The "exactly once, with an explicit status" rule applies to requirements (BR, NFR, AC). Open questions, risks and monitorings (`M-01`) live in their own tables with the ID in the first column and don't disappear from the document: a closed question stays as a row with a reference to the answer.
