#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - sistem_tool.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
"""
SIFO System Tool / Alat Sistem SIFO
==================================
Deteksi, perbandingan, backup, restore, dan penerapan konfigurasi sistem
(Ollama, model Ollama, override systemd, LiteLLM, .env) TANPA merusak
pengaturan yang sudah ada. Standar: hanya pustaka bawaan Python (stdlib).

Detect, compare, back up, restore, and apply system configuration
(Ollama, Ollama models, systemd override, LiteLLM, .env) WITHOUT breaking
existing settings. Uses only the Python standard library.

Perintah / Commands:
  status                       cek semua komponen / check all components
  backup                       backup konfigurasi sekarang / back up current config
  restore [nama]               restore dari backup / restore from a backup
  terapkan --profil NAMA       samakan dengan profil (pilihan per komponen)
                               align with a profile (per-component choice)
  daftar-profil                daftar profil tersedia / list available profiles
  jalur                        tampilkan semua jalur / show all paths

Pilihan mode terapkan / Apply modes:
  aman        (default) yang BEDA dibiarkan, yang hilang dibuat — aman
              (default) differing files are kept, missing ones are created — safe
  pakai-profil semua yang BEDA ditimpa profil (backup otomatis dulu)
              all differing files are overwritten by the profile (auto backup first)
  interaktif  tanya per komponen / ask per component

Contoh / Examples:
  python3 sistem_tool.py status -b id
  python3 sistem_tool.py backup
  python3 sistem_tool.py terapkan --profil sifo-laptop-4gb --mode interaktif
  python3 sistem_tool.py restore
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
PROFIL_DIR = os.path.join(BASE, "profiles")
BACKUP_DIR = os.environ.get("SIFO_BACKUP_DIR", os.path.join(BASE, "backup"))
OVERRIDE_PATH = os.environ.get("SIFO_OVERRIDE_PATH",
                               "/etc/systemd/system/ollama.service.d/zzzzzzzz-sifo-vulkan.conf")
LITELLM_PATH = os.environ.get("SIFO_LITELLM_PATH",
                              os.path.join(BASE, "deploy", "litellm_config.yaml"))
LITELLM_TEMPLATE = os.path.join(BASE, "deploy", "litellm_config.yaml")
ENV_PATH = os.environ.get("SIFO_ENV_PATH", os.path.join(BASE, ".env"))
ENV_EXAMPLE = os.path.join(BASE, ".env.example")
UNIT_DIR = os.environ.get("SIFO_UNIT_DIR", "/etc/systemd/system")
UNIT_WEB = "sifo-super-chat.service"
UNIT_LITELLM = "sifo-litellm.service"
SUDO = os.environ.get("SIFO_SUDO", "").split() if os.environ.get("SIFO_SUDO") else []

# ============================================================
#  TEKS DWIBAHASA / BILINGUAL TEXTS
# ============================================================
T = {
    "id": {
        "judul": "SIFO System Tool — cek & sesuaikan konfigurasi",
        "ok": "SAMA", "beda": "BEDA", "tidak_ada": "TIDAK ADA",
        "c_ollama": "Ollama terpasang", "c_model": "Model Ollama",
        "c_override": "Override systemd Ollama", "c_litellm": "Konfig LiteLLM",
        "c_unit": "Layanan systemd SIFO", "c_env": "Berkas .env", "c_suara": "Model suara offline",
        "ringkas": "Ringkasan", "sama_jalan": "semua sudah sama — tinggal jalan",
        "rekomendasi": "Rekomendasi",
        "r_aman": "python3 sistem_tool.py terapkan --profil {p} --mode aman  (yang beda dibiarkan, yang hilang dibuat)",
        "r_profil": "python3 sistem_tool.py terapkan --profil {p} --mode pakai-profil  (backup otomatis dulu)",
        "r_interaktif": "python3 sistem_tool.py terapkan --profil {p} --mode interaktif  (ditanya per komponen)",
        "model_ada": "ada", "model_kurang": "kurang", "model_ekstra": "ekstra (dibiarkan)",
        "beda_kunci": "kunci beda", "hilang": "hilang",
        "backup_ok": "Backup tersimpan", "backup_kosong": "Tidak ada yang perlu dibackup (tidak ada berkas konfigurasi).",
        "restore_pilih": "Pilih nomor backup", "restore_ok": "Restore selesai dari",
        "restore_gagal": "Backup tidak ditemukan", "daftar_backup": "Backup tersedia",
        "tanya_beda": "{k}: konfigurasi sudah ada tapi BEDA dari profil.",
        "tanya_tak": "{k}: komponen belum ada.",
        "opsi": "  [1] pakai yang sudah ada (tidak diubah)  [2] samakan dengan profil (backup dulu)",
        "jawaban": "Pilihan [1/2, default 1]:",
        "dibiarkan": "dibiarkan (yang lama dipakai)", "disamakan": "disamakan dengan profil",
        "dibuat": "dibuat baru", "menulis": "menulis", "lewat": "dilewati",
        "daemon": "systemctl daemon-reload + restart ollama...",
        "pull_hint": "Model Ollama yang belum ada — tarik dengan:",
        "profil_tak": "Profil tidak ditemukan", "profil_pakai": "Profil dipakai",
        "sama_detail": "isi identik dengan profil", "tidak_bisa_root": "(butuh root/sudo untuk memeriksa unit systemd)",
    },
    "en": {
        "judul": "SIFO System Tool — check & adapt configuration",
        "ok": "SAME", "beda": "DIFFERENT", "tidak_ada": "MISSING",
        "c_ollama": "Ollama installed", "c_model": "Ollama models",
        "c_override": "Ollama systemd override", "c_litellm": "LiteLLM config",
        "c_unit": "SIFO systemd services", "c_env": ".env file", "c_suara": "Offline voice models",
        "ringkas": "Summary", "sama_jalan": "everything already matches — just run it",
        "rekomendasi": "Recommendation",
        "r_aman": "python3 sistem_tool.py terapkan --profil {p} --mode aman  (keep differences, create missing)",
        "r_profil": "python3 sistem_tool.py terapkan --profil {p} --mode pakai-profil  (auto backup first)",
        "r_interaktif": "python3 sistem_tool.py terapkan --profil {p} --mode interaktif  (ask per component)",
        "model_ada": "present", "model_kurang": "missing", "model_ekstra": "extra (kept)",
        "beda_kunci": "differing keys", "hilang": "missing",
        "backup_ok": "Backup saved at", "backup_kosong": "Nothing to back up (no config files found).",
        "restore_pilih": "Pick a backup number", "restore_ok": "Restore finished from",
        "restore_gagal": "Backup not found", "daftar_backup": "Available backups",
        "tanya_beda": "{k}: existing config DIFFERS from the profile.",
        "tanya_tak": "{k}: component is missing.",
        "opsi": "  [1] keep existing (untouched)  [2] align with profile (backup first)",
        "jawaban": "Choice [1/2, default 1]:",
        "dibiarkan": "kept (existing wins)", "disamakan": "aligned with profile",
        "dibuat": "created fresh", "menulis": "writing", "lewat": "skipped",
        "daemon": "systemctl daemon-reload + restart ollama...",
        "pull_hint": "Ollama models still missing — pull them with:",
        "profil_tak": "Profile not found", "profil_pakai": "Using profile",
        "sama_detail": "content matches the profile", "tidak_bisa_root": "(root/sudo needed to inspect systemd units)",
    },
}


def t(bahasa, kunci, **kw):
    teks = T.get(bahasa, T["id"]).get(kunci, kunci)
    return teks.format(**kw) if kw else teks


# ============================================================
#  PROFIL / PROFILES
# ============================================================
def daftar_profil():
    if not os.path.isdir(PROFIL_DIR):
        return []
    return sorted(f[:-5] for f in os.listdir(PROFIL_DIR) if f.endswith(".json"))


def muat_profil(nama):
    jalur = os.path.join(PROFIL_DIR, nama + ".json")
    if not os.path.isfile(jalur):
        raise SystemExit("Profil tidak ditemukan / Profile not found: %s (tersedia / available: %s)"
                         % (nama, ", ".join(daftar_profil()) or "-"))
    with open(jalur, encoding="utf-8") as f:
        return json.load(f)


# ============================================================
#  DETEKSI / DETECTION
# ============================================================
def _jalankan(cmd, timeout=15):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 127, "", "tidak bisa dijalankan / cannot run"


def cek_ollama():
    if shutil.which("ollama") is None:
        return "tidak_ada", "ollama: binari tidak ditemukan / binary not found"
    rc, keluar, _ = _jalankan(["ollama", "--version"])
    rc2, aktif, _ = _jalankan(["systemctl", "is-active", "ollama"])
    status_layanan = aktif if rc2 == 0 else "?"
    return "ok", "ollama %s (layanan/service: %s)" % (keluar or "?", status_layanan)


def cek_model(profil):
    rc, keluar, _ = _jalankan(["ollama", "list"], timeout=30)
    if rc != 0:
        return "tidak_ada", {"ada": [], "kurang": list(profil.get("ollama_models", [])), "ekstra": []}
    ada = set()
    for baris in keluar.splitlines()[1:]:
        if baris.strip():
            ada.add(baris.split()[0])
    butuh = set(profil.get("ollama_models", []))
    kurang = sorted(butuh - ada)
    ekstra = sorted(ada - butuh)
    status = "ok" if not kurang else "beda"
    return status, {"ada": sorted(ada & butuh), "kurang": kurang, "ekstra": ekstra}


def _norm_baris(teks):
    return [l.strip() for l in teks.splitlines() if l.strip() and not l.strip().startswith(("#", ";"))]


def _parse_env_lines(lines):
    """Ambil KEY=VALUE dari baris Environment=\"...\" atau KEY=VALUE polos."""
    hasil = {}
    for l in lines:
        m = re.search(r'Environment="?([A-Z_]+)=([^"]*)"?', l) or re.match(r'([A-Z_]+)=(.*)$', l)
        if m:
            hasil[m.group(1)] = m.group(2).strip().strip('"')
    return hasil


