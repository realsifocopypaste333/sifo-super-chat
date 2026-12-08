"""One Jinja renderer shared by every language template pack."""
import json
from pathlib import Path
from jinja2 import Environment,FileSystemLoader,StrictUndefined
from .specification import LANGUAGE_TYPES,validate_spec
ROOT=Path(__file__).with_name("templates")
ENV=Environment(loader=FileSystemLoader(str(ROOT)),undefined=StrictUndefined,autoescape=False,keep_trailing_newline=True,trim_blocks=True,lstrip_blocks=True)
def render_specification(spec):
 clean=validate_spec(spec); lang=clean["project"]["language"]; pack=ROOT/lang
 if not pack.is_dir(): raise ValueError(f"Template pack belum tersedia: {lang}")
 out={}
 for path in sorted(pack.glob("*.j2")): out[path.name[:-3]]=ENV.get_template(f"{lang}/{path.name}").render(spec=clean,types=LANGUAGE_TYPES[lang])
 if lang=="c": out["src/main.c"]=out.pop("main.c")
 elif lang=="cpp": out["src/main.cpp"]=out.pop("main.cpp")
 elif lang=="rust": out["src/main.rs"]=out.pop("main.rs")
 if lang=="python":
  out["tests/test_main.py"]="from main import main\n\n\ndef test_main_runs(capsys):\n    main([])\n    assert "+repr(clean["project"]["name"])+" in capsys.readouterr().out\n"
  out["pyproject.toml"]='[project]\nname = "'+clean["project"]["name"].replace("_","-")+'"\nversion = "0.1.0"\nrequires-python = ">=3.10"\n\n[tool.pytest.ini_options]\npythonpath = ["."]\ntestpaths = ["tests"]\n'
 elif lang in {"c","cpp"}:
  if lang=="c": out["CMakeLists.txt"]=f"cmake_minimum_required(VERSION 3.16)\nproject({clean['project']['name']} C)\nset(CMAKE_C_STANDARD 11)\nadd_executable({clean['project']['name']} src/main.c)\n"
  else: out["CMakeLists.txt"]=f"cmake_minimum_required(VERSION 3.16)\nproject({clean['project']['name']} LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 17)\nadd_executable({clean['project']['name']} src/main.cpp)\n"
 else: out["Cargo.toml"]='[package]\nname = "'+clean["project"]["name"].replace("_","-")+'"\nversion = "0.1.0"\nedition = "2021"\n'
 for path in ("web/index.html", "web/app.js", "web/styles.css"):
  out[path]=ENV.get_template(f"shared/{path.split('/')[-1]}.j2").render(spec=clean)
 out["sifo-spec.json"]=json.dumps(clean,ensure_ascii=False,indent=2)+"\n"
 out["README.md"]=f"# {clean['project']['name']}\n\nGenerated from neutral SIFO JSON specification.\n\nLanguage: {lang}. Source of truth: sifo-spec.json.\n"
 return out
