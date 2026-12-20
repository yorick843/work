# Domain profiles

## Contents

- Universal core (always asked) («Универсальное ядро»)
- Profile А — Retail brokerage (Розничный брокеридж)
- Profile Б — Corporate / B2B products (Корпоративные / B2B-продукты)
- Profile В — Operational systems (back/middle office) (Операционные системы)
- Profile Г — Client service systems (Системы обслуживания клиентов)


The question bank (`question-bank.md`) is tuned for retail brokerage. Initiatives can be different — corporate products, internal systems. The profile sets the interview's **width** (which questions are relevant to the subject), rule 24 of SKILL.md sets its **depth** (how many blocks we go through).

The agent determines the profile itself from the pitch and presents it for confirmation: «Похоже на корпоративный продукт для юрлиц — беру профиль Б, поправьте, если не так». Profiles combine: a corporate product with an internal operator tool = Б + В; a CRM change for corporate clients = Б + Г.

---

## Universal core (always asked) («Универсальное ядро»)

Question bank blocks **1** (context and goals), **2** (users and roles), **5** (interface and presentation — if the initiative touches UI), **10** (constraints and risks), **11** (acceptance criteria) are domain-independent and are covered under any profile.

The profile **replaces** blocks **3–4** — scope and scenarios, where domains really differ — and **supplements** blocks **6–9**: these are always asked from the bank, and the profile's questions are added to them. A bank question irrelevant to the profile is skipped with confirmation (rule 24). Profile questions are tagged with a block number; a question tagged with a core block supplements that block. When profiles are combined, blocks 3–4 are the union of their questions.

---

## Profile А — Retail brokerage (Розничный брокеридж)

Investment apps, brokerage services for individuals, ИИС, trading interfaces.

Use `question-bank.md` as is: blocks 3–4 and 6–9 unchanged (accounts and instruments, trading scenarios, tariffs and taxes, retail regulation, exchange integrations, NFR).

---

## Profile Б — Corporate / B2B products (Корпоративные / B2B-продукты)

Programs for company employees, treasury services, products for legal entities where the end recipients of the service are often the client's employees.

**Scope** · block 3

Б.1. Какие активы или инструменты в обращении продукта? Публичные бумаги, непубличные доли, денежные расчёты?

Б.2. Кто контрагент по договору: юрлицо-клиент, его сотрудники/участники, обе стороны одновременно? Кто из них наш клиент в терминах брокерского обслуживания?

Б.3. Сколько программ/договоров одновременно может действовать у одного клиента? Может ли участник входить в несколько программ?

Б.4. Каков жизненный цикл программы: заведение → исполнение → закрытие? Что происходит с незавершёнными обязательствами при закрытии?

**Scenarios and data** · block 4

Б.5. Как данные попадают в систему: единый шаблон, который диктуем мы, или произвольные файлы клиента? Кто отвечает за качество данных на входе?

Б.6. Что валидирует система автоматически, а что остаётся содержательной проверкой человека? Где проходит эта граница?

Б.7. Как участники сопоставляются с существующими клиентами? По каким идентификаторам, что делать при неоднозначности и при отсутствии совпадения?

Б.8. Какие события исполнения предусмотрены: разовые, по графику, по наступлению условия? Кто их инициирует — система по расписанию или человек подтверждением?

Б.9. Как обрабатываются исключения: неполные комплекты документов, участники без счёта, отказы? Блокируется всё событие или только проблемная запись?

Б.10. Что происходит с необработанным остатком: переносится в следующий цикл, разбирается вручную, аннулируется?

**Two-sidedness** · block 4

Б.11. Какие действия выполняются на стороне клиента-юрлица, а какие на нашей? Где граница ответственности?

Б.12. Как клиент-юрлицо узнаёт о статусе: уведомления, кабинет, отчёты, менеджер? Коммуницируем ли мы с участниками напрямую или только через юрлицо?

**Monetization** · block 6

Б.13. Как продукт зарабатывает: плата с юрлица (подписка / за программу / за участника), комиссия за операции, или монетизация косвенная — через привлечение сотрудников клиента как розничных клиентов?

**Regulation and document flow** · block 7