def cek_override(profil):
    if not os.path.isfile(OVERRIDE_PATH):
        return "tidak_ada", None, None
    with open(OVERRIDE_PATH, encoding="utf-8") as f:
        isi_ada = f.read()
    ada = _parse_env_lines(_norm_baris(isi_ada))
    butuh = _parse_env_lines(_norm_baris("\n".join(profil.get("systemd_override", []))))
    hilang = {k: v for k, v in butuh.items() if ada.get(k) != v}
    lines = set(isi_ada.splitlines())
    for variable in ("OLLAMA_LLM_LIBRARY", "OLLAMA_ORIGINS"):
        if f"UnsetEnvironment={variable}" not in lines:
            hilang[f"__unset_environment_{variable}"] = variable
    if "OLLAMA_ORIGINS" in ada:
        # Even with UnsetEnvironment present, remove the stale wildcard source
        # so the drop-in itself remains least-privilege and easy to audit.
        hilang["__clear_ollama_origins"] = "OLLAMA_ORIGINS"
    ekstra = {k: v for k, v in ada.items() if k not in butuh}
    status = "ok" if not hilang else "beda"
    return status, hilang, ekstra


def _nama_model_litellm(jalur):
    if not os.path.isfile(jalur):
        return set(), False
    with open(jalur, encoding="utf-8") as f:
        isi = f.read()
    nama = set(re.findall(r'^\s*-\s*model_name:\s*(\S+)', isi, re.M))
    return nama, "fallbacks:" in isi


