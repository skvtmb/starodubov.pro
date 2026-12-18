#!/bin/bash
# Деплой сайта starodubov.pro в Yandex Object Storage.
# - корректные MIME-типы и Cache-Control по типам файлов
# - NFC-нормализация ключей (macOS хранит имена в NFD — иначе кириллические
#   URL с «й»/«ё» отдают 404)
# - инкрементальность: неизменённые объекты (md5 == ETag) не перезаливаются
# - редиректы со старых адресов /ru/<путь>/ и /en/
# - --no-delete: загрузка без удаления существующих объектов бакета
# - --dry-run:   только показать, что будет загружено и удалено (бакет не меняется)
# Использует Yandex CLI (yc).

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

BUCKET="starodubov.pro"
DELETE_STALE="true"
DRY_RUN="false"
USAGE="Использование: $0 [--no-delete] [--dry-run]"
for arg in "$@"; do
    case "$arg" in
        --no-delete) DELETE_STALE="false" ;;
        --dry-run) DRY_RUN="true" ;;
        *) echo "$USAGE"; exit 2 ;;
    esac
done

echo -e "${BLUE}🚀 Деплой сайта starodubov.pro${NC}"
echo "=================================="

if ! command -v hugo &> /dev/null; then
    echo -e "${RED}❌ Hugo не установлен!${NC}"
    exit 1
fi

if ! command -v yc &> /dev/null; then
    echo -e "${RED}❌ Yandex CLI (yc) не найден!${NC}"
    echo "  curl https://storage.yandexcloud.net/yandexcloud-yc/install.sh | bash"
    exit 1
fi

# В CI вход идёт по IAM-токену из окружения (YC_IAM_TOKEN), профиля yc там нет
if [ -z "${YC_IAM_TOKEN:-}" ] && ! yc config list &> /dev/null; then
    echo -e "${RED}❌ Yandex CLI не настроен! Выполните: yc init${NC}"
    exit 1
fi

echo -e "\n${YELLOW}🔨 Сборка сайта...${NC}"
# --cleanDestinationDir: убрать из public/ всё, чего нет в сборке
# (в том числе копии iCloud вида «index 2.html»)
hugo --minify --cleanDestinationDir

if [ ! -d "public" ]; then
    echo -e "${RED}❌ Папка public/ не создана!${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Сайт собран${NC}"

echo -e "\n${YELLOW}📤 Загрузка в Object Storage (инкрементально)...${NC}"

BUCKET="$BUCKET" DELETE_STALE="$DELETE_STALE" DRY_RUN="$DRY_RUN" python3 - <<'PYEOF'
import hashlib, html, json, os, re, subprocess, sys, tempfile, unicodedata
from concurrent.futures import ThreadPoolExecutor

# iCloud при конфликте синхронизации создаёт копии «index 2.html», «sitemap 2.xml».
# Их не выгружаем; уже лежащие в бакете удалит зачистка устаревших объектов.
ICLOUD_DUP = re.compile(r' [2-9](\.[^./ ]+)?$')

def walk_public():
    """os.walk('public') без копий iCloud — и файлов, и каталогов."""
    for root, dirs, files in os.walk('public'):
        dirs[:] = [d for d in dirs if not ICLOUD_DUP.search(d)]
        yield root, dirs, [f for f in files if not ICLOUD_DUP.search(f)]

BUCKET = os.environ['BUCKET']
SITE = 'https://starodubov.pro'
MAINTENANCE = os.path.isfile('maintenance/enabled')

CONTENT_TYPES = {
    '.html': 'text/html; charset=utf-8', '.css': 'text/css',
    '.js': 'application/javascript', '.json': 'application/json',
    '.svg': 'image/svg+xml', '.xml': 'application/xml',
    '.webmanifest': 'application/manifest+json', '.txt': 'text/plain; charset=utf-8',
    '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
    '.gif': 'image/gif', '.webp': 'image/webp', '.avif': 'image/avif',
    '.ico': 'image/x-icon', '.woff': 'font/woff', '.woff2': 'font/woff2',
    '.ttf': 'font/ttf', '.eot': 'application/vnd.ms-fontobject',
}

def content_type(path):
    return CONTENT_TYPES.get(os.path.splitext(path)[1].lower(), 'application/octet-stream')

def cache_control(path):
    if MAINTENANCE:
        return 'no-store'
    ext = os.path.splitext(path)[1].lower()
    # CSS/JS фингерпринтятся Hugo — можно кэшировать навсегда
    if ext in ('.css', '.js'):
        return 'public, max-age=31536000, immutable'
    if ext in ('.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif', '.ico',
               '.svg', '.woff', '.woff2', '.ttf', '.eot'):
        return 'public, max-age=2592000'
    if ext == '.html':
        return 'no-cache'
    return 'public, max-age=3600'

