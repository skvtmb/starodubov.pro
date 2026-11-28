---
title: "MikroTik hAP ax3 с нуля: полный разбор конфигурации на RouterOS 7"
date: 2026-03-07T00:00:00+03:00
lastmod: 2026-11-29
draft: false
summary: "Разбор рабочей конфигурации роутера MikroTik hAP ax3 на RouterOS 7: Wi‑Fi 6, DHCP, DoH, WireGuard, split-tunnel для AI и YouTube, BGP, firewall, скрипты и обслуживание."
description: "Настройка MikroTik hAP ax3 на RouterOS 7 с нуля: Wi-Fi 6, DHCP, DoH, WireGuard, split-tunnel, BGP, firewall и скрипты. Разбор рабочего конфига."
series: "net"
categories: ["Технологии"]
tags: ["сеть", "железо"]
cover:
  image: "/images/external/mikrotik-hap-ax3-diagram.png"
  alt: "MikroTik hAP ax³: блок-схема устройства (Block Diagram)"
  caption: "Официальная блок-схема hAP ax³ (источник: MikroTik)"
---

Роутер с Wi‑Fi 6 (802.11ax) жалко просто включить и забыть. Хочется понять, что даёт новый стандарт, как выжать из него пользу и где лежат типичные грабли. Здесь я собрал разбор своей рабочей конфигурации **MikroTik hAP ax3** на **RouterOS 7.21.3**: от схемы и сброса до Wi‑Fi, VPN, BGP и скриптов. Если нужна пошаговая настройка «с нуля» с картинками и тестами, ориентируйтесь на [статью на Gregory Gost про hAP ax3 и RouterOS 7](https://gregory-gost.ru/mikrotik-perehodim-na-routeros-7-i-wi-fi-6-802-11ax-nastroika-hap-ax3/).

*Обновлено 29 ноября 2026 года. Конфиг собран на 7.21.3, а сейчас актуальны stable 7.25.2 и long-term 7.24.7. Места, где в новых версиях изменился синтаксис, отмечены в тексте.*

---

## 0. Кратко об устройстве hAP ax3 и RouterOS 7

![Блок-схема MikroTik hAP ax³: расположение чипов и интерфейсов](/images/external/mikrotik-hap-ax3-diagram.png "Официальный Block Diagram hAP ax³, источник: MikroTik")

**hAP ax³** представляет собой полноценный роутер с Wi‑Fi 6. Внешне это привычный MikroTik: чёрный корпус, приятный soft-touch, ничего лишнего. Выше приведена официальная блок-схема платы (Block Diagram) с сайта производителя: где стоят процессор IPQ-6010, радиомодули, порты и USB. Фотографии корпуса и спецификация есть на странице продукта: [mikrotik.com/product/hap_ax3](https://mikrotik.com/product/hap%5Fax3).

Под крышкой: ARM 64-bit, процессор **IPQ-6010** (4 ядра, авточастота 864–1800 МГц), 1 ГБ RAM и 128 МБ NAND. Порты: один на 2.5G и четыре гигабитных Ethernet, плюс USB 3.0 (до 1.5 А), что удобно для флешки с бэкапами. Беспроводная часть заявлена как **AX1800**: до 574 Mbit/s на 2.4 ГГц и до 1200 Mbit/s на 5 ГГц, два радиомодуля (Qualcomm QCN-5022 и QCN-5052), стандарты 802.11b/g/n/ax и 802.11a/n/ac/ax. То есть и старые устройства подключатся, и новые смогут использовать Wi‑Fi 6. Габариты 251×130×39 мм, рабочая температура от −20 до +70 °C, для дома с запасом.

**RouterOS 7** компания MikroTik впервые показала в 2019 году на MUM в России; стабильной ветка стала в декабре 2021-го. hAP ax3 выпускается сразу с седьмой версией. От шестой её отличает новое ядро Linux (5+): поддержка современных Wi‑Fi чипов, 5G-модемов и другой периферии, которой не было на старом ядре. Ветка long-term у v7 появилась только в январе 2026 года (7.20.x), в ноябре 2026 года это уже 7.24.x. Я живу на stable. Важный нюанс: Wi‑Fi 6 на чипах Qualcomm в ROS 7 вынесен в отдельный пакет **wifi-qcom**. При обновлении прошивки его нужно ставить вместе с основным пакетом, иначе беспроводная часть не заработает. Подробная спецификация, фото платы и пошаговая настройка есть в [статье Gregory Gost](https://gregory-gost.ru/mikrotik-perehodim-na-routeros-7-i-wi-fi-6-802-11ax-nastroika-hap-ax3/).

---

## 1. Что мы в итоге строим

Сначала общая картина, чтобы потом не блуждать по разделам. Роутер здесь служит и точкой входа в интернет (WAN по DHCP от провайдера), и центром всей домашней сети и Wi‑Fi.

**Сеть и порты.** Один порт (`ether1`) отдан под WAN, четыре остальных плюс Wi‑Fi объединены в один LAN bridge. То есть и проводные устройства, и беспроводные оказываются в одной подсети. Два SSID: основной, условно `home-wifi`, для телефонов, ноутбуков и всего привычного; отдельный `iot-guest` на 2.4 ГГц для умных лампочек, датчиков, принтера и прочего, что не хочется мешать с основным трафиком. Локальная сеть: классические `192.168.10.0/24`, роутер на `.1`, DHCP раздаёт адреса из пула (например 100–254).

**Интернет и DNS.** DNS не доверяем провайдеру: всё идёт через **AdGuard DoH** на роутере, а клиентов принудительно перенаправляем на него, чтобы даже при ручной настройке DNS на устройстве запросы шли через наш фильтр.

**VPN и маршрутизация.** Подняты **WireGuard** и **L2TP/IPsec**: два варианта на выбор или в запас. Часть трафика (например AI-сервисы и YouTube) уходит через WireGuard по отдельной routing table и mangle, остальное идёт напрямую через провайдера. Для обхода блокировок используются BGP-подписки (antifilter.download и antifilter.network): маршруты подтягиваются динамически, трафик к нужным префиксам уходит через VPN.

**Безопасность и обслуживание.** Доступ к управлению (SSH, Winbox) только из LAN. Firewall, DDoS-защита, отключённые лишние сервисы. Плюс скрипты: резервные копии на USB, проверка обновлений RouterOS и уведомления в Telegram, мониторинг доступности хоста, сбор IP для YouTube из DNS-кэша и импорт списков подсетей. Всё это завязано на scheduler, чтобы работало само.

Дальше расскажу, как к этой схеме прийти по шагам и что важно не упустить.

---

## 2. С чего начать с нуля

Сначала обновите RouterOS: Main package и **wifi-qcom** из Extra packages. Затем переносите настройки по частям. Полный порядок ручной настройки собран в [разделе 27](#27-порядок-настройки-вручную). Так меньше шансов что-то сломать в уже работающем.

---

## 2.1. Сброс и обновление прошивки

Роутер из коробки уже настроен под типовой сценарий. Чтобы собрать свою схему, конфигурацию лучше сбросить. Подключаться удобнее к порту **Eth2** (красный): у заводской конфигурации в Eth1 (зелёный) обычно предполагается кабель провайдера, и после сброса вы не потеряете связь с ПК. На компьютере выставляем статический IP, например 192.168.88.250/24, заходим в WinBox по MAC-адресу и выполняем:

```routeros
system reset-configuration no-defaults=yes skip-backup=yes
```

После сброса у роутера не будет IP, поэтому подключаемся снова по MAC. Заводской пароль написан на наклейке **Product information** на выдвижной площадке под корпусом: «всё как у взрослых», ничего не придумываем.

Частая ошибка: попытаться залить бэкап со старого роутера и «чуть подправить». Версия ОС и железо другие, лучше не рисковать. Разумнее экспортировать конфиг с предыдущего устройства (`export file=myconfig`), сохранить файл и переносить настройки по частям, сверяясь с документацией. Ошибки так виднее, да и в конфиге начинаешь разбираться.

Обновление до актуальной stable (или long-term): скачиваем **Main package** и из архива **Extra packages** достаём пакет **wifi-qcom**. Оба файла перетаскиваем в WinBox на роутер и перезагружаем. Роутер сам подхватит пакеты и обновится. После перезагрузки снова заходим и продолжаем настройку.

---

## 3. Диск и хранение резервных копий

Встроенной памяти у роутера немного (128 МБ NAND), и таскать туда тяжёлые backup’ы не хочется. Удобнее сразу завести флешку: разбить её как отдельный раздел и складывать туда и бинарные backup’ы, и текстовые export’ы. Пример создания раздела (размер под свой носитель):

```routeros
/disk
add parent=usb1 partition-number=1 partition-offset=512 partition-size=15676210688 type=partition
```

Файлы резервных копий и экспортов тогда лежат, например, в `usb1-part1/backup/`. И место не жрём с роутера, и при перепрошивке или смене устройства архив под рукой.

---

## 4. Именование интерфейсов

По умолчанию интерфейсы называются ether1, ether2 и т.д. В конфиге и в головах быстро путаешься. Лучше сразу переименовать их во что-то читаемое:

```routeros
/interface ethernet
set [ find default-name=ether1 ] name=LAN-Eth1
set [ find default-name=ether2 ] name=LAN-Eth2
set [ find default-name=ether3 ] name=LAN-Eth3
set [ find default-name=ether4 ] name=LAN-Eth4
set [ find default-name=ether5 ] name=LAN-Eth5
```

В моей схеме `LAN-Eth1` по факту используется как WAN (кабель провайдера). Название, конечно, сбивает с толку, правильнее было бы что-то вроде `WAN-Eth1`. Но раз уж в рабочем конфиге имя прижилось, я его не трогал. Если настраиваете с нуля, можно сразу задать осмысленные имена: так и в списке интерфейсов всё будет сортироваться понятнее.

---

## 5. Bridge для локальной сети

Один общий bridge объединяет все LAN-интерфейсы и Wi‑Fi в один L2-сегмент:

```routeros
/interface bridge
add comment=LAN mtu=1500 name=LAN-Bridge protocol-mode=none
```

В него добавляются порты `LAN-Eth2`…`LAN-Eth5`, радиомодули `LAN-wifi5ghz` и `LAN-wifi24ghz`, а также виртуальный интерфейс для IoT (`iot-guest`). И основная сеть, и «умный дом» оказываются в одной подсети; разделение только по SSID и security profile, без VLAN. Для домашнего сценария этого часто хватает: устройства видят друг друга, при необходимости можно вынести IoT в отдельный VLAN позже.

Добавление портов в bridge (виртуальный интерфейс IoT создаётся в §8 и тогда же добавляется в bridge). Имена `LAN-wifi5ghz` и `LAN-wifi24ghz` появляются только после переименования `wifi1`/`wifi2` в §7, так что две последние строки выполняю уже после него:

```routeros
/interface bridge port
add bridge=LAN-Bridge interface=LAN-Eth2
add bridge=LAN-Bridge interface=LAN-Eth3
add bridge=LAN-Bridge interface=LAN-Eth4
add bridge=LAN-Bridge interface=LAN-Eth5
add bridge=LAN-Bridge interface=LAN-wifi5ghz
add bridge=LAN-Bridge interface=LAN-wifi24ghz
```

---

## 6. Списки интерфейсов

Чтобы не привязывать firewall и NAT к конкретным портам (которые потом можно перекинуть), в RouterOS удобно пользоваться **interface list**. Я завёл три: `LAN` (в нём bridge), `WAN` (порт с провайдером), `VPN` (интерфейс WireGuard). Все правила фильтрации, NAT, raw и mangle ссылаются на эти списки. Поменял порт, обновил членство в списке, а правила остаются теми же.

Создание списков и привязка интерфейсов (член списка = интерфейс, по которому потом фильтруем):

```routeros
/interface list
add name=LAN
add name=WAN
add name=VPN comment=VPN

/interface list member
add interface=LAN-Bridge list=LAN
add interface=LAN-Eth1 list=WAN
add interface=wireguard1 list=VPN
```

Дополнительно имеет смысл включить **neighbor discovery** только для LAN, чтобы WinBox и прочие утилиты видели роутер в списке соседей только с внутренней сети: `/ip neighbor discovery-settings set discover-interface-list=LAN`.

---

## 7. Wi‑Fi 6: основная домашняя сеть

Настройки в RouterOS 7 разнесены по меню **WiFi** (Security, Channel, Configuration); отдельного «Advanced Mode» больше нет, все опции на виду.

### Что даёт стандарт 802.11ax (Wi‑Fi 6)

Кроме заявленных скоростей, есть вещи, которые реально чувствуются в быту. **Beamforming**: роутер «подстраивает» луч под клиента, приём и передача стабильнее. **WPA3** даёт более стойкую аутентификацию. **OFDMA** (то, что давно есть в LTE) помогает, когда к одной точке висит куча устройств: они меньше мешают друг другу. Модуляция **QAM-1024** против прежней QAM-256 даёт прирост бит на герц. Плюс 802.11r/k/v: быстрый роуминг между точками, RRM (клиент может запрашивать список соседних AP), WNM (сеть может подсказывать клиенту перейти на другую точку доступа). Всё это уже заложено в железе и драйверах; важно только не отключать лишнего и правильно выбрать канал.

### 5 ГГц в России: UNII-1 и грабли с DFS

С 5 ГГц в нашей стране ситуация особая. Внутри помещений для Wi‑Fi разрешены полосы 5150–5350 и 5650–5850 МГц, но проще всего с диапазоном **UNII-1** (5170–5250 МГц). И вот тут подвох: на части остальных частот работает **DFS** (Dynamic Frequency Selection). Если роутер «услышит» радар (а радарные импульсы короткие, единицы или десятки микросекунд, и их бывает сложно отличить от помех), он обязан сменить канал. В итоге все клиенты разом теряют связь: сидишь, работаешь или смотришь фильм, и в один момент всё обрывается. Неприятно и непредсказуемо. Найти «тихую» частоту в DFS-диапазоне методом тыка можно, но гарантий нет: полгода всё ок, потом в один день происходит смена канала и обрыв.

Практичный вывод для домашней сети: зафиксировать канал в **UNII-1**, например **5180 МГц**, и запретить каналы с DFS (`skip-dfs-channels=all`; значение `disabled`, наоборот, разрешает любые каналы). Тогда Wi‑Fi не будет самопроизвольно перепрыгивать. Ширина канала: 20, 40 или 80 MHz. 80 MHz занимает весь UNII-1 и даёт максимум скорости, но в плотной застройке все соседи тоже сидят на 5 ГГц, и узкий канал (20 или 40 MHz) часто оказывается стабильнее. Узнать, какие диапазоны разрешены для страны, можно так (для России):

```routeros
/interface wifi radio reg-info country=Russia number=0
```

В выводе будут указаны допустимые диапазоны, например 2402–2482 (2.4 ГГц) и 5170–5250 (UNII-1) и далее. Подробнее про 5 ГГц в РФ, DFS и тесты есть в [статье Gregory Gost](https://gregory-gost.ru/mikrotik-perehodim-na-routeros-7-i-wi-fi-6-802-11ax-nastroika-hap-ax3/).

### Профиль безопасности и конфигурация

Сначала создаём профиль безопасности: WPA2 и WPA3, отключаем PMKID и WPS, **management protection** ставим в `allowed` (WPA3-клиенты используют его обязательно, а WPA2-клиенты, если умеют), там же включаем 802.11r (`ft=yes`). Потом настраиваем каналы: для 5 ГГц берём 5180 МГц, отключаем DFS, ширину 20/40/80 MHz по вкусу; для 2.4 ГГц задаём свой channel (например 2437), ширина 20 MHz. В конфигурации привязываем канал, страну (Russia), SSID и security. RRM (802.11k) и WNM (802.11v) в steering включены по умолчанию, поэтому клиенты и так могут плавно переключаться между 2.4 и 5 ГГц.

В ROS 7 логика такая: **Security** (аутентификация, passphrase) → **Channel** (band, frequency, width) → **Configuration** (channel + security + SSID + country) → вешаем configuration на интерфейсы `wifi1` и `wifi2`. Иногда security-профиль приходится указывать и в configuration, и прямо на интерфейсе: в разных версиях ведут себя по-разному. Ниже пример шаблона (passphrase и имена подставьте свои):

```routeros
/interface wifi security
add authentication-types=wpa2-psk,wpa3-psk disable-pmkid=yes ft=yes ft-over-ds=yes management-protection=allowed name=sec1 wps=disable

/interface wifi channel
add band=5ghz-ax frequency=5180 name=ch5 skip-dfs-channels=all width=20/40/80mhz
add band=2ghz-ax frequency=2437 name=ch24 width=20mhz

/interface wifi configuration
add channel=ch5 country=Russia mode=ap name=cfg5ghz security=sec1 ssid=home-wifi
add channel=ch24 country=Russia mode=ap name=cfg24ghz security=sec1 ssid=home-wifi

/interface wifi
set [ find default-name=wifi1 ] configuration=cfg5ghz name=LAN-wifi5ghz security=sec1 disabled=no
set [ find default-name=wifi2 ] configuration=cfg24ghz name=LAN-wifi24ghz security=sec1 disabled=no
```

### Один SSID для 2.4 и 5 ГГц с роумингом

Если хочется один и тот же SSID для обоих диапазонов и чтобы телефон или ноутбук сам переключался между 2.4 и 5 ГГц в зависимости от уровня сигнала, то для этого как раз и придуманы 802.11r/k/v. Включаем **802.11r** (FT, Fast BSS Transition) в security (`ft=yes`, в примере выше это уже сделано): при переключении на другую точку или канал ключи уже согласованы, разрыв минимальный. В steering по умолчанию включены **802.11k** (`rrm=yes`) и **802.11v** (`wnm=yes`): клиент получает список соседних AP и подсказки, куда перейти. Один и тот же SSID задаём в обеих configuration (2.4 и 5 ГГц). Общий `steering.neighbor-group` руками задавать не обязательно: для точек с одинаковым SSID и настройками аутентификации RouterOS сама создаёт динамическую neighbor group. Важно: когда именно переключаться, решает само клиентское устройство, роутер только даёт информацию. В логах потом можно увидеть строки вроде «roamed to LAN-wifi24ghz, signal strength -69».

---

## 8. Отдельная IoT сеть

Умные лампочки, датчики, принтер и прочая мелочь не обязательно должны сидеть в той же сети, что и ноутбуки. Отдельный SSID (например `iot-guest`) только на 2.4 ГГц с собственным security profile позволяет просто логически отгородить их. В моей схеме они по-прежнему в одном L2 с основной сетью (без VLAN), но уже в отдельном SSID; при необходимости доступ можно ограничить через access-list по MAC или вынести IoT в отдельный VLAN.

**Security profile для IoT** обычно ограничивается WPA2 (многие устройства ещё не поддерживают WPA3), без management protection. Отдельный профиль даёт свой пароль и при желании другие настройки:

```routeros
/interface wifi security
add authentication-types=wpa2-psk disable-pmkid=yes management-protection=disabled name=sec_iot wps=disable
# passphrase задайте своим
```

**Виртуальный интерфейс** работает как «вторая точка доступа» на том же радиомодуле 2.4 ГГц, со своим SSID. Указываем master-interface (основной Wi‑Fi 2.4 ГГц), имя виртуального интерфейса, SSID и привязываем security:

```routeros
/interface wifi
add comment=iot-guest configuration.mode=ap configuration.ssid=iot-guest disabled=no master-interface=LAN-wifi24ghz name=iot-guest security=sec_iot

/interface bridge port
add bridge=LAN-Bridge interface=iot-guest
```

Второй командой добавляем этот виртуальный интерфейс в **bridge port**, чтобы трафик IoT шёл в тот же LAN-Bridge. **Access-list** по MAC нужен, если хотите явно разрешать только известные устройства (например принтер): тогда на интерфейсе IoT и при необходимости на основном 2.4 ГГц добавляете правило `action=accept` с `mac-address=AA:BB:CC:DD:EE:FF` (подставьте MAC принтера или датчика). Остальные по умолчанию могут быть reject или не подключаться без пароля, в зависимости от политики.

---

## 9. Kid Control

RouterOS умеет ограничивать устройства по расписанию и по скорости (rate-limit). В конфиге заведён профиль Kid Control для одного из пользователей: к нему привязаны устройства по MAC, заданы окна доступа и лимиты. Руками в firewall для этого ничего добавлять не нужно: RouterOS сама создаёт динамические правила.

**Профиль** задаёт имя пользователя, дни/часы доступа и лимит скорости. Например: пятница (fri) 7:00–21:00, суббота (sat) 6:00–21:00, лимит 2 Mbit/s:

```routeros
/ip kid-control
add name=kid-user fri=7h-21h sat=6h-21h rate-limit=2M
```

**Устройства** привязываются к профилю по MAC (и при желании имя для удобства):

```routeros
/ip kid-control device
add mac-address=AA:BB:CC:DD:EE:01 name=Phone user=kid-user
add mac-address=AA:BB:CC:DD:EE:02 name=Tablet user=kid-user
```

Своей цепочки `kid-control` в firewall нет, и jump туда делать не нужно (jump в пустую цепочку ничего не даёт). Kid Control находит IP устройства по MAC в ARP-таблице и сам добавляет динамические правила: `action=reject` в цепочке forward, когда доступ по расписанию закрыт, и simple queue с `max-limit` для rate-limit. Увидеть их можно в `/ip firewall filter` и `/queue simple` с флагом D (dynamic). FastTrack у меня отключён (см. §17), так что queue действительно ограничивает весь трафик устройства.

---

## 10. Адресация LAN и DHCP

Роутер получает адрес `192.168.10.1/24` на `LAN-Bridge`. Пул DHCP: например `192.168.10.100`–`192.168.10.254`. В опциях DHCP клиентам отдаём адрес роутера как DNS и NTP, чтобы все ходили через наш DNS и единое время. Для серверов, камер, NAS и прочего, что должно быть по постоянному IP, настроены статические lease по MAC: так и в логах понятнее, и резервирование не съезжает.

**IP на bridge** и **пул**:

```routeros
/ip address
add address=192.168.10.1/24 interface=LAN-Bridge network=192.168.10.0 comment=Local

/ip pool
add name=dhcp_pool1 ranges=192.168.10.100-192.168.10.254
```

**DHCP-сервер** привязываем к интерфейсу LAN-Bridge и пулу; в **сети** та же подсеть, шлюз и DNS/NTP указываем на роутер, чтобы клиенты получали их через опции DHCP:

```routeros
/ip dhcp-server
add address-pool=dhcp_pool1 interface=LAN-Bridge name=dhcp_Lan

/ip dhcp-server network
add address=192.168.10.0/24 dns-server=192.168.10.1 gateway=192.168.10.1 ntp-server=192.168.10.1
```

Через **статические lease** по MAC закрепляем постоянный IP за камерой, NAS, умным устройством (comment для удобства):

```routeros
/ip dhcp-server lease
add address=192.168.10.10 comment=NAS mac-address=AA:BB:CC:DD:EE:FF server=dhcp_Lan
add address=192.168.10.70 comment=Camera mac-address=11:22:33:44:55:66 server=dhcp_Lan
```

---

## 11. WAN и базовый интернет

Кабель провайдера подключён к порту WAN; адрес получаем по DHCP. Важно: `use-peer-dns=no` и `use-peer-ntp=no`, чтобы DNS и время задавались на роутере, а не подставлялись от провайдера. Тогда все клиенты гарантированно идут через наш DoH и NTP.

Конкретно:

```routeros
/ip dhcp-client
add comment=Internet interface=LAN-Eth1 use-peer-dns=no use-peer-ntp=no
```

Роутер получит IP, маску и шлюз от провайдера, но не будет подставлять полученные от него DNS и NTP: их мы задаём в `/ip dns` и через NTP client на роутере.

---

## 12. DNS через AdGuard DoH

Все DNS-запросы с роутера и с клиентов (благодаря redirect) идут через **AdGuard DoH**. В `/ip dns` включаем `allow-remote-requests=yes`, прописываем DoH-URL `https://dns.adguard-dns.com/dns-query`, `verify-doh-cert=yes`. Чтобы при первом запросе не упереться в «курицу и яйцо», добавляем статические A-записи для `dns.adguard-dns.com` (94.140.14.14, 94.140.15.15), это и есть bootstrap. В NAT настроен redirect DNS (TCP и UDP) и NTP на роутер для клиентов из LAN: даже если на устройстве прописать другой DNS, трафик всё равно пойдёт через наш.

**Настройка DNS и DoH** (таймауты уменьшаем, чтобы долгие запросы не висели):

```routeros
/ip dns
set allow-remote-requests=yes query-server-timeout=1s query-total-timeout=4s use-doh-server=https://dns.adguard-dns.com/dns-query verify-doh-cert=yes
```

**Bootstrap для DoH** нужен, потому что пока резолвера ещё нет, роутер должен знать IP AdGuard; добавляем две A-записи (у AdGuard два адреса):

```routeros
/ip dns static
add address=94.140.14.14 name=dns.adguard-dns.com type=A comment="AdGuard DoH"
add address=94.140.15.15 name=dns.adguard-dns.com type=A comment="AdGuard DoH"
```

После этого первый запрос к `dns.adguard-dns.com` пойдёт по одной из этих записей, и DoH заработает без «курицы и яйца».

С `verify-doh-cert=yes` роутер должен доверять корневому сертификату сервера. Импортировать его руками на свежих версиях не нужно: встроенное хранилище корневых CA настраивается в `/certificate settings` параметром `builtin-trust-store` (с 7.21; раньше это был `builtin-trust-anchors`), и значение по умолчанию `default` уже включает DNS. С 7.20 это хранилище остаётся доверенным и после сброса конфигурации.

---

## 13. WireGuard

Поднят интерфейс `wireguard1`, listen-port 51820, своя подсеть (например 10.8.0.2/24). Peer настроен с `allowed-address=0.0.0.0/0`, но по умолчанию весь трафик через WG не гоняем. Кто куда идёт, решаем через отдельную routing table и mangle: помечаем нужные потоки и направляем их в таблицу с default gateway через WireGuard. Так получается аккуратный split-tunnel без перевода всей сети в VPN.

**Интерфейс** (private-key и peer добавляются своими; ключи в статью не подставляем):

```routeros
/interface wireguard
add listen-port=51820 mtu=1420 name=wireguard1
# private-key= и адрес на интерфейсе задаются при настройке
```

**Отдельная routing table** для трафика в VPN; в неё потом добавляется default route через wireguard1:

```routeros
/routing table
add fib name=to_wg
```

**IP на WireGuard** и **peer**: у роутера свой адрес в подсети туннеля (например 10.8.0.2/24); peer с `allowed-address=0.0.0.0/0`, `endpoint-address` и `endpoint-port` указывают на ваш WG-сервер, а `persistent-keepalive=25s` нужен, чтобы туннель не засыпал за NAT. Маршрут по умолчанию в таблице `to_wg` задаётся отдельным правилом: `dst-address=0.0.0.0/0 gateway=wireguard1 routing-table=to_wg`. Весь трафик, помеченный mangle в эту таблицу, пойдёт через WG.

---

## 14. Split-tunnel для AI и YouTube

Чтобы только трафик к AI-сервисам и YouTube шёл через VPN, а остальное через провайдера, заведена отдельная routing table `to_wg` с default route через `wireguard1`. В mangle по address-list `ai_wg` и `youtube_wg` ставится mark-routing с `new-routing-mark=to_wg`. Списки пополняются доменами и подсетями (OpenAI, YouTube и т.п.); удобно вести их в отдельном export или скриптами (см. ниже). В итоге браузер и приложения ходят в интернет как обычно, а запросы к выбранным сервисам уходят через WireGuard.

**Mangle** помечает маршрутизацию для трафика из LAN, у которого destination попал в списки `ai_wg` или `youtube_wg`:

```routeros
/ip firewall mangle
add action=mark-routing chain=prerouting comment="Route AI via WireGuard" dst-address-list=ai_wg in-interface-list=LAN new-routing-mark=to_wg passthrough=no
add action=mark-routing chain=prerouting comment="Route YouTube via WireGuard" dst-address-list=youtube_wg in-interface-list=LAN new-routing-mark=to_wg passthrough=no
add action=mark-routing chain=prerouting comment="Route YouTube subnets (iplist) via WireGuard" dst-address-list=youtube_cidr4 in-interface-list=LAN new-routing-mark=to_wg passthrough=no
```

Третье правило нужно для подсетей, которые импортирует скрипт `youtube ip` (см. §24): файл с iplist.opencck.org сам создаёт список `youtube_cidr4`. Скрипт `youtube dns` пишет адреса сразу в `youtube_wg`.

**Address-list** `ai_wg` и `youtube_wg` содержат домены (openai.com, api.openai.com, chatgpt.com, youtube.com, googlevideo.com и т.д.) и подсети (например 172.64.150.0/24 из сетей Cloudflare или 173.194.0.0/16 у Google/YouTube). Домены резолвятся в IP при первом запросе; подсети добавляются вручную или скриптами. Примеры записей (остальные по тому же принципу):

```routeros
/ip firewall address-list
add address=api.openai.com list=ai_wg comment="AI split"
add address=openai.com list=ai_wg comment="AI split"
add address=youtube.com list=youtube_wg comment="YouTube split"
add address=142.250.150.0/24 list=youtube_wg comment="YouTube split"
```

---

## 15. L2TP/IPsec клиент

Помимо WireGuard настроен L2TP-клиент к своему VPN-серверу (например `vpn.example.com`) с IPsec. Две технологии дают и запас на случай проблем с одной, и возможность раскидывать разные задачи по разным туннелям.

**Профиль PPP** для L2TP: трафик туннеля помечаем для interface-list=VPN (чтобы применять к нему свои правила и NAT), включаем сжатие и шифрование, change-tcp-mss, чтобы не ломать MTU по туннелю:

```routeros
/ppp profile
add bridge-learning=no change-tcp-mss=yes interface-list=VPN name=l2tp use-compression=yes use-encryption=yes use-mpls=no use-upnp=no
```

**L2TP-клиент**: адрес сервера, логин и пароль (и при необходимости IPsec secret) подставляем свои; keepalive чтобы соединение не рвалось:

```routeros
/interface l2tp-client
add allow=mschap2 allow-fast-path=yes connect-to=vpn.example.com keepalive-timeout=30 name=L2TP-VPN profile=l2tp use-ipsec=yes user=your_l2tp_user
```

Пароль клиента задаётся прямо на интерфейсе параметром `password=`, а IPsec secret параметром `ipsec-secret=` (`/ppp secret` содержит учётки для PPP-сервера, клиенту они не нужны). IPsec: в **IPsec proposal** можно оставить aes-128-cbc; в **IPsec profile** выбрать dh-group и enc-algorithm под ваш сервер. После подключения интерфейс L2TP появится в списке, и маршруты через него настраиваются по необходимости.

---

## 16. BGP и антифильтр

Для обхода блокировок используются BGP-подписки: два instance (antifilter.download и antifilter.network), свои router-id и AS. Подключение к пирам: один через `wireguard1`, второй через WAN. Routing filters решают, какие префиксы принимать и через какой шлюз их отдавать. Вся логика «что принимать и куда слать» живёт в фильтрах, поэтому конфиг не превращается в сотни статических маршрутов.

Меню `/routing bgp instance` появилось в RouterOS 7.20, на более старых версиях этот пример не сработает.

**Instance** заводим по одному на подписку, со своим router-id (обычно ваш внешний IP или произвольный уникальный в сети; в примере стоит документационный адрес, подставьте свой):

```routeros
/routing bgp instance
add as=64999 name=bgp-instance-1 router-id=203.0.113.1 comment="antifilter.download"
add as=64999 name=antifilter.network router-id=203.0.113.1 comment="antifilter.network"
```

**Template** задаёт hold-time и keepalive для стабильной сессии, а input filter определяет, какие префиксы принять и с каким gateway (wireguard1 или WAN):

```routeros
/routing bgp template
add as=64999 hold-time=4m input.filter=bgp_in keepalive-time=1m multihop=yes name=tpl_antifilter_download routing-table=main
add as=64999 hold-time=4m input.filter=antifilter-in keepalive-time=1m multihop=yes name=tpl_antifilter_network routing-table=main output.network=bgp-networks
```

**Connection** содержит привязку к instance и template, адрес пира (у antifilter это публичные IP, например 45.154.73.71 и 45.148.244.55), remote AS. Один пир доступен через wireguard1, и для него добавляем статический маршрут до его IP через wireguard1; второй доступен через WAN (gateway провайдера). **Routing filter** в input задаёт правило вида: принять префиксы с нужными BGP communities и установить им gateway wireguard1 (или WAN). Детали фильтров смотрите в документации antifilter.download и antifilter.network.

---

## 17. Firewall filter

На input: принимаем established/related/untracked, ICMP, разрешаем BGP от известных peer; invalid дропаем; всё, что не из LAN, в конце дропаем. Для защиты от перебора по SSH и Winbox агрессивные попытки с WAN попадают в blacklist. Forward: для established/related accept, для invalid drop, новое с WAN идёт через цепочку DDoS, а новое с WAN без dstnat получает drop. Правила Kid Control RouterOS добавляет в forward сама, отдельный jump под них не нужен. FastTrack отключён: из-за mangle, WireGuard, BGP и DDoS нужен полный проход пакетов через фильтр.

**Input**: по порядку сначала разрешаем «нормальные» состояния и ICMP, потом BGP от IP пиров (чтобы не потерять сессию), затем защита портов 22 и 8291 (при превышении лимита соединений добавляем в blacklist и дропаем), в конце дроп всего не из LAN:

```routeros
/ip firewall filter
add action=accept chain=input connection-state=established,related,untracked comment="accept established,related,untracked"
add action=drop chain=input connection-state=invalid comment="drop invalid"
add action=accept chain=input protocol=icmp comment="accept ICMP"
add action=accept chain=input dst-port=179 protocol=tcp src-address=45.154.73.71 comment="BGP peer antifilter.download"
add action=accept chain=input dst-port=179 protocol=tcp src-address=45.148.244.55 comment="BGP peer antifilter.network"
add action=add-src-to-address-list address-list=mgmt_blacklist address-list-timeout=1d chain=input connection-limit=20,32 connection-state=new dst-port=22,8291 in-interface-list=WAN protocol=tcp comment="blacklist on limit"
add action=drop chain=input dst-port=22,8291 in-interface-list=WAN protocol=tcp src-address-list=mgmt_blacklist comment="drop blacklisted"
add action=drop chain=input in-interface-list=!LAN comment="drop all not from LAN"
```

**Forward**: accept established/related, drop invalid, jump в detect_DDoS для нового трафика с WAN (и при желании такой же jump для input на порты 22,80,443,8291), затем drop новое с WAN не dstnat. **Цепочка detect_DDoS**: при нормальной частоте делаем return; при превышении выполняем add-dst-to-address-list ddos-targets и add-src-to-address-list ddos-attackers (timeout 10m). Пороги взяты из примера MikroTik:

```routeros
/ip firewall filter
add action=accept chain=forward connection-state=established,related,untracked comment="accept established,related,untracked"
add action=drop chain=forward connection-state=invalid comment="drop invalid"
add action=jump chain=forward connection-state=new in-interface-list=WAN jump-target=detect_DDoS comment="new from WAN -> detect_DDoS"
add action=drop chain=forward connection-nat-state=!dstnat connection-state=new in-interface-list=WAN comment="drop new from WAN not dstnat"
add action=return chain=detect_DDoS dst-limit=32,32,src-and-dst-addresses/10s
add action=add-dst-to-address-list address-list=ddos-targets address-list-timeout=10m chain=detect_DDoS
add action=add-src-to-address-list address-list=ddos-attackers address-list-timeout=10m chain=detect_DDoS
```

Имя в `jump-target` должно буква в букву совпадать с `chain` правил цепочки: иначе jump уходит в пустую цепочку, и пакет просто идёт дальше по forward.

---

## 18. DDoS-защита

Отдельная цепочка `detect_DDoS` по порогам добавляет в address-list `ddos-targets` и `ddos-attackers`. В raw эти пары дропаются, чтобы не нагружать основной firewall. BGP peer из DDoS-обработки исключены, иначе можно потерять сессию с антифильтром.

**Raw** обрабатывается до filter; сначала разрешаем трафик до BGP peer (чтобы их не занести в DDoS по ошибке), затем дроп по паре attackers → targets:

```routeros
/ip firewall raw
add action=accept chain=prerouting dst-port=179 protocol=tcp src-address=45.148.244.55 comment="Bypass DDoS for BGP antifilter.network"
add action=accept chain=prerouting dst-port=179 protocol=tcp src-address=45.154.73.71 comment="Bypass DDoS for BGP antifilter.download"
add action=drop chain=prerouting dst-address-list=ddos-targets in-interface-list=WAN src-address-list=ddos-attackers comment="DDoS drop attackers->targets"
```

Цепочка **detect_DDoS** в filter при превышении dst-limit добавляет адреса в `ddos-targets` и `ddos-attackers`; raw затем режет трафик между ними без нагрузки на основные правила.

---

## 19. NAT

Masquerade на WAN: весь исходящий трафик в интернет уходит с адресом роутера. Отдельно masquerade на интерфейсе WireGuard для трафика, уходящего в VPN. Redirect DNS (TCP/UDP) и NTP (UDP) на роутер для клиентов из LAN, чтобы все запросы шли через наш DNS и NTP.

```routeros
/ip firewall nat
add action=masquerade chain=srcnat out-interface-list=WAN ipsec-policy=out,none comment="masquerade WAN"
add action=masquerade chain=srcnat out-interface-list=VPN comment="WG_NAT"
add action=redirect chain=dstnat dst-address-type=!local dst-port=53 in-interface-list=LAN protocol=tcp comment="Redirect DNS TCP to router"
add action=redirect chain=dstnat dst-address-type=!local dst-port=53 in-interface-list=LAN protocol=udp comment="Redirect DNS UDP to router"
add action=redirect chain=dstnat dst-address-type=!local dst-port=123 in-interface-list=LAN protocol=udp comment="Redirect NTP UDP to router"
```

`ipsec-policy=out,none` в masquerade WAN нужен, чтобы не маскарадить трафик, уже уходящий в IPsec. Redirect перехватывает запросы клиентов к внешним 53 и 123 портам и отправляет их на роутер.

---

## 20. MSS-clamp

По VPN туннелю MTU обычно меньше, и большие TCP-сегменты начинают фрагментироваться или рваться. В mangle для трафика через `wireguard1` ставится change-mss для TCP с `new-mss=1380`, и тогда соединения не упираются в лимит и работают стабильнее.

```routeros
/ip firewall mangle
add action=change-mss chain=forward new-mss=1380 out-interface=wireguard1 protocol=tcp tcp-flags=syn tcp-mss=1381-65535
```

Правило срабатывает только для SYN с MSS больше 1380: подменяем на 1380, чтобы по туннелю не уходили слишком большие сегменты.

---

## 21. Отключение ненужных service-port

В `/ip firewall service-port` отключены ftp, tftp, h323, sip, pptp и прочее, чем не пользуемся. Чем меньше открытых портов, тем меньше поверхность для случайных сканеров и ботов.

```routeros
/ip firewall service-port
set ftp disabled=yes
set tftp disabled=yes
set h323 disabled=yes
set sip disabled=yes
set pptp disabled=yes
```

---

## 22. Ограничение сервисов управления

SSH и Winbox разрешены только с подсети `192.168.10.0/24`. Telnet, www, api, api-ssl, ftp отключены. Для домашнего роутера этого обычно достаточно: с улицы до управления не добраться, а изнутри сети всё под рукой.

```routeros
/ip service
set ssh available-from=192.168.10.0/24
set winbox available-from=192.168.10.0/24
set telnet disabled=yes
set www disabled=yes
set api disabled=yes
set api-ssl disabled=yes
set ftp disabled=yes
```

Подставьте свою LAN-подсеть в `available-from`: с других адресов SSH и Winbox будут недоступны. Это имя параметра действует с RouterOS 7.24. На версиях до 7.24 он называется `address`, и новые версии это старое имя пока тоже принимают.

---

## 23. NTP, логирование и системные параметры

Часовой пояс задан `Europe/Moscow`, identity роутера задаётся своим именем (например `home-ax3`), чтобы в логах и уведомлениях было понятно, какое устройство пишет. Логирование включено по нужным topic’ам. NTP client работает со своими серверами (например российские NTP-пулы), NTP server на роутере включён: он и сам синхронизируется, и раздаёт время клиентам в LAN. При желании можно настроить светодиоды (например привязка к интерфейсам в `/system leds`); в [статье Gregory Gost](https://gregory-gost.ru/mikrotik-perehodim-na-routeros-7-i-wi-fi-6-802-11ax-nastroika-hap-ax3/) есть пример.

Конкретные команды:

```routeros
/system clock
set time-zone-autodetect=no time-zone-name=Europe/Moscow

/system identity
set name=home-ax3

/system ntp client
set enabled=yes

/system ntp server
set enabled=yes

/system ntp client servers
add address=0.ru.pool.ntp.org
add address=1.ru.pool.ntp.org
```

Серверы NTP указаны для примера (российская зона pool.ntp.org); подставьте свои. Логирование по темам, например account и critical: `/system logging add topics=account` и `topics=critical`. Обновление времени через облако MikroTik можно отключить: `/ip cloud set update-time=no`.

---

## 24. Скрипты (по данным из export)

Ручное обслуживание роутера быстро надоедает: проверять обновления, смотреть, жив ли NAS, чистить старые бэкапы. В конфиге заведены несколько скриптов, которые висят на scheduler и делают это сами: бэкапы на USB, проверка новой версии RouterOS с уведомлением в Telegram, пинг хоста с алертом при недоступности, сбор IP для YouTube из DNS-кэша и импорт списков подсетей, плюс выгрузка логов (например вход/выход пользователей) в Telegram. Ниже приведены тела скриптов в виде кода. Вместо секретов (токен бота, chat ID, пароли) стоят плейсхолдеры: подставьте свои значения перед использованием.

### Back_up_1

Создаёт бинарный backup и текстовый export в `usb1-part1/backup/`. Запускается из scheduler Backup. Расширения не указываю: `/system backup save` сам допишет `.backup`, а `/export file=` допишет `.rsc`. Двоеточия из времени убираю, чтобы в имени файла были только буквы, цифры, дефисы и подчёркивание. С RouterOS 7.10 `[/system clock get date]` отдаёт дату в ISO-формате (`2026-09-27`), раньше было `sep/27/2026`, и слэши превращались в лишние папки.

```routeros
:local curDate [/system clock get date]
:local curTime [/system clock get time]
:local stamp ($curDate . "_" . [:pick $curTime 0 2] . [:pick $curTime 3 5])
:local base ("usb1-part1/backup/backup-" . $stamp)
/system backup save name=$base
/export show-sensitive file=$base
```

На выходе получаются пары вида `backup-2026-09-27_0000.backup` и `backup-2026-09-27_0000.rsc`.

### Backup_2

Удаляет из `usb1-part1/backup/` файлы `backup-*` (и `.backup`, и `.rsc`) старше 30 дней. Запускается сразу после Back_up_1. Даты превращаются в номер дня по честному календарю, с учётом длины месяцев и високосных лет, так что переход через месяц или год не ломает подсчёт. Скрипт рассчитан на RouterOS 7.16+: там дата в ISO-формате, а свойство файла называется `last-modified` (до 7.16 было `creation-time`). Если формат даты неожиданный, скрипт ничего не удаляет и пишет ошибку в лог.

```routeros
{
    :local daysAgo 30
    :local prefix "usb1-part1/backup/backup-"

    # "YYYY-MM-DD..." -> порядковый номер дня (алгоритм days-from-civil)
    :local toDays do={
        :local y [:tonum [:pick $1 0 4]]
        :local m [:pick $1 5 7]
        :if ([:pick $m 0 1] = "0") do={ :set m [:pick $m 1 2] }
        :set m [:tonum $m]
        :local d [:pick $1 8 10]
        :if ([:pick $d 0 1] = "0") do={ :set d [:pick $d 1 2] }
        :set d [:tonum $d]
        :if ($m <= 2) do={
            :set y ($y - 1)
            :set m ($m + 9)
        } else={
            :set m ($m - 3)
        }
        :local era ($y / 400)
        :local yoe ($y - ($era * 400))
        :local doy ((((153 * $m) + 2) / 5) + ($d - 1))
        :local doe (((($yoe * 365) + ($yoe / 4)) - ($yoe / 100)) + $doy)
        :return (($era * 146097) + $doe)
    }

    :local curDate [/system clock get date]
    :if ([:pick $curDate 4 5] != "-") do={
        :log error ("Backup_2: unexpected date format " . $curDate . ", nothing removed")
        :error "Backup_2: unexpected date format"
    }
    :local today [$toDays $curDate]

    :foreach f in=[/file find where name~("^" . $prefix)] do={
        :local fDate [:tostr [/file get $f last-modified]]
        :if ([:pick $fDate 4 5] = "-") do={
            :if (($today - [$toDays $fDate]) >= $daysAgo) do={
                :log info ("Backup_2: removing " . [/file get $f name])
                /file remove $f
            }
        }
    }
}
```

### Telegram

Проверяет наличие новой версии RouterOS и при наличии отправляет уведомление в Telegram. **Замените `YOUR_BOT_TOKEN` и `YOUR_CHAT_ID` на свои.** Текст сообщения перед вставкой в URL кодирую через `:convert ... to=url` (команда есть с 7.11, пробелы и переводы строк она кодирует с 7.15): иначе пробелы, `<b>` и прочие спецсимволы ломают запрос.

```routeros
:local TGSendMessage do={
    :local tgUrl ("https://api.telegram.org/bot" . $Token . "/sendMessage?chat_id=" . $ChatID . "&text=" . [:convert $Text to=url] . "&parse_mode=html&disable_web_page_preview=True")
    /tool fetch http-method=get url=$tgUrl keep-result=no
}

:local TelegramBotToken "YOUR_BOT_TOKEN"
:local TelegramChatID "YOUR_CHAT_ID"
:local DeviceName [/system identity get name]
:local TelegramMessageText ("<b>" . $DeviceName . ":</b>  ")

:local MyVar [/system package update check-for-updates as-value]
:local Chan ($MyVar -> "channel")
:local InstVer ($MyVar -> "installed-version")
:local LatVer ($MyVar -> "latest-version")

:if ($InstVer = $LatVer) do={
    :set TelegramMessageText ($TelegramMessageText . "System is already up to date")
} else={
    :set TelegramMessageText ($TelegramMessageText . "New version " . $LatVer . " is available! [Installed: " . $InstVer . ", channel " . $Chan . "].")
    $TGSendMessage Token=$TelegramBotToken ChatID=$TelegramChatID Text=$TelegramMessageText
}

:log info $TelegramMessageText
```

### check-host-and-alert

Проверяет доступность хоста пингом; при отсутствии ответов шлёт alert в Telegram. **Замените `YOUR_BOT_TOKEN`, `YOUR_CHAT_ID` и при необходимости IP хоста.**

```routeros
# IP проверяемого хоста (например NAS или сервер в LAN)
:local host "192.168.10.10"

:local telegramToken "YOUR_BOT_TOKEN"
:local chatId "YOUR_CHAT_ID"
:local message ("Host " . $host . " unreachable!")

:local result [/ping $host count=3]

:if ($result = 0) do={
    /tool fetch url=("https://api.telegram.org/bot" . $telegramToken . "/sendMessage?chat_id=" . $chatId . "&text=" . [:convert $message to=url]) keep-result=no
    :log warning ("Host " . $host . " unreachable. Alert sent to Telegram.")
} else={
    :log info ("Host " . $host . " reachable (" . $result . " replies).")
}
```

### youtube dns

Собирает IP YouTube из DNS-кэша и добавляет их в address-list `youtube_wg` (timeout 2d); это тот самый список, по которому mangle из §14 отправляет трафик в WireGuard. Поиск и чтение записей идут через одно и то же меню `/ip dns cache all`, чтобы ID записей гарантированно совпадали. Секретов нет.

```routeros
:foreach i in=[/ip dns cache all find where type="A" and ((name~"youtube") or (name~"ytstatic") or (name~"ytimg") or (name~"googlevideo.com") or (name~"googleapis.com"))] do={
  :local cacheName [/ip dns cache all get $i name]
  :local cacheData [/ip dns cache all get $i data]
  :delay delay-time=10ms
  :if ([:len [/ip firewall address-list find where list="youtube_wg" and address=$cacheData]] = 0) do={
    :put ("add: " . $cacheName . " " . $cacheData)
    /ip firewall address-list add address=$cacheData comment=$cacheName timeout=2d list=youtube_wg
  }
}
```

### youtube ip

Скачивает список подсетей YouTube с iplist.opencck.org и импортирует в RouterOS. Сам файл сначала удаляет старые статические записи списка `youtube_cidr4`, а потом добавляет актуальные, поэтому повторный импорт не плодит дубли. Чтобы эти подсети шли через WireGuard, в mangle нужно правило на `youtube_cidr4` (оно есть в §14). Секретов нет.

```routeros
/tool fetch url="https://iplist.opencck.org/?format=mikrotik&site=youtube.com&data=cidr4" mode=https dst-path=iplist_v4_0cidr4.rsc
:delay 5s
:log info "Downloaded iplist_v4_0cidr4.rsc youtube.com"

/import file-name=iplist_v4_0cidr4.rsc
:delay 10s
:log info "New iplist_v4_0cidr4 added youtube.com"
```

### Log_allert

Выбирает новые записи логов по маске (например вход/выход), при необходимости исключает по подстроке, формирует текст в `MSG` и вызывает TG_ME. Подставьте свои фильтры в `IncludeMessages` и `ExcludeMessages`.

```routeros
:local IncludeMessages "logged in|logged out"
:local ExcludeMessages "user1|user2"
:local Topics "info|warning|error|critical"
:local MsgLength 100

:global LogId
:local Msg ""
:local Array [/log find where topics~$Topics message~$IncludeMessages]
:local End ([:len $Array] - 1)
:local Start ([:find $Array $LogId])

:if ([:len $Start] = 0) do={
    :set Start ($End + 1)
} else={
    :set Start ($Start + 1)
}

:if ($Start <= $End) do={
    :for i from=$Start to=$End do={
        :if (($ExcludeMessages = "") || !([/log get ($Array->$i) message] ~ $ExcludeMessages)) do={
            :set Msg ($Msg . "\n" . [/log get ($Array->$i) time] . " " . [:pick [/log get ($Array->$i) message] 0 $MsgLength])
        }
    }
}

:set LogId ($Array->$End)

:if ($Msg != "") do={
    :global MSG
    :set MSG $Msg
    /system script run TG_ME
}
```

### TG_ME

Отправляет глобальную переменную `MSG` в Telegram. **Замените `YOUR_CHAT_ID` и `YOUR_BOT_TOKEN` на свои.** Вызывается из Log_allert (скрипты Telegram и check-host-and-alert шлют сообщения сами). Переводы строк `\n` из Log_allert и пробелы кодирует `:convert ... to=url`, поэтому `%0A` вручную больше не вставляю.

```routeros
:local ID "YOUR_CHAT_ID"
:local TKN "YOUR_BOT_TOKEN"
:global MSG
:local text ([/system identity get name] . ": " . $MSG)

/tool fetch keep-result=no url=("https://api.telegram.org/bot" . $TKN . "/sendMessage?chat_id=" . $ID . "&text=" . [:convert $text to=url])
```

---

## 25. Scheduler

- **Backup** (каждые 5 дней в 00:00:00): Back_up_1, затем Backup_2.
- **Telegram** (ежедневно в 16:00): скрипт Telegram.
- **check-host** (каждый час): check-host-and-alert.
- **Log_allert_daily** (ежедневно в 22:00): Log_allert.

В виде команд (с 7.10 `start-date` тоже задаётся в ISO-формате):

```routeros
/system scheduler
add interval=5d name=Backup on-event="/system script run Back_up_1; /system script run Backup_2" start-date=2026-01-01 start-time=00:00:00
add interval=1d name=Telegram on-event=Telegram start-date=2026-01-01 start-time=16:00:00
add interval=1h name=check-host on-event=check-host-and-alert start-date=2026-01-01 start-time=00:00:00
add interval=1d name=Log_allert_daily on-event=Log_allert start-date=2026-01-01 start-time=22:00:00
```

Про политики (`policy`): скрипт из scheduler работает с правами самого задания. Если урезаете набор, проверьте, что остались нужные: `/export show-sensitive` в Back_up_1 требует `sensitive`, `/ping` в check-host-and-alert требует `test`, изменения конфигурации (address-list, удаление файлов) требуют `read` и `write`. Иначе скрипт не запустится или упадёт на середине; с 7.24 такие отказы по правам пишутся в лог.

---

## 26. Безопасность и практические замечания

Уже хорошо: сервисы ограничены, firewall input не открыт наружу, DoH, DDoS, backup и очистка, принудительный DNS/NTP на роутер, разделение WAN/VPN/LAN через interface list.

Стоит помнить: IoT без отдельного VLAN; в скриптах Telegram в export попадают токены и chat ID, поэтому полный `show-sensitive` нельзя публиковать. Для следующей итерации можно рассмотреть: VLAN для IoT, отдельный guest SSID, вынос секретов из script source, переименование WAN-порта в `WAN-Eth1`.

---

## 27. Порядок настройки вручную

Если собирать конфиг вручную с нуля, удобно идти так: переименовать интерфейсы → создать LAN-Bridge и добавить порты → interface list (LAN, WAN, VPN) → Wi‑Fi security, channel, configuration → включить wifi1/wifi2 → при необходимости IoT SSID → IP на bridge → DHCP pool и server → DHCP client на WAN → DNS и DoH, bootstrap для AdGuard → ограничение доступа к управлению → WireGuard и при необходимости L2TP/IPsec → routing-table to_wg → address-list для AI/YouTube → mangle → BGP и фильтры → filter, raw, nat → service-port и `/ip service` → NTP, identity, логи → скрипты и scheduler. В конце выполняем `export show-sensitive` и сохраняем в архив, чтобы не потерять наработки.

---

## 28. Сравнение с hAP ac и что даёт переход на ax3

Резонный вопрос: стоит ли менять старый hAP ac на ax3, или это «просто ещё один роутер»? Судя по тестам, разница ощутимая. На Gregory Gost проводили сравнительные тесты по Wi‑Fi, сценарий один и тот же: iPerf3 (60 потоков, 20 секунд, TCP) и передача файла 20 ГБ по SCP, сначала на hAP ac (RouterOS 6.49), потом на hAP ax3 (RouterOS 7.15). Результаты такие (разница посчитана от hAP ac):

| Направление              | hAP ac          | hAP ax3         | Разница              |
|--------------------------|-----------------|-----------------|----------------------|
| Client → Server (sender) | 434 Mbit/s      | 614 Mbit/s      | ax3 быстрее на ~41%  |
| Client → Server (receiver) | 378 Mbit/s    | 595 Mbit/s      | ax3 быстрее на ~57%  |
| Server → Client (sender) | 340 Mbit/s      | 522 Mbit/s      | ax3 быстрее на ~54%  |
| Server → Client (receiver) | 335 Mbit/s    | 493 Mbit/s      | ax3 быстрее на ~47%  |
| Скачивание файла 20 ГБ   | 27 MB/s         | 48 MB/s         | ax3 быстрее на ~78%  |
| Загрузка файла 20 ГБ     | 47 MB/s         | 35 MB/s         | ac быстрее на ~34%   |

В iPerf3 ax3 быстрее на 41–57%, скачивание файла почти вдвое, а вот загрузка файла в этом тесте быстрее шла через hAP ac. По наблюдению автора тестов, на новом роутере картина стабилизировалась, а в speedtest на линке 500 Mbit/s канал по Wi‑Fi утилизировался полностью. Детальные замеры, графики и пошаговую настройку с нуля смотрите в [статье Gregory Gost про hAP ax3 и RouterOS 7](https://gregory-gost.ru/mikrotik-perehodim-na-routeros-7-i-wi-fi-6-802-11ax-nastroika-hap-ax3/) (раздел «Сравнительное тестирование»).

Если нужна именно точка доступа без лишних портов, можно присмотреться к **cAP ax**: характеристики близкие, несколько таких устройств можно объединить через CAPsMAN и сделать бесшовный Wi‑Fi по квартире или офису.

---

## Итог

В одной коробке в итоге уживаются: Wi‑Fi 6 с отдельным IoT SSID и роумингом между 2.4 и 5 ГГц, DoH и принудительный redirect DNS/NTP, WireGuard и L2TP/IPsec, split-routing для AI и YouTube, BGP с антифильтром, firewall, DDoS-защита, резервные копии на USB, scheduler и оповещения в Telegram. Собрать всё это на одном устройстве реально, если раскладывать конфиг по слоям и не сваливать правила в кучу. Для пошаговой настройки «с нуля», сброса, выбора каналов 5 ГГц и живых бенчмарков очень рекомендую [подробную статью по hAP ax3 и RouterOS 7 на Gregory Gost](https://gregory-gost.ru/mikrotik-perehodim-na-routeros-7-i-wi-fi-6-802-11ax-nastroika-hap-ax3/): там скриншоты, консольные команды и тесты в цифрах.
