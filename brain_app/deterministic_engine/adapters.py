"""Fixed-command compiler/test adapters and bounded shared repair loop."""
import importlib.util,json,os,re,shutil,subprocess,sys,tempfile
from pathlib import Path
def _run(cmd,cwd,timeout=45,env=None):
 try:
  process_env=os.environ.copy()
  if env: process_env.update(env)
  r=subprocess.run(cmd,cwd=str(cwd),env=process_env,capture_output=True,text=True,timeout=timeout,check=False)
  return {"returncode":r.returncode,"stdout":r.stdout[-10000:],"stderr":r.stderr[-10000:]}
 except subprocess.TimeoutExpired: return {"returncode":124,"stdout":"","stderr":f"timeout {timeout}s"}
def _cargo_diagnostics(output):
 found=[]
 for line in output.splitlines():
  try: item=json.loads(line)
  except (ValueError,TypeError): continue
  if item.get("reason")=="compiler-message":
   msg=item.get("message",{})
   if msg.get("level") in {"error","warning"}:
    span=next((s for s in msg.get("spans",[]) if s.get("is_primary")),{})
    found.append({"tool":"cargo","level":msg.get("level"),"code":(msg.get("code") or {}).get("code"),"message":msg.get("message",""),"file":span.get("file_name",""),"line":span.get("line_start")})
 return found
