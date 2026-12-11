#!/usr/bin/env python3
"""Install SC16IS752 SPI-UART support on Jetson Xavier NX devkit, JetPack 5 (L4T r35).

    ./install.py --dry-run          build everything in a temp dir, show the extlinux.conf change;
                                    touches nothing in /boot or /lib/modules (no root needed)
    sudo ./install.py               install the module, build the DTB, add + select a boot entry
    sudo ./install.py --uninstall   switch DEFAULT back to the previous entry, remove module + DTB

What "install" does:
  1. builds driver/sc16is7xx.ko against the running kernel's headers and checks its vermagic;
  2. compiles sc16is752-xavier-nx-overlay.dts and merges it with fdtoverlay onto the DTB that the
     current DEFAULT boot entry uses (so Jetson-IO / Arducam customisations are kept);
  3. puts the result in /boot/sc16is752/ (outside the dirs Jetson-IO scans);
  4. copies the module to /lib/modules/<release>/extra/ and runs depmod (udev autoloads it from DT);
  5. adds "LABEL SC16IS752" to extlinux.conf (a copy of the current DEFAULT entry with the new FDT)
     and makes it DEFAULT. The old entry stays in the menu as a fallback; a backup of extlinux.conf
     is written next to it.
Reboot afterwards. Re-running install is safe: it rebuilds from the original base DTB.
"""
import argparse
import datetime
import difflib
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DRIVER_DIR = os.path.join(HERE, 'driver')
OVERLAY_SRC = os.path.join(HERE, 'sc16is752-xavier-nx-overlay.dts')
EXTLINUX = '/boot/extlinux/extlinux.conf'
BOOT_DIR = '/boot/sc16is752'
LABEL = 'SC16IS752'
MARKER = '# sc16is752:'
KREL = os.uname().release
KDIR = '/lib/modules/%s/build' % KREL
MOD_DST = '/lib/modules/%s/extra/sc16is7xx.ko' % KREL
SUPPORTED = ('nvidia,p3509-0000+p3668-0000', 'nvidia,p3509-0000+p3668-0001')


def log(msg):
    print('==> ' + msg, flush=True)


def die(msg):
    sys.exit('ERROR: ' + msg)


def run(cmd, **kw):
    print('    $ ' + ' '.join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def out(cmd):
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE,
                          universal_newlines=True).stdout.strip()


# --- extlinux.conf ---------------------------------------------------------------------------

class Extlinux:
    """Minimal extlinux.conf model: header lines, then LABEL blocks (each a list of lines)."""

    def __init__(self, text):
        self.head, self.blocks = [], []
        for line in text.splitlines():
            if re.match(r'\s*LABEL\s+\S', line):
                self.blocks.append([line])
            elif self.blocks:
                self.blocks[-1].append(line)
            else:
                self.head.append(line)

    def text(self):
        lines = list(self.head)
        for b in self.blocks:
            lines += b
        return '\n'.join(lines) + '\n'

    def default(self):
        for line in self.head:
            m = re.match(r'\s*DEFAULT\s+(\S+)', line)
            if m:
                return m.group(1)
        return None

    def set_default(self, label):
        for i, line in enumerate(self.head):
            if re.match(r'\s*DEFAULT\s+\S', line):
                self.head[i] = 'DEFAULT ' + label
                return
        self.head.insert(0, 'DEFAULT ' + label)

    def find(self, label):
        for b in self.blocks:
            if re.match(r'\s*LABEL\s+%s\s*$' % re.escape(label), b[0]):
                return b
        return None

    @staticmethod
    def get(block, key):
        for line in block:
            m = re.match(r'\s*%s\s+(.*?)\s*$' % key, line)
            if m:
                return m.group(1)
        return None

    @staticmethod
    def marker(block):
        """Parse our '# sc16is752: k=v k=v' line."""
        for line in block:
            s = line.strip()
            if s.startswith(MARKER):
                return dict(kv.split('=', 1) for kv in s[len(MARKER):].split())
        return {}

    def remove(self, label):
        b = self.find(label)
        if b is None:
            return
        # keep trailing comments that belonged to the file, not to our entry; drop blank lines
        tail = []
        while len(b) > 1 and (not b[-1].strip() or b[-1].lstrip().startswith('#')) \
                and not b[-1].strip().startswith(MARKER):
            line = b.pop()
            if line.strip():
                tail.insert(0, line)
        idx = self.blocks.index(b)
        self.blocks.remove(b)
        prev = self.blocks[idx - 1] if idx > 0 else self.head
        while len(prev) > 1 and not prev[-1].strip():   # separator added by install()
            prev.pop()
        prev += tail


