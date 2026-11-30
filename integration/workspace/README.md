# R5-001 — Изолированное рабочее пространство SedravaOS

Первый рабочий демонстратор поверх Linux/systemd. Настоящие программы Sedrava, не браузерная симуляция. Фиксированный каталог counter и stock: один объект типа int32 на приложение, screen main с Text/Value/Button, правило проверяется native runtime. Ядро v5 через SDR1. Корневой оператор только для запуска тестового стенда; посредники работают непривилегированно, приложения — с разными временными DynamicUser. Сеанс уничтожает искусственные данные и полномочия при штатном завершении.

## Повторение опыта

Нужны Linux с systemd и поддержкой DynamicUser, Python 3, Git, Rust/Cargo 1.90, системные SQLite и OpenSSL 3, C toolchain для зависимостей. Запуск только на своём тестовом хосте. Используйте проверенные исходники, не запускайте неизвестные скрипты с sudo. Родительские каталоги исполняемых файлов должны допускать проход тестовых UID; проще всего использовать отдельный временный каталог.

```bash
# Если постоянное окружение Sedrava уже установлено на VDS:
source ~/.local/share/sedrava-dev/env.sh
d=$(mktemp -d /tmp/sedra-demo.XXXXXXXX)
chmod 755 "$d"
git clone https://github.com/VasiliiBabkin/sedravaos.git "$d/os"
git -C "$d/os" checkout 761613b70d577f5b5a085dec5e6612aad7b62e3b
git clone https://github.com/VasiliiBabkin/sedrava.git "$d/lang"
git -C "$d/lang" checkout e467694b13bad1139e97ba754b5942801736669c
mkdir -p "$d/lang/rust/sedrava-core/examples"
cp "$d/os/integration/workspace/workspace.rs" "$d/lang/rust/sedrava-core/examples/sedra_os_workspace.rs"
cp "$d/os/integration/workspace/"*.sdr "$d/lang/rust/sedrava-core/examples/"
cargo test --locked --manifest-path "$d/lang/rust/Cargo.toml" --example sedra_os_workspace
cargo build --locked --manifest-path "$d/lang/rust/Cargo.toml" --example sedra_os_workspace
rustc --edition=2021 -D warnings -O "$d/os/prototype/store.rs" -o "$d/store"
install -m 755 "$d/lang/rust/target/debug/examples/sedra_os_workspace" "$d/workspace"
chmod 755 "$d/store"
sudo python3 "$d/os/integration/workspace/test_workspace.py" "$d/store" "$d/workspace"
sudo python3 "$d/os/integration/workspace/test_workspace.py" "$d/store" "$d/workspace" --interactive
# После выхода и проверки результата удалите только временный каталог этого опыта.
rm -rf -- "$d"
```

На VDS постоянная копия pinned runtime с собранным workspace доступна в приватном каталоге ~/.local/share/sedrava-dev/runtime-e467694; для новой сборки используйте этот стабильный путь, предварительно сверяя исходники и lockfile. Не удаляйте Cargo/Rustup и кэш зависимостей при очистке временных испытаний.

## Команды

catalog, open counter, open stock, show, act increment/decrement/reset (counter), act receive/ship (stock), history ROOT, recover (последний слот), rights, revoke, quit. Номера корней задаются оператором; общий менеджер истории/объектов пока отсутствует. rights — отражение выданных стендом полномочий и сделанного в текущей консоли отзыва, не запрос универсального списка прав из ядра. Ввод ограничен фиксированными командами; сессия 600 секунд и 64 попытки действия. Повтор не вычисляет новое действие. Квитанция подтверждает прошлую запись, не текущее значение; после checkout смотрите show. Неподтверждённый запрос нельзя считать гарантированно отменённым. Слоты содержат сырые полномочия, не производственный журнал. Консоль показывает последний слот, остальные остаются до очистки стенда; безопасный жизненный цикл и восстановление всех слотов после остановки сеанса ещё предстоят.

Не публикуйте root harness в интернете. Фиксированные приложения не являются универсальной изоляцией произвольных программ. Ограничения systemd проверены в этом окружении, но не проведён полный аудит всех путей утечки, ресурсных лимитов и атак на runtime. Не обещается устойчивость к физическому сбою, злонамеренному доверенному оператору или внезапному завершению самого root harness. См. [отчёт](../../docs/experiments/R5-001.md).

## R5-002 — Локальная графическая оболочка

Для новых исходников используйте проверенный коммит SedravaOS 7b0e95a37aa67cebd3d38db1b155ff701d8b914d вместо предыдущего. Соберите те же бинарники. Затем из доверенного локального терминала запустите:

```bash
sudo python3 "$d/os/integration/workspace/test_workspace.py" "$d/store" "$d/workspace" --visual-test
sudo python3 "$d/os/integration/workspace/test_workspace.py" "$d/store" "$d/workspace" --visual
```

Второй запуск выводит приватный URL вида http://127.0.0.1:PORT/#session=...; откройте его на этом же компьютере. Для VDS при необходимости используйте SSH-туннель с одинаковым локальным и удалённым портом: ssh -N -L PORT:127.0.0.1:PORT USER@HOST. Не передавайте секрет сеанса в чат/публичные журналы, не открывайте порт в firewall и не ставьте публичный reverse proxy. После перезагрузки вкладки заново откройте первоначальный приватный URL. Сеанс ограничен девятью минутами, данные искусственные, сервер привязан к loopback. Root harness предназначен только для доверенного тестового оператора. Полноценная проверка браузера и независимый аудит ещё не завершены; фактический HTTP-стенд испытан. [Отчёт R5-002](../../docs/experiments/R5-002.md).

## R5-003 — Реальный Chromium

Проверенный коммит 0f0c46b91c1c7e49164b8bf23e82bb92d8b665bd. HTTP-посредник запускается отдельным непривилегированным UID; корневой стенд остаётся доверенным. Используйте тот же способ сборки и локальный запуск --visual. На нашем VDS Playwright и Chromium размещены в постоянном приватном каталоге ~/.local/share/sedrava-dev/browser. Для воспроизведения автоматического опыта с этим установленным окружением выполните из доверенного терминала (каталог снимков ещё не должен существовать, его родитель должен быть доступен для прохода тестовому пользователю):

```bash
sudo python3 "$d/os/integration/workspace/test_browser.py" "$d/store" "$d/workspace" "$HOME/.local/share/sedrava-dev/browser" "$d/shots" "$(id -un)"
```

Тест создаёт браузерный процесс без root с включённой Chromium sandbox, использует только локальную искусственную сессию и не печатает её секрет. Завершает стенд, сохраняет три PNG. Не используйте закреплённый старый браузер для произвольных сайтов. Полный отчёт и скриншоты: [R5-003](../../docs/experiments/R5-003.md).
