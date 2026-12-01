#!/usr/bin/env python3
"""Обложки с рисованными от руки сценками и людьми. Рендер в 2x с даунскейлом.

Стиль (редизайн 14.11.2026): светлое спокойное поле, подходящее к светлой и тёмной
теме сайта; без сетки, без полосы слева, без моно-подписи капсом над заголовком.
Каталог вывода можно переопределить переменной COVERS_OUT (для пробных образцов)."""
import os, re, math, random, tempfile, inspect
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("COVERS_OUT") or os.path.join(ROOT, "assets", "images")
SC = os.path.join(tempfile.gettempdir(), "starodubov-cover-fonts")   # кэш TTF
S = 2                                   # суперсэмплинг

def prepare_fonts():
    """Шрифты сайта лежат в woff2; Pillow нужен TTF — конвертируем один раз (pip: fonttools brotli)."""
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    os.makedirs(SC, exist_ok=True)
    src = os.path.join(ROOT, "static", "fonts")
    for name, (f, w) in {
        "manrope700cyr": ("manrope-cyrillic-wght-normal.woff2", 700),
        "manrope700lat": ("manrope-latin-wght-normal.woff2", 700),
        "manrope500cyr": ("manrope-cyrillic-wght-normal.woff2", 500),
        "manrope500lat": ("manrope-latin-wght-normal.woff2", 500),
        "geo700cyr": ("geologica-cyrillic-wght-normal.woff2", 700),
        "geo700lat": ("geologica-latin-wght-normal.woff2", 700),
        "mono600cyr": ("jetbrains-mono-cyrillic-wght-normal.woff2", 600),
        "mono600lat": ("jetbrains-mono-latin-wght-normal.woff2", 600),
    }.items():
        dst = os.path.join(SC, name + ".ttf")
        if os.path.exists(dst):
            continue
        font = TTFont(os.path.join(src, f)); font.flavor = None
        if "fvar" in font:
            instantiateVariableFont(font, {"wght": w}, inplace=True)
        font.save(dst)
W, H = 1600, 900
# светлое поле; ACC — зелёный для рисунка (читается и на тёмных экранах приборов),
# TITLE_ACC — фирменный тёмно-зелёный для второй строки заголовка (как акцент сайта)
ACC = (46, 160, 80); TITLE_ACC = (26, 122, 53); BLUE = (126, 178, 235); INK = (21, 23, 21)
MUT = (76, 82, 78); DIM = (128, 133, 129); BG = (243, 243, 239); CARD = (18, 18, 21)
AMB = (240, 196, 96); CORAL = (236, 130, 110); SKIN = (238, 196, 160); SKIN2 = (196, 140, 104)
LILAC = (176, 150, 230); PAPER = (255, 255, 255); LINE = (214, 215, 211)
CYR = re.compile(r'[А-Яа-яЁё№]')   # № есть только в кириллических наборах шрифтов
rnd = random.Random(7)

def F(name, size):
    return ImageFont.truetype(os.path.join(SC, name + ".ttf"), size * S)

def _impeccable_bin():
    """Утилита impeccable для записи происхождения: из IMPECCABLE_BIN или из кеша плагина Claude Code."""
    import glob
    env = os.environ.get("IMPECCABLE_BIN")
    if env and os.path.exists(env):
        return env
    found = sorted(glob.glob(os.path.expanduser(
        "~/.claude/plugins/cache/impeccable/impeccable/*/skills/impeccable/scripts/impeccable")))
    return found[-1] if found else None


