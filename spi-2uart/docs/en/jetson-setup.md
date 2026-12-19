# SPI-2UART: setting up the Jetson

[Back to SPI-2UART](../../README.md) · [Українська](../uk/jetson-setup.md)

The board is a standard NXP SC16IS752 on SPI, handled by the Linux driver `sc16is7xx`. Two things are needed on the Jetson: the driver module, which NVIDIA's stock kernels do not include, and a device-tree overlay that tells the kernel where the chip is. After that the ports appear as `/dev/ttySC0` (J2) and `/dev/ttySC1` (J3).

| Developer kit | JetPack | Status | Folder |
|---|---|---|---|
| Xavier NX (module P3668 on carrier P3509) | 5.x (L4T r35) | **Tested** on L4T 35.4.1: both ports, loopback, MAVLink 2 with ArduPilot 4.6.3 at 115200 through a straight cable | [`jetson/xavier-nx-jp5/`](../../jetson/xavier-nx-jp5/) |
| Orin Nano / Orin NX (carrier P3768) | 6.x (L4T r36) | Overlay included, **not yet tested on hardware** | [`jetson/orin-jp6/`](../../jetson/orin-jp6/) |
| Orin NX (P3767-0001 on P3768) | 7.x (R39.2.1, Linux 6.8.12) | Both ports received MAVLink 2 at 115200 baud. See section C for the installer and remaining checks | [`jetson/orin-jp7/`](../../jetson/orin-jp7/) |

First solder the socket and plug the board in as described in the [README](../../README.md), with the Jetson powered off.

Get the files onto the Jetson, for example:

```sh
git clone --depth 1 https://github.com/vdoom/boards.git
cd boards/spi-2uart/jetson
```

## A. Xavier NX developer kit, JetPack 5

`install.py` does the whole job:

1. builds the `sc16is7xx` module from `driver/` against the running kernel and checks that it matches;
2. compiles the overlay and merges it with `fdtoverlay` onto the device tree the Jetson boots now, so earlier changes (from `jetson-io` or a camera driver package, for example) are kept;
3. puts the result into `/boot/sc16is752/`;
4. installs the module into `/lib/modules/<kernel>/extra/`, where it loads automatically at boot;
5. adds a boot entry `SC16IS752` to `/boot/extlinux/extlinux.conf` and makes it the default. The previous entry stays in the boot menu as a fallback, and a backup of `extlinux.conf` is written next to it.

`jetson-io` is not used here on purpose: it rebuilds the device tree from the stock files in `/boot/dtb/`, which would drop any custom device-tree changes already on the system. The overlay sets the pin functions of pins 18–24 itself.

### 1. Tools

```sh
sudo apt install build-essential device-tree-compiler
ls /lib/modules/$(uname -r)/build
```

The second command must list a directory: the kernel headers come with JetPack as the package `nvidia-l4t-kernel-headers`. If it is missing, install that package for your L4T release.

### 2. Dry run

```sh
cd xavier-nx-jp5
python3 install.py --dry-run
```

This builds the module and the device tree in a temporary folder and shows the change it would make to `extlinux.conf`. Nothing in `/boot` or `/lib/modules` is touched, and no root is needed.

### 3. Install and reboot

```sh
sudo python3 install.py
sudo reboot
```

### 4. Check

```sh
sudo python3 selftest.py status
```

All lines should read `[ OK ]`: module loaded, `spi@3210000/spi@0` is `nxp,sc16is752`, two ports `/dev/ttySC0` and `/dev/ttySC1`, interrupt registered. It also prints the pin functions: pins 19, 21, 23, 24 must show `spi1`.

Then a loopback test on each port. The first two need no wiring: they use the chip's internal loopback.

```sh
sudo python3 selftest.py loopback /dev/ttySC0 -i
sudo python3 selftest.py loopback /dev/ttySC1 -i
```

Each sends 4 KiB at 115200 baud and expects every byte back: `sent 4096/4096, got back 4096/4096 bytes, identical`. To test the connectors themselves, join GH pins 2 (RX) and 3 (TX) of J2 with a wire and run the test without `-i`, then the same on J3:

