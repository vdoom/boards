# Прошивки, програми й документація до плат

[English](README.md)

Невеликі плати для мейкерів. Кожна плата продається окремо, а все, щоб нею користуватися, разом із сирцями, лежить тут безкоштовно. У кожного продукту своя тека.

Сторінки продуктів: https://vdoom.github.io/boards/

| Продукт | Що це | Документація |
|---|---|---|
| <img src="ins10-a3/images/module-iso.png" width="200" alt="INS10-A3"><br>[**INS10-A3**](ins10-a3/README.uk.md) | Датчик орієнтації 10-DoF для Raspberry Pi Pico (ICM-42688-P, MMC5983MA, LPS22DF). Прошивка з фільтром Калмана, додаток калібрування INS10 Studio для Windows і підставка під 3D-друк | [Посібник](ins10-a3/docs/uk/user-guide.md) · [Технічний опис](ins10-a3/docs/uk/datasheet.md) |
| <img src="i42688-a/images/module-iso.png" width="200" alt="I42688-A"><br>[**I42688-A**](i42688-a/README.uk.md) | Плата 6-осьового IMU 10,5 × 10,5 мм (ICM-42688-P). Стає в макетну плату, SPI або I²C, 1,8–3,3 В | [Розпіновка, підключення, перше читання](i42688-a/README.uk.md) |
| <img src="m2-keye-uart/images/module-iso.png" width="200" alt="M2-KeyE-UART"><br>[**M2-KeyE-UART v1.0**](m2-keye-uart/README.uk.md) | Карта M.2 2230 Key E для плати розробника Jetson Orin Nano / Orin NX: UART слота 1,8 В на площадках 3,3 В, пронумерованих як порт TELEM Pixhawk (RX, TX, RTS, CTS, GND). Оверлей дерева пристроїв додається | [Площадки й підключення](m2-keye-uart/README.uk.md) · [Налаштування Jetson, JetPack 6.2](m2-keye-uart/docs/uk/jetson-setup.md) |
| <img src="spi-2uart/images/module-iso.png" width="200" alt="SPI-2UART"><br>[**SPI-2UART rev A**](spi-2uart/README.uk.md) | Два додаткові UART для плати розробника Jetson: сідає на піни 17–26 40-пінового роз'єму й додає `/dev/ttySC0` і `/dev/ttySC1` (NXP SC16IS752 на SPI) на роз'ємах GH на 6 контактів, що з'єднуються з портом TELEM Pixhawk прямим кабелем 1:1. Драйвер, оверлей та інсталятор для Xavier NX з JetPack 5; оверлей для Orin з JetPack 6 | [Гніздо, встановлення, роз'єми](spi-2uart/README.uk.md) · [Налаштування Jetson](spi-2uart/docs/uk/jetson-setup.md) |

## Завантаження

Готові файли (образи прошивки, програми для Windows, STL) — на сторінці **Releases** цього репозиторію. Назва кожного релізу починається з назви теки продукту, наприклад `ins10-a3-v1.0.0`. Щоб побачити файли одного продукту, введіть назву його теки в пошук релізів.

## Ліцензія

Прошивки й програми відкриті за ліцензією з файлу `LICENSE`, якщо в теці продукту не сказано інакше. Їх можна змінювати під свої проєкти.

## Питання

Пишіть на {{SUPPORT_EMAIL}} або відкрийте issue тут. Будь ласка, вкажіть у заголовку назву продукту.
