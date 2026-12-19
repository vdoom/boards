# SPI-2UART: налаштування Jetson

[Назад до SPI-2UART](../../README.uk.md) · [English](../en/jetson-setup.md)

Плата — це звичайна NXP SC16IS752 на SPI, з якою працює драйвер Linux `sc16is7xx`. На Jetson потрібні дві речі: модуль драйвера, якого немає в стокових ядрах NVIDIA, і оверлей дерева пристроїв, що каже ядру, де стоїть мікросхема. Після цього порти з'являються як `/dev/ttySC0` (J2) і `/dev/ttySC1` (J3).

| Devkit | JetPack | Стан | Тека |
|---|---|---|---|
| Xavier NX (модуль P3668 на платі P3509) | 5.x (L4T r35) | **Перевірено** на L4T 35.4.1: обидва порти, петля, MAVLink 2 з ArduPilot 4.6.3 на 115200 через прямий кабель | [`jetson/xavier-nx-jp5/`](../../jetson/xavier-nx-jp5/) |
| Orin Nano / Orin NX (плата P3768) | 6.x (L4T r36) | Оверлей є, **на залізі ще не перевірено** | [`jetson/orin-jp6/`](../../jetson/orin-jp6/) |
| Orin NX (P3767-0001 на P3768) | 7.x (R39.2.1, Linux 6.8.12) | Обидва порти приймали MAVLink 2 на 115200 бод. Встановлення й перевірки описано в розділі C | [`jetson/orin-jp7/`](../../jetson/orin-jp7/) |

Спершу припаяйте гніздо й установіть плату, як описано в [README](../../README.uk.md), при вимкненому Jetson.

Скопіюйте файли на Jetson, наприклад:

```sh
git clone --depth 1 https://github.com/vdoom/boards.git
cd boards/spi-2uart/jetson
```

## A. Xavier NX devkit, JetPack 5

Усю роботу робить `install.py`:

1. збирає модуль `sc16is7xx` з `driver/` під ядро, що працює, і перевіряє, що вони збігаються;
2. компілює оверлей і накладає його через `fdtoverlay` на те дерево пристроїв, з яким Jetson вантажиться зараз, тож попередні зміни (від `jetson-io` чи пакета драйвера камери, наприклад) зберігаються;
3. кладе результат у `/boot/sc16is752/`;
4. ставить модуль у `/lib/modules/<ядро>/extra/`, звідки він вантажиться автоматично;
5. додає пункт завантаження `SC16IS752` у `/boot/extlinux/extlinux.conf` і робить його типовим. Попередній пункт лишається в меню завантаження як запасний, а поруч пишеться резервна копія `extlinux.conf`.

`jetson-io` тут навмисно не використовується: він перебудовує дерево пристроїв зі стокових файлів у `/boot/dtb/`, і це скинуло б наявні власні зміни. Функції пінів 18–24 оверлей виставляє сам.

### 1. Інструменти

```sh
sudo apt install build-essential device-tree-compiler
ls /lib/modules/$(uname -r)/build
```

Друга команда має показати теку: заголовки ядра йдуть із JetPack у пакеті `nvidia-l4t-kernel-headers`. Якщо теки немає, встановіть цей пакет для свого випуску L4T.

### 2. Пробний запуск

```sh
cd xavier-nx-jp5
python3 install.py --dry-run
```

Збирає модуль і дерево пристроїв у тимчасовій теці й показує, що змінилося б в `extlinux.conf`. У `/boot` і `/lib/modules` нічого не змінюється, root не потрібен.

### 3. Встановлення й перезавантаження

```sh
sudo python3 install.py
sudo reboot
```

### 4. Перевірка

```sh
sudo python3 selftest.py status
```

Усі рядки мають бути `[ OK ]`: модуль завантажено, `spi@3210000/spi@0` — це `nxp,sc16is752`, є два порти `/dev/ttySC0` і `/dev/ttySC1`, переривання зареєстровано. Ще команда показує функції пінів: на пінах 19, 21, 23, 24 має бути `spi1`.

Далі тест петлею на кожному порту. Перші два не потребують дротів: вони вмикають внутрішню петлю мікросхеми.

```sh
sudo python3 selftest.py loopback /dev/ttySC0 -i
sudo python3 selftest.py loopback /dev/ttySC1 -i
```

Кожен надсилає 4 КіБ на 115200 бод і чекає назад усі байти: `sent 4096/4096, got back 4096/4096 bytes, identical`. Щоб перевірити самі роз'єми, з'єднайте дротом контакти 2 (RX) і 3 (TX) роз'єму GH на J2 і запустіть тест без `-i`, потім те саме на J3:

```sh
python3 selftest.py loopback /dev/ttySC0
python3 selftest.py loopback /dev/ttySC1
```