```sh
python3 selftest.py loopback /dev/ttySC0
python3 selftest.py loopback /dev/ttySC1
```

Add `-b 460800` (or another standard rate) to test another speed.

To open the ports without `sudo`, add yourself to the `dialout` group and log in again:

```sh
sudo usermod -aG dialout $USER
```

### After a kernel update

The module is built for one kernel version. After an L4T or kernel update, run `sudo python3 install.py` again and reboot. Running it again at any time is safe: it starts from the original device tree each time.

### Undo

```sh
sudo python3 install.py --uninstall
sudo reboot
```

This makes the previous boot entry the default again and removes `/boot/sc16is752/` and the module.

### If something goes wrong

- **"this is not a Xavier NX devkit"**: the installer only runs on the Xavier NX developer kit (P3509 carrier). `--force` skips the check at your own risk.
- **"module vermagic … != running kernel"** or no `build` directory: the kernel headers do not match the running kernel. Install `nvidia-l4t-kernel-headers` for your L4T release.
- **The Jetson does not boot after installing:** the previous entry is still in the boot menu (`TIMEOUT 30` on the serial console). Boot it, then run `sudo python3 install.py --uninstall`.
- **`/dev/ttySC1` appears but never sends or receives,** with a driver built elsewhere: that is a bug in the 5.10 and 5.15 kernel driver. The driver in `driver/` has it fixed (look for "Local fix" in `sc16is7xx.c`).

## B. Orin Nano / Orin NX developer kit, JetPack 6

> Not yet tested on hardware. The pins are the same as on the Xavier NX developer kit and the overlay compiles cleanly, but nobody has run this path on a real board yet.

### 1. Driver

```sh
zcat /proc/config.gz | grep SC16IS7XX
```

If this shows nothing, build the `sc16is7xx` module from `drivers/tty/serial/sc16is7xx.c` of the L4T r36 kernel sources for your exact kernel, with `CONFIG_SERIAL_SC16IS7XX_SPI` enabled. The driver in `xavier-nx-jp5/driver/` is for the 5.10 kernel of JetPack 5 and will not build on JetPack 6 as is.

If the kernel's `sc16is7xx.c` has a function `sc16is7xx_regmap_noinc()` that compares `reg` directly with `SC16IS7XX_RHR_REG`, change that line to

```c
return (reg >> SC16IS7XX_REG_SHIFT) == SC16IS7XX_RHR_REG;
```

Without this fix, `/dev/ttySC1` registers but never sends or receives anything.

### 2. jetson-io

```sh
sudo /opt/nvidia/jetson-io/jetson-io.py
```

Enable **spi1** (pins 19, 21, 23, 24, 26). Do **not** enable the second SPI (pins 13, 16, 18, 22, 37): pin 18 is the board's interrupt and must stay a GPIO.

### 3. Overlay

```sh
cd orin-jp6
find / -name tegra234-gpio.h 2>/dev/null
cpp -nostdinc -I <include dir> -undef -x assembler-with-cpp sc16is752-spi-uart-overlay.dts tmp.dts
dtc -@ -I dts -O dtb -o sc16is752-spi-uart.dtbo tmp.dts
sudo cp sc16is752-spi-uart.dtbo /boot/
sudo /opt/nvidia/jetson-io/config-by-hardware.py -n "SC16IS752 SPI-UART"
sudo reboot
```

`<include dir>` is the `include` directory that holds `dt-bindings/gpio/tegra234-gpio.h`, as found by `find`. `dtc` comes with `sudo apt install device-tree-compiler`. The overlay covers every Orin Nano and Orin NX module on the P3768 carrier, including the JetPack 6.2 "Super" device trees.

### 4. Check

```sh
dmesg | grep -i sc16
ls -l /dev/ttySC*
python3 ../xavier-nx-jp5/selftest.py loopback /dev/ttySC0 -i
python3 ../xavier-nx-jp5/selftest.py loopback /dev/ttySC1 -i
```

The `loopback` test works on any Jetson (use `sudo` until you are in the `dialout` group); the other `selftest.py` commands are for the Xavier NX only.

