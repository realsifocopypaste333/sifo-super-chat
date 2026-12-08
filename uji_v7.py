# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - uji_v7.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
"""
Uji v7: installer bilingual + animasi, siklus layanan (sifo-ctl.sh),
shortcut desktop (sifo-desktop.sh), uninstaller aman, dan
api_shutdown (web tutup -> semua layanan mati).
Semua uji berjalan di direktori sementara — tidak mengubah sistem.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
INSTALL = os.path.join(BASE, "install.sh")
CTL = os.path.join(BASE, "sifo-ctl.sh")
DESKTOP = os.path.join(BASE, "sifo-desktop.sh")
UNINST = os.path.join(BASE, "uninstaller.sh")
URLS = os.path.join(BASE, "core_project", "urls.py")
VIEWS = os.path.join(BASE, "brain_app", "views.py")
INDEX = os.path.join(BASE, "brain_app", "templates", "brain_app", "index.html")


def baca(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class UjiV7(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="sifuji7-")
        self.env = dict(os.environ, HOME=self.tmp, SIFO_LANG="en")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def bash(self, skrip, *args, lang="en"):
        env = dict(os.environ, HOME=self.tmp, SIFO_LANG=lang)
        r = subprocess.run(["bash", skrip, *args], capture_output=True,
                           text=True, env=env, cwd=BASE, timeout=120)
        return r.returncode, r.stdout + r.stderr

    # ---------------- 1. SINTAKS ----------------
    def test_01_semua_skrip_bash_valid(self):
        for s in (INSTALL, CTL, DESKTOP, UNINST):
            rc = subprocess.run(["bash", "-n", s], capture_output=True, text=True)
            self.assertEqual(rc.returncode, 0, (s, rc.stderr))
        for p in (VIEWS, URLS):
            rc = subprocess.run([sys.executable, "-m", "py_compile", p],
                                capture_output=True, text=True)
            self.assertEqual(rc.returncode, 0, (p, rc.stderr))

    # ---------------- 2. INSTALLER BILINGUAL + ANIMASI ----------------
    def test_02_installer_pilihan_bahasa(self):
        out = baca(INSTALL)
        for teks in ("Pilih bahasa", "Choose language", "Bahasa Indonesia",
                     "English", "SIFO_LANG"):
            self.assertIn(teks, out, teks)

    def test_03_installer_animasi_dan_log(self):
        out = baca(INSTALL)
        for teks in ("mulai_spin", "henti_spin", "⠋", "progres", "judul",
                     "install.log", "banner"):
            self.assertIn(teks, out, teks)

    def test_04_installer_unit_shutdown_dan_shortcut(self):
        out = baca(INSTALL)
        self.assertIn("SIFO_ALLOW_SHUTDOWN=1", out)
        self.assertIn("--noreload", out)
        self.assertIn("ExecStop=$DIR/sifo-ctl.sh stop-deps", out)
        self.assertIn("After=network.target ollama.service sifo-litellm.service", out)
        self.assertIn("sifo-desktop.sh", out)
        self.assertIn("chmod +x \"$DIR/sifo-ctl.sh\" \"$DIR/sifo-desktop.sh\" \"$DIR/uninstaller.sh\"", out)
        self.assertIn("uninstaller.sh", out)

    # ---------------- 3. SIFO-CTL ----------------
    def test_05_ctl_perintah_dan_trap(self):
        out = baca(CTL)
        for teks in ("start)", "stop)", "restart)", "status)", "foreground)",
                     "open)", "trap", "SIFO_ALLOW_SHUTDOWN=1", "ollama.kita",
                     "--noreload", "stop-deps"):
            self.assertIn(teks, out, teks)

    def test_06_ctl_tidak_ever_menghentikan_ollama_sistem(self):
        out = baca(CTL)
        self.assertNotIn("systemctl stop ollama", out)
        self.assertIn("bukan milik SIFO", out)
        self.assertIn("not SIFO-owned", out)

    def test_07_ctl_stop_berjalan_rc0_di_tmp(self):
        rc, out = self.bash(CTL, "stop")
        self.assertEqual(rc, 0, out)
        self.assertIn("stopped", out)
        rc, out = self.bash(CTL, "status")
        self.assertEqual(rc, 0, out)

    # ---------------- 4. SHORTCUT DESKTOP ----------------
    def test_08_desktop_pasang_dan_hapus(self):
        rc, out = self.bash(DESKTOP)
        self.assertEqual(rc, 0, out)
        dpath = os.path.join(self.tmp, ".local/share/applications/sifo-super-chat.desktop")
        spath = os.path.join(self.tmp, ".local/share/icons/hicolor/scalable/apps/sifo-super-chat.svg")
        self.assertTrue(os.path.isfile(dpath), dpath)
        self.assertTrue(os.path.isfile(spath), spath)
        d = baca(dpath)
        for teks in ("[Desktop Entry]", "sifo-ctl.sh", "Actions=stop;status",
                     "[Desktop Action stop]", "[Desktop Action status]",
                     "Name[id]=", "Comment[id]=", "Icon=sifo-super-chat"):
            self.assertIn(teks, d, teks)
        import xml.dom.minidom
        xml.dom.minidom.parse(spath)
        rc, out = self.bash(DESKTOP, "--remove")
        self.assertEqual(rc, 0, out)
        self.assertFalse(os.path.exists(dpath))
        self.assertFalse(os.path.exists(spath))

    def test_09_desktop_dua_bahasa(self):
        rc_en, out_en = self.bash(DESKTOP, "--status", lang="en")
        rc_id, out_id = self.bash(DESKTOP, "--status", lang="id")
        self.assertEqual(rc_en, 0)
        self.assertEqual(rc_id, 0)
        self.assertIn("shortcut", out_en.lower())
        self.assertIn("shortcut", out_id.lower())

    # ---------------- 5. UNINSTALLER ----------------
    def test_10_uninstaller_hanya_sifo(self):
        out = baca(UNINST)
        self.assertIn("sifo-super-chat.service", out)
        self.assertIn("sifo-litellm.service", out)
        self.assertIn("sifo-desktop.sh", out)
        for teks in ("systemctl disable ollama", "apt-get remove ollama",
                     "yum remove ollama", "pacman -R ollama"):
            self.assertNotIn(teks, out, teks)
        self.assertIn("Ollama", out)
        self.assertIn("LiteLLM", out)
        self.assertIn("--ya", out)

    def test_11_uninstaller_rc0_di_tmp_tanpa_unit(self):
        salinan = os.path.join(self.tmp, "proyek")
        os.makedirs(salinan)
        for s in (CTL, DESKTOP, UNINST):
            shutil.copy(s, salinan)
        rc, out = self.bash(os.path.join(salinan, "uninstaller.sh"), "--ya")
        self.assertEqual(rc, 0, out)
        self.assertIn("uninstalled", out)
        self.assertFalse(os.path.exists(salinan))

    # ---------------- 6. API SHUTDOWN + UI ----------------
    def test_12_shutdown_endpoint_dan_tombol(self):
        self.assertIn("api/shutdown/", baca(URLS))
        v = baca(VIEWS)
        self.assertIn("SIFO_ALLOW_SHUTDOWN", v)
        self.assertIn("def api_shutdown", v)
        self.assertIn("sifo-ctl.sh", v)
        i = baca(INDEX)
        for teks in ("btn-shutdown", "matikanSemua", "/api/shutdown/", "confirm("):
            self.assertIn(teks, i, teks)
        self.assertIn('"umum.shutdown"', i)

    def test_13_shutdown_ditolak_tanpa_env(self):
        env = dict(os.environ)
        env.pop("SIFO_ALLOW_SHUTDOWN", None)
        rc = subprocess.run(
            [sys.executable, "-c",
             "import django,os;os.environ.setdefault('DJANGO_SETTINGS_MODULE','core_project.settings');"
             "import sys;sys.path.insert(0,'.');django.setup();"
             "from django.test.utils import setup_test_environment;setup_test_environment();"
             "from django.test import Client;c=Client();"
             "r=c.post('/api/shutdown/');print(r.status_code);"
             "assert r.status_code==403, r.status_code"],
            capture_output=True, text=True, env=env, cwd=BASE, timeout=120)
        self.assertEqual(rc.returncode, 0, rc.stdout + rc.stderr)
        self.assertIn("403", rc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
