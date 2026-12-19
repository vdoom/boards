# SPI-2UART rev A: two extra UARTs for NVIDIA Jetson, over SPI

[All products](../README.md) · [Українська](README.uk.md)

![SPI-2UART rev A](images/module-iso.png)

A small board that plugs onto pins 17–26 of the 40-pin header J12 of a Jetson developer kit and adds two serial ports through an NXP SC16IS752 dual UART: `/dev/ttySC0` and `/dev/ttySC1`. Each port ends in a GH 1.25 mm 6-pin connector with the device-side pinout of a Pixhawk TELEM link (pin 2 = RX, pin 3 = TX), so it goes to a flight controller's TELEM port with a **straight 1:1 cable**.

The board is printed "JETSON SPI > 2x UART rev A".

> **Use a straight cable, pin N to pin N.** The GH cable that comes in the box with a flight controller crosses RX and TX. With it, the board receives nothing, and the TX outputs of the board and the flight controller are wired to each other. Re-pin one end of that cable or use a straight one: see [The cable](#the-cable-straight-not-the-flight-controllers-own).

| | |
|---|---|
| Tested on | Jetson Xavier NX developer kit (module P3668 on carrier P3509), JetPack 5, L4T 35.4.1: both ports talk MAVLink 2 with ArduPilot 4.6.3 at 115200 baud through a straight cable. Higher speeds and RTS/CTS are not tested yet |
| Orin NX on P3768 | JetPack 7, L4T R39.2.1. Both ports received ArduPilot MAVLink 2 at 115200 baud. J2 passed internal loopback and J3 also passed a two-way parameter read. Boot after installation still needs verification |
| Other Orin configurations | The JetPack 6 overlay and Orin Nano on JetPack 7 remain untested on hardware |
| Ports | 2 × UART with RTS/CTS: `/dev/ttySC0` on J2, `/dev/ttySC1` on J3. 3.3 V levels. Device-side TELEM pinout: a straight 1:1 cable to the flight controller |
| Speed | Standard rates up to 921600 baud (14.7456 MHz crystal), 64-byte FIFO in each direction; tested at 115200. Both ports share a 4 MHz SPI link: above 460800 baud, use RTS/CTS |
| Jetson side | 2×5 socket on J12 pins 17–26: 3.3 V, GND, SPI1 (MOSI, MISO, SCK, CS0) and the interrupt on pin 18 |
| Power | 3.3 V from J12 pin 17. Red power LED |
| Size | 35 × 22.5 mm, 1.6 mm board. Overhangs the edge of the developer kit by about 15 mm |

## In the bag

- 1 × SPI-2UART rev A board, assembled
- 1 × 2×5 female socket, 2.54 mm pitch, **not soldered**: you solder it yourself, 10 joints (see [step 1](#1-solder-the-socket))
- No cables. For a flight controller you need a **straight** (1:1) GH 1.25 mm 6-pin cable per port, or the flight controller's own cable with one end re-pinned (see [The cable](#the-cable-straight-not-the-flight-controllers-own))

## Before you start

- Plug the board in and take it off only with the Jetson powered off.
- The board takes pins 17–26 (3.3 V, two GND, SPI1, pin 18). While it is fitted, it physically covers header pins from about 9 to 38: they stay electrically free, but a jumper wire will not reach them.
- In `jetson-io`, never enable the second SPI bus (pins 13, 16, 18, 22, 37): pin 18 is this board's interrupt and must stay a GPIO.
- The board overhangs the developer kit, so it does not fit into a case that hugs the kit tightly.

## 1. Solder the socket

![How to solder the J1 socket](images/socket-en.png)

- The socket's black body goes on the **bottom** of the board: the side without chips, where "SOCKET: JETSON J12 PINS 17-26" is printed. That side faces the Jetson.
- Solder the pins on the **top**, the chip side.
- The socket is symmetrical, so it can go either way round; what matters is which side of the board it is on.
- Solder one pin first, check that the socket stands straight (square to the board), then solder the rest.
- Do not solder the socket while it is plugged onto the Jetson.

## 2. Plug it onto J12

![Where the board goes on the Jetson header J12](images/where-to-plug-en.png)

- The socket takes J12 pins 17–26: the 9th to 13th pin pair, counting from pin 1. The pin numbers printed on the board are J12 pin numbers; the square pad is pin 17.
- J12 pin 1 is in the outer row, the one nearer the edge of the carrier board, at the end towards the USB, RJ45 and DisplayPort connectors. The outer row has the odd pins, the inner row (nearer the heatsink) the even pins.
- Chips face up. The board hangs outwards past the edge of the developer kit, not over the heatsink.
- **Check before the first time:** with the Jetson on and nothing plugged in, measure J12 pin 17 against pin 20 or pin 25. It must read 3.3 V. If you see 5 V, you are counting from the wrong end. Then power off and plug the board in.

The drawing uses NVIDIA's 3D model of the Orin Nano developer kit. The board was fitted and tested on Xavier NX and Orin NX developer kits. Locate pin 1 and check pin 17 the same way on either kit.

## 3. Connectors J2 and J3

![J2 and J3 pinout](images/connectors-en.png)

| GH pin | Signal | Direction | Flight-controller TELEM pin, straight cable |
|---|---|---|---|
| 1 | not connected | — | 1, +5 V **from** the flight controller: not used |
| 2 | RX | into the board | 2 (flight controller TX) |
| 3 | TX | out of the board | 3 (flight controller RX) |
| 4 | RTS# | out of the board | 4 (flight controller CTS) |
| 5 | CTS# | into the board | 5 (flight controller RTS) |
| 6 | GND | — | 6 (GND) |

- **J2** (right edge, printed `A: ttySC0`) is `/dev/ttySC0`; **J3** (left edge, printed `B: ttySC1`) is `/dev/ttySC1`.
- The connectors have no pin numbers printed next to them, and they face opposite ways, so they are turned 180° to each other: **J2 has pin 1 at the bottom** (pin 6 next to the crystal Y1), **J3 has pin 1 at the top** (next to U2).
- To check with a multimeter: pin 6 (GND) beeps to the connector's metal side tabs.
- The flight controller's +5 V on pin 1 goes nowhere on this board.
- RTS and CTS are optional. Without those two wires, keep hardware flow control off on both ends.

### The cable: straight, not the flight controller's own

The pinout is the device side of a TELEM link: pin 2 is the board's RX, pin 3 its TX. It needs a **straight** cable, pin N to pin N, so that the flight controller's TX (its pin 2) reaches the board's RX (pin 2).

**The GH cable that comes in the box with a flight controller is crossed:** it swaps wires 2 and 3, and possibly 4 and 5. With it, the board receives nothing at any speed, and the TX outputs of the board and the flight controller (possibly RTS too) are wired to each other. Do not use it as it is. Either:

- **Re-pin one end of a crossed cable.** Swap wires 2 and 3, and 4 and 5 if those are crossed too. A GH contact comes out of the housing when you lift its latch with a needle. For TX and RX without flow control, the finished cable needs three connections, **2→2, 3→3, 6→6**.
- **Or use a straight 1:1 GH 6-pin cable.** To tell: lay both plugs side by side, the same way up. If the wire colours run in the same order, the cable is straight. With a multimeter: pin 2 must beep to pin 2 at the other end.

Tested with a re-pinned cable: both ports talk MAVLink 2 with ArduPilot 4.6.3 at 115200 baud, in both directions.

## 4. Set up the Jetson

**Step-by-step guide: [docs/en/jetson-setup.md](docs/en/jetson-setup.md).**

- **Xavier NX developer kit, JetPack 5 (tested):** the folder [`jetson/xavier-nx-jp5/`](jetson/xavier-nx-jp5/) has everything: the `sc16is7xx` driver module (the stock kernel does not have it), the device-tree overlay and `install.py`, which builds both, adds a boot entry and keeps the previous one as a fallback. `selftest.py` checks the result with a loopback test.
- **Orin Nano / Orin NX developer kit, JetPack 6 (not yet tested on hardware):** the overlay [`jetson/orin-jp6/`](jetson/orin-jp6/) and manual steps with `jetson-io`. You build the driver module for your kernel yourself.
- **Orin NX, JetPack 7 (L4T R39.2.1, Linux 6.8.12)** — [Installer and MAVLink checks](jetson/orin-jp7/). Run `python3 install.py --dry-run` from that folder first. The installer configures the header pins and keeps the previous boot entry and camera overlays.

## Flight controller

- Wire it as in [Connectors J2 and J3](#3-connectors-j2-and-j3), with a [straight cable](#the-cable-straight-not-the-flight-controllers-own).
- Start at 115200 baud: that is what has been tested, with ArduPilot 4.6.3. Without flow control, stay at or below 460800 baud; for 921600, wire RTS/CTS and enable flow control on both ends.
- ArduPilot, for example on TELEM2: `SERIAL2_PROTOCOL = 2` (MAVLink2), `SERIAL2_BAUD = 115` (115200; `460` = 460800, `921` = 921600), `BRD_SER2_RTSCTS = 0` without RTS/CTS wires or `1` with them.
- PX4: `MAV_1_CONFIG = TELEM 2`, `SER_TEL2_BAUD = 115200`.
- On the Jetson: mavlink-router, MAVROS or MAVSDK on `/dev/ttySC0` or `/dev/ttySC1` at the same speed. With RTS/CTS: `FlowControl = true` in a mavlink-router `[UartEndpoint]`, or `serial-hwfc:///dev/ttySC0:921600` as the MAVROS `fcu_url`.

## Circuit

- **U1**, NXP SC16IS752IPW: two UARTs with 64-byte FIFOs, on SPI mode 0 at up to 4 MHz. Crystal Y1, 14.7456 MHz, so the baud-rate divider reaches 921600 exactly.
- **U2**, 74LVC1G17: turns the chip's open-drain IRQ# into a push-pull signal before J12. On the developer kits the header lines pass through auto-direction level shifters, on which an open-drain line with a pull-up can get stuck.
- **D1, D2**, SRV05-4: ESD protection on all lines of each UART. Their supply pins are deliberately left open, so a powered flight controller does not feed the board, and the Jetson's 3.3 V rail, through the protection diodes while the Jetson is off. A small path remains through the RX pull-ups (under 0.3 mA) and U1's inputs; on a drone both power up together.
- 10 kΩ pull-up on each RX, so an unplugged port does not pick up noise. No pull-ups on CTS#.
- RESET# is tied to 3.3 V: the chip has a power-on reset, and the driver resets it again at start-up. GPIO0–7 of the SC16IS752 are not connected.

| J12 pin | Signal | J12 pin | Signal |
|---|---|---|---|
| 17 | 3.3 V | 18 | IRQ# → PY.03 |
| 19 | SPI MOSI | 20 | GND |
| 21 | SPI MISO | 22 | — |
| 23 | SPI SCK | 24 | SPI CS0 |
| 25 | GND | 26 | — |

SPI is the controller at `spi@3210000`, called "spi1" in `jetson-io`.

## Dimensions

| | |
|---|---|
| Board | 35 × 22.5 mm, two layers, 1.6 mm, HASL |
| Height above the carrier | Board bottom about 11 mm above the Jetson carrier with an 8.5 mm socket |
| Overhang | About 15 mm past the edge of the developer kit |
| Connectors | J1: 2×5 female socket, 2.54 mm, 8.5 mm body, on the bottom. J2, J3: GH 1.25 mm 6-pin, horizontal, cable from the side |

| Top | Bottom |
|---|---|
| ![Top side](images/module-top.png) | ![Bottom side](images/module-bottom.png) |

## Safety

- Plug in and remove the board only with the Jetson powered off.
- Check that J12 pin 17 is 3.3 V before plugging the board in the first time.
- Only 3.3 V signals on J2 and J3.
- Never connect a flight controller through a crossed cable: the two TX outputs would drive each other.
- Development board for makers and engineers. Not certified for aviation, medical, automotive or other safety-critical use. Sensitive to static electricity.

## In this folder

| Path | What |
|---|---|
| `README.md`, `README.uk.md` | This guide |
| `docs/en/jetson-setup.md`, `docs/uk/jetson-setup.md` | Jetson setup for Xavier NX with JetPack 5 and Orin with JetPack 6 or 7 |
| `jetson/xavier-nx-jp5/` | Xavier NX, JetPack 5: overlay, `sc16is7xx` driver source, `install.py`, `selftest.py` |
| `jetson/orin-jp6/` | Orin Nano / Orin NX, JetPack 6: overlay |
| `jetson/orin-jp7/` | Orin on P3768, JetPack 7. Installer, module build, overlay, status and MAVLink checks |
| `images/` | Renders of the board and the diagrams in this guide |

The driver in `jetson/xavier-nx-jp5/driver/sc16is7xx.c` is the Linux kernel driver (GPL-2.0+, see its header) with compatibility changes and one bug fix, both marked in the file.

## Questions

Open an issue in this repository. Please put "SPI-2UART" in the title.