If the ports appear but the test reports `TX stalled`, the interrupt does not arrive. On the Xavier NX, pin 18 also had to be switched to GPIO mode by the overlay (the `gpio-hog` fragment in `xavier-nx-jp5/sc16is752-xavier-nx-overlay.dts`); the Orin may need the same.

### Undo

Run `jetson-io` again and remove the overlay, or pick the previous entry in `/boot/extlinux/extlinux.conf`.

## C. Orin NX on P3768 with JetPack 7

The [installer](../../jetson/orin-jp7/install.py) targets L4T R39 and `6.8.12-*-tegra` on P3768. Orin Nano on the same carrier has not been tested. Keep the whole `jetson/` folder because the overlay includes the JetPack 6 clock and SPI definitions. Skip the JetPack 6 setup steps. The installer configures SPI1 and keeps J12 pin 18 as the interrupt input. Leave SPI3 disabled.

### Prepare and preview

From the `jetson/` directory, check the release and install the tools. The kernel headers must match `uname -r`. Install the matching `nvidia-l4t-kernel-headers` package if they are missing.

```sh
cd orin-jp7
head -1 /etc/nv_tegra_release
uname -r
sudo apt install build-essential curl device-tree-compiler kmod
python3 install.py --dry-run
```

The preview downloads and verifies the Linux v6.8.12 driver, builds it, merges the board overlay into a copy of the base DTB and tests the result with existing overlays. It prints the boot menu changes without writing to `/boot` or `/lib/modules`. Check the source entry, DTB and camera overlays in the output.

### Install and verify

```sh
sudo python3 install.py
sudo reboot
```

The installer saves a dated backup of `/boot/extlinux/extlinux.conf` and makes `SC16IS752` the default. It leaves the original boot entry available. After reboot, return to `jetson/orin-jp7/` and run

```sh
python3 install.py --status
```

Expect five `[ OK ]` lines for the running device tree, bound driver, interrupt and both ports. If the device tree check fails, verify that the Jetson booted the new entry. If the ports are missing, check `sudo dmesg | grep -Ei 'spi0.0|sc16is|ttySC'`. For permission errors, add your account to `dialout` with `sudo usermod -aG dialout "$USER"` and log in again.

### Test with ArduPilot

Use a straight 1:1 cable and close other serial clients. Install the optional Python packages in a virtual environment. Run the command for the connected port. Both listen at 115200 baud by default.

```sh
sudo apt install python3-venv
python3 -m venv ~/.venvs/spi-2uart
. ~/.venvs/spi-2uart/bin/activate
python3 -m pip install pyserial pymavlink
python3 check_mavlink.py /dev/ttySC0  # J2, A
python3 check_mavlink.py /dev/ttySC1  # J3, B
```

Add `--query` to check both directions by reading `SYSID_THISMAV` from a disarmed controller. No parameter is changed. For an unused port, run `python3 ../xavier-nx-jp5/selftest.py loopback /dev/ttySC0 -i` or substitute `/dev/ttySC1`. Internal loopback bypasses the cable.

On R39.2.1, a temporary driver binding passed internal loopback on A, received ArduPilot heartbeats on both ports and read a parameter on B. The combined DTB with the IMX415 overlay passed offline checks. Booting that configuration, external TX on A, higher baud rates and RTS/CTS remain unverified.

### Updates and rollback

After a supported kernel update, install matching headers and rerun the preview and installer. The installer starts from the original DTB each time. If boot fails, select the previous entry in the Jetson boot menu. To preview removal and then restore the previous default, run

```sh
python3 install.py --uninstall --dry-run
sudo python3 install.py --uninstall
sudo reboot
```

## Settings

| | |
|---|---|
| SPI | `spi@3210000` ("spi1"), chip select 0, mode 0, up to 4 MHz |
| Interrupt | J12 pin 18 = GPIO PY.03, active low, level-triggered |
| Clock | 14.7456 MHz crystal: standard rates up to 921600 baud |
| Ports | `/dev/ttySC0` = UART A = J2, `/dev/ttySC1` = UART B = J3 |
