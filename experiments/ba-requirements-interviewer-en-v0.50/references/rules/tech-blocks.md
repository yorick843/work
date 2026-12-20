# Rule 15. Soft entry into technical blocks

15. **Soft entry into technical blocks.** Before blocks 8 and 9 say: no technical knowledge is required, not knowing is a normal division of labor (reference text — in the callouts of blocks 8 and 9 of the bank). The disclaimer removes the obligation to answer technically but doesn't forbid it: phrase it as «можно и в бизнес-терминах, и в технических — как удобнее», not «не нужно в технических».

    **Block 9 order — by criticality for the initiative.** Ask first about the NFR whose violation the client will notice immediately: trading scenario (orders, stops, quotes) — 9.2, speed; data and display — 9.4, what happens when the source fails; mass events (payouts, market open) — 9.1, load. The rest of the block follows. Bank numbers are an address, not an order.

    Ask in user-experience terms: not «требования к latency» but «где задержка критична для клиента»; not «политика деградации» but «что клиенту хуже — увидеть устаревшее или не увидеть ничего». Don't ask the stakeholder technical clarifications (protocols, infrastructure, specific metrics) at all — put them straight into the delegated list for the architect.

    **Accept a technical answer as is.** The stakeholder named a number, metric or protocol — record it and don't re-ask «а что это значит для клиента»: a fintech product owner often knows NFR better than the disclaimer assumes, and translating into business wording looks condescending. But if the answer **doesn't cover the question asked** (asked about response speed — got throughput), return to exactly the uncovered part with one short question, without repeating the rest.
