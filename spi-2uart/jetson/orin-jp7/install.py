#!/usr/bin/env python3
"""Install SPI-2UART on Jetson Orin with a P3768 carrier and JetPack 7."""
import argparse
import difflib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path


HERE = Path(__file__).resolve().parent
RELEASE = os.uname().release
MODULES = Path("/lib/modules") / RELEASE
MODULE = MODULES / "extra/sc16is7xx.ko"
BOOT = Path("/boot")
CONFIG = BOOT / "extlinux/extlinux.conf"
DTB = BOOT / "sc16is752/sc16is752.dtb"
LABEL = "SC16IS752"
MARKER = "# spi-2uart-jp7 previous-default="
SPI = "/bus@0/spi@3210000"
CLIENT = SPI + "/spi@0"
PINMUX = "/bus@0/pinmux@2430000"
GPIO = "/bus@0/gpio@2200000"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def field(block, key):
    values = re.findall(rf"(?im)^[ \t]*{re.escape(key)}[ \t]+(.+)$", block)
    require(len(values) <= 1, f"Ambiguous {key} in extlinux.conf")
    return values[0].strip() if values else ""


def boot_plan(text, uninstall=False):
    """Return the new config and the original source entry. Keep unrelated blocks intact."""
    header, *blocks = re.split(r"(?im)(?=^[ \t]*LABEL[ \t]+\S)", text)
    entries = {field(block, "LABEL"): block for block in blocks}
    require(len(entries) == len(blocks), "Duplicate LABEL in extlinux.conf")
    default = field(header, "DEFAULT")
    require(default in entries, "Expected an explicit DEFAULT matching a LABEL")
    current = entries.get(LABEL)
    previous = None
    if current:
        require(field(current, "FDT") == str(DTB), f"Unrelated LABEL {LABEL}")
        match = re.search(rf"(?m)^[ \t]*{re.escape(MARKER)}(\S+)$", current)
        if match:
            previous = match[1]
        elif field(current, "MENU LABEL") == "IMX415 camera + SC16IS752 dual UART":
            # First manual installation on R39.2.1, before the installer existed.
            previous = "imx415"
            for key in ("LINUX", "INITRD", "APPEND", "OVERLAYS"):
                require(field(current, key) == field(entries.get(previous, ""), key),
                        f"Manual entry differs from imx415 in {key}")
        require(previous in entries and previous != LABEL, "Missing or unknown fallback entry")
        blocks.remove(current)
    elif uninstall:
        return text, None

    source_name = previous if default == LABEL else default
    source = entries[source_name]
    require(not any(field(b, "FDT") == str(DTB) for b in blocks),
            "Another boot entry references the SPI-2UART DTB")
    if not uninstall:
        if not current:
            require(not MODULE.exists() and not DTB.exists(),
                    "Existing module or DTB has no managed entry")
        require(field(source, "LINUX") and not field(source, "FDTDIR"),
                "Expected a LINUX entry without FDTDIR")
        require(not field(source, "FDTOVERLAYS"), "Use a Jetson OVERLAYS entry")
        menu = field(source, "MENU LABEL") or source_name
        lines = [f"LABEL {LABEL}", f"\tMENU LABEL {menu} + SPI-2UART",
                 f"\t{MARKER}{source_name}"]
        for line in source.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or re.match(r"(?i)(LABEL|MENU LABEL|FDT)\s", line):
                continue
            lines.append("\t" + line)
            if re.match(r"(?i)LINUX\s", line):
                lines.append(f"\tFDT {DTB}")
        if not blocks[-1].endswith("\n\n"):
            blocks[-1] = blocks[-1].rstrip("\n") + "\n\n"
        blocks.append("\n".join(lines) + "\n")
    selected = source_name if uninstall else LABEL
    header = re.sub(r"(?im)^([ \t]*DEFAULT[ \t]+).+$", lambda m: m[1] + selected, header)
    return header + "".join(blocks), source


def board_id():
    ids = Path("/proc/device-tree/compatible").read_text().split("\0")
    for name in ids:
        if re.fullmatch(r"nvidia,p3768-0000\+p3767-000[01345](-super)?", name):
            return name
    raise ValueError("Expected Orin NX or Nano on the P3768 devkit carrier")


def prop(tree, node, key, kind="s"):
    return subprocess.check_output(
        ["fdtget", "-t", kind, tree, node, key], text=True).strip()


def inputs(source, board):
    path = field(source, "FDT")
    if not path:
        matches = [p for p in (BOOT / "dtb").glob("kernel_*.dtb")
                   if board in prop(p, "/", "compatible").split()]
        require(len(matches) == 1, "Cannot identify a unique base DTB. Set FDT in the source entry.")
        path = matches[0]
    base = Path(path)
    overlays = [Path(p) for p in re.split(r"[,\s]+", field(source, "OVERLAYS")) if p]
    for item in [base, *overlays]:
        require(item.is_absolute() and item.is_file(), f"Missing or non-absolute boot file {item}")
    require(board in prop(base, "/", "compatible").split(), f"{base} does not match {board}")
    return base, overlays


