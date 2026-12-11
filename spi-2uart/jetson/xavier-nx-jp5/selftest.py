#!/usr/bin/env python3
"""Bring-up checks for the SC16IS752 SPI-UART board on Jetson Xavier NX (JetPack 5). No pip deps.

  ./selftest.py irqpin                      read J12 pin 18 (PY.03, IRQ#) level; no root needed
  sudo ./selftest.py spi                    BEFORE install.py: talk to the chip over spidev0.0
                                            (register R/W on both channels + IRQ# toggle test)
  sudo ./selftest.py status                 AFTER install.py + reboot: driver, ttys, IRQ, pinmux
  ./selftest.py loopback /dev/ttySC0 [-b N] GH pin 2 (RX) jumpered to pin 3 (TX) on J2/J3
  ./selftest.py loopback /dev/ttySC0 -i     chip-internal loopback (MCR[4]): no wiring needed
"""
import argparse
import ctypes
import fcntl
import glob
import os
import re
import select
import struct
import subprocess
import sys
import termios
import time

SPIDEV = '/dev/spidev0.0'
GPIOCHIP, IRQ_LINE = '/dev/gpiochip1', 152          # tegra194-gpio, PY.03 = J12 pin 18
PINMUX_DBG = '/sys/kernel/debug/pinctrl/2430000.pinmux/pinconf-groups'
PINS = {'spi3_cs0_py3': '18 IRQ#', 'spi1_mosi_pz5': '19 MOSI', 'spi1_miso_pz4': '21 MISO',
        'spi1_sck_pz3': '23 SCK', 'spi1_cs0_pz6': '24 CS0'}

# SC16IS7xx registers (LCR[7] = 0)
IER, LCR, SPR = 0x01, 0x03, 0x07


def _ioc(d, t, nr, size):
    return (d << 30) | (size << 16) | (ord(t) << 8 if isinstance(t, str) else t << 8) | nr


def ok(cond, msg):
    print(('  [ OK ] ' if cond else '  [FAIL] ') + msg)
    return cond


# --- GPIO (chardev v1 ABI) -------------------------------------------------------------------

def read_irq_pin():
    req = struct.pack('64I I 64B 32s I i', IRQ_LINE, *([0] * 63), 1, *([0] * 64),
                      b'sc16-selftest', 1, 0)
    fd = os.open(GPIOCHIP, os.O_RDWR)
    try:
        res = fcntl.ioctl(fd, _ioc(3, 0xB4, 0x03, len(req)), req)
        lfd = struct.unpack_from('i', res, len(req) - 4)[0]
        try:
            val = fcntl.ioctl(lfd, _ioc(3, 0xB4, 0x08, 64), bytes(64))[0]
        finally:
            os.close(lfd)
    finally:
        os.close(fd)
    return val


def cmd_irqpin(_):
    try:
        v = read_irq_pin()
    except OSError as e:
        sys.exit('cannot read PY.03 (%s). Busy means the driver owns it: use "status".' % e)
    print('J12 pin 18 (PY.03, IRQ#) = %d  (%s)' % (v, 'idle/high' if v else 'LOW: IRQ asserted, '
          'or pad input disabled before the overlay'))


# --- spidev ----------------------------------------------------------------------------------

class Spi:
    def __init__(self, path, hz=1000000):
        self.fd = os.open(path, os.O_RDWR)
        self.hz = hz
        fcntl.ioctl(self.fd, _ioc(1, 'k', 1, 1), struct.pack('B', 0))         # SPI_MODE_0
        fcntl.ioctl(self.fd, _ioc(1, 'k', 4, 4), struct.pack('I', hz))

    def xfer(self, data):
        tx = ctypes.create_string_buffer(bytes(data), len(data))
        rx = ctypes.create_string_buffer(len(data))
        tr = struct.pack('QQIIHBBBBBB', ctypes.addressof(tx), ctypes.addressof(rx), len(data),
                         self.hz, 0, 8, 0, 0, 0, 0, 0)
        fcntl.ioctl(self.fd, _ioc(1, 'k', 0, len(tr)), tr)                    # SPI_IOC_MESSAGE(1)
        return rx.raw

    def rd(self, ch, reg):
        return self.xfer([0x80 | reg << 3 | ch << 1, 0])[1]

    def wr(self, ch, reg, val):
        self.xfer([reg << 3 | ch << 1, val])


