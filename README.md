# starodubov.pro

Личный сайт Константина Стародубова: наука о безопасности, комплаенс ИБ,
финтех. Генератор — [Hugo](https://gohugo.io/) (extended),
тема — собственная `themes/signal` (тёмная, неоновый акцент).

## Структура

- `content/` — контент: `_index.md` (главная, всё в front matter), `posts/`,
  `now.md`, `about.md`. Файлы `*.en.md` — архив английской версии, язык `en`
  отключён в `config/_default/languages.yaml`.
- `themes/signal/` — тема (включена в репозиторий, не сабмодуль).
- `config/_default/` — конфигурация (hugo, languages, menus, params).
- `static/` — favicon, robots.txt, изображения (`images/portrait.jpg` — фото
  для главной).
- `maintenance/index.html` — заглушка «сайт в разработке».
- `deploy.sh` — деплой в Yandex Object Storage.

## Локальная сборка

```bash
hugo server          # http://localhost:1313
hugo --minify        # прод-сборка в public/
```

Посты датированы будущим относительно создания сайта — в конфиге включён
`buildFuture: true`.

## Деплой

Хостинг — бакет Yandex Object Storage `starodubov.pro` (website hosting:
index `index.html`, ошибки `404.html`). Нужны Hugo и настроенный `yc`.

```bash
./deploy.sh
```

Скрипт собирает сайт, загружает файлы с корректными MIME-типами,
**нормализует ключи в NFC** (macOS хранит имена файлов в NFD — без этого
кириллические URL с «й»/«ё» отдают 404) и заливает редиректы со старых
адресов `/ru/...` и `/en/` на новые пути.

### Режим «сайт в разработке»

Пока в проекте есть файл `maintenance/enabled`, команда `./deploy.sh`
показывает `maintenance/index.html` по всем адресам страниц, включая старые
ссылки, RSS и карту сайта. Поисковый индекс временно пуст. Скрипт сохраняет
изображения и другие ресурсы, пропускает удаление объектов и вызов IndexNow.

Чтобы закрыть сайт, создайте файл `touch maintenance/enabled`. Чтобы открыть,
удалите этот файл. Перед публикацией проверьте список изменений командой
`./deploy.sh --dry-run`, затем запустите `./deploy.sh`. Для автопубликации
сохраните изменение режима в Git.
