# Out-of-tree build of the SC16IS7xx SPI/I2C UART driver for L4T r35 (JetPack 5, kernel 5.10.120).
#
# sc16is7xx.c = drivers/tty/serial/sc16is7xx.c from linux-stable tag v5.10.276
#   (sha256 of the unmodified file: a06e9a91551771533ce367281c4e2c83fd4be9fd9b66003e6d0f2eed9b41f1d2)
#   plus three compat shims for 5.10.120, marked "Compat shims" / "does not exist in 5.10.120",
#   plus one bug fix, marked "Local fix": sc16is7xx_regmap_noinc() rejected channel B's FIFO
#   address, so ttySC1 never moved data (upstream 5.10.y/5.15.y bug; 6.x is fine).
# The stock L4T kernel is built without CONFIG_SERIAL_SC16IS7XX, hence this module.
#
#   make            build against the running kernel's headers (nvidia-l4t-kernel-headers)
#   make KDIR=...   build against another kernel tree with the same .config

obj-m := sc16is7xx.o
ccflags-y += -DCONFIG_SERIAL_SC16IS7XX_SPI=1

KDIR ?= /lib/modules/$(shell uname -r)/build

all:
	$(MAKE) -C $(KDIR) M=$(CURDIR) modules

clean:
	$(MAKE) -C $(KDIR) M=$(CURDIR) clean

.PHONY: all clean