`-b 460800` (або інша стандартна швидкість) перевіряє іншу швидкість.

Щоб відкривати порти без `sudo`, додайте себе до групи `dialout` і перелогіньтеся:

```sh
sudo usermod -aG dialout $USER
```

### Після оновлення ядра

Модуль зібрано під одну версію ядра. Після оновлення L4T чи ядра знову запустіть `sudo python3 install.py` і перезавантажтеся. Повторний запуск безпечний будь-коли: щоразу він починає з початкового дерева пристроїв.

### Відкат

```sh
sudo python3 install.py --uninstall
sudo reboot
```

Повертає попередній пункт завантаження як типовий і видаляє `/boot/sc16is752/` та модуль.

### Якщо щось не так

- **«this is not a Xavier NX devkit»**: інсталятор працює лише на Xavier NX devkit (плата P3509). `--force` пропускає перевірку на ваш ризик.
- **«module vermagic … != running kernel»** або немає теки `build`: заголовки ядра не відповідають ядру, що працює. Встановіть `nvidia-l4t-kernel-headers` для свого випуску L4T.
- **Jetson не вантажиться після встановлення:** попередній пункт лишився в меню завантаження (`TIMEOUT 30` на послідовній консолі). Завантажтеся з нього й виконайте `sudo python3 install.py --uninstall`.
- **`/dev/ttySC1` з'являється, але нічого не передає й не приймає**, з драйвером, зібраним деінде: це помилка драйвера в ядрах 5.10 і 5.15. У драйвері з `driver/` її виправлено (шукайте «Local fix» у `sc16is7xx.c`).

## B. Orin Nano / Orin NX devkit, JetPack 6

> На залізі ще не перевірено. Піни ті самі, що на Xavier NX devkit, і оверлей компілюється без попереджень, але на справжній платі цей шлях ще ніхто не проходив.

### 1. Драйвер

```sh
zcat /proc/config.gz | grep SC16IS7XX
```

Якщо нічого не показує, зберіть модуль `sc16is7xx` з `drivers/tty/serial/sc16is7xx.c` джерел ядра L4T r36 під своє ядро, з увімкненим `CONFIG_SERIAL_SC16IS7XX_SPI`. Драйвер з `xavier-nx-jp5/driver/` — для ядра 5.10 з JetPack 5, на JetPack 6 він як є не збереться.

Якщо в `sc16is7xx.c` вашого ядра є функція `sc16is7xx_regmap_noinc()`, яка порівнює `reg` прямо з `SC16IS7XX_RHR_REG`, замініть цей рядок на

```c
return (reg >> SC16IS7XX_REG_SHIFT) == SC16IS7XX_RHR_REG;
```

Без цього виправлення `/dev/ttySC1` реєструється, але нічого не передає й не приймає.

### 2. jetson-io

```sh
sudo /opt/nvidia/jetson-io/jetson-io.py
```

Увімкніть **spi1** (піни 19, 21, 23, 24, 26). Другий SPI (піни 13, 16, 18, 22, 37) **не вмикайте**: пін 18 — це переривання плати, він має лишатися GPIO.

### 3. Оверлей

```sh
cd orin-jp6
find / -name tegra234-gpio.h 2>/dev/null
cpp -nostdinc -I <тека include> -undef -x assembler-with-cpp sc16is752-spi-uart-overlay.dts tmp.dts
dtc -@ -I dts -O dtb -o sc16is752-spi-uart.dtbo tmp.dts
sudo cp sc16is752-spi-uart.dtbo /boot/
sudo /opt/nvidia/jetson-io/config-by-hardware.py -n "SC16IS752 SPI-UART"
sudo reboot
```

`<тека include>` — тека `include`, у якій лежить `dt-bindings/gpio/tegra234-gpio.h`, її показує `find`. `dtc` ставиться через `sudo apt install device-tree-compiler`. Оверлей охоплює всі модулі Orin Nano та Orin NX на платі P3768, разом із деревами «Super» з JetPack 6.2.

### 4. Перевірка

```sh
dmesg | grep -i sc16
ls -l /dev/ttySC*
python3 ../xavier-nx-jp5/selftest.py loopback /dev/ttySC0 -i
python3 ../xavier-nx-jp5/selftest.py loopback /dev/ttySC1 -i
```

Тест `loopback` працює на будь-якому Jetson (з `sudo`, поки ви не в групі `dialout`); решта команд `selftest.py` — лише для Xavier NX.

Якщо порти з'явилися, а тест пише `TX stalled`, переривання не доходить. На Xavier NX пін 18 довелося ще й перемкнути в режим GPIO самим оверлеєм (фрагмент `gpio-hog` у `xavier-nx-jp5/sc16is752-xavier-nx-overlay.dts`); на Orin, можливо, потрібне те саме.

