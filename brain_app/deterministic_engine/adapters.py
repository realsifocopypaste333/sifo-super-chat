"""Fixed-command compiler/test adapters and bounded shared repair loop."""
import importlib.util,json,shutil,subprocess,sys,tempfile
from pathlib import Path
def _run(cmd,cwd,timeout=45):
 try:
  r=subprocess.run(cmd,cwd=str(cwd),capture_output=True,text=True,timeout=timeout,check=False)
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
 if language=="python":
  r=_run([sys.executable,"-m","compileall","-q","."],root,25); checks.append({"tool":"compileall","status":"passed" if r["returncode"]==0 else "failed"})
  if r["returncode"]: diagnostics.append({"tool":"python","level":"error","message":r["stderr"]})
  if importlib.util.find_spec("pytest"):
   r=_run([sys.executable,"-m","pytest","-q"],root,45); checks.append({"tool":"pytest","status":"passed" if r["returncode"]==0 else "failed"})
   if r["returncode"]: diagnostics.append({"tool":"pytest","level":"error","message":r["stdout"]+r["stderr"]})
  else: checks.append({"tool":"pytest","status":"skipped","reason":"not installed"})
  ruff=shutil.which("ruff")
  if ruff:
   r=_run([ruff,"check","--output-format","json","."],root,25); checks.append({"tool":"ruff","status":"passed" if r["returncode"]==0 else "failed"})
   try: diagnostics.extend({"tool":"ruff",**x} for x in json.loads(r["stdout"] or "[]"))
   except ValueError: pass
  else: checks.append({"tool":"ruff","status":"skipped","reason":"not installed"})
 elif language in {"c","cpp"}:
  compiler=(shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")) if language=="c" else (shutil.which("c++") or shutil.which("g++") or shutil.which("clang++"))
  source=root/("src/main.c" if language=="c" else "src/main.cpp")
  if not compiler: checks.append({"tool":"compiler","status":"skipped","reason":"not installed"})
  else:
   with tempfile.TemporaryDirectory(prefix="sifo-build-") as tmp:
    r=_run([compiler,"-std=c11" if language=="c" else "-std=c++17","-Wall","-Wextra","-Werror",str(source),"-o",str(Path(tmp)/"app")],root,35)
   checks.append({"tool":Path(compiler).name,"status":"passed" if r["returncode"]==0 else "failed"})
   if r["returncode"]: diagnostics.append({"tool":Path(compiler).name,"level":"error","message":r["stderr"] or r["stdout"]})
 elif language=="rust":
  cargo=shutil.which("cargo")
  if not cargo: checks.append({"tool":"cargo","status":"skipped","reason":"not installed"})
  else:
   r=_run([cargo,"check","--offline","--message-format=json"],root,60); checks.append({"tool":"cargo check","status":"passed" if r["returncode"]==0 else "failed"})
   diagnostics.extend(_cargo_diagnostics(r["stdout"]))
   if r["returncode"] and not diagnostics: diagnostics.append({"tool":"cargo","level":"error","message":r["stderr"]})
   if r["returncode"]==0:
    t=_run([cargo,"test","--offline","--message-format=json"],root,60); checks.append({"tool":"cargo test","status":"passed" if t["returncode"]==0 else "failed"})
    diagnostics.extend(_cargo_diagnostics(t["stdout"]))
    if t["returncode"] and not diagnostics: diagnostics.append({"tool":"cargo test","level":"error","message":t["stderr"]})
 status="passed" if all(x["status"] in {"passed","skipped"} for x in checks) else "failed"
 return {"status":status,"checks":checks,"diagnostics":diagnostics,"language":language}
def apply_safe_repairs(root,language,diagnostics):
 actions=[]
 if language=="python" and any(x.get("tool")=="ruff" for x in diagnostics):
  ruff=shutil.which("ruff")
  if ruff:
   r=_run([ruff,"check","--fix","--output-format","json","."],root,25); actions.append({"rule":"python.ruff.safe-fix","status":"applied" if r["returncode"] in {0,1} else "failed"})
 if language=="rust" and any(x.get("tool")=="cargo" and x.get("level")=="warning" for x in diagnostics):
  cargo=shutil.which("cargo")
  if cargo:
   r=_run([cargo,"fix","--allow-dirty","--allow-staged","--offline"],root,60); actions.append({"rule":"rust.cargo-fix.compiler-suggestions","status":"applied" if r["returncode"]==0 else "failed"})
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
        command=[cargo,"run","--offline","--quiet"]
    else:
        return {"status":"unsupported","stdout":"","stderr":"language not supported"}
    result=_run(command,root,15)
    return {"status":"passed" if result["returncode"]==0 else "failed",
            "returncode":result["returncode"],"stdout":result["stdout"],"stderr":result["stderr"]}