def cek_litellm(profil):
    ada, ada_fb = _nama_model_litellm(LITELLM_PATH)
    butuh = set(profil.get("litellm_models", []))
    _, tpl_fb = _nama_model_litellm(LITELLM_TEMPLATE)
    if not ada:
        return "tidak_ada", {"kurang": sorted(butuh), "ekstra": []}
    kurang = sorted(butuh - ada)
    ekstra = sorted(ada - butuh)
    status = "ok" if not kurang and (ada_fb or not tpl_fb) else "beda"
    return status, {"kurang": kurang, "ekstra": ekstra, "failover": ada_fb}


def cek_unit():
    hasil = {}
    for unit in (UNIT_WEB, UNIT_LITELLM):
        jalur = os.path.join(UNIT_DIR, unit)
        if not os.path.exists(jalur):
            hasil[unit] = "tidak_ada"
            continue
        rc, aktif, _ = _jalankan(["systemctl", "is-active", unit.replace(".service", "")])
        hasil[unit] = (aktif or "ada") if rc == 0 else "ada"
    status = "ok" if all(v != "tidak_ada" for v in hasil.values()) else "tidak_ada"
    return status, hasil


def cek_env():
    return ("ok" if os.path.isfile(ENV_PATH) else "tidak_ada"), ENV_PATH


