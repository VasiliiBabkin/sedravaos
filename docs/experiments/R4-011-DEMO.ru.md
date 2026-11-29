# Практический опыт: счётчик Sedrava в SedravaOS

29 ноября 2026 года. Это протокол реального исполнения на Linux VDS, а не браузерная симуляция и не самостоятельная загрузка ОС.

## Программа

```text
app "SedravaOS Counter"
state count = 0
action increment: count = count + 1
action decrement: count = count - 1
action reset: count = 0
rule count >= 0
```

Полный исходник (включая тесты и декларацию экрана): [counter.sdr](../../integration/sedrava/counter.sdr). Исполнение использует настоящий парсер и transition из sedrava-core 0.12.0-alpha.5, адаптер SDR1 и объектное ядро v5. Экран пока не рендерится: опыт консольный.

## Фактический вывод испытательного сценария

Из Gateway job job_01M8M96X3M00HZG6JWSY1D779V (exit 0). Приведён полный вывод нового адаптера и его проверок, без служебных хешей.

```text
STATE generation=1 count=0
STATE generation=1 count=0
PASS Sedrava invariant rejects decrement at zero
COMMITTED|2|1
STATE generation=2 count=1
STATE generation=2 count=1
PASS normal real program and exact replay
STATE generation=2 count=1
PASS slot cannot be overwritten
SIGKILL after DURABLE_PENDING
STATE generation=2 count=1
STATE generation=3 count=2
PASS process death before send recovered once
SIGKILL after SERVER_CONFIRMED
STATE generation=4 count=3
STATE generation=4 count=3
PASS client and broker restart no double increment
SIGKILL after DURABLE_PENDING
STATE generation=5 count=7
PASS stale pending action not recomputed
SIGKILL after DURABLE_PENDING
STATE generation=5 count=7
PASS revocation blocks recovery
PASS partial journal quarantined
PASS symlink refused
PASS nonprivate slot refused
PASS receipt count and integrity
11 groups PASS
```

Значение 7 устанавливает доверенный тестовый оператор для моделирования конкурентного изменения. Прежний незавершённый запрос не вычисляется заново и не перезаписывает новое значение. SIGKILL после SERVER_CONFIRMED означает, что клиент получил ответ ядра, но завершён до вывода подтверждения пользователю.

## Как повторить на Linux

Нужны git, Python 3, Rust/Cargo 1.90.0 (или совместимый инструмент), компилятор C и системная библиотека SQLite для ядра. Работайте в отдельном временном каталоге; сборки и тесты используют только искусственные данные.

```bash
git clone https://github.com/VasiliiBabkin/sedravaos.git
git -C sedravaos checkout e12fac71d370bc705e077568d17ae1f766eda8fd
git clone https://github.com/VasiliiBabkin/sedrava.git
git -C sedrava checkout e467694b13bad1139e97ba754b5942801736669c
mkdir -p sedrava/rust/sedrava-core/examples
cp sedravaos/integration/sedrava/counter.sdr sedrava/rust/sedrava-core/examples/
cp sedravaos/integration/sedrava/durable_adapter.rs \
  sedrava/rust/sedrava-core/examples/sedra_os_durable.rs
cargo +1.90.0 test --locked --manifest-path sedrava/rust/Cargo.toml \
  --example sedra_os_durable
cargo +1.90.0 build --locked --manifest-path sedrava/rust/Cargo.toml \
  --example sedra_os_durable
rustc --edition=2021 -D warnings sedravaos/prototype/store.rs -o store
# Каталог должен быть доступен для прохода тестовым UID.
chmod 755 store sedrava/rust/target/debug/examples/sedra_os_durable
sudo python3 sedravaos/integration/sedrava/test_durable_adapter.py \
  "$PWD/store" "$PWD/sedrava/rust/target/debug/examples/sedra_os_durable"
```

Для harness нужны root-права, но приложение и посредник запускаются с разными непривилегированными UID. Не используйте каталог с настоящими секретами; убедитесь, что родительские каталоги исполняемых файлов доступны для прохода этим UID. Временный тестовый журнал содержит полномочие в открытом виде и удаляется после испытания. Это инженерный прототип, не готовый механизм хранения секретов. Подробности: [инструкция адаптера](../../integration/sedrava/README.md), [R4-011](R4-011.md).
