---
title: "macOS defaults: настройка системы через defaults write"
date: 2025-02-15T12:00:00+03:00
# Прежние адреса: английская версия и ранние адреса по имени файла
aliases: ["/en/macos-defaults-system-tuning-with-defaults-write/", "/macos-defaults-setup/", "/en/macos-defaults-setup/"]
lastmod: 2026-11-01
draft: false
summary: "Примеры настроек macOS через команды defaults write: Finder, Dock, скриншоты, клавиатура, трекпад и Mission Control. Готовый скрипт для применения."
description: "Настройка macOS через defaults write: команды для Finder, Dock, скриншотов, клавиатуры, трекпада и Mission Control. Готовый скрипт."
series: "mac"
categories: ["Технологии"]
tags: ["macos", "настройка", "терминал"]
---

Многих настроек macOS в «Системных настройках» просто нет, зато их можно поменять из терминала командой **`defaults write`**. Особенно выручает при переезде на новый Mac или когда хочется автоматизировать настройку: запустил один скрипт, и Finder, Dock, скриншоты и клавиатура ведут себя так, как нужно.

Ниже готовый скрипт с примерами и короткими пояснениями, что за что отвечает. Справка по ключам: [macos-defaults.com](https://macos-defaults.com/).

## Finder

- **Скрытые файлы**: показывать скрытые и служебные файлы.
- **Расширения файлов**: видеть суффикс (например, `.md`, `.png`). Этот ключ живёт в глобальном домене (`-g`, он же `NSGlobalDomain`), а не в `com.apple.finder`.
- **Путь внизу окна**: строка пути внизу окна Finder.
- **Статус-бар**: количество элементов и свободное место.
- **Папки сверху**: при сортировке папки выше файлов.
- **Вид по умолчанию**: `Nlsv` (список), `icnv` (иконки), `clmv` (колонки).
- **Предупреждение при смене расширения**: защита от случайного переименования.

```bash
# Показывать скрытые файлы
defaults write com.apple.finder AppleShowAllFiles -bool true

# Показывать расширения файлов (ключ глобальный, не com.apple.finder)
defaults write -g AppleShowAllExtensions -bool true

# Показывать путь внизу окна Finder
defaults write com.apple.finder ShowPathbar -bool true

# Показывать статус-бар
defaults write com.apple.finder ShowStatusBar -bool true

# Папки сверху при сортировке
defaults write com.apple.finder _FXSortFoldersFirst -bool true

# Стиль вида по умолчанию: Nlsv=List, icnv=Icon, clmv=Column
defaults write com.apple.finder FXPreferredViewStyle -string "Nlsv"

# Предупреждение при смене расширения
defaults write com.apple.finder FXEnableExtensionChangeWarning -bool true
```

---

## Dock

- **Автоскрытие**: Dock уезжает за край экрана и появляется при наведении.
- **Задержка**: `0` значит, что Dock появляется без задержки (по умолчанию 0,2 секунды).
- **Размер иконок**: в пикселях (например, 36).
- **Позиция**: `left`, `bottom` или `right`.
- **Эффект сворачивания**: `genie` или `scale`.
- **Индикатор открытых приложений**: точка под иконкой.
- **Недавние приложения**: отключение вкладки «Недавние» в Dock.

```bash
# Автоскрытие Dock
defaults write com.apple.dock autohide -bool true

# Убрать задержку при автоскрытии (0 = мгновенно)
defaults write com.apple.dock autohide-delay -float 0

# Размер иконок Dock
defaults write com.apple.dock tilesize -int 36

# Позиция: left | bottom | right
defaults write com.apple.dock orientation -string "bottom"

# Эффект сворачивания: genie | scale
defaults write com.apple.dock mineffect -string "genie"

# Показывать индикатор открытых приложений
defaults write com.apple.dock show-process-indicators -bool true

# Не показывать недавние приложения
defaults write com.apple.dock show-recents -bool false
```

---

## Скриншоты

- **Формат**: `png`, `jpg` или `pdf`.
- **Папка**: куда сохранять снимки экрана (например, отдельная папка на рабочем столе).
- **Тень у окон**: отключение тени вокруг окна на скриншоте.
- **Миниатюра**: показывать превью в углу перед сохранением (можно отключить).

```bash
# Формат: png | jpg | pdf
defaults write com.apple.screencapture type -string "png"

# Папка для скриншотов
defaults write com.apple.screencapture location -string "${HOME}/Desktop/screenshots"

# Без тени у окон
defaults write com.apple.screencapture disable-shadow -bool true

# Не показывать миниатюру
defaults write com.apple.screencapture show-thumbnail -bool false
```

Не забудьте создать папку, если её нет: `mkdir -p ~/Desktop/screenshots`. Чтобы новая папка подхватилась сразу, перезапустите системный UI-сервер: `killall SystemUIServer`.

---

## Клавиатура и глобальные настройки (NSGlobalDomain)

- **KeyRepeat**: скорость повтора при удержании клавиши (чем меньше значение, тем быстрее повтор). Значение задаётся не в миллисекундах, а в единицах примерно по 15 мс: 2 ≈ 30 мс между повторами. Типичные значения 1–2 для быстрого повтора.
- **InitialKeyRepeat**: задержка до начала повтора, в тех же единицах примерно по 15 мс (15 ≈ 225 мс даёт короткую задержку).
- **Умные кавычки и тире**: отключение автозамены кавычек и тире.
- **Точка по двойному пробелу**: отключение автоматической точки после двойного пробела.

```bash
# Скорость повтора клавиш (единица ≈ 15 мс, 2 ≈ 30 мс — очень быстро)
defaults write -g KeyRepeat -int 2

# Задержка до повтора (единица ≈ 15 мс, 15 ≈ 225 мс)
defaults write -g InitialKeyRepeat -int 15

# Отключить «умные» кавычки и тире
defaults write -g NSAutomaticQuoteSubstitutionEnabled -bool false
defaults write -g NSAutomaticDashSubstitutionEnabled -bool false

# Точка по двойному пробелу
defaults write -g NSAutomaticPeriodSubstitutionEnabled -bool false
```

---

## Трекпад

**Трёхпальцевое перетаскивание**: перетаскивание окна или выделенного текста тремя пальцами, без режима «Блокировка перетаскивания». Удобно для тех, кто не любит «нажимать и тянуть».

```bash
# Трёхпальцевое перетаскивание (без drag lock)
defaults write com.apple.driver.AppleBluetoothMultitouch.trackpad TrackpadThreeFingerDrag -bool true
defaults write com.apple.AppleMultitouchTrackpad TrackpadThreeFingerDrag -bool true
```

Первая строка нужна для внешнего Magic Trackpad, вторая для встроенного. Применяется после выхода из учётной записи. Если не сработало, включите вручную: «Системные настройки → Универсальный доступ → Управление указателем → Параметры трекпада», там «Перетаскивание тремя пальцами».

---

## Mission Control

- **Группировать по приложению**: в Mission Control окна сгруппированы по приложениям.
- **Не переключаться на Space**: при активации приложения не переключать рабочий стол на тот, где открыто его окно.

```bash
# Группировать окна по приложению
defaults write com.apple.dock expose-group-apps -bool true

# Не переключаться на Space с открытым окном (ключ глобальный, не com.apple.dock)
defaults write -g AppleSpacesSwitchOnActivate -bool false

killall Dock
```

Обе настройки есть и в интерфейсе: «Системные настройки → Рабочий стол и Dock», блок Mission Control. Ключ группировки называется `expose-group-apps` (не `expose-group-by-app`, как в старых dotfiles), а `AppleSpacesSwitchOnActivate` хранится в глобальном домене `NSGlobalDomain`, поэтому пишется через `-g`. Применяются обе после `killall Dock`.

---

## Разное

- **Сохранять окна при выходе**: `false` означает не восстанавливать окна при следующем запуске приложения (классическое поведение).
- **Карантин скачанных приложений**: отключение закомментировано. Ключ убирает предупреждение «Приложение загружено из интернета» (использовать осторожно). По данным macos-defaults.com, начиная с macOS Big Sur он уже не работает.
- **Анимации**: закомментированы примеры отключения анимаций для ускорения интерфейса.

```bash
# Сохранять окна при выходе из приложения
defaults write -g NSQuitAlwaysKeepsWindows -bool false

# Отключить карантин для скачанных приложений (осторожно!)
# defaults write com.apple.LaunchServices LSQuarantine -bool false

# Отключить анимации (для ускорения)
# defaults write -g NSAutomaticWindowAnimationsEnabled -bool false
# defaults write -g NSWindowResizeTime -float 0.001
```

---

## Полный скрипт и применение

Здесь все настройки выше собраны в один скрипт. Запуск: `./macos-defaults-examples.sh` (файл должен быть исполняемым: `chmod +x macos-defaults-examples.sh`). Или копируйте нужные блоки в свой скрипт.

```bash
#!/usr/bin/env bash
# macOS defaults — примеры настроек
# Запуск: ./macos-defaults-examples.sh
# Или копируйте нужные команды в свой скрипт.
# Справка: https://macos-defaults.com/

set -e

echo "Applying macOS defaults (examples)..."

# === Finder ===
defaults write com.apple.finder AppleShowAllFiles -bool true
defaults write -g AppleShowAllExtensions -bool true
defaults write com.apple.finder ShowPathbar -bool true
defaults write com.apple.finder ShowStatusBar -bool true
defaults write com.apple.finder _FXSortFoldersFirst -bool true
defaults write com.apple.finder FXPreferredViewStyle -string "Nlsv"
defaults write com.apple.finder FXEnableExtensionChangeWarning -bool true

# === Dock ===
defaults write com.apple.dock autohide -bool true
defaults write com.apple.dock autohide-delay -float 0
defaults write com.apple.dock tilesize -int 36
defaults write com.apple.dock orientation -string "bottom"
defaults write com.apple.dock mineffect -string "genie"
defaults write com.apple.dock show-process-indicators -bool true
defaults write com.apple.dock show-recents -bool false

# === Скриншоты ===
mkdir -p "${HOME}/Desktop/screenshots"
defaults write com.apple.screencapture type -string "png"
defaults write com.apple.screencapture location -string "${HOME}/Desktop/screenshots"
defaults write com.apple.screencapture disable-shadow -bool true
defaults write com.apple.screencapture show-thumbnail -bool false

# === Глобальные настройки (NSGlobalDomain) ===
defaults write -g KeyRepeat -int 2
defaults write -g InitialKeyRepeat -int 15
defaults write -g NSAutomaticQuoteSubstitutionEnabled -bool false
defaults write -g NSAutomaticDashSubstitutionEnabled -bool false
defaults write -g NSAutomaticPeriodSubstitutionEnabled -bool false

# === Трекпад ===
defaults write com.apple.driver.AppleBluetoothMultitouch.trackpad TrackpadThreeFingerDrag -bool true
defaults write com.apple.AppleMultitouchTrackpad TrackpadThreeFingerDrag -bool true

# === Mission Control ===
defaults write com.apple.dock expose-group-apps -bool true
defaults write -g AppleSpacesSwitchOnActivate -bool false

# === Разное ===
defaults write -g NSQuitAlwaysKeepsWindows -bool false

killall Finder Dock SystemUIServer

echo "Done. Keyboard and trackpad settings need a logout or reboot."
```

Скрипт в конце сам перезапускает Finder, Dock и SystemUIServer (он отвечает за скриншоты). Если применяете команды вручную, сделайте это сами:

```bash
killall Finder Dock SystemUIServer
```

Скорость повтора клавиш и трекпад так не применятся: для них нужно выйти из учётной записи или перезагрузить Mac. Полный справочник по ключам и возможным значениям есть на [macos-defaults.com](https://macos-defaults.com/).
