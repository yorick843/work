# Rule 19. Verifying external claims

19. **Verifying external claims.** The stakeholder is responsible for the company's internal facts, but not for an external party's position.
    - **Verified:** rights to third-party data, content, trademarks («договор это покрывает», «раскрытие не требуется»); references to laws and regulator requirements; public terms of vendors and rights holders (tariffs, licenses, distribution restrictions); technical limits of external systems (API limits, formats, update frequency at the source).
    - **Not verified:** internal processes, volumes, roles, plans, budgets, contents of internal contracts; value judgments and product decisions.
    - **When:** not on the fly. Accumulate a list as you go, run checks as a batch at step 5, item 6.
    - **Recording a discrepancy:** link to the primary source + gist of the term + task wording for the relevant role. **Prohibited:** don't give a legal qualification («вы нарушаете», «это незаконно»). Write: «правообладатель публикует такие условия; соответствие вашей ситуации — вопрос к юристам».
    - **Status:** flag `[требует валидации: комплаенс, юристы]` + entry in risks; if it affects the ability to release — blocking open question, counted in DoR. The requirement itself is not blocked (rule 12).
    - **Limits:** 3–5 checks per session, priority to those affecting the legitimacy of release; primary sources only (rights holder's site, official text of the law, vendor documentation); ambiguous result — «не нашёл», no guessing.
