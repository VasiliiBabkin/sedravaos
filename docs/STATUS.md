# Development status and synchronization checklist

2026-12-01 — R5-005 plus SR-006A/SR-007A and LDOC-OS-001C evidence snapshot. Constitution P01–P13 is unchanged.

| Track | State | Next |
|---|---|---|
| R0 research | Open; bounded models tested | independent review, deeper related work and baselines |
| R1/R2/R3 prototype | Embedded SQLite and scoped authority; 231 cumulative completed groups/tests (including negative reproductions); 153 kernel groups and 7 stress phases last passed in R4-012 | branches, typed errors, migration review, resource budgets |
| R4 runtime/effects | Local UID broker, fixed sandbox, durable receipts, SDR1, synthetic effect ledger and restricted monotone confidentiality and v5 compatibility gate and permanent mediated-copy provenance tested; general launcher and real effects pending | observer profile tested; earlier mediated-copy counterexample closed; ordinary metadata leakage and arbitrary derivation remain; paired broker optimization tested; R5-003 separated non-root HTTP frontend and real browser verified; secure durable-client lifecycle and effect reconciliation |
| Sedrava | Native two-app GUI, two-field transfer and typed note; L-DOC native preview, v5 transport, independent store and v6 document broker: 11 integration +6 unit groups PASS | migration design, allocator, durable journal, broker fault/stress, R5-006 graphical note and manager |
| Storage Research | SR-001–003 39 initial trials; SR-003B 42 branch/linear trials, 331497 combined version/payload checks, no layout selected | SR-004A retention, SR-005A receipt lifecycle, SR-006A 1024 paired broker operations and SR-007A 16 group-commit trials / 2048 writes PASS; next SR-008 controlled storage faults, native grouping/batch reads and equivalent security |
| Hardware | x86-64 Linux host tested; bootable OS not implemented | QEMU/bare-metal experiments only after relevant gates |
| Book | Draft chapters 1, 2, 3, 4, 5, 7, 8, 10; accessible narrative with deeper technical sections | maintain status and citations, expand chapters with evidence |
| Public lab | Browser simulations and source snapshots | keep report and metrics synchronized; real engine lab only with separate isolation |
| Infrastructure | GitHub canonical, VDS isolated tests, persistent Rust/Cargo 1.90 and pinned runtime cache, Forgejo available but not yet used as mirror | verify mirror credentials/permissions before setup |
| Release | No production OS or certification; license decision pending | explicit owner license decision, independently reviewed release gate |

Every major increment: (1) cite constitution and hypothesis; (2) preserve exact source/test results and failures, run regression and stress gate; (3) update README, relevant specification/status, book, and report; (4) rebuild library snapshots and lab metrics, validate source hashes and public HTTPS assets; (5) document actual scope, blockers and remaining gaps. Do not equate simulation with OS execution. Do not expose experimental CLI to the web. No unsafe production deployment or hidden telemetry.

