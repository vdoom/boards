#!/bin/bash
# Build in a private staging directory as a regular user. No changes to /boot.
set -euo pipefail

if [[ $# != 2 || ! -f $1 || ! -d $2 ]]; then
    echo "Usage: bash build.sh /boot/dtb/kernel_....dtb EMPTY_BUILD_DIR" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
base=$(realpath "$1")
out=$(realpath "$2")
release=$(uname -r)
headers="/lib/modules/$release/build"
if [[ $release != 6.8.12-*-tegra || ! -f $headers/Module.symvers ]]; then
    echo "Expected Jetson Linux 6.8.12 and matching kernel headers" >&2
    exit 1
fi
spi=/bus@0/spi@3210000
if [[ $(fdtget -t s "$base" "$spi/spi@0" compatible) != tegra-spidev ]] ||
   fdtget "$base" "$spi" pinctrl-0 &>/dev/null; then
    echo "Unexpected SPI client or existing SPI pin configuration" >&2
    exit 1
fi

cd "$out"
if [[ -n $(ls -A) ]]; then
    echo "Use a fresh build directory" >&2
    exit 1
fi
curl -fsSL --max-time 60 -o sc16is7xx.c \
    https://raw.githubusercontent.com/gregkh/linux/v6.8.12/drivers/tty/serial/sc16is7xx.c
echo '1b72e38a52a3995bcd3eeec2a80027f573d8afc7b43e54bb9fce05c51cc7ce19  sc16is7xx.c' | sha256sum -c -
printf 'obj-m := sc16is7xx.o\nccflags-y += -DCONFIG_SERIAL_SC16IS7XX_SPI=1\n' > Makefile
make -C "$headers" M="$out" modules
[[ $(modinfo -F vermagic ./sc16is7xx.ko) == "$release "* ]]
modinfo -F alias ./sc16is7xx.ko | grep -Fx spi:sc16is752

cpp -nostdinc -I "$headers/include" -undef -x assembler-with-cpp \
    "$here/sc16is752-overlay.dts" overlay.dts
dtc -@ -I dts -O dtb -o sc16is752.dtbo overlay.dts
fdtoverlay -i "$base" -o sc16is752.dtb sc16is752.dtbo
[[ $(fdtget -t s sc16is752.dtb "$spi/spi@0" compatible) == nxp,sc16is752 ]]
[[ $(fdtget -t u sc16is752.dtb "$spi/spi@0" interrupts) == '147 8' ]]
[[ $(fdtget -t u sc16is752.dtb "$spi" pinctrl-0) == \
   "$(fdtget -t u sc16is752.dtb /bus@0/pinmux@2430000/sc16-spi-pins phandle)" ]]
echo "Built $out/sc16is7xx.ko and $out/sc16is752.dtb"