def cek_suara(profil):
    dibutuhkan = profil.get("models_suara", [
        "models/id_ID-news_tts-medium.onnx", "models/en_US-lessac-medium.onnx",
        "models/faster-whisper-small/model.bin"])
    kurang = [p for p in dibutuhkan if not os.path.isfile(os.path.join(BASE, p))]
    return ("ok" if not kurang else "beda"), kurang


def status_semua(profil=None, bahasa="id"):
    profil = profil or muat_profil(os.environ.get("SIFO_PROFIL", "sifo-laptop-4gb"))
    s_ollama, d_ollama = cek_ollama()
    s_model, d_model = cek_model(profil)
    s_over, d_hilang, d_ekstra = cek_override(profil)
    s_lite, d_lite = cek_litellm(profil)
    s_unit, d_unit = cek_unit()
    s_env, _ = cek_env()
    s_suara, d_suara = cek_suara(profil)
    komponen = [
        ("ollama", t(bahasa, "c_ollama"), s_ollama, d_ollama),
        ("model", t(bahasa, "c_model"), s_model, d_model),
        ("override", t(bahasa, "c_override"), s_over, (d_hilang, d_ekstra)),
        ("litellm", t(bahasa, "c_litellm"), s_lite, d_lite),
        ("unit", t(bahasa, "c_unit"), s_unit, d_unit),
        ("env", t(bahasa, "c_env"), s_env, ""),
        ("suara", t(bahasa, "c_suara"), s_suara, d_suara),
    ]
    return komponen


def cetak_status(bahasa="id", profil_nama=None, ringkas=False):
    profil = muat_profil(profil_nama or os.environ.get("SIFO_PROFIL", "sifo-laptop-4gb"))
    komponen = status_semua(profil, bahasa)
    ikon = {"ok": "✔", "beda": "⚠", "tidak_ada": "✘"}
    print("=" * 66)
    print(t(bahasa, "judul"), "| profil:", profil["nama"])
    print("=" * 66)
    for kunci, label, st, detail in komponen:
        print("%s [%s] %s" % (ikon[st], t(bahasa, st), label))
        if ringkas:
            continue
        if kunci == "model" and isinstance(detail, dict):
            print("    %s: %s | %s: %s | %s: %s" % (
                t(bahasa, "model_ada"), len(detail["ada"]),
                t(bahasa, "model_kurang"), len(detail["kurang"]),
                t(bahasa, "model_ekstra"), len(detail["ekstra"])))
            for m in detail["kurang"]:
                print("      - %s" % m)
        elif kunci == "override" and isinstance(detail, tuple):
            hilang, ekstra = detail
            if hilang:
                print("    %s: %s" % (t(bahasa, "beda_kunci"), ", ".join(hilang)))
            if ekstra:
                print("    ekstra/extra: %s" % ", ".join(ekstra))
        elif kunci == "litellm" and isinstance(detail, dict):
            if detail.get("kurang"):
                print("    %s: %s" % (t(bahasa, "model_kurang"), ", ".join(detail["kurang"])))
            if detail.get("ekstra"):
                print("    ekstra/extra: %s" % ", ".join(detail["ekstra"]))
            print("    failover: %s" % ("✔" if detail.get("failover") else "✘"))
        elif kunci == "unit" and isinstance(detail, dict):
            for unit, v in detail.items():
                print("    %s: %s" % (unit, v))
        elif kunci == "suara" and isinstance(detail, list) and detail:
            for p in detail:
                print("      - %s" % p)
        elif isinstance(detail, str) and detail:
            print("    %s" % detail)
    ada_beda = any(st != "ok" for _, _, st, _ in komponen)
    print("-" * 66)
    print("%s: %s" % (t(bahasa, "ringkas"),
                      t(bahasa, "r_interaktif", p=profil["nama"]) if ada_beda else t(bahasa, "sama_jalan")))
    return 1 if ada_beda else 0