### Відкат

Запустіть `jetson-io` ще раз і приберіть оверлей або виберіть попередній пункт у `/boot/extlinux/extlinux.conf`.

## C. Orin NX на P3768 з JetPack 7

[Інсталятор](../../jetson/orin-jp7/install.py) розраховано на L4T R39 та ядро `6.8.12-*-tegra` на платі P3768. Orin Nano на цій самій платі ще не перевіряли. Збережіть усю теку `jetson/`, бо оверлей використовує описи генератора й SPI з теки JetPack 6. Кроки налаштування для JetPack 6 пропустіть. Інсталятор налаштовує SPI1 і залишає пін 18 роз'єму J12 входом переривання. Не вмикайте SPI3.

### Підготовка й пробний запуск

Почніть у теці `jetson/`. Перевірте випуск системи й встановіть інструменти. Заголовки ядра мають відповідати версії з `uname -r`. Якщо їх немає, встановіть відповідну версію пакета `nvidia-l4t-kernel-headers`.

```sh
cd orin-jp7
head -1 /etc/nv_tegra_release
uname -r
sudo apt install build-essential curl device-tree-compiler kmod
python3 install.py --dry-run
```

Під час пробного запуску скрипт завантажує та перевіряє драйвер Linux v6.8.12, збирає модуль, накладає оверлей плати на копію базового DTB і перевіряє результат разом із наявними оверлеями. Він показує зміни в меню завантаження й нічого не записує в `/boot` або `/lib/modules`. Перевірте у виводі вихідний пункт меню, DTB й оверлеї камер.

### Встановлення й перевірка

```sh
sudo python3 install.py
sudo reboot
```

Інсталятор зберігає резервну копію `/boot/extlinux/extlinux.conf` з датою й часом у назві та вибирає `SC16IS752` за замовчуванням. Попередній пункт лишається в меню. Після перезавантаження поверніться до `jetson/orin-jp7/` і виконайте

```sh
python3 install.py --status
```

Має бути п'ять рядків `[ OK ]` для активного дерева пристроїв, драйвера, переривання й обох портів. Якщо дерево не пройшло перевірку, переконайтеся, що Jetson завантажився з нового пункту меню. Якщо портів немає, перевірте `sudo dmesg | grep -Ei 'spi0.0|sc16is|ttySC'`. Якщо бракує прав доступу, додайте користувача до групи `dialout` командою `sudo usermod -aG dialout "$USER"` і увійдіть у систему знову.

### Перевірка з ArduPilot

Використовуйте прямий кабель 1:1. Закрийте інші програми, які працюють із портом. Встановіть додаткові пакети Python у віртуальне середовище. Виконайте команду для під'єднаного порту. Обидві команди за замовчуванням лише слухають на 115200 бод.

```sh
sudo apt install python3-venv
python3 -m venv ~/.venvs/spi-2uart
. ~/.venvs/spi-2uart/bin/activate
python3 -m pip install pyserial pymavlink
python3 check_mavlink.py /dev/ttySC0  # J2, A
python3 check_mavlink.py /dev/ttySC1  # J3, B
```

Щоб перевірити обмін в обидва боки, додайте `--query`. Скрипт прочитає `SYSID_THISMAV` з контролера у стані Disarmed, не змінюючи параметрів. Для вільного порту виконайте `python3 ../xavier-nx-jp5/selftest.py loopback /dev/ttySC0 -i` або підставте `/dev/ttySC1`. Внутрішня петля оминає кабель.

На R39.2.1 з тимчасово підключеним драйвером перевірено внутрішню петлю на A, приймання повідомлень HEARTBEAT від ArduPilot на обох портах і читання параметра на B. DTB з оверлеєм IMX415 пройшов перевірку без завантаження системи. Ще не перевірено завантаження з новим DTB, передавання через роз'єм A, вищі швидкості та RTS/CTS.

### Оновлення й відкат

Після оновлення ядра до підтримуваної версії встановіть відповідні заголовки й повторіть пробний запуск та встановлення. Інсталятор щоразу бере початковий DTB. Якщо система не завантажується, виберіть попередній пункт у меню Jetson. Щоб переглянути зміни й повернути попередній пункт за замовчуванням, виконайте

```sh
python3 install.py --uninstall --dry-run
sudo python3 install.py --uninstall
sudo reboot
```

## Параметри

| | |
|---|---|
| SPI | `spi@3210000` («spi1»), chip select 0, mode 0, до 4 МГц |
| Переривання | Пін 18 J12 = GPIO PY.03, активний низький рівень, за рівнем |
| Тактування | Кварц 14,7456 МГц: стандартні швидкості до 921600 бод |
| Порти | `/dev/ttySC0` = UART A = J2, `/dev/ttySC1` = UART B = J3 |