def validate_project(root,language):
 root=Path(root); checks=[]; diagnostics=[]
 source_files={"python":root/"main.py","c":root/"src/main.c","cpp":root/"src/main.cpp","rust":root/"src/main.rs"}
 source_file=source_files.get(language)
 try:
  try:
   from tree_sitter_language_pack import get_parser
  except ImportError:
   from tree_sitter_language_pack import Pack
   pack=Pack.new()
   get_parser=pack.parser
 except ImportError:
  checks.append({"tool":"tree-sitter","status":"failed","reason":"required parser package not installed"})
  diagnostics.append({"tool":"tree-sitter","level":"error","message":"tree-sitter-language-pack wajib dipasang untuk validasi source."})
 else:
  if not source_file or not source_file.is_file():
   checks.append({"tool":"tree-sitter","status":"failed","reason":"generated source file missing"})
   diagnostics.append({"tool":"tree-sitter","level":"error","message":"Source file untuk Tree-sitter tidak ditemukan."})
  else:
   try:
    tree=get_parser(language).parse(source_file.read_bytes())
    errors=[]
    def collect_errors(node):
     if node.type=="ERROR" or node.is_missing:
      errors.append({"line":node.start_point.row+1,"column":node.start_point.column+1,"type":node.type})
     for child in node.children:
      if child.has_error or child.type=="ERROR" or child.is_missing:
       collect_errors(child)
    if tree.root_node.has_error:
     collect_errors(tree.root_node)
    checks.append({"tool":"tree-sitter","status":"failed" if errors else "passed"})
    diagnostics.extend({"tool":"tree-sitter","level":"error","message":item["type"],"line":item["line"],"column":item["column"]} for item in errors[:100])
   except Exception as exc:
    checks.append({"tool":"tree-sitter","status":"failed"})
    diagnostics.append({"tool":"tree-sitter","level":"error","message":exc.__class__.__name__})
 if language=="python":
  if not (root/"main.py").is_file():
   checks.append({"tool":"python AST","status":"failed"})
   diagnostics.append({"tool":"python AST","level":"error","message":"main.py tidak ditemukan."})
  r=_run([sys.executable,"-B","-c","import ast,pathlib; [ast.parse(p.read_text(encoding='utf-8'), filename=str(p)) for p in pathlib.Path('.').rglob('*.py') if not any(x in {'.git','__pycache__'} for x in p.parts)]"],root,25); checks.append({"tool":"python AST","status":"passed" if r["returncode"]==0 else "failed"})
  if r["returncode"]: diagnostics.append({"tool":"python","level":"error","message":r["stderr"]})
  if importlib.util.find_spec("pytest"):
   r=_run([sys.executable,"-B","-m","pytest","-q","-p","no:cacheprovider"],root,45); checks.append({"tool":"pytest","status":"passed" if r["returncode"]==0 else "failed"})
   if r["returncode"]: diagnostics.append({"tool":"pytest","level":"error","message":r["stdout"]+r["stderr"]})
  else:
   checks.append({"tool":"pytest","status":"failed","reason":"required test runner not installed"})
   diagnostics.append({"tool":"pytest","level":"error","message":"pytest is required for a successful Python project validation."})
  ruff=shutil.which("ruff")
  if ruff:
   r=_run([ruff,"check","--no-cache","--output-format","json","."],root,25); checks.append({"tool":"ruff","status":"passed" if r["returncode"]==0 else "failed"})
   try: diagnostics.extend({"tool":"ruff",**x} for x in json.loads(r["stdout"] or "[]"))
   except ValueError: pass
  else: checks.append({"tool":"ruff","status":"skipped","reason":"not installed"})
 elif language in {"c","cpp"}:
  compiler=(shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")) if language=="c" else (shutil.which("c++") or shutil.which("g++") or shutil.which("clang++"))
  source=root/("src/main.c" if language=="c" else "src/main.cpp")
  if not compiler: checks.append({"tool":"compiler","status":"failed","reason":"not installed"}); diagnostics.append({"tool":"compiler","level":"error","message":"Compiler C/C++ tidak ditemukan; instal build-essential atau clang."})
  else:
   with tempfile.TemporaryDirectory(prefix="sifo-build-") as tmp:
    r=_run([compiler,"-std=c11" if language=="c" else "-std=c++17","-Wall","-Wextra","-Werror",str(source),"-o",str(Path(tmp)/"app")],root,35)
   checks.append({"tool":Path(compiler).name,"status":"passed" if r["returncode"]==0 else "failed"})
   if r["returncode"]: diagnostics.append({"tool":Path(compiler).name,"level":"error","message":r["stderr"] or r["stdout"]})
 elif language=="rust":
  cargo=shutil.which("cargo")
  if not cargo: checks.append({"tool":"cargo","status":"failed","reason":"not installed"}); diagnostics.append({"tool":"cargo","level":"error","message":"Cargo tidak ditemukan; instal rustc dan cargo."})
  else:
   lockfile=root/"Cargo.lock"; had_lock=lockfile.exists()
   with tempfile.TemporaryDirectory(prefix="sifo-cargo-") as target_dir:
    env={"CARGO_TARGET_DIR":target_dir}
    r=_run([cargo,"check","--offline","--message-format=json"],root,60,env); checks.append({"tool":"cargo check","status":"passed" if r["returncode"]==0 else "failed"})
    diagnostics.extend(_cargo_diagnostics(r["stdout"]))
    if r["returncode"] and not diagnostics: diagnostics.append({"tool":"cargo","level":"error","message":r["stderr"]})
    if r["returncode"]==0:
     t=_run([cargo,"test","--offline","--message-format=json"],root,60,env); checks.append({"tool":"cargo test","status":"passed" if t["returncode"]==0 else "failed"})
     diagnostics.extend(_cargo_diagnostics(t["stdout"]))
     if t["returncode"] and not diagnostics: diagnostics.append({"tool":"cargo test","level":"error","message":t["stderr"]})
   if not had_lock: lockfile.unlink(missing_ok=True)
 web_script = root / "web" / "app.js"
 node = shutil.which("node")
 if not web_script.is_file():
  checks.append({"tool":"node syntax","status":"failed","reason":"web/app.js missing"})
  diagnostics.append({"tool":"node","level":"error","message":"Generated web/app.js tidak ditemukan."})
 elif not node:
  checks.append({"tool":"node syntax","status":"failed","reason":"node not installed"})
  diagnostics.append({"tool":"node","level":"error","message":"Node.js wajib dipasang untuk memvalidasi generated web UI."})
 else:
  r = _run([node, "--check", str(web_script)], root, 20)
  checks.append({"tool": "node syntax", "status": "passed" if r["returncode"] == 0 else "failed"})
  if r["returncode"]:
   diagnostics.append({"tool": "node", "level": "error", "message": r["stderr"] or r["stdout"]})
 status="passed" if all(x["status"] in {"passed","skipped"} for x in checks) else "failed"
 return {"status":status,"checks":checks,"diagnostics":diagnostics,"language":language}
def apply_safe_repairs(root,language,diagnostics):
 actions=[]
 if language in {"c","cpp"}:
  source=Path(root)/("src/main.c" if language=="c" else "src/main.cpp")
  allow={"c":{"stdbool.h","stdint.h","stdio.h","string.h","stdlib.h","stddef.h","math.h"},
         "cpp":{"cstdint","iostream","optional","string","vector","utility","algorithm"}}[language]
  combined="\n".join(str(item.get("message","")) for item in diagnostics)
  suggested=re.findall(r"#include\s*<([A-Za-z0-9_.]+)>",combined)
  safe=[header for header in dict.fromkeys(suggested) if header in allow]
  if source.is_file() and safe:
   original=source.read_text(encoding="utf-8")
   updated=original
   added=[]
   for header in safe:
    include_pattern=r'^\s*#\s*include\s*[<"]'+re.escape(header)+r'[>"]'
    if not re.search(include_pattern,updated,re.M):
     added.append(header)
   if added:
    updated="".join(f"#include <{header}>\n" for header in added)+updated
    source.write_text(updated,encoding="utf-8")
    actions.append({"rule":"c_cpp.compiler-suggested-standard-header","status":"applied","headers":added})
 if language=="python" and any(x.get("tool")=="ruff" for x in diagnostics):
  ruff=shutil.which("ruff")
  if ruff:
   r=_run([ruff,"check","--no-cache","--fix","--output-format","json","."],root,25); actions.append({"rule":"python.ruff.safe-fix","status":"applied" if r["returncode"] in {0,1} else "failed"})
 if language=="rust" and any(x.get("tool")=="cargo" and x.get("level")=="warning" for x in diagnostics):
  cargo=shutil.which("cargo")
  if cargo:
   lockfile=Path(root)/"Cargo.lock"; had_lock=lockfile.exists()
   with tempfile.TemporaryDirectory(prefix="sifo-cargo-fix-") as target_dir:
    r=_run([cargo,"fix","--allow-dirty","--allow-staged","--offline"],root,60,{"CARGO_TARGET_DIR":target_dir})
   if not had_lock: lockfile.unlink(missing_ok=True)
   actions.append({"rule":"rust.cargo-fix.compiler-suggestions","status":"applied" if r["returncode"]==0 else "failed"})
 return actions
def validate_with_retries(root,language,max_retries=1,safe_auto_fix=False):
 attempts=[]; repairs=[]; result=validate_project(root,language); attempts.append(result)
 for _ in range(max(0,min(int(max_retries),2))):
  rust_suggestion=language=="rust" and any(x.get("tool")=="cargo" and x.get("level")=="warning" for x in result["diagnostics"])
  if (result["status"]=="passed" and not rust_suggestion) or not safe_auto_fix: break
  actions=apply_safe_repairs(root,language,result["diagnostics"])
  if not actions or not any(x["status"]=="applied" for x in actions): break
  repairs.extend(actions); result=validate_project(root,language); attempts.append(result)
 return {"status":result["status"],"attempts":attempts,"repairs":repairs,"retry_count":len(attempts)-1,"diagnostics":result["diagnostics"]}


def run_project(root,language):
    """Run generated starter app with a fixed argv and strict time/output bounds."""
    root=Path(root)
    if language=="python":
        command=[sys.executable,"main.py"]
    elif language in {"c","cpp"}:
        compiler=(shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")) if language=="c" else (shutil.which("c++") or shutil.which("g++") or shutil.which("clang++"))
        if not compiler:
            return {"status":"skipped","reason":"compiler not installed","stdout":"","stderr":""}
        source=root/("src/main.c" if language=="c" else "src/main.cpp")
        with tempfile.TemporaryDirectory(prefix="sifo-run-") as tmp:
            binary=str(Path(tmp)/"app")
            built=_run([compiler,"-std=c11" if language=="c" else "-std=c++17","-Wall","-Wextra","-Werror",str(source),"-o",binary],root,30)
            if built["returncode"]:
                return {"status":"build_failed","returncode":built["returncode"],"stdout":built["stdout"],"stderr":built["stderr"]}
            result=_run([binary],root,10)
            return {"status":"passed" if result["returncode"]==0 else "failed","returncode":result["returncode"],"stdout":result["stdout"],"stderr":result["stderr"]}
    elif language=="rust":
        cargo=shutil.which("cargo")
        if not cargo: return {"status":"skipped","reason":"cargo not installed","stdout":"","stderr":""}
        lockfile=root/"Cargo.lock"; had_lock=lockfile.exists()
        with tempfile.TemporaryDirectory(prefix="sifo-cargo-run-") as target_dir:
            result=_run([cargo,"run","--offline","--quiet"],root,15,{"CARGO_TARGET_DIR":target_dir})
        if not had_lock: lockfile.unlink(missing_ok=True)
        return {"status":"passed" if result["returncode"]==0 else "failed",
                "returncode":result["returncode"],"stdout":result["stdout"],"stderr":result["stderr"]}
    else:
        return {"status":"unsupported","stdout":"","stderr":"language not supported"}
    result=_run(command,root,15)
    return {"status":"passed" if result["returncode"]==0 else "failed",
            "returncode":result["returncode"],"stdout":result["stdout"],"stderr":result["stderr"]}