# ============================================================
#  BACKUP & RESTORE
# ============================================================
DAFTAR_BACKUP = [
    ("override", OVERRIDE_PATH),
    ("litellm", LITELLM_PATH),
    ("env", ENV_PATH),
    (UNIT_WEB, os.path.join(UNIT_DIR, UNIT_WEB)),
    (UNIT_LITELLM, os.path.join(UNIT_DIR, UNIT_LITELLM)),
]


def _sha256(jalur):
    h = hashlib.sha256()
    with open(jalur, "rb") as f:
        for blok in iter(lambda: f.read(65536), b""):
            h.update(blok)
    return h.hexdigest()


def buat_backup(bahasa="id"):
    stempel = time.strftime("%Y%m%d-%H%M%S")
    tujuan = os.path.join(BACKUP_DIR, stempel)
    entri = []
    for nama, sumber in DAFTAR_BACKUP:
        if os.path.isfile(sumber):
            salin = os.path.join(tujuan, nama + os.path.splitext(sumber)[1] or nama)
            os.makedirs(tujuan, exist_ok=True)
            shutil.copy2(sumber, salin)
            entri.append({"nama": nama, "asal": sumber, "salinan": salin,
                          "sha256": _sha256(sumber)})
    if not entri:
        print(t(bahasa, "backup_kosong"))
        return None
    manifest = {"waktu": stempel, "profil": os.environ.get("SIFO_PROFIL", "-"), "berkas": entri}
    with open(os.path.join(tujuan, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print("%s: %s (%d berkas/files)" % (t(bahasa, "backup_ok"), tujuan, len(entri)))
    return tujuan


def daftar_backup():
    if not os.path.isdir(BACKUP_DIR):
        return []
    return sorted(d for d in os.listdir(BACKUP_DIR)
                  if os.path.isfile(os.path.join(BACKUP_DIR, d, "manifest.json")))


def restore_backup(bahasa="id", nama=None):
    tersedia = daftar_backup()
    if not tersedia:
        print(t(bahasa, "restore_gagal"))
        return 1
    if nama is None:
        print(t(bahasa, "daftar_backup") + ":")
        for i, d in enumerate(tersedia, 1):
            print("  [%d] %s" % (i, d))
        if not sys.stdin.isatty():
            nama = tersedia[-1]
            print("  -> %s (terbaru/latest)" % nama)
        else:
            jawab = input(t(bahasa, "restore_pilih") + " [1-%d]: " % len(tersedia)).strip()
            nama = tersedia[int(jawab) - 1] if jawab.isdigit() and 1 <= int(jawab) <= len(tersedia) else tersedia[-1]
    elif nama not in tersedia:
        print("%s: %s" % (t(bahasa, "restore_gagal"), nama))
        return 1
    with open(os.path.join(BACKUP_DIR, nama, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    dipulihkan = 0
    for entri in manifest["berkas"]:
        if os.path.isfile(entri["salinan"]):
            os.makedirs(os.path.dirname(entri["asal"]) or ".", exist_ok=True)
            shutil.copy2(entri["salinan"], entri["asal"])
            dipulihkan += 1
            print("  <- %s" % entri["asal"])
    print("%s %s (%d berkas/files)" % (t(bahasa, "restore_ok"), nama, dipulihkan))
    return 0


# ============================================================
#  TERAPKAN / APPLY
# ============================================================
def _tulis(jalur, isi):
    os.makedirs(os.path.dirname(jalur) or ".", exist_ok=True)
    with open(jalur, "w", encoding="utf-8") as f:
        f.write(isi)


def _isi_override(profil):
    return "\n".join(profil.get("systemd_override", [])) + "\n"


def _reload_ollama(bahasa):
    print(t(bahasa, "daemon"))
    for cmd in (["daemon-reload"], ["restart", "ollama"], ["enable", "ollama"]):
        _jalankan(SUDO + ["systemctl"] + cmd, timeout=60)


def terapkan(bahasa="id", profil_nama="sifo-laptop-4gb", mode="aman"):
    profil = muat_profil(profil_nama)
    print("%s: %s (mode: %s)" % (t(bahasa, "profil_pakai"), profil_nama, mode))
    keputusan = {}

    def putuskan(kunci, ada_bedanya):
        """True = tulis profil, False = biarkan yang ada."""
        if mode == "pakai-profil":
            return True
        if mode == "aman":
            return False
        print(t(bahasa, "tanya_beda" if ada_bedanya else "tanya_tak", k=kunci))
        print(t(bahasa, "opsi"))
        jawab = input(t(bahasa, "jawaban") + " ").strip()
        return jawab == "2"

    # --- override systemd ---
    st, hilang, ekstra = cek_override(profil)
    if st == "ok":
        print("  override: ✔ %s" % t(bahasa, "sama_detail"))
    else:
        # Never preserve a final-priority systemd override that disables Vulkan.
        env_lama = {}
        isi_lama = ""
        if os.path.isfile(OVERRIDE_PATH):
            with open(OVERRIDE_PATH, encoding="utf-8") as f:
                isi_lama = f.read()
            env_lama = _parse_env_lines(_norm_baris(isi_lama))
        lines_lama = set(isi_lama.splitlines())
        vulkan_dinonaktifkan = (
            env_lama.get("OLLAMA_VULKAN") != "1"
            or env_lama.get("OLLAMA_HOST") != "127.0.0.1:11434"
            or "OLLAMA_ORIGINS" in env_lama
            or "UnsetEnvironment=OLLAMA_LLM_LIBRARY" not in lines_lama
            or "UnsetEnvironment=OLLAMA_ORIGINS" not in lines_lama
        )
        tulis = True if vulkan_dinonaktifkan else (
            putuskan("systemd override", st == "beda") if st == "beda" else True
        )
        if tulis:
            if st == "beda" or os.path.isfile(OVERRIDE_PATH):
                buat_backup(bahasa)
            _tulis(OVERRIDE_PATH, _isi_override(profil))
            keputusan["override"] = t(bahasa, "dibuat" if st == "tidak_ada" else "disamakan")
            print("  override: %s -> %s" % (t(bahasa, "menulis"), OVERRIDE_PATH))
            _reload_ollama(bahasa)
        else:
            keputusan["override"] = t(bahasa, "dibiarkan")

    # --- litellm ---
    st, d = cek_litellm(profil)
    if st == "ok":
        print("  litellm: ✔ %s" % t(bahasa, "sama_detail"))
    else:
        tulis = putuskan("litellm", st == "beda") if st == "beda" else True
        if tulis and os.path.isfile(LITELLM_TEMPLATE):
            if st == "beda":
                buat_backup(bahasa)
            _tulis(LITELLM_PATH, open(LITELLM_TEMPLATE, encoding="utf-8").read())
            keputusan["litellm"] = t(bahasa, "dibuat" if st == "tidak_ada" else "disamakan")
            print("  litellm: %s -> %s" % (t(bahasa, "menulis"), LITELLM_PATH))
        else:
            keputusan["litellm"] = t(bahasa, "dibiarkan")

    # --- .env ---
    if not os.path.isfile(ENV_PATH):
        if os.path.isfile(ENV_EXAMPLE):
            _tulis(ENV_PATH, open(ENV_EXAMPLE, encoding="utf-8").read())
            keputusan["env"] = t(bahasa, "dibuat")
            print("  .env: %s (dari .env.example / from .env.example)" % t(bahasa, "dibuat"))
    else:
        print("  .env: ✔ sudah ada / exists (tidak diubah / not touched)")
        keputusan.setdefault("env", "ada / exists")

    # --- unit systemd (dibuat install.sh; di sini hanya info) ---
    st, d = cek_unit()
    if st != "ok":
        print("  unit systemd: %s (jalankan / run: sudo bash install.sh)" % t(bahasa, "tidak_ada"))

    # --- model ollama ---
    st, d = cek_model(profil)
    if d.get("kurang"):
        print(t(bahasa, "pull_hint"))
        for m in d["kurang"]:
            print("  ollama pull %s" % m)
        if mode == "pakai-profil" and shutil.which("ollama"):
            for m in d["kurang"]:
                print("  ollama pull %s ..." % m)
                _jalankan(["ollama", "pull", m], timeout=1800)
    elif st == "ok":
        print("  model: ✔ (%d)" % len(d.get("ada", [])))

    # --- model suara ---
    st, kurang = cek_suara(profil)
    if st != "ok":
        print("  model suara / voice models kurang/missing: %s (jalankan / run: bash install.sh)"
              % ", ".join(kurang))

    print("-" * 66)
    for k, v in keputusan.items():
        print("  %s: %s" % (k, v))
    print(t(bahasa, "restore_hint", b=BACKUP_DIR) if "restore_hint" in T[bahasa] else
          "Backup & restore / cadangkan & pulihkan: python3 sistem_tool.py backup | restore")
    return 0


# ============================================================
#  CLI
# ============================================================
def main():
    opsi = argparse.ArgumentParser(add_help=False)
    opsi.add_argument("-b", "--bahasa", choices=["id", "en"], default=argparse.SUPPRESS)
    p = argparse.ArgumentParser(description="SIFO System Tool / Alat Sistem SIFO", parents=[opsi])
    sub = p.add_subparsers(dest="perintah")

    sp = sub.add_parser("status", parents=[opsi]); sp.add_argument("--profil"); sp.add_argument("--ringkas", action="store_true")
    sub.add_parser("backup", parents=[opsi])
    sr = sub.add_parser("restore", parents=[opsi]); sr.add_argument("nama", nargs="?", default=None)
    st = sub.add_parser("terapkan", parents=[opsi])
    st.add_argument("--profil", default=os.environ.get("SIFO_PROFIL", "sifo-laptop-4gb"))
    st.add_argument("--mode", choices=["aman", "pakai-profil", "interaktif"], default="aman")
    sub.add_parser("daftar-profil", parents=[opsi])
    sub.add_parser("jalur", parents=[opsi])

    a = p.parse_args()
    a.bahasa = getattr(a, "bahasa", None) or os.environ.get("SIFO_LANG", "id")
    if a.perintah in (None, "status"):
        return cetak_status(a.bahasa, getattr(a, "profil", None), getattr(a, "ringkas", False))
    if a.perintah == "backup":
        return 0 if buat_backup(a.bahasa) else 1
    if a.perintah == "restore":
        return restore_backup(a.bahasa, a.nama)
    if a.perintah == "terapkan":
        return terapkan(a.bahasa, a.profil, a.mode)
    if a.perintah == "daftar-profil":
        print("\n".join(daftar_profil()) or "-")
        return 0
    if a.perintah == "jalur":
        print("override :", OVERRIDE_PATH)
        print("litellm  :", LITELLM_PATH)
        print("env      :", ENV_PATH)
        print("backup   :", BACKUP_DIR)
        print("unit dir :", UNIT_DIR)
        return 0
    p.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
