"""Strict neutral JSON specification and cross-language type mappings."""
import copy
import keyword
import math
import re

SCHEMA_VERSION = 1
LANGUAGE_TYPES = {
    "python": {"text": "str", "integer": "int", "decimal": "float", "boolean": "bool", "date": "str"},
    "c": {"text": "char", "integer": "int64_t", "decimal": "double", "boolean": "bool", "date": "char"},
    "cpp": {"text": "std::string", "integer": "std::int64_t", "decimal": "double", "boolean": "bool", "date": "std::string"},
    "rust": {"text": "String", "integer": "i64", "decimal": "f64", "boolean": "bool", "date": "String"},
}
ABSTRACT_TYPES = set(next(iter(LANGUAGE_TYPES.values())))
IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,47}$")
PROJECT_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,47}$")
SAFE_TEXT = re.compile(r"^[A-Za-z0-9 _.,:!?()/-]{1,100}$")
RESERVED = {
    "class","struct","enum","union","typedef","int","float","double","char","bool","void",
    "return","if","else","for","while","switch","case","default","break","continue","const",
    "static","extern","auto","new","delete","namespace","using","template","typename","public",
    "private","protected","fn","let","mut","pub","mod","use","crate","self","Self","match",
    "loop","move","async","await","where","type","impl","trait","true","false","None","True",
    "False","concept","requires","dyn","gen","import","module","export","co_await","co_return","co_yield","char8_t","char16_t",
    "char32_t","wchar_t","constexpr","consteval","constinit","decltype","noexcept","nullptr",
    "operator","reinterpret_cast","static_cast","dynamic_cast","thread_local","alignas",
    "alignof","asm","volatile","restrict","goto","register","signed","unsigned","short","long",
    "sizeof","abstract","as","become","box","do","final","macro","override","priv","typeof",
    "unsized","virtual","yield","try","catch","throw","throws","extends","implements","interface",
    "package","super","synchronized","transient","native",
}


class SpecificationError(ValueError):
    pass


def default_spec(name, language):
    return {
        "schema_version": SCHEMA_VERSION,
        "project": {"name": name, "language": language},
        "entities": [],
        "pages": [{"name": "home", "title": "Home"}],
        "cli_commands": [{"name": "run", "description": "Run the application"}],
        "validation_rules": [],
        "generation": {"safe_auto_fix": True, "max_retries": 1, "auto_run": True},
    }


def _ident(value, label):
    if not isinstance(value, str) or not IDENT.fullmatch(value) or keyword.iskeyword(value) or value in RESERVED:
        raise SpecificationError(f"{label} harus identifier valid dan bukan keyword bahasa.")
    return value