def nfc(s):
    return unicodedata.normalize('NFC', s)

def md5_file(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def list_remote():
    """key -> etag (md5 для немногочастных загрузок)"""
    remote, marker = {}, None
    while True:
        cmd = ['yc', 'storage', 's3api', 'list-objects', '--bucket', BUCKET,
               '--max-keys', '1000', '--format', 'json']
        if marker:
            cmd += ['--start-after', marker]   # listObjectsV2: --marker не поддерживается
        out = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout or '{}')
        contents = out.get('contents') or []
        for obj in contents:
            remote[obj['key']] = (obj.get('etag') or '').strip('"')
        if out.get('is_truncated') and contents:
            marker = contents[-1]['key']
        else:
            return remote

def put(args):
    key, body = args
    cmd = ['yc', 'storage', 's3api', 'put-object', '--bucket', BUCKET,
           '--key', key, '--body', body,
           '--content-type', content_type(body if MAINTENANCE else key),
           '--cache-control', cache_control(key)]
    r = subprocess.run(cmd, capture_output=True)
    return key, r.returncode == 0

print('Получаю список объектов бакета...')
remote = list_remote()
print(f'В бакете объектов: {len(remote)}')

if MAINTENANCE:
    # Закрываем и старые адреса, которых уже нет в сборке Hugo.
    with tempfile.TemporaryDirectory() as tmp:
        empty = os.path.join(tmp, 'empty.json')
        with open(empty, 'w') as f:
            f.write('[]')
        bodies = {'.html': 'maintenance/index.html', '.xml': 'maintenance/index.html',
                  '.json': empty}
        keys = ['index.html', '404.html', 'about/index.html', 'search.json']
        keys += sorted(set(remote) - set(keys))
        jobs = []
        for key in keys:
            body = bodies.get(os.path.splitext(key)[1])
            if body and remote.get(key) != md5_file(body):
                jobs.append((key, body))
        print(f'Сайт в разработке. К замене {len(jobs)} объектов, без удаления.', flush=True)
        if os.environ['DRY_RUN'] != 'true':
            with ThreadPoolExecutor(max_workers=8) as ex:
                failed = [key for key, ok in ex.map(put, jobs) if not ok]
            if failed:
                sys.exit(f'Ошибки загрузки: {failed}')
    sys.exit(0)

# 1) файлы сайта из public/
jobs, skipped = [], 0
for root, _, files in walk_public():
    for name in files:
        path = os.path.join(root, name)
        key = nfc(os.path.relpath(path, 'public'))
        if remote.get(key) == md5_file(path):
            skipped += 1
        else:
            jobs.append((key, path))

# 2) редиректы /ru/<путь>/ и /en/ со старой структуры
stub_dir = tempfile.mkdtemp()
stub_tpl = ('<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">'
            '<meta http-equiv="refresh" content="0; url={u}">'
            '<link rel="canonical" href="{u}"><title>Перенаправление</title></head>'
            '<body><a href="{u}">Страница переехала</a></body></html>')
stub_keys = ['en/index.html']
stub_target = {}
alias_re = re.compile(r'http-equiv="?refresh"? content="0; url=([^"]+)"')
for root, _, files in walk_public():
    if 'index.html' in files:
        rel = nfc(os.path.relpath(root, 'public'))
        if rel == 'en' or rel.startswith('en/'):
            continue  # алиасы старой английской версии собирает Hugo
        key = 'ru/index.html' if rel == '.' else f'ru/{rel}/index.html'
        stub_keys.append(key)
        # если страница сама алиас Hugo, ведём сразу на конечный адрес, без цепочки
        with open(os.path.join(root, 'index.html'), encoding='utf-8', errors='replace') as fh:
            m = alias_re.search(fh.read(2048))
        if m:
            stub_target[key] = html.unescape(m.group(1))
for i, key in enumerate(stub_keys):
    target = key[3:-len('index.html')].lstrip('/')
    body = stub_tpl.format(u=html.escape(stub_target.get(key, f'{SITE}/{target}'), quote=True))
    if remote.get(key) == hashlib.md5(body.encode()).hexdigest():
        skipped += 1
        continue
    path = os.path.join(stub_dir, f'stub{i}.html')
    open(path, 'w', encoding='utf-8').write(body)
    jobs.append((key, path))

