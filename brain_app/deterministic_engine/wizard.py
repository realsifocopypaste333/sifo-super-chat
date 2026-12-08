"""Human-friendly guided app brief; technical specification is inferred internally."""
import re
from .specification import validate_spec, SpecificationError

QUESTIONS = {
    "project_name": "Apa nama program yang ingin kamu buat? Contoh: MPV GUI, Aplikasi Catatan, atau Pengelola Foto.",
    "purpose": "Program ini untuk apa? Ceritakan dengan bahasa sehari-hari. Contoh: untuk memutar video dan musik di laptop.",
    "app_type": "Programnya ingin digunakan seperti apa? Contoh: aplikasi desktop yang dibuka di laptop, website di browser, atau aplikasi terminal. Kalau bingung, tulis: terserah SIFO.",
    "platform": "Program ini ingin dijalankan di perangkat apa? Contoh: Debian/Linux, Windows, macOS, atau semuanya. Kalau tidak tahu, tulis: terserah SIFO.",
    "features": "Apa saja yang ingin bisa dilakukan program ini? Sebutkan bebas dengan bahasa sehari-hari. Contoh: buka video, playlist, subtitle, pilih audio, play, pause, dan stop.",
    "appearance": "Tampilan seperti apa yang kamu suka? Contoh: modern, sederhana, gelap, tombol besar, dan mudah digunakan. Boleh tulis: terserah SIFO.",
}
STEPS = list(QUESTIONS)


def _text(answer, label, *, required=True, limit=1200):
    if not isinstance(answer, str):
        raise SpecificationError(f"Jawaban {label} harus berupa teks.")
    value = answer.strip()
    if required and not value:
        raise SpecificationError(f"Ceritakan {label.lower()} dengan bahasa biasa, atau tulis 'terserah SIFO' jika belum tahu.")
    if len(value) > limit:
        raise SpecificationError(f"Jawaban {label} terlalu panjang (maksimal {limit} karakter).")
    return value


def _slug_name(value):
    value = re.sub(r"[^A-Za-z0-9]+", "-", value.strip()).strip("-").lower()
    if not value:
        raise SpecificationError("Nama program belum bisa dibaca. Masukkan nama sederhana, misalnya MPV GUI.")
    if len(value) > 48:
        value = value[:48].rstrip("-")
    if not value[0].isalpha():
        value = "app-" + value
    return value


def _app_kind(answer):
    value = answer.lower()
    if any(word in value for word in ("website", "web app", "browser", "situs")):
        return "web"
    if any(word in value for word in ("terminal", "command line", "cli", "baris perintah")):
        return "cli"
    return "desktop"


def _platform(answer):
    value = answer.lower()
    if any(word in value for word in ("semua", "all platform", "lintas platform")):
        return "cross-platform"
    if any(word in value for word in ("terserah", "tidak tahu", "gak tahu", "nggak tahu")):
        return "Linux desktop"
    return answer or "Linux desktop"


def _feature_list(answer):
    parts = re.split(r"[,;\n]+|\s+dan\s+", answer, flags=re.IGNORECASE)
    return [part.strip(" .-") for part in parts if part.strip(" .-")][:40]


def start_wizard():
    return {
        "step": "project_name",
        "question": QUESTIONS["project_name"],
        "step_number": 1,
        "total_steps": len(STEPS),
        "spec": {
            "schema_version": 1,
            "project": {"language": "python"},
            "entities": [],
            "pages": [{"name": "home", "title": "Home"}],
            "cli_commands": [],
            "validation_rules": [],
            "generation": {"auto_run": True, "safe_auto_fix": True, "max_retries": 1},
        },
    }


def answer_wizard(step, spec, answer):
    if step not in STEPS:
        raise SpecificationError("Langkah panduan tidak dikenal. Mulai panduan dari awal.")
    clean = dict(spec or {})
    project = dict(clean.get("project") or {})

    if step == "project_name":
        project["name"] = _slug_name(_text(answer, "nama program", limit=120))
    elif step == "purpose":
        project["description"] = _text(answer, "kegunaan program")
    elif step == "app_type":
        value = _text(answer, "jenis program", limit=300)
        project["app_type"] = _app_kind(value)
        project["app_type_description"] = value
    elif step == "platform":
        project["platform"] = _platform(_text(answer, "perangkat tujuan", limit=300))
    elif step == "features":
        value = _text(answer, "fitur program")
        project["features"] = _feature_list(value)
        project["feature_description"] = value
    elif step == "appearance":
        project["appearance"] = _text(answer, "gaya tampilan", limit=600)
        clean["project"] = project
        clean.setdefault("entities", [])
        clean.setdefault("pages", [{"name": "home", "title": "Home"}])
        clean.setdefault("cli_commands", [])
        clean.setdefault("validation_rules", [])
        clean.setdefault("generation", {"auto_run": True, "safe_auto_fix": True, "max_retries": 1})
        result_spec = validate_spec(clean)
        return {
            "done": True,
            "step": None,
            "question": "Terima kasih! SIFO sudah menyusun ringkasan kebutuhan aplikasimu. Periksa ringkasannya, lalu buat rencana aplikasi.",
            "step_number": len(STEPS),
            "total_steps": len(STEPS),
            "spec": result_spec,
            "summary": {
                "name": project["name"],
                "purpose": project["description"],
                "type": project.get("app_type_description", "Aplikasi desktop"),
                "platform": project.get("platform", "Linux desktop"),
                "features": project.get("features", []),
                "appearance": project["appearance"],
            },
        }

    clean["project"] = project
    next_step = STEPS[STEPS.index(step) + 1]
    return {
        "done": False,
        "step": next_step,
        "question": QUESTIONS[next_step],
        "step_number": STEPS.index(next_step) + 1,
        "total_steps": len(STEPS),
        "spec": clean,
    }