def verify_tree(tree):
    def number(node, key):
        return prop(tree, node, key, "u")

    require(prop(tree, SPI, "status") == "okay" and
            prop(tree, CLIENT, "compatible") == "nxp,sc16is752" and
            number(CLIENT, "spi-max-frequency") == "4000000", "SPI0 CS0 configuration conflict")
    require(number(CLIENT, "clocks") == number("/sc16is752-xtal", "phandle") and
            number("/sc16is752-xtal", "clock-frequency") == "14745600", "Wrong UART clock")
    require(number(CLIENT, "interrupt-parent") == number(GPIO, "phandle") and
            number(CLIENT, "interrupts") == "147 8" and
            number(GPIO + "/sc16is752-irq", "gpios") == "147 0", "Wrong IRQ on J12 pin 18")
    require(number(SPI, "pinctrl-0") == number(PINMUX + "/sc16-spi-pins", "phandle"),
            "Another overlay changed the SPI pin configuration")
    dts = subprocess.check_output(["dtc", "-q", "-I", "dtb", "-O", "dts", tree], text=True)
    pins = "\n".join(line for line in dts.splitlines() if "nvidia,pins =" in line)
    require("spi3_cs0_py3" not in pins, "J12 pin 18 must remain GPIO. Disable SPI3.")
    for pin in ("spi1_mosi_pz5", "spi1_miso_pz4", "spi1_sck_pz3", "spi1_cs0_pz6"):
        require(pins.count(pin) == 1, f"Missing or conflicting pin assignment for {pin}")


def build(source, work):
    board = board_id()
    require(Path("/etc/nv_tegra_release").read_text().startswith("# R39 "),
            "Expected Jetson Linux R39")
    headers = MODULES / "build"
    require((headers / "Module.symvers").is_file() and
            (headers / "include/config/kernel.release").read_text().strip() == RELEASE,
            f"Install nvidia-l4t-kernel-headers matching {RELEASE}")
    require("CONFIG_SERIAL_SC16IS7XX=" not in (headers / ".config").read_text(),
            "Kernel already provides SC16IS7XX. Refusing to install a duplicate driver.")
    base, overlays = inputs(source, board)
    print(f"Using {field(source, 'LABEL')} with {base} on {board}", flush=True)
    command = ["bash", HERE / "build.sh", base, work]
    if os.geteuid() == 0 and os.environ.get("SUDO_UID"):
        uid = int(os.environ["SUDO_UID"])
        os.chown(work, uid, -1)
        command = ["sudo", "-H", "-u", f"#{uid}", "--", *command]
    subprocess.run(command, check=True)
    tree = work / DTB.name
    if overlays:
        print("Checking existing overlays", *overlays, flush=True)
        tree = work / "combined.dtb"
        subprocess.run(["fdtoverlay", "-i", work / DTB.name, "-o", tree, *overlays], check=True)
    verify_tree(tree)


def replace_file(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.flush()
            os.fchmod(tmp.fileno(), mode)
            os.fsync(tmp.fileno())
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def deploy(old, new, work):
    """Publish the menu last on install, first on removal. Restore files on errors."""
    files = {MODULE: None, DTB: None}
    if work:
        files = {path: (work / path.name).read_bytes() for path in files}
    if new != old:
        files[CONFIG] = new.encode()
    if not work:
        files = dict(reversed(files.items()))
    require(CONFIG.read_text() == old, "Boot menu changed during build. Run again.")
    for path in files:
        require(not path.is_symlink() and (not path.exists() or path.is_file()),
                f"Expected a regular file at {path}")
    backup = CONFIG.with_name(CONFIG.name + datetime.now().strftime(".sc16is752-bak-%Y%m%d-%H%M%S-%f"))
    shutil.copy2(CONFIG, backup)
    print(f"Boot menu backup saved to {backup}")
    saved = {}
    try:
        for path, data in files.items():
            previous = path.read_bytes() if path.exists() else None
            replace_file(path, data)
            saved[path] = previous
            if path == MODULE:
                subprocess.run(["depmod", "-a", RELEASE], check=True)
                if work:
                    aliases = subprocess.check_output(["modprobe", "-R", "spi:sc16is752"], text=True)
                    require("sc16is7xx" in aliases.split(), "Driver autoload check failed")
    except (Exception, KeyboardInterrupt):
        for path, data in reversed(saved.items()):
            replace_file(path, data)
        if MODULE in saved:
            subprocess.run(["depmod", "-a", RELEASE], check=False)
        raise


def status():
    compatible = Path("/proc/device-tree" + CLIENT + "/compatible")
    checks = {
        "Booted with the SC16IS752 device tree":
            compatible.exists() and compatible.read_text().rstrip("\0") == "nxp,sc16is752",
        "Driver bound to SPI0 CS0": Path("/sys/bus/spi/drivers/sc16is7xx/spi0.0").exists(),
        "Interrupt registered": "spi0.0" in Path("/proc/interrupts").read_text(),
    }
    for tty in ("ttySC0", "ttySC1"):
        checks[f"/dev/{tty} on spi0.0"] = (Path("/dev", tty).is_char_device() and
                                          "spi0.0" in Path("/sys/class/tty", tty).resolve().parts)
    for name, result in checks.items():
        print("[ OK ]" if result else "[FAIL]", name)
    if not next(iter(checks.values())):
        print("The running device tree lacks the converter. Check the selected entry after reboot.")
    return 0 if all(checks.values()) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="preview without writing system files")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--uninstall", action="store_true", help="remove support and restore fallback")
    action.add_argument("--status", action="store_true", help="check the running device tree and ports")
    args = parser.parse_args()
    if args.status:
        return status()
    require(args.dry_run or os.geteuid() == 0, "Use sudo or --dry-run")
    old = CONFIG.read_text()
    new, source = boot_plan(old, args.uninstall)
    if source is None:
        print("No SPI-2UART entry to remove.")
        return 0
    with tempfile.TemporaryDirectory(prefix="spi-2uart-") as directory:
        work = None if args.uninstall else Path(directory)
        if work:
            build(source, work)
        print("Remove" if args.uninstall else "Install", MODULE, "and", DTB)
        sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                                   str(CONFIG), str(CONFIG) + " (proposed)"))
        if args.dry_run:
            print("Dry run complete. No system files changed.")
        else:
            deploy(old, new, work)
            print("Done. Reboot when ready to apply the change.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"ERROR: {error}")
