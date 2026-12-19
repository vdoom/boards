"""Exercise the boot menu and installation transaction without root or hardware."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import install


PRIMARY = """TIMEOUT 30
DEFAULT primary

LABEL primary
  MENU LABEL primary kernel
  LINUX /boot/Image
  INITRD /boot/initrd
  APPEND ${cbootargs} root=PARTUUID=example rw

# LABEL backup
#   LINUX /boot/Image.old

"""
CAMERA = PRIMARY.replace("DEFAULT primary", "DEFAULT imx415") + """LABEL imx415
  MENU LABEL Camera
  LINUX /boot/Image
  FDT /boot/dtb/kernel_orin.dtb
  INITRD /boot/initrd
  APPEND ${cbootargs} root=PARTUUID=example rw
  OVERLAYS /boot/camera.dtbo,/boot/other.dtbo

"""


class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.work = root / "build"
        self.work.mkdir()
        paths = patch.multiple(install, BOOT=root, CONFIG=root / "extlinux.conf",
                               MODULE=root / "extra/sc16is7xx.ko", DTB=root / "sc16is752.dtb")
        paths.start()
        self.addCleanup(paths.stop)
        install.CONFIG.write_text(CAMERA)
        for path in (install.MODULE, install.DTB):
            (self.work / path.name).write_bytes(b"new")

    def test_round_trip(self):
        for original in (PRIMARY, CAMERA):
            with self.subTest(original=original):
                result, source = install.boot_plan(original)
                self.assertEqual(install.field(result, "DEFAULT"), install.LABEL)
                self.assertEqual(install.boot_plan(result)[0], result)
                self.assertEqual(install.boot_plan(result, uninstall=True)[0], original)
                new = result.split("LABEL SC16IS752\n")[1]
                self.assertEqual(install.field(new, "FDT"), str(install.DTB))
                for key in ("LINUX", "INITRD", "APPEND", "OVERLAYS"):
                    self.assertEqual(install.field(new, key), install.field(source, key))

    def test_manual_install(self):
        configured, _ = install.boot_plan(CAMERA)
        manual = configured.replace("\t# spi-2uart-jp7 previous-default=imx415\n", "")
        manual = manual.replace("Camera + SPI-2UART", "IMX415 camera + SC16IS752 dual UART")
        self.assertEqual(install.boot_plan(manual)[0], configured)
        self.assertEqual(install.boot_plan(manual, uninstall=True)[0], CAMERA)
        with self.assertRaises(ValueError):
            install.boot_plan(manual.replace("camera.dtbo", "changed.dtbo", 1))

    def test_unsafe_configs(self):
        for config in (PRIMARY.replace("DEFAULT primary", "DEFAULT missing"),
                       PRIMARY + "LABEL primary\n", CAMERA + "LABEL SC16IS752\n",
                       PRIMARY.replace("  LINUX", "  FDTDIR /boot\n  LINUX")):
            with self.subTest(config=config), self.assertRaises(ValueError):
                install.boot_plan(config)
        install.DTB.write_bytes(b"unmanaged")
        with self.assertRaises(ValueError):
            install.boot_plan(CAMERA)

    def test_implicit_base(self):
        directory = install.BOOT / "dtb"
        directory.mkdir()
        base = directory / "kernel_orin.dtb"
        base.touch()
        with patch.object(install, "prop", return_value="orin"):
            self.assertEqual(install.inputs(PRIMARY, "orin"), (base, []))
            (directory / "kernel_second.dtb").touch()
            with self.assertRaises(ValueError):
                install.inputs(PRIMARY, "orin")

    def test_install_and_remove(self):
        new, _ = install.boot_plan(CAMERA)
        with patch.object(subprocess, "run"), patch.object(subprocess, "check_output",
                                                          return_value="sc16is7xx\n"):
            install.deploy(CAMERA, new, self.work)
            self.assertEqual(install.CONFIG.read_text(), new)
            self.assertEqual(install.DTB.read_bytes(), b"new")
            self.assertEqual(install.MODULE.read_bytes(), b"new")
            self.assertEqual(next(install.BOOT.glob("*.sc16is752-bak-*")).read_text(), CAMERA)
            install.deploy(new, CAMERA, None)
            self.assertFalse(install.MODULE.exists())
            self.assertFalse(install.DTB.exists())
            self.assertEqual(install.CONFIG.read_text(), CAMERA)

    def test_rollback_on_failed_update(self):
        configured, _ = install.boot_plan(CAMERA)
        install.CONFIG.write_text(configured)
        install.MODULE.parent.mkdir()
        install.MODULE.write_bytes(b"old")
        install.DTB.write_bytes(b"old")
        with patch.object(subprocess, "run"), patch.object(subprocess, "check_output",
                                                          return_value="wrong_driver\n"):
            with self.assertRaisesRegex(ValueError, "autoload"):
                install.deploy(configured, configured, self.work)
        self.assertEqual(install.MODULE.read_bytes(), b"old")
        self.assertEqual(install.DTB.read_bytes(), b"old")
        self.assertEqual(install.CONFIG.read_text(), configured)

    def test_concurrent_boot_change(self):
        new, _ = install.boot_plan(CAMERA)
        install.CONFIG.write_text(PRIMARY)
        with self.assertRaisesRegex(ValueError, "changed"):
            install.deploy(CAMERA, new, self.work)
        self.assertFalse(install.MODULE.exists())
        self.assertEqual(install.CONFIG.read_text(), PRIMARY)


if __name__ == "__main__":
    unittest.main()
