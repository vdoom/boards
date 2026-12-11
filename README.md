# Firmware, software and documentation for maker boards

[Українська](README.uk.md)

Small boards for makers. Each board is sold on its own; everything needed to use it, including source code, is here for free. Every product has its own folder.

Product pages: https://vdoom.github.io/boards/

| Product | What it is | Documentation |
|---|---|---|
| <img src="ins10-a3/images/module-iso.png" width="200" alt="INS10-A3"><br>[**INS10-A3**](ins10-a3/README.md) | 10-DoF orientation sensor for Raspberry Pi Pico (ICM-42688-P, MMC5983MA, LPS22DF). Kalman-filter firmware, the INS10 Studio calibration app for Windows and a printable calibration jig | [User guide](ins10-a3/docs/en/user-guide.md) · [Datasheet](ins10-a3/docs/en/datasheet.md) |
| <img src="i42688-a/images/module-iso.png" width="200" alt="I42688-A"><br>[**I42688-A**](i42688-a/README.md) | 6-axis IMU breakout, 10.5 × 10.5 mm (ICM-42688-P). Breadboard-friendly, SPI or I²C, 1.8–3.3 V | [Pinout, wiring, first reading](i42688-a/README.md) |
| <img src="m2-keye-uart/images/module-iso.png" width="200" alt="M2-KeyE-UART"><br>[**M2-KeyE-UART v1.0**](m2-keye-uart/README.md) | M.2 2230 Key E card for the Jetson Orin Nano / Orin NX developer kit: the slot's 1.8 V UART on 3.3 V pads numbered like a Pixhawk TELEM port (RX, TX, RTS, CTS, GND). Device-tree overlay included | [Pads and wiring](m2-keye-uart/README.md) · [Jetson setup, JetPack 6.2](m2-keye-uart/docs/en/jetson-setup.md) |
| <img src="spi-2uart/images/module-iso.png" width="200" alt="SPI-2UART"><br>[**SPI-2UART rev A**](spi-2uart/README.md) | Two extra UARTs for a Jetson developer kit: sits on pins 17–26 of the 40-pin header and adds `/dev/ttySC0` and `/dev/ttySC1` (NXP SC16IS752 on SPI) on GH 6-pin connectors that take a straight 1:1 cable to a Pixhawk TELEM port. Driver, overlay and installer for the Xavier NX with JetPack 5; overlay for the Orin with JetPack 6 | [Socket, fitting, connectors](spi-2uart/README.md) · [Jetson setup](spi-2uart/docs/en/jetson-setup.md) |

## Downloads

Ready-made files (firmware images, Windows apps, STL files) are on this repository's **Releases** page. Each release name starts with the product's folder name, for example `ins10-a3-v1.0.0`, so type the folder name into the release search to see one product's files.

## Licence

The firmware and software are open source under the licence in the `LICENSE` file, unless a product folder says otherwise. You may change them for your own projects.

## Questions

Write to {{SUPPORT_EMAIL}} or open an issue here. Please name the product in the title.
