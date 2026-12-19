# SPI-2UART on JetPack 7

[English setup guide](../../docs/en/jetson-setup.md) · [Налаштування українською](../../docs/uk/jetson-setup.md)

Use this installer on a P3768 carrier with Jetson Linux R39 and a
`6.8.12-*-tegra` kernel. Hardware tests used an Orin NX P3767-0001 on
R39.2.1, kernel `6.8.12-1021-tegra`. Orin Nano remains untested.

## Install

Keep the sibling `orin-jp6/` directory for the shared device-tree definitions.
Run these commands from `jetson/orin-jp7/` with internet access and the
matching `nvidia-l4t-kernel-headers` package installed.

```sh
sudo apt install build-essential curl device-tree-compiler kmod
python3 install.py --dry-run
sudo python3 install.py
sudo reboot
```

Check the preview before installing. The installer uses the default boot
entry's FDT or a single matching `/boot/dtb/kernel_*.dtb` when FDT is
absent. It validates existing overlays on a temporary copy, retains their
original boot directives, backs up `/boot/extlinux/extlinux.conf` and
selects a new `SC16IS752` entry. The previous entry remains available.
There is no need to run Jetson-IO or change live pin registers.
Installation takes effect on reboot.

## Hardware results at 115200 baud

| Port | Verified with the temporary driver binding |
|---|---|
| A · J2 · `/dev/ttySC0` | 4096 identical bytes in internal loopback and MAVLink 2 telemetry from ArduPilot. External TX remains untested |
| B · J3 · `/dev/ttySC1` | MAVLink 2 heartbeats and a successful read of `SYSID_THISMAV` over the cable |

Both UARTs passed the register and IRQ checks. The installer dry run
validated the DTB with the IMX415 camera overlay. Booting this configuration,
higher baud rates and RTS/CTS still need hardware verification.

## Check the ports

Run from this directory. Close other serial clients first. The MAVLink
check uses pyserial and pymavlink and defaults to J3 (B).

```sh
python3 install.py --status
python3 check_mavlink.py /dev/ttySC0
python3 check_mavlink.py /dev/ttySC1 --query
```

After reboot, expect five passing status checks. Choose the MAVLink command
for the connected port. Either port accepts `--query` to read a parameter
after a disarmed ArduPilot heartbeat. Omit it for passive listening.
To test an **unused** J2 internally, run
`python3 ../xavier-nx-jp5/selftest.py loopback /dev/ttySC0 -i`.
Internal loopback does not test the connector or cable.

## Build without installing

The stock kernel lacks `CONFIG_SERIAL_SC16IS7XX`. The build script downloads
the Linux v6.8.12 driver, checks its SHA-256, builds against the running
kernel headers and merges the overlay into a copy of the base DTB. It
needs curl, build-essential, matching kernel headers, kmod and
device-tree-compiler. Use the original FDT path from the previous boot entry.

```sh
out=$(mktemp -d)
bash build.sh /boot/dtb/kernel_tegra234-p3768-0000+p3767-0001-nv.dtb "$out"
```

On this carrier the overlay uses SPI1 CS0 and leaves J12 pin 18 as a GPIO
input for IRQ. Do not enable SPI3. The SPI controller owns the SPI pin
state so the IMX415 camera overlay can keep its IR-cut pin configuration.
Test any existing overlays with `fdtoverlay` against the new DTB before
installing it.

## Updates and removal

Rerun the installer with matching headers after a supported kernel update.
It rebuilds from the original DTB. For recovery, select the previous boot
entry. The following commands remove the generated entry,
`/boot/sc16is752/sc16is752.dtb` and the running kernel's
`/lib/modules/$(uname -r)/extra/sc16is7xx.ko`.

```sh
python3 install.py --uninstall --dry-run
sudo python3 install.py --uninstall
sudo reboot
```

Run `python3 -B -m unittest -v test_install` in this directory to test boot
menu handling and recovery with temporary files. No Jetson or root access
is needed for the unit tests.