def validate_spec(spec):
    if not isinstance(spec, dict) or spec.get("schema_version") != SCHEMA_VERSION:
        raise SpecificationError("schema_version tidak didukung.")
    project = spec.get("project")
    if not isinstance(project, dict):
        raise SpecificationError("project harus berupa object.")
    project_name, language = project.get("name"), project.get("language")
    if not isinstance(project_name, str) or not PROJECT_NAME.fullmatch(project_name):
        raise SpecificationError("project.name tidak valid.")
    if not isinstance(language, str) or language not in LANGUAGE_TYPES:
        raise SpecificationError("Bahasa harus python, c, cpp, atau rust.")
    clean = copy.deepcopy(spec)
    for key in ("entities", "pages", "cli_commands", "validation_rules"):
        value = clean.get(key, [])
        if not isinstance(value, list) or len(value) > 100:
            raise SpecificationError(f"{key} harus array maksimal 100 item.")
    entity_index = {}
    for entity in clean.get("entities", []):
        if not isinstance(entity, dict):
            raise SpecificationError("Entity harus object.")
        entity_name = _ident(entity.get("name"), "Entity")
        if entity_name in entity_index:
            raise SpecificationError(f"Entity duplikat: {entity_name}.")
        fields = entity.get("fields")
        if not isinstance(fields, list) or not 1 <= len(fields) <= 64:
            raise SpecificationError(f"Entity {entity_name} harus punya 1–64 fields.")
        field_index = {}
        for field in fields:
            if not isinstance(field, dict):
                raise SpecificationError("Field harus object.")
            field_name, field_type = _ident(field.get("name"), "Field"), field.get("type")
            if field_name in field_index:
                raise SpecificationError(f"Field duplikat: {field_name}.")
            if not isinstance(field_type, str) or field_type not in ABSTRACT_TYPES:
                raise SpecificationError(f"Tipe abstrak tidak dikenal: {field_type}.")
            required = field.get("required", False)
            if not isinstance(required, bool):
                raise SpecificationError("Field required harus boolean.")
            field["required"] = required
            field_index[field_name] = field_type
        entity_index[entity_name] = field_index
    page_names = set()
    for page in clean.get("pages", []):
        if not isinstance(page, dict):
            raise SpecificationError("Page harus object.")
        name, title = _ident(page.get("name"), "Page"), page.get("title")
        if name in page_names:
            raise SpecificationError(f"Page duplikat: {name}.")
        if not isinstance(title, str) or not SAFE_TEXT.fullmatch(title):
            raise SpecificationError("Judul page wajib berupa teks sederhana maksimal 100 karakter.")
        page_names.add(name)
        mapped = page.get("entities", [])
        if (not isinstance(mapped, list) or len(mapped) > 100
                or any(not isinstance(item, str) for item in mapped)
                or len(set(mapped)) != len(mapped)):
            raise SpecificationError("Page entities harus array unik.")
        if any(item not in entity_index for item in mapped):
            raise SpecificationError("Page merujuk entity yang tidak dikenal.")
    command_names = set()
    for command in clean.get("cli_commands", []):
        if not isinstance(command, dict):
            raise SpecificationError("CLI command harus object.")
        name, description = _ident(command.get("name"), "CLI command"), command.get("description", "")
        if name in command_names:
            raise SpecificationError(f"CLI command duplikat: {name}.")
        if not isinstance(description, str) or (description and not SAFE_TEXT.fullmatch(description)):
            raise SpecificationError("Deskripsi CLI hanya boleh teks sederhana maksimal 100 karakter.")
        command_names.add(name)
    seen_rules, bounds = set(), {}
    for rule in clean.get("validation_rules", []):
        if not isinstance(rule, dict):
            raise SpecificationError("Aturan validasi harus object.")
        rule_name = rule.get("rule")
        if not isinstance(rule_name, str) or rule_name not in {"required", "min", "max", "unique"}:
            raise SpecificationError("Aturan validasi tidak dikenal.")
        entity_name, field_name = _ident(rule.get("entity"), "Entity aturan"), _ident(rule.get("field"), "Field aturan")
        if entity_name not in entity_index or field_name not in entity_index[entity_name]:
            raise SpecificationError(f"Field aturan tidak ditemukan: {entity_name}.{field_name}.")
        identity = (entity_name, field_name, rule_name)
        if identity in seen_rules:
            raise SpecificationError(f"Aturan duplikat: {entity_name}.{field_name}:{rule_name}.")
        seen_rules.add(identity)
        field_type = entity_index[entity_name][field_name]
        if rule_name in {"min", "max"}:
            value = rule.get("value")
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise SpecificationError("Aturan min/max membutuhkan angka finite.")
            try:
                finite = math.isfinite(value)
            except (OverflowError, TypeError):
                finite = False
            if not finite:
                raise SpecificationError("Aturan min/max membutuhkan angka finite.")
            if field_type not in {"integer", "decimal"}:
                raise SpecificationError("Aturan min/max hanya untuk field angka.")
            if field_type == "integer" and not isinstance(value, int):
                raise SpecificationError("Batas field integer harus bilangan bulat.")
            bounds.setdefault((entity_name, field_name), {})[rule_name] = value
        elif "value" in rule:
            raise SpecificationError("Aturan required/unique tidak menerima value.")
    for (entity_name, field_name), limits in bounds.items():
        if "min" in limits and "max" in limits and limits["min"] > limits["max"]:
            raise SpecificationError(f"Batas minimum melebihi maksimum: {entity_name}.{field_name}.")
    generation = clean.setdefault("generation", {})
    if not isinstance(generation, dict):
        raise SpecificationError("generation harus object.")
    retries, auto_fix, auto_run = generation.get("max_retries", 1), generation.get("safe_auto_fix", False), generation.get("auto_run", True)
    if not isinstance(retries, int) or isinstance(retries, bool) or not 0 <= retries <= 2:
        raise SpecificationError("max_retries harus 0..2.")
    if not isinstance(auto_fix, bool) or not isinstance(auto_run, bool):
        raise SpecificationError("safe_auto_fix dan auto_run harus boolean.")
    generation["safe_auto_fix"], generation["auto_run"], generation["max_retries"] = auto_fix, auto_run, retries
    return clean