def dump_pinmux():
    print('Pinmux (debugfs):')
    try:
        text = open(PINMUX_DBG).read()
    except OSError as e:
        print('  n/a (%s)' % e)
        return
    # Format (same as Jetson-IO parses): "<n> (<group>):<anything>" then "\t<key>=<value>" lines
    lines = text.splitlines()
    found = set()
    for i, line in enumerate(lines):
        m = re.match(r'\s*\d+ \(([0-9A-Za-z_]+)\):', line)
        if not m or m.group(1) not in PINS:
            continue
        pin = m.group(1)
        found.add(pin)
        props = {}
        for l in lines[i + 1:i + 30]:
            if re.match(r'\s*\d+ \(', l):
                break
            k, _, v = l.strip().partition('=')
            props[k] = v
        print('  pin %-8s %-14s func=%-6s tristate=%s enable-input=%s pull=%s' % (
            PINS[pin], pin, props.get('func'), props.get('tristate'),
            props.get('enable-input'), props.get('pull')))
    if len(found) < len(PINS):
        print('  could not parse %s; raw lines:' % ', '.join(sorted(set(PINS) - found)))
        for i, line in enumerate(lines):
            if any(p in line for p in set(PINS) - found):
                print('\n'.join('    ' + repr(l) for l in lines[i:i + 12]))


def cmd_spi(_):
    if os.geteuid() != 0:
        sys.exit('run with sudo')
    if not os.path.exists(SPIDEV):
        subprocess.run(['modprobe', 'spidev'], check=False)
        time.sleep(0.5)
    if not os.path.exists(SPIDEV):
        sys.exit('%s missing. If install.py already ran, spi0.0 belongs to sc16is7xx: use "status".'
                 % SPIDEV)
    dump_pinmux()
    spi = Spi(SPIDEV)
    print('SPI register test on %s @ 1 MHz:' % SPIDEV)
    good = True
    for ch, name in ((0, 'A'), (1, 'B')):
        if spi.rd(ch, LCR) & 0x80:
            spi.wr(ch, LCR, 0x1D)
        bad = []
        for pat in (0x55, 0xAA, 0x00, 0xFF, 0xA0 | ch, 0x0F ^ ch):
            spi.wr(ch, SPR, pat)
            got = spi.rd(ch, SPR)
            if got != pat:
                bad.append('%02x->%02x' % (pat, got))
        good &= ok(not bad, 'channel %s scratchpad R/W %s' % (name, ', '.join(bad) or ''))
    spi.wr(0, SPR, 0x3C)
    spi.wr(1, SPR, 0xC3)
    good &= ok((spi.rd(0, SPR), spi.rd(1, SPR)) == (0x3C, 0xC3), 'channels A/B are independent')
    if not good:
        print('  -> all 0x00 / 0xFF: no answer on MISO. Check J1 soldering/seating, 3V3 LED, and that'
              ' pins 19/21/23/24 show func=spi1 above (if not, install.py fixes the pinmux).')
        return
    print('IRQ# test (THR-empty interrupt on channel A):')
    try:
        spi.wr(0, IER, 0x00)
        idle = read_irq_pin()
        spi.wr(0, IER, 0x02)
        time.sleep(0.01)
        active = read_irq_pin()
        spi.wr(0, IER, 0x00)
        time.sleep(0.01)
        after = read_irq_pin()
        ok((idle, active, after) == (1, 0, 1),
           'pin 18 idle=%d asserted=%d released=%d (want 1/0/1)' % (idle, active, after))
    except OSError as e:
        print('  [skip] cannot read PY.03: %s' % e)
    print('Chip answers on SPI. Next: sudo ./install.py && sudo reboot')


# --- after install ---------------------------------------------------------------------------