[Latest document report](experiments/LDOC-OS-001C.md) · [Profiling](experiments/SR-006A.md) · [Grouping](experiments/SR-007A.md) · [Constitution](../CONSTITUTION.md) · [Laboratory](https://os.virtreal.ru/) · [Manuscript](../book/README.md)

## Координация экосистемы (решение владельца, 30.11.2026)

После каждого этапа явно сообщать владельцу, требуется ли развитие смежного продукта. Если требуется, выделять отдельный статус «НУЖНО РАЗВИТИЕ: <проект>» с конкретным недостающим механизмом, причиной, минимальным контрактом и проверкой готовности. Не менять смежные репозитории молча и не вводить обязательные зависимости ради единого бренда.

- Sedrava: необходимость изменения языка возникает, когда существующий runtime/API не обеспечивает типизированные объектные привязки, безопасное исполнение, нужные интерфейсы или явные эффекты без обходов. R5-004 использовал существующие многострочные действия; изменения языка не требуются. Раньше расширения синтаксиса проверять, достаточно ли адаптера/SDK.
- SedravaSQL: переход к сравнительному исследованию хранилища после стабильного контракта объекта/версии/транзакции/полномочия и воспроизводимого baseline SQLite; требуются доказательства эквивалентности, миграции и восстановления. Не подключать в ядро без сравнительной проверки. Сейчас не блокирует ОС.
- Sedravarch: вернуться к исследованию при появлении конкретного класса данных и проверяемой новой гипотезы либо необходимости надёжного архива резервных копий; сначала сравнить с подходящими специализированными средствами, не заявлять преимущество заранее. Сейчас не блокирует ОС.
- Sedraweb: вернуться при наличии устойчивого гостевого интерфейса, контролируемых сетевых эффектов, изоляции веб-содержимого и ясного объёма браузерного проекта. Текущий Chromium — испытательный инструмент, не наш движок. Сейчас не блокирует ОС.
- Офисные приложения: начинать с реального редактора, когда доступны текстовые объекты, редактирование, история, сохранение и переносимый экспорт. Программы на Sedrava — предпочтительное направление, не основание для исключений безопасности.

Эти условия — инженерные точки принятия решения, а не автоматическое обязательство переписывать готовые компоненты. Конституция P01–P13 не изменена.

### НУЖНО РАЗВИТИЕ: Sedrava (R5-005)

Подтверждено ограничение MAX_TEXT_SCALARS=1024 в закреплённом runtime e467694. Для заметок достаточно; для полноценных документов нужна модель большого текста с ограниченными ресурсами, редактированием частей, Unicode, безопасным экспортом/импортом и совместимостью с объектным API. Предлагается сравнительно проверить сегментированный документ и другие подходы, прежде чем менять синтаксис или предел Text. Критерии: воспроизводимая работа с документом существенно длиннее 1024 кодовых точек, сохранение/чтение без потерь, атомарность редактирования и отказ при превышении бюджета. Сначала отдельная ветка развития языка, не молчаливое изменение в ОС. R5-006 короткие заметки и менеджер привязанных объектов не блокированы. SedravaSQL, Sedravarch, Sedraweb пока не требуются.

### Storage Research и L-DOC: обновление 30.11.2026

[Программа SR](STORAGE-RESEARCH.md) начата: [39 сравнительных прогонов](experiments/SR-001-003.md), исходное ядро и четыре изолированные модели; линейный индекс оказался наиболее компактным в этом опыте. Окончательный выбор не сделан. Следующие сравнения должны учитывать ветвление, действующие полномочия, миграцию и одинаковую семантику.

Поступил кандидат L-DOC 1aea87cafd35e9239832068dbc0e95c7bc01054a. [Реальный транспортный опыт](experiments/LDOC-OS-001-PREFLIGHT.md) подтвердил передачу 1 МиБ многоязычного документа и предельного пакета 32 объектов. Текущий v5 не поддерживает scoped create-only, immutable segments, manifest version CAS или отдельный receipt inquiry; эти пробелы не обходятся предварительным созданием объектов в рабочей архитектуре. Нужен отдельный кандидат ОС. Неизменённый v5 остаётся эталоном. Полная интеграция Rust DocumentStore ещё не выполнена. Для ближайшего шага новое изменение языка не требуется; SedravaSQL, Sedravarch и Sedraweb пока не блокируют работу. Предыдущий счётчик 231 сохраняется как исторический, новые группы и прогоны учитываются отдельно.

### SR-003B / LDOC-OS-001A

Новый [исследовательский отчёт о ветвлении](experiments/SR-003B.md): 42 прогона, дельты по предкам, checkpoint32, страничные деревья и реальный v5. Отдельный [Rust-кандидат](experiments/LDOC-OS-001A.md) реализует DocumentStore на реальном SQLite, 10/10 групп; v5 56/56 выбранных повторных проверок. В отдельной схеме отсутствуют общий объектный граф v5, его confidentiality/provenance, делегирование, guest ABI, миграция и защита от физического отката. Результаты не означают завершения интеграции с основным ядром. Следующий шаг — кандидат ядра, ограниченные документные полномочия и безопасный ABI; по SR — глубокое ветвление и жизненный цикл истории. Sedrava/SQL/архиватор/браузер сейчас не блокируют. Старый счётчик 231 сохраняется; исследования и новые группы учитываются отдельно.

### SR-004A / LDOC-OS-001B

Реальный native DocumentStore через SDR1 и v6-кандидат: 11/11 новых интеграционных групп, 6/6 unit, 81/81 выбранных регрессионных групп (включая адаптированный отказ миграции), двусторонний отказ реальных v5/v6 без изменения файлов. Изначальный тест hardening остановился на ожидаемой версии 5, исправлен только номер схемы; миграция не реализована. Основное ядро v5 не изменено. [Отчёт](experiments/LDOC-OS-001B.md). [SR-004A](experiments/SR-004A.md): отдельный опыт удаления 229 состояний, сохранение 12 и квитанций, компакция 440→244 КиБ, процессные аварии до/после COMMIT. Политика примерная, не принята по умолчанию, физическое удаление не доказано. Следующий приоритет: SR-005 компактный жизненный цикл квитанций, безопасный протокол миграции и генерация IDs, реальные аварии нового брокера. Sedrava, SedravaSQL, Sedravarch, Sedraweb пока не блокируют. Конституция неизменна. Старый счётчик 231 сохраняется; новые группы отдельно.

### SR-005A / LDOC-OS-001C

[SR-005A](experiments/SR-005A.md): отдельный SQLite-опыт 8192 новых подтверждённых операций, максимум 17 квитанций одновременно, 13 групп включая 4 SIGKILL. Подробности удаляются только после явного ACK, граница последовательности сохраняется; старые ID не исполняются. Не новая реализация WRITE_ONCE и не ограничение общего объёма истории. [LDOC-OS-001C](experiments/LDOC-OS-001C.md): копирующая офлайн-миграция 5/5, настоящий брокер v6 SIGKILL до/после COMMIT 2/2 и повтор 11/11. Основная ветка v5 неизменна, автоматическое переключение и обратная миграция не реализованы. Следующее: SR-006 профилирование; протокол последовательностей с текущими правами и устойчивым журналом клиента; crash/scale миграции, allocator. Смежные проекты пока не блокируют. Конституция сохранена. Старый счётчик 231 не изменён.

### SR-006A / SR-007A

Реальный v5-брокер: 1024 операции с инструментированной и обычной сборками; измерены фактические вызовы fsync/fdatasync. При 1024 объектах обычное чтение p50 1,9773 мс, запись 11,4117 мс; синхронизация — медиана 43,78% от инструментированного времени записи. Первичная гипотеза 80% не подтверждена. Изолированная группировка на схеме v5: 16 прогонов, 2048 записей, четыре SIGKILL до/после COMMIT в DELETE/EXTRA и WAL/FULL, индивидуальная авторизация и квитанции. Это не готовый API брокера, не выбор режима SQLite и не гарантия при потере питания. Следующий рубеж — SR-008. Отдельно требуется native scheduler с ограничениями времени ожидания, batch read, durable client journal, полноценная миграция и эквивалентное сравнение хранилищ. Sedrava, SedravaSQL, Sedravarch, Sedraweb пока не блокируют. Конституция и главное ядро неизменны; старый счётчик 231 сохраняется. [SR-006A](experiments/SR-006A.md) · [SR-007A](experiments/SR-007A.md).