print(f'К загрузке: {len(jobs)}, без изменений (пропущено): {skipped}')
if os.environ['DRY_RUN'] == 'true':
    expected = {nfc(os.path.relpath(os.path.join(r, f), 'public'))
                for r, _, fs in walk_public() for f in fs} | set(stub_keys)
    stale = sorted(k for k in remote if nfc(k) not in expected)
    print('\nБудет загружено:')
    for k, _ in sorted(jobs):
        print('  +', k)
    print(f'\nБудет удалено устаревших: {len(stale) if os.environ["DELETE_STALE"] == "true" else 0}'
          + ('' if os.environ['DELETE_STALE'] == 'true' else ' (--no-delete)'))
    if os.environ['DELETE_STALE'] == 'true':
        for k in stale:
            print('  -', k)
    print('\nПробный прогон: бакет не изменён, IndexNow не вызывался.')
    sys.exit(0)
failed = []
with ThreadPoolExecutor(max_workers=8) as ex:
    for key, ok in ex.map(put, jobs):
        sys.stdout.write('.' if ok else '!')
        sys.stdout.flush()
        if not ok:
            failed.append(key)
print()
if failed:
    print('ОШИБКИ загрузки:')
    for k in failed:
        print(' -', k)
    sys.exit(1)
print(f'Загружено: {len(jobs) - len(failed)}')

# 3) зачистка: удаляем из бакета то, чего больше нет ни в сборке, ни в редиректах
expected = {nfc(os.path.relpath(os.path.join(r, f), 'public'))
            for r, _, fs in walk_public() for f in fs}
expected |= set(stub_keys)
stale = [k for k in remote if nfc(k) not in expected]
if stale and os.environ['DELETE_STALE'] == 'true':
    def delete(key):
        r = subprocess.run(['yc', 'storage', 's3api', 'delete-object',
                            '--bucket', BUCKET, '--key', key], capture_output=True)
        return key, r.returncode == 0
    del_failed = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for key, ok in ex.map(delete, stale):
            if not ok:
                del_failed.append(key)
    print(f'Удалено устаревших: {len(stale) - len(del_failed)}'
          + (f', ошибок: {len(del_failed)}' if del_failed else ''))
elif os.environ['DELETE_STALE'] != 'true':
    print(f'Удаление отключено (--no-delete), сохранено объектов вне сборки: {len(stale)}')

# IndexNow: сообщаем поисковикам об изменённых страницах (Яндекс, Bing и др.)
key_line = [l for l in open('config/_default/params.yaml', encoding='utf-8')
            if l.startswith('indexNowKey:')]
changed = [f'{SITE}/' + k[:-len('index.html')]
           for k, _ in jobs
           if k.endswith('index.html') and k != '404.html'
           and not k.startswith(('ru/', 'en/'))]
if key_line and changed:
    import urllib.request
    inkey = key_line[0].split(':', 1)[1].strip().strip('"')
    payload = json.dumps({
        'host': 'starodubov.pro',
        'key': inkey,
        'keyLocation': f'{SITE}/{inkey}.txt',
        'urlList': changed[:10000],
    }).encode()
    req = urllib.request.Request('https://api.indexnow.org/indexnow', data=payload,
                                 headers={'Content-Type': 'application/json; charset=utf-8'})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(f'IndexNow: отправлено {len(changed)} URL (HTTP {resp.status})')
    except Exception as e:
        print(f'IndexNow: не удалось отправить ({e}) — не критично')
PYEOF

if [ "$DRY_RUN" = "true" ]; then
    exit 0
fi

echo -e "\n${YELLOW}🔍 Проверка MIME-типов...${NC}"
CSS_FILE=$(find public -name "*.css" -type f | head -1)
if [ -n "$CSS_FILE" ]; then
    CSS_KEY="${CSS_FILE#public/}"
    CONTENT_TYPE=$(curl -sI "https://$BUCKET/$CSS_KEY" 2>/dev/null | grep -i "content-type:" | cut -d' ' -f2 | tr -d '\r')
    if [[ "$CONTENT_TYPE" == "text/css"* ]]; then
        echo -e "${GREEN}  ✅ CSS: $CONTENT_TYPE${NC}"
    else
        echo -e "${RED}  ❌ CSS: $CONTENT_TYPE (ожидается text/css)${NC}"
    fi
fi

echo -e "\n${GREEN}=================================="
echo -e "✅ Деплой завершен!"
echo -e "==================================${NC}"
echo -e "${BLUE}🌐 https://$BUCKET${NC}"