def embed_provenance(path, fn):
    """Записывает в файл, чем и как он сделан. Без утилиты молча пропускает:
    обложка остаётся валидной, просто без встроенного описания."""
    import subprocess
    tool = _impeccable_bin()
    if not tool:
        return
    prompt = (f"Procedural illustration rendered by scripts/make_covers.py, function {fn} "
              "(light calm ground, composition centred by content with even margins, "
              "no grid/stripe/mono kicker; Geologica title, Manrope subtitle). "
              f"Regenerate: python scripts/make_covers.py {fn.removeprefix('cover_')}")
    subprocess.run([tool, "embed-prompt", path, "--prompt", prompt],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


class Canvas:
    def __init__(self):
        self.img = Image.new("RGB", (W * S, H * S), BG)
        self.d = ImageDraw.Draw(self.img)

    # ---------- текст ----------
    def text(self, x, y, s, cyr, lat, fill, tracking=0):
        x *= S; y *= S
        for ch in s:
            f = cyr if CYR.match(ch) else lat
            self.d.text((x, y), ch, font=f, fill=fill)
            x += self.d.textlength(ch, font=f) + tracking * S
        return x / S

    def layout(self, badge, t1, t2, s1, s2, head=92):
        hc, hl = F("geo700cyr", head), F("geo700lat", head)
        sc, sl = F("manrope500cyr", 33), F("manrope500lat", 33)
        X = 84
        sub2 = H - 76 - 42; sub1 = sub2 - 46
        ty2 = sub1 - 36 - (head + 20); ty1 = ty2 - (head + 12); by = ty1 - 64
        self.text(X - 4, ty1, t1, hc, hl, INK)
        self.text(X - 4, ty2, t2, hc, hl, TITLE_ACC)
        self.text(X, sub1, s1, sc, sl, MUT)
        self.text(X, sub2, s2, sc, sl, MUT)

    # ---------- «карандаш» ----------
    def _wob(self, pts, amp=1.6, step=14):
        out = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(int(math.hypot(x1 - x0, y1 - y0) // step), 1)
            for i in range(n):
                t = i / n
                out.append(((x0 + (x1 - x0) * t + rnd.uniform(-amp, amp)) * S,
                            (y0 + (y1 - y0) * t + rnd.uniform(-amp, amp)) * S))
        out.append((pts[-1][0] * S, pts[-1][1] * S))
        return out

    def line(self, pts, fill=INK, width=4, amp=1.6):
        self.d.line(self._wob(pts, amp), fill=fill, width=width * S, joint="curve")

    def poly(self, pts, fill, outline=None, width=4, amp=1.8):
        p = self._wob(pts + [pts[0]], amp)
        self.d.polygon(p, fill=fill)
        if outline:
            self.d.line(p, fill=outline, width=width * S, joint="curve")

    def blob(self, cx, cy, rx, ry, fill, outline=None, width=4, amp=1.5, n=28, a0=0, a1=360):
        pts = []
        for i in range(n + 1):
            a = math.radians(a0 + (a1 - a0) * i / n)
            pts.append((cx + rx * math.cos(a) + rnd.uniform(-amp, amp),
                        cy + ry * math.sin(a) + rnd.uniform(-amp, amp)))
        p = [(x * S, y * S) for x, y in pts]
        if fill:
            self.d.polygon(p, fill=fill)
        if outline:
            self.d.line(p, fill=outline, width=width * S, joint="curve")

    def arc(self, cx, cy, rx, ry, a0, a1, fill=INK, width=4, n=16):
        pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
        self.line(pts, fill, width, amp=0.8)

    def rrect(self, x0, y0, x1, y1, fill, outline=None, width=4, r=14):
        pts = [(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r),
               (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r)]
        self.poly(pts, fill, outline, width)

    def arrow(self, x0, y0, x1, y1, fill=ACC, width=5, dashed=False):
        if dashed:
            L = math.hypot(x1 - x0, y1 - y0); n = max(int(L // 30), 1)
            for i in range(n):
                t0, t1 = i / n, (i + 0.55) / n
                self.line([(x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0),
                           (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1)], fill, width)
        else:
            self.line([(x0, y0), (x1, y1)], fill, width)
        a = math.atan2(y1 - y0, x1 - x0)
        for s in (0.5, -0.5):
            self.line([(x1, y1), (x1 - 22 * math.cos(a - s), y1 - 22 * math.sin(a - s))], fill, width)

    def label(self, x, y, s, fill=DIM, size=22):
        self.text(x, y, s, F("mono600cyr", size), F("mono600lat", size), fill, tracking=2)

    # ---------- человек ----------
    def person(self, x, y, shirt=AMB, skin=SKIN, hair=(60, 44, 36), lhand=None, rhand=None,
               sit=False, look=0, hairstyle="short", k=1.0, smile=True):
        """x, y — точка под ногами (или под сиденьем при sit). Возвращает координаты головы."""
        hip_y = y - 118 * k
        sh_y = hip_y - 104 * k
        head_y = sh_y - 46 * k
        pants = (58, 70, 96)
        # ноги
        if sit:
            for sx in (-16, 16):
                self.line([(x + sx * k, hip_y), (x + (sx + 62) * k, hip_y + 6 * k),
                           (x + (sx + 66) * k, y)], pants, int(20 * k), amp=1.0)
                self.blob(x + (sx + 78) * k, y, 20 * k, 9 * k, (30, 30, 34))
        else:
            for sx in (-17, 17):
                self.line([(x + sx * k, hip_y - 4 * k), (x + sx * 1.15 * k, y - 6 * k)], pants, int(22 * k), amp=1.0)
                self.blob(x + (sx * 1.15 + 8) * k, y, 21 * k, 9 * k, (30, 30, 34))
        # туловище (свитер)
        self.poly([(x - 40 * k, sh_y + 8 * k), (x - 24 * k, sh_y - 8 * k), (x + 24 * k, sh_y - 8 * k),
                   (x + 40 * k, sh_y + 8 * k), (x + 34 * k, hip_y + 6 * k), (x - 34 * k, hip_y + 6 * k)],
                  shirt, amp=1.4)
        # руки
        lh = lhand or (x - 58 * k, hip_y - 6 * k)
        rh = rhand or (x + 58 * k, hip_y - 6 * k)
        for (sx, hand) in ((-36, lh), (36, rh)):
            ex = (x + sx * k + hand[0]) / 2 + (sx / 36) * 10 * k
            ey = (sh_y + hand[1]) / 2 + 16 * k
            self.line([(x + sx * k, sh_y + 8 * k), (ex, ey), hand], shirt, int(18 * k), amp=1.0)
            self.blob(hand[0], hand[1], 11 * k, 11 * k, skin)
        # шея и голова
        self.line([(x, sh_y - 6 * k), (x, head_y + 26 * k)], skin, int(16 * k), amp=0.5)
        self.blob(x, head_y, 34 * k, 37 * k, skin, amp=1.2)
        # волосы
        if hairstyle == "short":
            self.blob(x, head_y - 12 * k, 36 * k, 28 * k, hair, a0=180, a1=360, amp=2.0)
            self.blob(x - 4 * k, head_y - 30 * k, 26 * k, 12 * k, hair, amp=2.0)
        elif hairstyle == "long":
            self.blob(x, head_y - 10 * k, 38 * k, 30 * k, hair, a0=170, a1=370, amp=2.0)
            self.poly([(x - 38 * k, head_y - 8 * k), (x - 30 * k, head_y + 52 * k), (x - 18 * k, head_y + 30 * k),
                       (x - 22 * k, head_y - 6 * k)], hair)
            self.poly([(x + 38 * k, head_y - 8 * k), (x + 30 * k, head_y + 52 * k), (x + 18 * k, head_y + 30 * k),
                       (x + 22 * k, head_y - 6 * k)], hair)
        elif hairstyle == "bun":
            self.blob(x, head_y - 12 * k, 36 * k, 28 * k, hair, a0=180, a1=360, amp=2.0)
            self.blob(x + 6 * k, head_y - 46 * k, 15 * k, 14 * k, hair, amp=1.6)
        # лицо
        ex = look * 5 * k
        for sx in (-13, 13):
            self.blob(x + sx * k + ex, head_y + 2 * k, 3.6 * k, 4.2 * k, (40, 34, 32), amp=0.3, n=10)
        if smile:
            self.arc(x + ex, head_y + 12 * k, 11 * k, 8 * k, 20, 160, (120, 60, 50), max(int(3 * k), 2))
        else:
            self.line([(x - 8 * k + ex, head_y + 19 * k), (x + 8 * k + ex, head_y + 17 * k)], (120, 60, 50), max(int(3 * k), 2), amp=0.4)
        return x, head_y

    def bubble(self, x, y, w, h, text, tail=(0, 0), fill=PAPER, col=(30, 30, 34)):
        fc, fl = F("manrope700cyr", 24), F("manrope700lat", 24)
        tw = sum(self.d.textlength(ch, font=(fc if CYR.match(ch) else fl)) for ch in text) / S
        w = max(w, tw + 44)                      # облачко всегда шире текста
        if x + w > W - 24:
            x = W - 24 - w
        self.rrect(x, y, x + w, y + h, fill, outline=(196, 198, 192), width=3, r=18)
        self.poly([(x + 30, y + h - 4), (x + 60, y + h - 4), (x + 30 + tail[0], y + h + 26 + tail[1])], fill)
        self.text(x + 20, y + (h - 30) / 2, text, F("manrope700cyr", 24), F("manrope700lat", 24), col)

    def cat(self, x, y, col=PAPER, k=1.0):
        self.blob(x, y, 30 * k, 26 * k, col, amp=1.2)
        self.poly([(x - 26 * k, y - 14 * k), (x - 20 * k, y - 42 * k), (x - 6 * k, y - 22 * k)], col)
        self.poly([(x + 26 * k, y - 14 * k), (x + 20 * k, y - 42 * k), (x + 6 * k, y - 22 * k)], col)
        for sx in (-10, 10):
            self.arc(x + sx * k, y - 2 * k, 5 * k, 4 * k, 200, 340, (40, 34, 32), 3)
        self.arc(x, y + 8 * k, 6 * k, 4 * k, 20, 160, (40, 34, 32), 3)

    def save(self, name):
        # Композицию уменьшаем и ставим по центру с равными полями: в миниатюрах
        # и превью соцсетей текст не прижимается к краю, а сцена не обрезается.
        from PIL import ImageChops
        full = self.img.resize((W, H), Image.LANCZOS)
        box = ImageChops.difference(full, Image.new("RGB", (W, H), BG)).point(lambda v: 255 if v > 12 else 0).getbbox()
        if box:
            full = full.crop(box)
        k = min(W * 0.86 / full.width, H * 0.80 / full.height, 1.0)
        inner = full.resize((int(full.width * k), int(full.height * k)), Image.LANCZOS)
        out = Image.new("RGB", (W, H), BG)
        out.paste(inner, ((W - inner.width) // 2, (H - inner.height) // 2))
        path = os.path.join(OUT, name)
        out.save(path, quality=90)
        embed_provenance(path, inspect.stack()[1].function)
        print("saved", name)


# ================= СЦЕНЫ =================

def cover_mama():
    c = Canvas()
    c.layout(["КНИГА", "МАРИНА ПЕРЕСКОКОВА"], "Мама,", "я тимлид!",
             "Практические советы по руководству IT-командой",
             "и мой взгляд после госслужбы и Банка России")
    # пол
    c.line([(1040, 640), (1570, 640)], LINE, 3)
    # тимлид с чашкой машет команде
    c.person(1160, 640, shirt=AMB, hairstyle="bun", hair=(90, 52, 40), lhand=(1092, 470), rhand=(1222, 520), look=1)
    c.rrect(1210, 500, 1240, 534, PAPER, r=6)                     # чашка
    c.bubble(1010, 250, 250, 70, "Ну что, стендап?", tail=(70, 10))
    # команда котов за ноутбуками
    for i, (cx, col) in enumerate(((1330, PAPER), (1430, BLUE), (1522, PAPER))):
        c.cat(cx, 548 - (i % 2) * 14, col, k=0.95)
        c.rrect(cx - 40, 590, cx + 40, 640, (40, 52, 74), outline=(80, 100, 130), width=3, r=8)
        c.blob(cx, 615, 7, 7, ACC, amp=0.4, n=10)
    c.save("mama-ya-timlid-cover.jpg")


def cover_benzin():
    c = Canvas()
    c.layout(["АВТО", "ТОПЛИВО", "2026"], "Бензин Евро-3", "вернулся",
             "Что будет с нашими моторами", "и кому стоит напрячься уже сейчас")
    c.line([(1040, 650), (1570, 650)], LINE, 3)
    # колонка
    c.rrect(1360, 300, 1530, 650, (28, 34, 44), outline=BLUE, width=4, r=18)
    c.rrect(1384, 328, 1506, 410, (8, 16, 11), outline=(60, 70, 80), width=3, r=10)
    c.label(1398, 340, "АИ-95", ACC, 30)
    c.label(1398, 378, "К5? К3?", AMB, 20)
    for i in range(3):
        c.rrect(1384 + i * 44, 432, 1418 + i * 44, 466, (36, 40, 48), r=8)
    # шланг к руке человека
    c.line([(1360, 470), (1320, 500), (1300, 470)], (70, 80, 96), 7, amp=2.2)
    # человек с пистолетом, озадачен
    hx, hy = c.person(1200, 650, shirt=CORAL, hairstyle="short", lhand=(1140, 548), rhand=(1296, 466), look=1, smile=False)
    c.rrect(1288, 446, 1330, 470, (70, 80, 96), r=6)              # пистолет
    c.text(1236, hy - 118, "?", F("manrope700cyr", 64), F("manrope700lat", 64), AMB)
    c.text(1276, hy - 92, "?", F("manrope700cyr", 40), F("manrope700lat", 40), AMB)
    # капля с «S»
    c.blob(1108, 360, 26, 30, (70, 60, 30), outline=AMB, width=3)
    c.text(1098, 340, "S", F("manrope700cyr", 32), F("manrope700lat", 32), AMB)
    c.label(1064, 402, "сера ×15", AMB, 20)
    c.save("benzin-evro3-cover.jpg")


def cover_vpn():
    c = Canvas()
    c.layout(["ГАЙД", "СЕТЬ", "SELF-HOSTED"], "Свой VPN", "на AmneziaWG",
             "Сервер за пятнадцать минут без консоли",
             "и выборочная маршрутизация на Keenetic")
    c.line([(1040, 660), (1570, 660)], LINE, 3)
    # домик-контур
    c.line([(1050, 400), (1200, 270), (1350, 400)], (70, 80, 96), 5, amp=2.0)
    c.line([(1076, 388), (1076, 660)], (70, 80, 96), 5); c.line([(1324, 388), (1324, 660)], (70, 80, 96), 5)
    # диван и человек с ноутбуком
    c.rrect(1096, 540, 1300, 640, (52, 44, 70), r=26)
    c.rrect(1088, 500, 1130, 640, (62, 52, 84), r=18)
    c.person(1176, 650, shirt=ACC, hairstyle="long", hair=(70, 40, 30), sit=True,
             lhand=(1196, 520), rhand=(1250, 524), look=1)
    c.poly([(1196, 530), (1276, 530), (1268, 480), (1204, 480)], (40, 52, 74), outline=(90, 110, 140), width=3)
    # роутер на полке
    c.rrect(1226, 410, 1306, 440, (28, 34, 44), outline=BLUE, width=3, r=8)
    c.line([(1240, 410), (1236, 376)], BLUE, 3); c.line([(1292, 410), (1296, 376)], BLUE, 3)
    # туннель к серверу-облаку
    c.arrow(1330, 424, 1440, 330, ACC, 5)
    c.blob(1490, 290, 62, 40, (24, 40, 30), outline=ACC, width=4)
    c.label(1462, 278, "VPS", ACC, 24)
    c.rrect(1370, 360, 1398, 384, (20, 30, 24), outline=ACC, width=3, r=5)   # замочек
    c.arc(1384, 360, 9, 12, 180, 360, ACC, 3)
    c.save("vpn-awg-keenetic-cover.jpg")


def cover_split():
    c = Canvas()
    c.layout(["ГАЙД", "AMNEZIAVPN", "ЧАСТЬ 2"], "Раздельное", "туннелирование",
             "Список сайтов уходит в туннель, всё остальное",
             "идёт напрямую. Настройка в самом приложении")
    c.line([(1040, 650), (1570, 650)], LINE, 3)
    # человек на ходу с телефоном
    c.person(1150, 650, shirt=BLUE, hairstyle="short", hair=(40, 36, 40), lhand=(1092, 540), rhand=(1216, 470), look=1)
    c.rrect(1204, 420, 1240, 486, (28, 34, 44), outline=PAPER, width=3, r=8)
    # две дороги
    c.arrow(1256, 440, 1430, 330, ACC, 6)
    c.arrow(1256, 470, 1430, 560, BLUE, 6, dashed=True)
    c.blob(1490, 300, 66, 42, (24, 40, 30), outline=ACC, width=4)
    c.label(1456, 288, "VPN", ACC, 24)
    c.rrect(1322, 366, 1350, 390, (20, 30, 24), outline=ACC, width=3, r=5); c.arc(1336, 366, 9, 12, 180, 360, ACC, 3)
    c.rrect(1434, 530, 1560, 600, (24, 30, 40), outline=BLUE, width=4, r=16)
    c.label(1452, 552, "БАНК", BLUE, 24)
    c.label(1296, 296, "список", ACC, 20)
    c.label(1300, 560, "остальное", BLUE, 20)
    c.save("amnezia-split-cover.jpg")


def cover_openapi():
    c = Canvas()
    c.layout(["ИБ", "ФИНТЕХ", "СТАНДАРТЫ"], "Безопасность", "Open API",
             "Архитектура, токены и защита от атак:",
             "от Zero Trust и FAPI до ГОСТ и стандартов ЦБ")
    c.line([(1040, 650), (1570, 650)], LINE, 3)
    # банкир и финтех-разработчица обмениваются ключом через «шлюз»
    c.person(1120, 650, shirt=(70, 90, 140), hairstyle="short", hair=(50, 50, 56), rhand=(1216, 488), lhand=(1064, 540), look=1)
    c.person(1490, 650, shirt=CORAL, hairstyle="long", hair=(96, 56, 36), lhand=(1394, 488), rhand=(1546, 540), look=-1)
    # щит-шлюз между ними
    c.poly([(1250, 380), (1360, 380), (1360, 500), (1305, 570), (1250, 500)], (20, 34, 26), outline=ACC, width=5)
    c.line([(1280, 470), (1300, 496), (1336, 440)], ACC, 7, amp=1.0)
    # ключ-токен
    c.blob(1222, 470, 12, 12, None, outline=AMB, width=4); c.line([(1234, 470), (1262, 470)], AMB, 4)
    c.line([(1256, 470), (1256, 482)], AMB, 4)
    c.label(1256, 330, "{ API }", BLUE, 30)
    c.label(1090, 690, "БАНК", DIM, 20); c.label(1446, 690, "ФИНТЕХ", DIM, 20)
    c.save("open-api-cover.jpg")


def cover_agents():
    c = Canvas()
    c.layout(["ИБ", "ИИ-АГЕНТЫ", "АВТОМАТИЗАЦИЯ"], "Рутину — агенту,", "риски — под контроль",
             "Как автоматизировать работу с помощью ИИ",
             "и не открыть новую поверхность атаки", head=88)
    c.line([(1076, 650), (1570, 650)], LINE, 3)
    # стол
    c.rrect(1240, 520, 1560, 540, (70, 56, 44), r=6)
    c.line([(1262, 540), (1262, 650)], (70, 56, 44), 8); c.line([(1538, 540), (1538, 650)], (70, 56, 44), 8)
    # робот за ноутбуком
    c.rrect(1400, 380, 1500, 470, (28, 34, 44), outline=BLUE, width=4, r=18)
    c.line([(1450, 380), (1450, 350)], BLUE, 4); c.blob(1450, 344, 7, 7, ACC, amp=0.4, n=10)
    for sx in (-22, 22):
        c.blob(1450 + sx, 418, 9, 9, (8, 16, 11), outline=ACC, width=3)
    c.arc(1450, 440, 14, 8, 20, 160, ACC, 3)
    c.rrect(1416, 474, 1484, 520, (36, 44, 58), r=10)
    c.poly([(1300, 520), (1390, 520), (1380, 462), (1310, 462)], (40, 52, 74), outline=(90, 110, 140), width=3)
    # человек с чашкой, рука на кнопке
    c.person(1140, 650, shirt=AMB, hairstyle="short", hair=(60, 44, 36), lhand=(1080, 500), rhand=(1232, 500), look=1)
    c.rrect(1062, 462, 1094, 500, PAPER, r=6)
    c.arc(1078, 452, 8, 10, 200, 340, DIM, 3)
    c.blob(1248, 506, 20, 12, CORAL, outline=(140, 60, 50), width=3)
    c.label(1196, 552, "STOP", CORAL, 20)
    c.bubble(1330, 250, 210, 66, "Можно деплоить?", tail=(60, 8))
    c.save("ai-agents-cover.jpg")


def cover_risk():
    c = Canvas()
    c.layout(["ИИ", "РИСКИ", "РАЗБОР ОТЧЁТА"], "Отчёт о рисках", "Anthropic",
             "Как ИИ-лаборатория проверяет саму себя",
             "и чему у неё поучиться безопасникам", head=88)
    c.line([(1040, 650), (1570, 650)], LINE, 3)
    # большой лист отчёта
    c.poly([(1290, 250), (1540, 262), (1528, 610), (1278, 598)], PAPER, amp=1.2)
    c.text(1312, 282, "RISK REPORT", F("mono600cyr", 24), F("mono600lat", 24), (30, 30, 34), tracking=2)
    for i, wl in enumerate((190, 170, 196, 140, 182, 120)):
        c.line([(1312, 336 + i * 30), (1312 + wl, 338 + i * 30)], (150, 146, 136), 4, amp=0.8)
    # шкала риска на листе
    for i, col in enumerate(((190, 200, 190), (60, 170, 100), (200, 190, 170), (200, 180, 176))):
        c.rrect(1312 + i * 52, 534, 1356 + i * 52, 558, col, r=8)
    c.arrow(1330, 522, 1384, 522, (200, 120, 40), 4)
    # человек с лупой
    c.person(1140, 650, shirt=LILAC, hairstyle="short", hair=(70, 50, 40), lhand=(1078, 540), rhand=(1250, 430), look=1)
    c.blob(1290, 400, 38, 38, (210, 230, 240), outline=(60, 60, 66), width=6)
    c.line([(1262, 426), (1246, 442)], (60, 60, 66), 8)
    c.text(1268, 380, "!", F("manrope700cyr", 44), F("manrope700lat", 44), CORAL)
    c.save("anthropic-risk-report-cover.jpg")


def cover_openclaw():
    c = Canvas()
    c.layout(["SELF-HOSTED", "ИИ-АГЕНТ", "ТОКЕНЫ"], "Домашний агент", "и экономия токенов",
             "OpenClaw в отдельной виртуалке на NAS:",
             "изоляция, модели и куда уходит контекст", head=88)
    c.line([(1040, 650), (1570, 650)], LINE, 3)
    # мини-сервер, внутри — «комната» VM с агентом
    c.rrect(1320, 400, 1560, 650, (24, 28, 36), outline=BLUE, width=4, r=18)
    c.label(1340, 412, "NAS", BLUE, 20)
    c.rrect(1350, 450, 1530, 620, (14, 22, 17), outline=ACC, width=3, r=14)
    c.label(1366, 458, "VM", ACC, 20)
    RED = (214, 84, 72)
    c.blob(1440, 552, 44, 42, RED, amp=1.4)                        # агент-клешня
    for sx in (-1, 1):
        c.blob(1440 + sx * 52, 540, 15, 13, RED, amp=1.2)          # клешни
        c.line([(1440 + sx * 12, 512), (1440 + sx * 20, 494)], RED, 4)   # усики
        c.blob(1440 + sx * 14, 544, 8, 9, PAPER, amp=0.4, n=12)
        c.blob(1440 + sx * 14, 546, 4, 4.5, (30, 26, 26), amp=0.2, n=10)
    c.arc(1440, 566, 12, 7, 20, 160, (110, 36, 30), 3)
    for i in range(3):
        c.blob(1350 + i * 22, 636, 5, 5, ACC if i < 2 else (60, 66, 76), amp=0.3, n=10)
    # человек с телефоном получает сводку
    c.person(1150, 650, shirt=AMB, hairstyle="short", hair=(60, 44, 36),
             lhand=(1090, 540), rhand=(1222, 474), look=1)
    c.rrect(1208, 424, 1244, 490, (28, 34, 44), outline=PAPER, width=3, r=8)
    c.arrow(1346, 500, 1262, 462, ACC, 4, dashed=True)
    c.bubble(1060, 236, 200, 66, "Сводка готова!", tail=(110, 12))
    # счётчик контекста
    c.label(1330, 300, "КОНТЕКСТ · 42%", DIM, 20)
    c.rrect(1330, 334, 1560, 352, (34, 36, 42), r=8)
    c.rrect(1330, 334, 1427, 352, AMB, r=8)
    c.save("openclaw-cover.jpg")


def cover_sprut():
    c = Canvas()
    c.layout(["УМНЫЙ ДОМ", "ЛОКАЛЬНО", "ZIGBEE"], "Умный дом", "без облака",
             "Почему я выбрал Sprut.Hub 2",
             "и что проверить до покупки", head=92)
    c.line([(1040, 650), (1570, 650)], LINE, 3)
    # спрут-хаб на тумбе
    c.rrect(1270, 560, 1450, 650, (52, 44, 36), r=10)
    OCT = (150, 120, 220)
    # щупальца к устройствам (рисуем до тела)
    targets = [((1214, 258), AMB), ((1300, 250), BLUE), ((1470, 300), ACC), ((1540, 470), CORAL)]
    for (tx, ty), col in targets:
        mx, my = (1360 + tx) / 2 + (30 if tx < 1360 else -30), (470 + ty) / 2 + 40
        c.line([(1360, 480), (mx, my), (tx, ty + 34)], OCT, 9, amp=2.4)
    c.blob(1360, 490, 62, 56, OCT, amp=1.6)
    for sx in (-1, 1):
        c.line([(1360 + sx * 40, 530), (1360 + sx * 70, 556), (1360 + sx * 58, 560)], OCT, 9, amp=1.6)
        c.blob(1360 + sx * 20, 480, 10, 11, PAPER, amp=0.4, n=12)
        c.blob(1360 + sx * 20, 483, 5, 5.5, (30, 26, 40), amp=0.2, n=10)
    c.arc(1360, 508, 14, 8, 20, 160, (70, 50, 120), 3)
    # устройства: лампа, датчик, розетка, капля
    c.blob(1214, 248, 24, 26, AMB, amp=1.0); c.rrect(1204, 272, 1224, 288, (120, 110, 90), r=4)
    for a in (-60, -90, -120):
        import math as _m
        c.line([(1214 + 36 * _m.cos(_m.radians(a)), 248 + 36 * _m.sin(_m.radians(a))),
                (1214 + 50 * _m.cos(_m.radians(a)), 248 + 50 * _m.sin(_m.radians(a)))], AMB, 3)
    c.rrect(1272, 216, 1328, 272, (24, 30, 40), outline=BLUE, width=3, r=12); c.label(1282, 232, "24°", BLUE, 20)
    c.rrect(1442, 266, 1498, 322, (20, 34, 26), outline=ACC, width=3, r=12)
    for sx in (-9, 9):
        c.blob(1470 + sx, 294, 4, 4, ACC, amp=0.2, n=10)
    c.blob(1540, 462, 16, 20, (70, 36, 32), outline=CORAL, width=3)
    # довольный хозяин с кружкой, роутер без интернета не пугает
    c.person(1096, 650, shirt=ACC, hairstyle="short", hair=(60, 44, 36), lhand=(1052, 540), rhand=(1162, 520), look=1)
    c.rrect(1152, 490, 1182, 524, PAPER, r=6)
    c.label(1300, 600, "SPRUT.HUB", PAPER, 18)
    c.save("sprut-hub-cover.jpg")


def cover_biometria():
    """Реальная фотография книг в белой рамке-«полароиде» поверх фирменного макета."""
    from PIL import ImageFilter
    c = Canvas()
    c.layout(["КНИГА", "УЧЕБНОЕ ПОСОБИЕ", "2025"], "Биометрическая", "идентификация",
             "Новое учебное пособие под моей редакцией:",
             "метрики, право, угрозы, защита и практикум", head=84)
    photo = Image.open(os.path.join(OUT, "biometriya-posobie", "dva-posobiya.jpg")).convert("RGB")
    ph = 620 * S
    pw = round(photo.width * ph / photo.height)
    photo = photo.resize((pw, ph), Image.LANCZOS)
    pad = 18 * S
    size = (pw + 2 * pad, ph + 2 * pad + 36 * S)
    card = Image.new("RGB", size, PAPER)
    card.paste(photo, (pad, pad))
    card = card.rotate(4, resample=Image.BICUBIC, expand=True, fillcolor=(0, 0, 0))
    mask = Image.new("L", size, 255).rotate(4, resample=Image.BICUBIC, expand=True)
    x0, y0 = 1110 * S, 120 * S
    shadow = Image.new("RGB", card.size, (0, 0, 0))
    smask = mask.filter(ImageFilter.GaussianBlur(18 * S)).point(lambda v: int(v * 0.6))
    c.img.paste(shadow, (x0 + 14 * S, y0 + 20 * S), smask)
    c.img.paste(card, (x0, y0), mask)
    c.save("biometriya-posobie-cover.jpg")


def cover_biometria_kniga():
    """Фотография новой книги в рамке-«полароиде», как у обложки практикума."""
    from PIL import ImageFilter
    c = Canvas()
    c.layout([], "Вышла моя книга", "по биометрии",
             "Безопасность биометрической",
             "идентификации и аутентификации", head=84)
    photo = Image.open(os.path.join(OUT, "biometriya-kniga", "oblozhka-knigi.jpg")).convert("RGB")
    ph = 560 * S
    pw = round(photo.width * ph / photo.height)
    photo = photo.resize((pw, ph), Image.LANCZOS)
    pad = 18 * S
    size = (pw + 2 * pad, ph + 2 * pad + 36 * S)
    card = Image.new("RGB", size, PAPER)
    card.paste(photo, (pad, pad))
    card = card.rotate(4, resample=Image.BICUBIC, expand=True, fillcolor=(0, 0, 0))
    mask = Image.new("L", size, 255).rotate(4, resample=Image.BICUBIC, expand=True)
    x0, y0 = 1000 * S, 110 * S
    shadow = Image.new("RGB", card.size, (0, 0, 0))
    smask = mask.filter(ImageFilter.GaussianBlur(18 * S)).point(lambda v: int(v * 0.6))
    c.img.paste(shadow, (x0 + 14 * S, y0 + 20 * S), smask)
    c.img.paste(card, (x0, y0), mask)
    c.save("biometriya-kniga-cover.jpg")


def cover_research():
    c = Canvas()
    c.layout(["НАУКА", "2026", "4 СТАТЬИ"], "Мои исследования", "в 2026 году",
             "Нечёткая логика, скрытые марковские модели",
             "и данные с пропусками — про неопределённость", head=88)
    c.line([(1040, 650), (1570, 650)], LINE, 3)
    # доска
    c.rrect(1210, 200, 1560, 520, (24, 40, 32), outline=(90, 74, 56), width=8, r=10)
    c.line([(1236, 470), (1536, 470)], (200, 200, 190), 3)          # ось
    import math as _m
    pts = [(1236 + i * 6, 470 - 140 * _m.exp(-((i * 6 - 150) / 70) ** 2)) for i in range(51)]
    c.line(pts, AMB, 5, amp=1.0)                                     # функция принадлежности
    c.label(1236, 214, "РИСК", PAPER, 20)
    # скрытые состояния HMM
    for i, (sx, lab) in enumerate(((1270, "S1"), (1360, "S2"), (1450, "S3"))):
        c.blob(sx + 60, 262, 24, 24, None, outline=ACC, width=4)
        c.label(sx + 46, 250, lab, ACC, 18)
        if i < 2:
            c.arrow(sx + 88, 262, sx + 116, 262, ACC, 3)
    c.label(1470, 480, "?", CORAL, 30)
    # человек с мелом
    c.person(1120, 650, shirt=LILAC, hairstyle="short", hair=(60, 44, 36),
             lhand=(1060, 540), rhand=(1214, 380), look=1)
    c.rrect(1210, 370, 1226, 384, PAPER, r=3)
    c.save("issledovaniya-2026-cover.jpg")


def cover_jedi():
    c = Canvas()
    c.layout(["КНИГА", "ДОРОФЕЕВ", "ПРОДУКТИВНОСТЬ"], "Путь джедая", "пять уровней",
             "Как собрать свою методику продуктивности:",
             "вакцины, практики и индикаторы по уровням", head=92)
    c.line([(1040, 650), (1570, 650)], LINE, 3)
    # лестница из пяти ступеней
    x0, step_w, step_h = 1130, 86, 62
    for i in range(5):
        x = x0 + i * step_w
        top = 650 - (i + 1) * step_h
        c.rrect(x, top, x + step_w + 4, 650, (28 + i * 4, 34 + i * 4, 44 + i * 4),
                outline=(70, 80, 96), width=3, r=6)
        c.label(x + 32, top + 16, str(i + 1), ACC if i == 4 else DIM, 22)
    # смартфон экраном вниз у подножия
    c.rrect(1060, 630, 1112, 648, (30, 30, 34), outline=(90, 90, 96), width=3, r=6)
    # человек на третьей ступени со светящимся посохом
    sx, sy = x0 + 2 * step_w + 44, 650 - 3 * step_h
    c.person(sx, sy, shirt=(230, 222, 200), hairstyle="short", hair=(60, 44, 36),
             lhand=(sx - 58, sy - 118), rhand=(sx + 46, sy - 176), look=1)
    for w, col in ((16, (40, 90, 60)), (8, (110, 231, 150)), (3, (230, 255, 236))):
        c.line([(sx + 30, sy - 70), (sx + 78, sy - 300)], col, w, amp=0.6)
    c.save("put-dzhedaya-cover.jpg")



def cover_vault():
    c = Canvas()
    c.layout(["ПАРОЛИ", "SELF-HOSTED", "TRUENAS"], "Vaultwarden", "вместо KeePass",
             "Перенос базы без открытого файла,",
             "один адрес дома и снаружи, резервные копии", head=84)
    c.line([(1030, 650), (1580, 650)], LINE, 3)
    # файл базы KeePass с замком
    c.poly([(1050, 470), (1112, 470), (1134, 492), (1134, 574), (1050, 574)], PAPER, (60, 60, 64), 3)
    c.label(1062, 500, "KDBX", (40, 40, 44), 20)
    c.rrect(1076, 536, 1108, 562, AMB, outline=(90, 70, 30), width=3, r=4)
    c.arc(1092, 536, 11, 12, 180, 360, (90, 70, 30), 3)
    # перенос на сервер
    c.arrow(1146, 520, 1228, 520, ACC, 5, dashed=True)
    # домашний сервер-сейф
    c.rrect(1240, 380, 1390, 650, (30, 34, 42), outline=(84, 92, 108), width=4, r=12)
    for yy in (412, 444, 476):
        c.line([(1262, yy), (1368, yy)], (70, 78, 92), 3, amp=0.4)
        c.blob(1360, yy, 4, 4, ACC)
    c.blob(1315, 560, 46, 46, (22, 24, 30), (110, 231, 150), 4)
    c.blob(1315, 560, 10, 10, ACC)
    for a in range(0, 360, 60):
        import math
        c.line([(1315 + 20 * math.cos(math.radians(a)), 560 + 20 * math.sin(math.radians(a))),
                (1315 + 36 * math.cos(math.radians(a)), 560 + 36 * math.sin(math.radians(a)))], ACC, 3, amp=0.2)
    c.label(1262, 350, "vault", DIM, 22)
    # человек с телефоном, синхронизация
    px, py = 1500, 650
    c.person(px, py, shirt=(126, 178, 235), hairstyle="short", hair=(60, 44, 36),
             lhand=(px - 40, py - 150), rhand=(px - 52, py - 214), look=-1)
    c.rrect(px - 70, py - 252, px - 40, py - 200, (24, 24, 28), outline=(200, 200, 205), width=3, r=6)
    c.arrow(1400, 470, px - 78, py - 228, ACC, 4)
    c.save("vaultwarden-cover.jpg")


def cover_monitoring():
    import math
    c = Canvas()
    c.layout(["TRUENAS", "GRAFANA", "PROMETHEUS"], "Центр мониторинга", "домашнего сервера",
             "Один экран для дисков, приложений и ИИ-агента,",
             "предупреждения в Telegram без каскада дублей", head=84)
    c.line([(1030, 650), (1580, 650)], LINE, 3)
    # монитор с панелью
    c.rrect(1050, 330, 1420, 560, (24, 26, 32), outline=(90, 98, 112), width=4, r=14)
    c.rrect(1215, 560, 1255, 610, (60, 64, 74), width=3, r=4)
    c.rrect(1170, 606, 1300, 622, (60, 64, 74), width=3, r=6)
    # три плитки-показателя
    for i, (col, txt) in enumerate(((ACC, "CPU"), (AMB, "SMART"), (BLUE, "RAM"))):
        x = 1074 + i * 112
        c.rrect(x, 352, x + 98, 412, (32, 36, 44), outline=(70, 78, 92), width=3, r=8)
        c.label(x + 12, 360, txt, DIM, 16)
        c.line([(x + 14, 398), (x + 84, 398)], col, 6, amp=0.3)
    # график
    pts = [(1076 + k * 22, 500 - 40 * math.sin(k / 2.2) - (18 if k in (9, 10) else 0)) for k in range(15)]
    c.line(pts, ACC, 4, amp=0.6)
    c.line([(1076, 530), (1394, 530)], (60, 66, 78), 2, amp=0.3)
    # колокольчик уведомления над монитором
    c.blob(1418, 316, 26, 26, AMB, (120, 90, 30), 3)
    c.label(1410, 302, "!", (40, 30, 10), 24)
    # человек с телефоном
    px, py = 1500, 650
    c.person(px, py, shirt=(176, 150, 230), hairstyle="short", hair=(60, 44, 36),
             lhand=(px - 40, py - 150), rhand=(px - 52, py - 214), look=-1)
    c.rrect(px - 70, py - 252, px - 40, py - 200, (24, 24, 28), outline=(200, 200, 205), width=3, r=6)
    c.arrow(1446, 330, px - 74, py - 250, AMB, 4, dashed=True)
    c.save("truenas-monitoring-cover.jpg")


# ---------- обложки, перенесённые в скрипт при редизайне 14.11.2026 ----------

def _doc(c, x, y, w, h, title, lines=4, stamp=None):
    """Лист документа с заголовком-меткой, строками текста и (опционально) печатью."""
    c.rrect(x, y, x + w, y + h, PAPER, outline=(170, 172, 166), width=3, r=6)
    c.label(x + 16, y + 14, title, (60, 64, 60), 18)
    for i in range(lines):
        yy = y + 52 + i * 22
        c.line([(x + 16, yy), (x + w - 16 - (i % 2) * 30, yy)], (196, 198, 192), 4, amp=0.4)
    if stamp:
        c.blob(x + w - 40, y + h - 36, 24, 24, None, outline=stamp, width=4)
        c.line([(x + w - 52, y + h - 36), (x + w - 42, y + h - 26), (x + w - 26, y + h - 48)], stamp, 4, amp=0.3)


def cover_fintech():
    c = Canvas()
    c.layout([], "Комплаенс в финтехе:", "опыт с нормативкой",
             "Требования Банка России, ГОСТы и PCI DSS:",
             "как я с ними разбирался и что из этого вышло", head=72)
    c.line([(1030, 650), (1580, 650)], LINE, 3)
    # стопка нормативки
    _doc(c, 1090, 330, 170, 210, "ГОСТ 57580", stamp=TITLE_ACC)
    _doc(c, 1130, 290, 170, 210, "PCI DSS")
    _doc(c, 1170, 250, 170, 210, "Банк России", stamp=TITLE_ACC)
    # стол
    c.line([(1060, 560), (1400, 560)], (150, 120, 90), 10, amp=0.6)
    for lx in (1080, 1380):
        c.line([(lx, 560), (lx, 650)], (150, 120, 90), 8, amp=0.4)
    # человек с чек-листом
    px, py = 1480, 650
    c.person(px, py, shirt=BLUE, hairstyle="short", hair=(60, 44, 36),
             lhand=(px - 60, py - 190), rhand=(px - 20, py - 200), look=-1)
    c.rrect(px - 78, py - 250, px - 8, py - 170, PAPER, outline=(170, 172, 166), width=3, r=6)
    for i in range(3):
        yy = py - 232 + i * 22
        c.line([(px - 68, yy), (px - 60, yy + 6), (px - 50, yy - 6)], ACC, 3, amp=0.2)
        c.line([(px - 44, yy), (px - 18, yy)], (190, 192, 186), 3, amp=0.2)
    c.save("fintech-compliance-cover.jpg")


def cover_laws():
    c = Canvas()
    c.layout([], "Изменения в законах", "по ИБ в 2026 году",
             "ФСТЭК №117 вместо №17, КИИ, персональные данные,",
             "лицензирование: что поменяется и как подготовиться", head=84)
    c.line([(1030, 650), (1580, 650)], LINE, 3)
    # календарь 2026
    c.rrect(1040, 300, 1220, 510, PAPER, outline=(170, 172, 166), width=3, r=10)
    c.rrect(1040, 300, 1220, 350, CORAL, r=10)
    c.label(1096, 312, "2026", PAPER, 24)
    for r in range(4):
        for k in range(4):
            x0, y0 = 1060 + k * 38, 368 + r * 34
            c.rrect(x0, y0, x0 + 26, y0 + 22, (232, 233, 228), r=4)
    c.blob(1060 + 2 * 38 + 13, 368 + 34 + 11, 20, 18, None, outline=TITLE_ACC, width=4)
    # приказ: было №17 (зачёркнут) → стало №117
    _doc(c, 1250, 290, 130, 160, "№17", lines=3)
    c.line([(1258, 300), (1372, 440)], CORAL, 5, amp=0.4)
    c.arrow(1315, 462, 1315, 512, TITLE_ACC, 5)
    _doc(c, 1250, 520, 130, 124, "№117", lines=2, stamp=TITLE_ACC)
    # человек с новым приказом
    px, py = 1490, 650
    c.person(px, py, shirt=AMB, hairstyle="long", hair=(70, 48, 36),
             lhand=(px - 60, py - 170), rhand=(px + 50, py - 120), look=-1)
    c.save("izmeneniya-ib-2026-cover.jpg")


def cover_openclaw_month():
    import math
    c = Canvas()
    c.layout([], "OpenClaw", "месяц спустя",
             "Пять помощников и грабли домашнего ИИ:",
             "молчащий Telegram, reload, нехватка памяти", head=92)
    c.line([(1030, 650), (1580, 650)], LINE, 3)
    # сервер-коробка с агентом
    c.rrect(1150, 400, 1350, 600, (30, 34, 42), outline=(84, 92, 108), width=4, r=14)
    c.blob(1250, 490, 46, 40, CORAL, amp=1.0)                      # «краб»-агент
    for sx in (-16, 16):
        c.blob(1250 + sx, 480, 7, 8, PAPER, amp=0.3, n=10)
        c.blob(1250 + sx, 482, 3, 4, (30, 30, 34), amp=0.2, n=8)
    for sx in (-1, 1):
        c.line([(1250 + sx * 40, 476), (1250 + sx * 70, 450)], CORAL, 8, amp=0.6)
        c.blob(1250 + sx * 76, 444, 12, 10, CORAL, amp=0.6)
    c.line([(1180, 570), (1320, 570)], (70, 78, 92), 3, amp=0.3)
    # пять помощников вокруг
    tiles = [(1100, 300, BLUE), (1190, 250, AMB), (1300, 250, LILAC), (1390, 300, ACC), (1420, 400, CORAL)]
    for i, (x, y, col) in enumerate(tiles):
        c.rrect(x, y, x + 64, y + 56, PAPER, outline=col, width=4, r=10)
        c.line([(x + 14, y + 22), (x + 50, y + 22)], col, 4, amp=0.3)
        c.line([(x + 14, y + 36), (x + 38, y + 36)], (196, 198, 192), 4, amp=0.3)
        c.line([(x + 32, y + 56), (1250, 420)], (196, 198, 192), 2, amp=0.6)
    # предупреждение
    c.poly([(1470, 520), (1500, 470), (1530, 520)], AMB, (120, 90, 30), 3)
    c.label(1494, 488, "!", (40, 30, 10), 22)
    c.save("october-2026/openclaw-month-later-cover.png")


def cover_wd60():
    c = Canvas()
    c.layout([], "Отказ резервного", "диска на 6 ТБ",
             "WD60EFRX: рост SMART 5 при статусе PASSED",
             "и остановка резервного пула", head=88)
    c.line([(1030, 650), (1580, 650)], LINE, 3)
    # NAS
    c.rrect(1060, 380, 1220, 640, (30, 34, 42), outline=(84, 92, 108), width=4, r=10)
    for i in range(4):
        y = 404 + i * 56
        c.rrect(1078, y, 1202, y + 44, (44, 50, 60), outline=(70, 78, 92), width=3, r=6)
        c.blob(1186, y + 22, 5, 5, CORAL if i == 2 else ACC)
    # вынутый диск с треснувшей пластиной
    c.rrect(1270, 360, 1450, 590, (196, 200, 204), outline=(120, 124, 128), width=4, r=10)
    c.blob(1360, 450, 66, 66, (150, 156, 162), outline=(110, 114, 120), width=3)
    c.blob(1360, 450, 14, 14, (110, 114, 120))
    c.line([(1320, 430), (1352, 468), (1340, 500)], CORAL, 4, amp=0.6)
    c.label(1290, 540, "WD60EFRX", (50, 52, 56), 20)
    # SMART 5: растущий счётчик
    c.rrect(1460, 270, 1580, 340, PAPER, outline=(170, 172, 166), width=3, r=8)
    c.label(1474, 282, "SMART 5", (60, 64, 60), 16)
    c.line([(1474, 326), (1510, 318), (1540, 304), (1566, 286)], CORAL, 4, amp=0.3)
    c.poly([(1500, 600), (1530, 548), (1560, 600)], AMB, (120, 90, 30), 3)
    c.label(1524, 566, "!", (40, 30, 10), 22)
    c.save("october-2026/wd60efrx-backup-failure-cover.png")


def cover_ted():
    c = Canvas()
    c.layout([], "Победи", "прокрастинацию!",
             "Что происходит в голове мастера прокрастинации",
             "и почему это про каждого из нас", head=92)
    c.line([(1030, 650), (1580, 650)], LINE, 3)
    # экран на сцене: часы и список дел
    c.rrect(1080, 230, 1420, 470, PAPER, outline=(170, 172, 166), width=4, r=12)
    c.blob(1170, 340, 62, 62, None, outline=INK, width=4)
    c.line([(1170, 340), (1170, 300)], INK, 4, amp=0.2)
    c.line([(1170, 340), (1204, 356)], CORAL, 4, amp=0.2)
    for i in range(4):
        y = 282 + i * 42
        c.rrect(1270, y, 1292, y + 22, (232, 233, 228), outline=(170, 172, 166), width=2, r=4)
        c.line([(1306, y + 11), (1396 - i * 12, y + 11)], (190, 192, 186), 4, amp=0.3)
    c.line([(1274, 293), (1281, 300), (1290, 286)], ACC, 3, amp=0.1)
    # сцена
    c.blob(1310, 652, 230, 16, (210, 70, 60), amp=0.6)
    # спикер
    c.person(1480, 640, shirt=(60, 64, 72), hairstyle="short", hair=(60, 44, 36),
             lhand=(1430, 520), rhand=(1540, 560), look=-1)
    c.save("ted-urban-cover.jpg")


def cover_welcome():
    c = Canvas()
    c.layout([], "Константин", "Стародубов",
             "Наука о безопасности · Комплаенс ИБ · Финтех",
             "starodubov.pro", head=100)
    c.line([(1030, 650), (1580, 650)], LINE, 3)
    # стол с ноутбуком и камерой
    c.line([(1080, 560), (1420, 560)], (150, 120, 90), 10, amp=0.6)
    for lx in (1100, 1400):
        c.line([(lx, 560), (lx, 650)], (150, 120, 90), 8, amp=0.4)
    c.rrect(1130, 440, 1300, 548, (30, 34, 42), outline=(84, 92, 108), width=4, r=8)
    c.line([(1110, 556), (1320, 556)], (84, 92, 108), 8, amp=0.3)
    c.line([(1156, 470), (1236, 470)], ACC, 4, amp=0.2)
    c.line([(1156, 494), (1270, 494)], (110, 118, 132), 4, amp=0.2)
    c.line([(1156, 518), (1214, 518)], (110, 118, 132), 4, amp=0.2)
    c.rrect(1330, 500, 1400, 552, (40, 40, 44), outline=(90, 90, 96), width=3, r=8)
    c.blob(1365, 526, 16, 16, (90, 96, 108), outline=(150, 156, 166), width=3)
    # человек машет
    px, py = 1500, 650
    c.person(px, py, shirt=TITLE_ACC, hairstyle="short", hair=(60, 44, 36),
             lhand=(px - 58, py - 120), rhand=(px + 40, py - 290), look=-1)
    c.bubble(1380, 330, 120, 56, "Привет!", tail=(10, 0))
    c.save("welcome-blog-cover-v2.png")

def cover_cmr_smr():
    c = Canvas()
    c.layout([], "CMR или SMR", "и почему DAS не NAS",
             "Какие диски ставить в NAS и чем рискует",
             "хранилище на USB-корпусе", head=84)
    c.line([(1030, 660), (1500, 660)], LINE, 3)
    # пластины: дорожки CMR с промежутками и SMR внахлёст
    for cx, smr in ((1120, False), (1380, True)):
        cy = 330
        c.blob(cx, cy, 110, 110, (214, 218, 222), outline=(130, 136, 142), width=4)
        if smr:
            for i in range(7):
                r = 96 - i * 9
                c.arc(cx, cy, r, r, 200, 340, AMB if i % 2 else CORAL, 11)
        else:
            for i in range(5):
                r = 96 - i * 14
                c.arc(cx, cy, r, r, 200, 340, ACC, 7)
        c.blob(cx, cy, 15, 15, (120, 126, 132))
        c.label(cx - 22, cy + 126, "SMR" if smr else "CMR", (50, 52, 56), 22)
    # NAS: диски прямо в корпусе, сеть
    c.rrect(1050, 530, 1190, 650, (30, 34, 42), outline=(84, 92, 108), width=4, r=10)
    for i in range(2):
        y = 548 + i * 48
        c.rrect(1066, y, 1174, y + 36, (44, 50, 60), outline=(70, 78, 92), width=3, r=6)
        c.blob(1160, y + 18, 5, 5, ACC)
    c.label(1092, 674, "NAS", (50, 52, 56), 20)
    # DAS: корпус на USB-кабеле к мини-ПК
    c.rrect(1280, 530, 1420, 650, (196, 200, 204), outline=(120, 124, 128), width=4, r=10)
    for i in range(2):
        y = 548 + i * 48
        c.rrect(1296, y, 1404, y + 36, (170, 174, 178), outline=(120, 124, 128), width=3, r=6)
        c.blob(1390, y + 18, 5, 5, CORAL if i == 0 else AMB)
    c.line([(1420, 610), (1452, 622), (1470, 600), (1486, 612)], (90, 96, 108), 6, amp=1.2)
    c.rrect(1480, 590, 1540, 650, (60, 66, 78), outline=(90, 96, 108), width=3, r=8)
    c.label(1320, 674, "DAS", (50, 52, 56), 20)
    c.save("cmr-smr-nas-cover.jpg")

def cover_gh_deploy():
    c = Canvas()
    c.layout([], "Деплой из GitHub", "в облако без ключей",
             "GitHub Actions, федерация удостоверений",
             "и бакет Yandex Object Storage", head=84)
    c.line([(1030, 640), (1500, 640)], LINE, 3)
    # окно репозитория с веткой main
    c.rrect(1030, 300, 1190, 440, PAPER, outline=(170, 172, 166), width=4, r=12)
    c.line([(1060, 330), (1060, 410)], (90, 96, 108), 5, amp=0.4)
    c.line([(1060, 360), (1110, 340), (1150, 340)], ACC, 5, amp=0.4)
    for x, y, col in ((1060, 330, (90, 96, 108)), (1060, 410, (90, 96, 108)), (1150, 340, ACC)):
        c.blob(x, y, 9, 9, col)
    c.label(1080, 400, "main", (50, 52, 56), 20)
    # обмен токена: жетон вместо ключа
    c.arrow(1200, 370, 1270, 370, ACC, 5)
    c.blob(1310, 370, 34, 34, AMB, outline=(150, 112, 40), width=4)
    c.label(1292, 360, "JWT", (60, 44, 10), 16)
    c.arrow(1352, 370, 1410, 370, ACC, 5)
    # облако с бакетом
    for cx, cy, r in ((1450, 360, 46), (1500, 330, 56), (1550, 365, 44), (1500, 385, 50)):
        c.blob(cx, cy, r, r * 0.8, BLUE)
    c.poly([(1460, 470), (1540, 470), (1528, 600), (1472, 600)], (214, 218, 222), (120, 124, 128), 4)
    c.blob(1500, 470, 40, 10, (196, 200, 204), outline=(120, 124, 128), width=3)
    c.arrow(1500, 410, 1500, 455, ACC, 5)
    # перечёркнутый ключ
    c.line([(1250, 560), (1330, 560)], (120, 124, 128), 7, amp=0.4)
    c.blob(1235, 560, 22, 22, None, outline=(120, 124, 128), width=6)
    c.line([(1312, 560), (1312, 578)], (120, 124, 128), 6, amp=0.3)
    c.line([(1215, 600), (1345, 520)], CORAL, 6, amp=0.4)
    c.save("github-yandex-deploy-cover.jpg")

def cover_homelab():
    c = Canvas()
    c.layout([], "Пересобрал home lab:", "данные отдельно",
             "Synology с зеркалом под файлы,",
             "Proxmox на мини-ПК под сервисы", head=84)
    # NAS на четыре отсека: два диска в зеркале, два отсека свободны
    c.rrect(1090, 150, 1270, 380, (30, 34, 42), outline=(84, 92, 108), width=4, r=14)
    for i in range(4):
        x = 1106 + i * 40
        filled = i < 2
        c.rrect(x, 170, x + 32, 330, (52, 58, 70) if filled else (40, 45, 54),
                outline=(70, 78, 92), width=3, r=6)
        if filled:
            c.blob(x + 16, 314, 5, 5, ACC)
    c.arc(1142, 150, 40, 24, 200, 340, ACC, 5)
    c.label(1158, 400, "NAS", (50, 52, 56), 20)
    # сеть между узлами
    c.line([(1270, 300), (1330, 300)], (90, 96, 108), 5, amp=0.6)
    c.blob(1300, 300, 8, 8, ACC)
    # мини-ПК с контейнерами Proxmox
    c.rrect(1330, 260, 1530, 350, (196, 200, 204), outline=(120, 124, 128), width=4, r=14)
    for i, col in enumerate((ACC, BLUE, AMB, ACC)):
        x = 1344 + i * 46
        c.rrect(x, 200 - (i % 2) * 16, x + 36, 238 - (i % 2) * 16, col, outline=(70, 78, 92), width=3, r=5)
    c.blob(1510, 332, 5, 5, ACC)
    c.label(1384, 370, "Proxmox", (50, 52, 56), 20)
    # ИБП под обоими узлами
    c.rrect(1260, 450, 1380, 540, (60, 66, 78), outline=(90, 96, 108), width=3, r=8)
    c.line([(1312, 468), (1300, 496), (1324, 496), (1310, 524)], AMB, 5, amp=0.3)
    c.line([(1110, 380), (1110, 495), (1260, 495)], (90, 96, 108), 4, amp=0.5)
    c.line([(1380, 495), (1500, 495), (1500, 350)], (90, 96, 108), 4, amp=0.5)
    c.label(1300, 560, "ИБП", (50, 52, 56), 20)
    c.line([(1060, 620), (1540, 620)], LINE, 3)
    c.save("homelab-rebuild-cover.jpg")


def cover_ssh_keys():
    c = Canvas()
    c.layout([], "Вход по SSH", "по ключу",
             "Зачем он нужен, как настроить",
             "и как входить одним словом", head=84)
    c.line([(1040, 640), (1550, 640)], LINE, 3)
    # ноутбук: экран с приглашением командной строки
    c.rrect(1050, 330, 1250, 470, (30, 34, 42), outline=(84, 92, 108), width=4, r=12)
    c.line([(1074, 366), (1092, 380), (1074, 394)], ACC, 5, amp=0.3)
    c.line([(1104, 394), (1150, 394)], (200, 204, 210), 5, amp=0.3)
    c.label(1074, 420, "ssh media", (170, 176, 186), 18)
    c.poly([(1030, 470), (1270, 470), (1290, 500), (1010, 500)], (196, 200, 204), (120, 124, 128), 4)
    # ключ летит к серверу
    c.blob(1310, 300, 24, 24, None, outline=AMB, width=7)
    c.line([(1334, 300), (1404, 300)], AMB, 7, amp=0.3)
    c.line([(1380, 300), (1380, 320)], AMB, 6, amp=0.2)
    c.line([(1400, 300), (1400, 316)], AMB, 6, amp=0.2)
    c.arrow(1290, 400, 1410, 400, ACC, 5)
    # сервер из трёх блоков с индикаторами
    for i in range(3):
        y = 300 + i * 64
        c.rrect(1420, y, 1550, y + 52, (52, 58, 70), outline=(84, 92, 108), width=4, r=8)
        c.blob(1444, y + 26, 6, 6, ACC)
        c.line([(1470, y + 26), (1530, y + 26)], (96, 104, 120), 4, amp=0.3)
    # замок на сервере
    c.arc(1485, 268, 22, 22, 180, 360, (90, 96, 108), 6)
    c.rrect(1458, 266, 1512, 300, AMB, outline=(150, 112, 40), width=4, r=6)
    c.blob(1485, 283, 5, 5, (90, 66, 20))
    # зачёркнутое поле пароля
    c.rrect(1090, 540, 1290, 596, PAPER, outline=(170, 172, 166), width=4, r=10)
    for i in range(5):
        c.blob(1118 + i * 34, 568, 7, 7, (120, 124, 128))
    c.line([(1076, 606), (1304, 530)], CORAL, 6, amp=0.4)
    c.save("ssh-keys-cover.jpg")


def cover_finder_grid():
    c = Canvas()
    c.layout([], "Значки в macOS", "по сетке",
             "Finder и рабочий стол",
             "без уехавших за край файлов", head=84)
    c.line([(1000, 640), (1560, 640)], LINE, 3)

    def window(x0, y0, x1, y1):
        c.rrect(x0, y0, x1, y1, PAPER, outline=(150, 154, 150), width=4, r=14)
        c.line([(x0 + 4, y0 + 40), (x1 - 4, y0 + 40)], (200, 202, 198), 3, amp=0.3)
        for i, col in enumerate((CORAL, AMB, ACC)):
            c.blob(x0 + 24 + i * 22, y0 + 20, 7, 7, col)

    def icon(x, y, col):
        c.rrect(x, y, x + 36, y + 30, col, outline=(90, 96, 108), width=3, r=5)
        c.line([(x + 2, y + 44), (x + 34, y + 44)], (150, 154, 150), 3, amp=0.3)

    cols = (BLUE, AMB, ACC, LILAC, BLUE, CORAL)
    # слева: беспорядок, один значок вылез за край окна
    window(1000, 250, 1220, 500)
    for (x, y), col in zip(((1030, 310), (1120, 300), (1060, 410), (1150, 380), (1210, 330), (1020, 440)), cols):
        icon(x, y, col)
    c.arrow(1250, 440, 1312, 440, ACC, 5)
    # справа: те же значки ровной сеткой
    window(1330, 250, 1550, 500)
    for i, col in enumerate(cols):
        icon(1356 + (i % 3) * 64, 318 + (i // 3) * 82, col)
    c.save("finder-grid-cover.jpg")


def cover_synology_nov():
    c = Canvas()
    c.layout([], "Обновления DSM", "за ноябрь 2026",
             "Synology закрыла две уязвимости с CVSS 9.8:",
             "что исправлено и какие сборки ставить", head=84)
    c.line([(1030, 640), (1560, 640)], LINE, 3)
    # NAS на четыре отсека, два диска
    c.rrect(1060, 380, 1230, 620, (30, 34, 42), outline=(84, 92, 108), width=4, r=14)
    for i in range(4):
        x = 1076 + i * 38
        filled = i < 2
        c.rrect(x, 400, x + 30, 560, (52, 58, 70) if filled else (40, 45, 54),
                outline=(70, 78, 92), width=3, r=6)
        if filled:
            c.blob(x + 15, 544, 5, 5, ACC)
    c.blob(1210, 596, 6, 6, ACC)
    c.label(1116, 660, "DSM", (50, 52, 56), 20)
    # жучок-уязвимость, перечёркнутый
    bx, by = 1150, 250
    c.blob(bx, by, 40, 30, CORAL, outline=(150, 60, 50), width=4)
    c.blob(bx - 44, by, 14, 14, (150, 60, 50))
    for dy in (-18, 0, 18):
        c.line([(bx - 20, by + dy), (bx - 52, by + dy + 14)], (150, 60, 50), 4, amp=0.3)
        c.line([(bx + 20, by + dy), (bx + 52, by + dy + 14)], (150, 60, 50), 4, amp=0.3)
    c.line([(bx - 70, by + 50), (bx + 70, by - 50)], INK, 7, amp=0.4)
    c.label(bx - 34, by + 58, "CVSS 9.8", (150, 60, 50), 18)
    # стрелка обновления от сборки к NAS
    c.rrect(1340, 220, 1540, 300, PAPER, outline=(170, 172, 166), width=4, r=12)
    c.label(1364, 246, "7.4.1-90080-2", (40, 40, 44), 18)
    c.arrow(1400, 310, 1250, 430, ACC, 6)
    # щит с галочкой
    c.poly([(1340, 420), (1470, 420), (1470, 540), (1405, 610), (1340, 540)], (20, 34, 26), outline=ACC, width=5)
    c.line([(1372, 515), (1396, 545), (1440, 476)], ACC, 8, amp=1.0)
    c.save("synology-dsm-nov-2026-cover.jpg")


if __name__ == "__main__":
    import sys
    prepare_fonts()
    scenes = (cover_mama, cover_benzin, cover_vpn, cover_split, cover_openapi, cover_agents,
              cover_risk, cover_openclaw, cover_sprut, cover_biometria, cover_research, cover_jedi,
              cover_vault, cover_monitoring, cover_fintech, cover_laws, cover_openclaw_month,
              cover_wd60, cover_ted, cover_welcome, cover_cmr_smr, cover_gh_deploy, cover_homelab,
              cover_ssh_keys, cover_finder_grid, cover_biometria_kniga, cover_synology_nov)
    wanted = sys.argv[1:]                # напр.: make_covers.py openclaw
    for fn in scenes:
        if not wanted or any(w in fn.__name__ for w in wanted):
            fn()