# --- steps -----------------------------------------------------------------------------------

def check_board(force):
    compat = open('/proc/device-tree/compatible').read().split('\0')
    if not any(c in SUPPORTED for c in compat):
        msg = 'this is not a Xavier NX devkit (compatible: %s)' % ', '.join(c for c in compat if c)
        if not force:
            die(msg + '. Use --force to continue anyway.')
        log('WARNING: ' + msg)


def build_module():
    log('Building sc16is7xx.ko for %s' % KREL)
    if not os.path.isdir(KDIR):
        die('%s not found: install nvidia-l4t-kernel-headers' % KDIR)
    cmd = ['make', '-C', DRIVER_DIR, 'KDIR=' + KDIR]
    user = os.environ.get('SUDO_USER')
    if os.geteuid() == 0 and user and user != 'root':
        cmd = ['sudo', '-u', user] + cmd       # keep build files owned by the user
    run(cmd, stdout=subprocess.DEVNULL)
    ko = os.path.join(DRIVER_DIR, 'sc16is7xx.ko')
    vermagic = out(['modinfo', '-F', 'vermagic', ko]).split()[0]
    if vermagic != KREL:
        die('module vermagic %s != running kernel %s' % (vermagic, KREL))
    return ko


def build_dtbo(tmp):
    log('Compiling overlay')
    pre = os.path.join(tmp, 'overlay.pre.dts')
    dtbo = os.path.join(tmp, 'sc16is752-xavier-nx.dtbo')
    run(['cpp', '-nostdinc', '-I', os.path.join(KDIR, 'include'), '-undef', '-x',
         'assembler-with-cpp', OVERLAY_SRC, pre])
    run(['dtc', '-q', '-@', '-I', 'dts', '-O', 'dtb', '-o', dtbo, pre])
    return dtbo


def pick_base(ext):
    """Return (source entry, base DTB). If our entry is DEFAULT, use what it was built from."""
    default = ext.default()
    if default is None:
        die('no DEFAULT in %s' % EXTLINUX)
    block = ext.find(default)
    if block is None:
        die('DEFAULT %s has no LABEL block in %s' % (default, EXTLINUX))
    if default == LABEL:
        m = Extlinux.marker(block)
        if 'previous-default' not in m or 'base-fdt' not in m:
            die('LABEL %s exists but has no "%s" line; fix %s by hand' % (LABEL, MARKER, EXTLINUX))
        prev = ext.find(m['previous-default'])
        if prev is None:
            die('previous DEFAULT %s is gone from %s' % (m['previous-default'], EXTLINUX))
        return prev, Extlinux.get(prev, 'FDT') or m['base-fdt']
    fdt = Extlinux.get(block, 'FDT')
    if fdt:
        return block, fdt
    # No FDT line: UEFI uses the DTB from the kernel-dtb partition, i.e. /boot/dtb/kernel_*.dtb
    dtbs = glob.glob('/boot/dtb/kernel_*.dtb')
    if len(dtbs) != 1:
        die('entry %s has no FDT and /boot/dtb has %d kernel_*.dtb; add FDT to it first'
            % (default, len(dtbs)))
    return block, dtbs[0]


def merge_dtb(base, dtbo, dst):
    log('Merging overlay onto %s' % base)
    run(['fdtoverlay', '-i', base, '-o', dst, dtbo])
    comp = out(['fdtget', '-t', 's', dst, '/spi@3210000/spi@0', 'compatible'])
    if comp != 'nxp,sc16is752':
        die('merged DTB check failed: spi@0 compatible = %r' % comp)


def new_entry(src, base, fdt):
    src_label = re.match(r'\s*LABEL\s+(\S+)', src[0]).group(1)
    menu = Extlinux.get(src, 'MENU LABEL') or src_label
    lines = ['LABEL ' + LABEL,
             '\tMENU LABEL %s + SC16IS752 SPI-UART' % menu,
             '\t%s previous-default=%s base-fdt=%s' % (MARKER, src_label, base)]
    for line in src[1:]:
        s = line.strip()
        if not s or s.startswith('#') or s.startswith('MENU LABEL'):
            continue
        if re.match(r'FDT\s', s):
            continue
        lines.append('\t' + s)
        if re.match(r'LINUX\s', s):
            lines.append('\tFDT ' + fdt)
    if not any(re.match(r'\s*FDT\s', l) for l in lines):
        lines.append('\tFDT ' + fdt)
    return lines + ['']


def show_diff(old, new):
    sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                               EXTLINUX, EXTLINUX + ' (new)'))