def cmd_status(_):
    print('Kernel module:')
    mods = open('/proc/modules').read()
    ok('sc16is7xx ' in mods, 'sc16is7xx loaded')
    print('Device tree:')
    try:
        comp = open('/proc/device-tree/spi@3210000/spi@0/compatible').read().strip('\0')
    except OSError:
        comp = '?'
    ok(comp == 'nxp,sc16is752', 'spi@3210000/spi@0 compatible = %s' % comp)
    print('Kernel log:')
    try:
        log = subprocess.run(['dmesg'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             universal_newlines=True).stdout
        hits = [l for l in log.splitlines() if 'sc16is7xx' in l or 'ttySC' in l or 'spi0.0' in l]
        print('\n'.join('  ' + l for l in hits[-15:]) or '  (nothing; dmesg may need sudo)')
    except OSError:
        pass
    print('TTYs:')
    ttys = sorted(glob.glob('/dev/ttySC*'))
    ok(len(ttys) == 2, ' '.join(ttys) or 'no /dev/ttySC*')
    print('Interrupt:')
    irq = [l for l in open('/proc/interrupts') if 'sc16is7xx' in l or 'spi0.0' in l]
    if ok(bool(irq), 'IRQ registered'):
        print('  ' + ' '.join(irq[0].split()))
    try:
        gpio = [l.rstrip() for l in open('/sys/kernel/debug/gpio') if 'sc16is752' in l]
        print('  GPIO: ' + (gpio[0].strip() if gpio else 'hog not found'))
    except OSError:
        pass
    dump_pinmux()


def cmd_loopback(a):
    print('Loopback on %s @ %d baud (%s):' % (
        a.tty, a.baud, 'chip-internal, MCR loop bit' if a.internal else 'GH pin 2 <-> pin 3'))
    loop = struct.pack('I', getattr(termios, 'TIOCM_LOOP', 0x8000))
    fd = os.open(a.tty, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        speed = getattr(termios, 'B%d' % a.baud)
        attr = termios.tcgetattr(fd)
        attr[0] = 0                                                    # iflag
        attr[1] = 0                                                    # oflag
        attr[2] = termios.CS8 | termios.CREAD | termios.CLOCAL         # cflag
        attr[3] = 0                                                    # lflag
        attr[4] = attr[5] = speed
        attr[6][termios.VMIN], attr[6][termios.VTIME] = 0, 2
        termios.tcsetattr(fd, termios.TCSANOW, attr)
        if a.internal:
            fcntl.ioctl(fd, getattr(termios, 'TIOCMBIS', 0x5416), loop)
            time.sleep(0.05)                       # driver applies MCR from a kthread
        termios.tcflush(fd, termios.TCIOFLUSH)
        payload = bytes(range(256)) * 16                               # 4 KiB > 64-byte FIFO
        t0 = time.time()
        deadline = t0 + 2 + len(payload) * 10.0 / a.baud * 2
        sent, got = 0, b''
        # Non-blocking with a hard deadline: a dead channel must fail, not hang.
        while len(got) < len(payload) and time.time() < deadline:
            wl = [fd] if sent < len(payload) else []
            r, w, _ = select.select([fd], wl, [], 0.1)
            if w:
                try:
                    sent += os.write(fd, payload[sent:sent + 1024])
                except BlockingIOError:
                    pass
            if r:
                try:
                    got += os.read(fd, 4096)
                except BlockingIOError:
                    pass
        dt = time.time() - t0
    finally:
        if a.internal:
            fcntl.ioctl(fd, getattr(termios, 'TIOCMBIC', 0x5417), loop)
        termios.tcflush(fd, termios.TCIOFLUSH)     # else close() may wait 30 s for TX to drain
        os.close(fd)
    good = got == payload
    detail = 'identical' if good else 'MISMATCH'
    if not good and got:
        first = next((i for i, (x, y) in enumerate(zip(got, payload)) if x != y), min(len(got), len(payload)))
        detail += ' from byte %d' % first
    ok(good, 'sent %d/%d, got back %d/%d bytes, %s, %.0f ms' % (
        sent, len(payload), len(got), len(payload), detail, dt * 1000))
    if not good and sent < len(payload):
        print('  -> TX stalled: the driver is not draining its buffer (IRQ/THRI or FIFO writes).')
    elif not good and not got:
        print('  -> TX accepted but nothing came back: FIFO writes or reads are being dropped.')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('irqpin').set_defaults(fn=cmd_irqpin)
    sub.add_parser('spi').set_defaults(fn=cmd_spi)
    sub.add_parser('status').set_defaults(fn=cmd_status)
    p = sub.add_parser('loopback')
    p.add_argument('tty')
    p.add_argument('-b', '--baud', type=int, default=115200)
    p.add_argument('-i', '--internal', action='store_true', help='chip-internal loopback')
    p.set_defaults(fn=cmd_loopback)
    a = ap.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
