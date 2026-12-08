"""Neutral JSON application schema and language type mappings."""
import copy,re
SCHEMA_VERSION=1
LANGUAGE_TYPES={"python":{"text":"str","integer":"int","decimal":"float","boolean":"bool","date":"str"},"c":{"text":"char","integer":"int64_t","decimal":"double","boolean":"bool","date":"char"},"cpp":{"text":"std::string","integer":"std::int64_t","decimal":"double","boolean":"bool","date":"std::string"},"rust":{"text":"String","integer":"i64","decimal":"f64","boolean":"bool","date":"String"}}
ABSTRACT_TYPES=set(next(iter(LANGUAGE_TYPES.values())))
IDENT=re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,47}$")
class SpecificationError(ValueError): pass
def default_spec(name,language):
 return {"schema_version":1,"project":{"name":name,"language":language},"entities":[],"pages":[{"name":"home","title":"Home"}],"cli_commands":[{"name":"run","description":"Run the application"}],"validation_rules":[],"generation":{"safe_auto_fix":True,"max_retries":1}}
def _ident(v,label):
 if not isinstance(v,str) or not IDENT.fullmatch(v): raise SpecificationError(f"{label} harus identifier valid.")
 return v
def validate_spec(spec):
 if not isinstance(spec,dict) or spec.get("schema_version")!=1: raise SpecificationError("schema_version tidak didukung.")
 project=spec.get("project")
 if not isinstance(project,dict) or not isinstance(project.get("name"),str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}",project["name"]): raise SpecificationError("project.name tidak valid.")
 if project.get("language") not in LANGUAGE_TYPES: raise SpecificationError("Bahasa harus python, c, cpp, atau rust.")
 clean=copy.deepcopy(spec); index={}
 for k in ("entities","pages","cli_commands","validation_rules"):
  if not isinstance(clean.get(k,[]),list) or len(clean.get(k,[]))>100: raise SpecificationError(f"{k} harus array maksimal 100 item.")
 for entity in clean.get("entities",[]):
  if not isinstance(entity,dict): raise SpecificationError("Entity harus object.")
  name=_ident(entity.get("name"),"Entity")
  if name in index: raise SpecificationError(f"Entity duplikat: {name}.")
  fields=entity.get("fields",[])
  if not isinstance(fields,list) or not 1<=len(fields)<=64: raise SpecificationError(f"Entity {name} harus punya 1–64 fields.")
  names=set()
  for field in fields:
   if not isinstance(field,dict): raise SpecificationError("Field harus object.")
   fname=_ident(field.get("name"),"Field")
   if fname in names: raise SpecificationError(f"Field duplikat: {fname}.")
   names.add(fname)
   if field.get("type") not in ABSTRACT_TYPES: raise SpecificationError(f"Tipe abstrak tidak dikenal: {field.get('type')}.")
   field["required"]=bool(field.get("required",False))
  index[name]=names
 for page in clean.get("pages",[]):
  if not isinstance(page,dict): raise SpecificationError("Page harus object.")
  _ident(page.get("name"),"Page")
  if not isinstance(page.get("title"),str) or len(page["title"])>100: raise SpecificationError("Judul page tidak valid.")
 for cmd in clean.get("cli_commands",[]):
  if not isinstance(cmd,dict): raise SpecificationError("CLI command harus object.")
  _ident(cmd.get("name"),"CLI command")
  if not isinstance(cmd.get("description",""),str) or len(cmd.get("description",""))>200: raise SpecificationError("Deskripsi CLI tidak valid.")
 for rule in clean.get("validation_rules",[]):
  if not isinstance(rule,dict) or rule.get("rule") not in {"required","min","max","unique"}: raise SpecificationError("Aturan validasi tidak dikenal.")
  en=_ident(rule.get("entity"),"Entity aturan"); fn=_ident(rule.get("field"),"Field aturan")
  if en not in index or fn not in index[en]: raise SpecificationError(f"Field aturan tidak ditemukan: {en}.{fn}.")
 gen=clean.setdefault("generation",{})
 if not isinstance(gen,dict): raise SpecificationError("generation harus object.")
 retries=gen.get("max_retries",1)
 if not isinstance(retries,int) or isinstance(retries,bool) or not 0<=retries<=2: raise SpecificationError("max_retries harus 0..2.")
 gen["safe_auto_fix"]=bool(gen.get("safe_auto_fix",False))
 return clean