def write_extlinux(old, new):
    bak = '%s.sc16is752-bak-%s' % (EXTLINUX, datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    shutil.copy2(EXTLINUX, bak)
    log('Backup: ' + bak)
    tmp = EXTLINUX + '.tmp'
    with open(tmp, 'w') as f:
        f.write(new)
    os.replace(tmp, EXTLINUX)
    show_diff(old, new)


def install(dry_run, force):
    check_board(force)
    if not dry_run and os.geteuid() != 0:
        die('run with sudo (or use --dry-run)')
    old = open(EXTLINUX).read()
    ext = Extlinux(old)
    src, base = pick_base(ext)
    if not os.path.isfile(base):
        die('base DTB %s not found' % base)

    ko = build_module()
    tmp = tempfile.mkdtemp(prefix='sc16is752-')
    dtbo = build_dtbo(tmp)
    name = os.path.basename(base)[:-len('.dtb')] + '-sc16is752.dtb'
    fdt = os.path.join(BOOT_DIR, name)
    merged = os.path.join(tmp, name)
    merge_dtb(base, dtbo, merged)

    ext.remove(LABEL)
    if ext.blocks and ext.blocks[-1][-1].strip():
        ext.blocks[-1].append('')
    ext.blocks.append(new_entry(src, base, fdt))
    ext.set_default(LABEL)
    new = ext.text()

    if dry_run:
        log('Dry run: built %s and %s' % (ko, merged))
        log('Would install module to %s, DTB to %s, and change extlinux.conf:' % (MOD_DST, fdt))
        show_diff(old, new)
        return

    log('Installing module -> ' + MOD_DST)
    os.makedirs(os.path.dirname(MOD_DST), exist_ok=True)
    shutil.copy2(ko, MOD_DST)
    run(['depmod', '-a', KREL])
    reloaded = False
    if os.path.isdir('/sys/module/sc16is7xx'):
        log('Reloading the running sc16is7xx module')
        if subprocess.run(['rmmod', 'sc16is7xx']).returncode == 0:
            run(['modprobe', 'sc16is7xx'])
            reloaded = True
        else:
            log('WARNING: sc16is7xx is busy (a ttySC port is open?); the new module loads at reboot')
    log('Installing DTB -> ' + fdt)
    os.makedirs(BOOT_DIR, exist_ok=True)
    shutil.copy2(merged, fdt)
    shutil.copy2(dtbo, os.path.join(BOOT_DIR, os.path.basename(dtbo)))
    log('Updating ' + EXTLINUX)
    write_extlinux(old, new)
    shutil.rmtree(tmp, ignore_errors=True)
    live = os.path.realpath('/proc/device-tree/spi@3210000/spi@0')
    try:
        dt_live = open(os.path.join(live, 'compatible')).read().strip('\0') == 'nxp,sc16is752'
    except OSError:
        dt_live = False
    if reloaded and dt_live and new == old:
        log('Done. New module is live, boot config unchanged: no reboot needed.')
    else:
        log('Done. Reboot, then run: sudo %s/selftest.py status' % HERE)


def uninstall():
    if os.geteuid() != 0:
        die('run with sudo')
    old = open(EXTLINUX).read()
    ext = Extlinux(old)
    block = ext.find(LABEL)
    if block is not None:
        prev = Extlinux.marker(block).get('previous-default')
        if ext.default() == LABEL:
            if not prev or ext.find(prev) is None:
                die('cannot tell which entry to restore as DEFAULT; edit %s by hand' % EXTLINUX)
            ext.set_default(prev)
        ext.remove(LABEL)
        write_extlinux(old, ext.text())
    else:
        log('No LABEL %s in %s' % (LABEL, EXTLINUX))
    if os.path.isdir(BOOT_DIR):
        log('Removing ' + BOOT_DIR)
        shutil.rmtree(BOOT_DIR)
    if os.path.exists(MOD_DST):
        log('Removing ' + MOD_DST)
        os.remove(MOD_DST)
        run(['depmod', '-a', KREL])
    log('Done. Reboot to boot without the SPI-UART overlay.')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--dry-run', action='store_true', help='build and show changes only')
    g.add_argument('--uninstall', action='store_true', help='undo the install')
    ap.add_argument('--force', action='store_true', help='skip the board check')
    a = ap.parse_args()
    try:
        uninstall() if a.uninstall else install(a.dry_run, a.force)
    except subprocess.CalledProcessError as e:
        die('command failed (%d): %s' % (e.returncode, ' '.join(e.cmd)))


if __name__ == '__main__':
    main()
