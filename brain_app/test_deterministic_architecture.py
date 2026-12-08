from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from brain_app.deterministic_engine.specification import LANGUAGE_TYPES,SpecificationError,default_spec,validate_spec
from brain_app.deterministic_engine.rendering import render_specification
from brain_app.deterministic_engine.adapters import validate_with_retries,validate_project,apply_safe_repairs
class NeutralSpecificationTests(TestCase):
 def test_four_language_maps(self):
  self.assertEqual(set(LANGUAGE_TYPES),{"python","c","cpp","rust"}); self.assertEqual(LANGUAGE_TYPES["c"]["integer"],"int64_t")
 def test_invalid_language_and_type(self):
  spec=default_spec("demo","python"); spec["project"]["language"]="js"
  with self.assertRaises(SpecificationError): validate_spec(spec)
  spec=default_spec("demo","python"); spec["entities"]=[{"name":"Product","fields":[{"name":"price","type":"money"}]}]
  with self.assertRaises(SpecificationError): validate_spec(spec)
 def test_every_template_pack_renders(self):
  for lang in ("python","c","cpp","rust"):
   spec=default_spec("demo",lang); spec["entities"]=[{"name":"Product","fields":[{"name":"title","type":"text","required":True},{"name":"price","type":"decimal"}]}]
   output=render_specification(spec); self.assertIn("sifo-spec.json",output); self.assertIn("Product","\n".join(output.values())); self.assertIn("web/index.html",output); self.assertIn("web/app.js",output); self.assertIn("localStorage",output["web/app.js"]); self.assertIn("unique",output["web/app.js"])
 def test_duplicate_pages_commands_and_invalid_numeric_bounds_are_rejected(self):
  spec=default_spec("demo","python"); spec["pages"]=[{"name":"home","title":"Home"},{"name":"home","title":"Again"}]
  with self.assertRaises(SpecificationError): validate_spec(spec)
  spec=default_spec("demo","python"); spec["cli_commands"]=[{"name":"run"},{"name":"run"}]
  with self.assertRaises(SpecificationError): validate_spec(spec)
  spec=default_spec("demo","python"); spec["entities"]=[{"name":"Item","fields":[{"name":"price","type":"decimal"}]}]; spec["validation_rules"]=[{"entity":"Item","field":"price","rule":"min","value":10},{"entity":"Item","field":"price","rule":"max","value":2}]
  with self.assertRaises(SpecificationError): validate_spec(spec)
 def test_c_and_cpp_templates_compile_when_toolchains_exist(self):
  import shutil
  for lang,compilers in (("c",("cc","gcc","clang")),("cpp",("c++","g++","clang++"))):
   if not any(shutil.which(name) for name in compilers): continue
   with TemporaryDirectory() as tmp:
    root=Path(tmp)
    spec=default_spec("sample",lang)
    spec["entities"]=[{"name":"Product","fields":[{"name":"title","type":"text","required":True},{"name":"price","type":"decimal"}]}]
    for relative,content in render_specification(spec).items():
     target=root/relative; target.parent.mkdir(parents=True,exist_ok=True); target.write_text(content,encoding="utf-8")
    result=validate_project(root,lang)
    self.assertEqual(result["status"],"passed",result["diagnostics"])
 def test_missing_native_compiler_is_not_reported_as_passed(self):
  with TemporaryDirectory() as tmp, patch("brain_app.deterministic_engine.adapters.shutil.which",return_value=None):
   root=Path(tmp); (root/"src").mkdir(); (root/"src/main.c").write_text("int main(void){return 0;}\\n")
   result=validate_project(root,"c")
   self.assertEqual(result["status"],"failed")
 def test_missing_rust_toolchain_is_not_reported_as_passed(self):
  with TemporaryDirectory() as tmp, patch("brain_app.deterministic_engine.adapters.shutil.which",return_value=None):
   root=Path(tmp); (root/"src").mkdir(); (root/"src/main.rs").write_text("fn main() {}\\n")
   result=validate_project(root,"rust")
   self.assertEqual(result["status"],"failed")
 def test_retry_is_bounded_and_opt_in(self):
  with TemporaryDirectory() as tmp, patch("brain_app.deterministic_engine.adapters.validate_project",return_value={"status":"failed","diagnostics":[{"tool":"clang","level":"error"}]}) as run:
   result=validate_with_retries(Path(tmp),"c",2,False); self.assertEqual(result["retry_count"],0); self.assertEqual(run.call_count,1)

 def test_specification_rejects_wrong_json_types_without_type_errors(self):
  spec=default_spec("demo","python"); spec["project"]["language"]=[]
  with self.assertRaises(SpecificationError): validate_spec(spec)
  spec=default_spec("demo","python"); spec["entities"]=[{"name":"Product","fields":[{"name":"title","type":[]}]}]
  with self.assertRaises(SpecificationError): validate_spec(spec)
  spec=default_spec("demo","python"); spec["entities"]=[{"name":"Product","fields":[{"name":"count","type":"integer"}]}]; spec["validation_rules"]=[{"entity":"Product","field":"count","rule":"min","value":1.5}]
  with self.assertRaises(SpecificationError): validate_spec(spec)
 def test_optional_fields_have_native_optional_representations(self):
  for lang in ("python","c","cpp","rust"):
   spec=default_spec("demo",lang); spec["entities"]=[{"name":"Product","fields":[{"name":"title","type":"text","required":False},{"name":"count","type":"integer","required":True}]}]
   output=render_specification(spec)
   source=next(value for path,value in output.items() if path.endswith((".py",".c",".cpp",".rs")))
   if lang=="python": self.assertIn("title: str | None = None",source)
   if lang=="c": self.assertIn("struct { bool present;",source)
   if lang=="cpp": self.assertIn("std::optional<std::string> title",source)
   if lang=="rust": self.assertIn("Option<String>",source)

 def test_rust_template_builds_when_toolchain_exists(self):
  import shutil
  if not shutil.which("cargo") or not shutil.which("rustc"): self.skipTest("Rust toolchain unavailable.")
  with TemporaryDirectory() as tmp:
   root=Path(tmp); spec=default_spec("rust_sample","rust")
   spec["entities"]=[{"name":"Product","fields":[{"name":"title","type":"text","required":False},{"name":"price","type":"decimal","required":True}]}]
   spec["cli_commands"]=[{"name":"list","description":"List products"}]
   for relative,content in render_specification(spec).items():
    target=root/relative; target.parent.mkdir(parents=True,exist_ok=True); target.write_text(content,encoding="utf-8")
   result=validate_project(root,"rust")
   self.assertEqual(result["status"],"passed",result["diagnostics"])

 def test_c_cpp_repairs_only_compiler_suggested_allowlisted_headers(self):
  with TemporaryDirectory() as tmp:
   root=Path(tmp); source=root/"src/main.c"; source.parent.mkdir(); source.write_text("int main(void) { return 0; }\\n")
   actions=apply_safe_repairs(root,"c",[{"tool":"gcc","level":"error","message":"note: did you forget to '#include <stdbool.h>'?"}])
   self.assertEqual(actions[0]["status"],"applied")
   self.assertIn("#include <stdbool.h>",source.read_text())
   unsafe=apply_safe_repairs(root,"c",[{"tool":"gcc","message":"did you forget to '#include <evil.h>'?"}])
   self.assertEqual(unsafe,[])

 def test_empty_cli_command_lists_compile_for_each_language(self):
  import shutil
  with TemporaryDirectory() as tmp:
   root=Path(tmp); spec=default_spec("empty_cli","python"); spec["cli_commands"]=[]
   for relative,content in render_specification(spec).items():
    target=root/relative; target.parent.mkdir(parents=True,exist_ok=True); target.write_text(content,encoding="utf-8")
   result=validate_project(root,"python")
   self.assertEqual(result["status"],"passed",result["diagnostics"])
  for lang,compilers in (("c",("cc","gcc","clang")),("cpp",("c++","g++","clang++"))):
   if not any(shutil.which(name) for name in compilers): self.skipTest("Native C/C++ toolchain unavailable.")
   with TemporaryDirectory() as tmp:
    root=Path(tmp); spec=default_spec("empty_cli",lang); spec["cli_commands"]=[]
    for relative,content in render_specification(spec).items():
     target=root/relative; target.parent.mkdir(parents=True,exist_ok=True); target.write_text(content,encoding="utf-8")
    result=validate_project(root,lang)
    self.assertEqual(result["status"],"passed",result["diagnostics"])
  if shutil.which("cargo") and shutil.which("rustc"):
   with TemporaryDirectory() as tmp:
    root=Path(tmp); spec=default_spec("empty_cli","rust"); spec["cli_commands"]=[]
    for relative,content in render_specification(spec).items():
     target=root/relative; target.parent.mkdir(parents=True,exist_ok=True); target.write_text(content,encoding="utf-8")
    result=validate_project(root,"rust")
    self.assertEqual(result["status"],"passed",result["diagnostics"])