Б.14. Какова договорная конструкция с юрлицом? Какие документы обязательны и какова их юридическая значимость (оригиналы, ЭДО, скан-копии)?

Б.15. Каковы налоговые последствия для участников и является ли компания или брокер налоговым агентом? `[требует валидации: комплаенс]`

---

## Profile В — Operational systems (back/middle office) (Операционные системы)

Tools for processing the flow of operations: reconciliations, order processing, depository operations, reporting. The central entity is the operation and its correctness.

В.1. Как процесс выглядит сегодня, пошагово? Кто и что делает руками? *(block 4)*

В.2. Какой объём операций в день/месяц и когда пики? Сколько сотрудников и сколько времени тратят сейчас? *(block 9)*

В.3. Что автоматизируем в первую очередь, а что осознанно оставляем ручным на этой итерации? *(block 3)*

В.4. Что делать с некорректными входными данными: отбраковка, карантин, ручной разбор? Кто разбирает? *(block 4)*

В.5. Как обрабатываются исключения и ручной хвост? Есть ли риск, что он вырастет вместе с объёмом? *(block 4)*

В.6. Какие сверки и контрольные точки обязательны? С чем сверяемся и с какой периодичностью? *(block 8)*

В.7. Какой аудиторский след нужен: кто, что, когда сделал; неизменяемость записей; сроки хранения? `[требует валидации: комплаенс]` *(block 7)*

В.8. Как разделяются полномочия: кто инициирует, кто подтверждает, кто может отменить? Нужен ли принцип четырёх глаз? *(block 7)*

В.9. Каковы SLA внутренних процессов: к какому времени операция должна быть обработана, что считается просрочкой? *(block 9)*

В.10. Что происходит при отказе смежной системы: очередь, ручной режим, остановка процесса? *(block 9)*

---

## Profile Г — Client service systems (Системы обслуживания клиентов)

Client-service CRM, branch manager workstation, support interfaces. The central entity is the client and serving them in the moment, often with the client present.

**Service context** · block 4

Г.1. Сотрудник работает с клиентом в реальном времени (отделение, телефон, чат) или асинхронно? Сколько обращений за смену?

Г.2. Сколько времени допустимо на одно обращение? Где сейчас теряется время?

**Client card**

Г.3. Какие данные о клиенте нужны сотруднику на одном экране без переходов, а какие достаточно открывать по клику? *(block 5)*

Г.4. Из каких систем собирается карточка? Что делать, если часть данных не подгрузилась? *(block 8)*

Г.5. Какие данные сотруднику видеть нельзя или можно только по обоснованию? `[требует валидации: комплаенс, ИБ]` *(block 7)*

**Scenarios** · block 4

Г.6. Как сотрудник находит и идентифицирует клиента? По каким атрибутам поиск, как подтверждается личность?

Г.7. Какие типы обращений в периметре? Какие из них должны решаться за один контакт?

Г.8. Какие действия сотрудник выполняет от имени клиента и с каким подтверждением (согласие, код, подпись)? `[требует валидации: комплаенс, ИБ]`

Г.9. Как фиксируется результат обращения? Обязательны ли структурированные причины/темы для аналитики?

Г.10. Как обращение передаётся другому сотруднику или на другую линию? Что видит принимающий?

**Rights and oversight** · block 7

Г.11. Как разграничен доступ между линиями, офисами, регионами? Может ли сотрудник открыть карточку любого клиента?

Г.12. Логируются ли просмотры персональных данных и кто это контролирует? `[требует валидации: ИБ]`

Г.13. Какой контроль нужен руководителю: мониторинг, выборочная проверка, отчёты по сотрудникам?

**Knowledge and quality** · block 4

Г.14. Нужны ли скрипты, подсказки, next-best-action? Кто отвечает за их актуальность?

Г.15. Как обеспечивается актуальность продуктовых условий на экране сотрудника (тарифы, ставки, ограничения)?

**Integrations and metrics**

Г.16. Какие системы-источники задействованы и как ведёт себя интерфейс при недоступности одной из них? Может ли сотрудник обслужить клиента в деградированном режиме? *(block 8)*

Г.17. Какие метрики улучшаем: время обслуживания, доля решённых с первого контакта, удовлетворённость, нагрузка на сотрудника? *(block 1)*
