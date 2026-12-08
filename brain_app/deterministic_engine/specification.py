"""Neutral JSON application schema and language type mappings."""
import copy,re,keyword
SCHEMA_VERSION=1
LANGUAGE_TYPES={"python":{"text":"str","integer":"int","decimal":"float","boolean":"bool","date":"str"},"c":{"text":"char","integer":"int64_t","decimal":"double","boolean":"bool","date":"char"},"cpp":{"text":"std::string","integer":"std::int64_t","decimal":"double","boolean":"bool","date":"std::string"},"rust":{"text":"String","integer":"i64","decimal":"f64","boolean":"bool","date":"String"}}
ABSTRACT_TYPES=set(next(iter(LANGUAGE_TYPES.values())))
IDENT=re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,47}$")
SAFE_TEXT=re.compile(r"^[A-Za-z0-9 _.,:!?()/-]{0,100}$")
RESERVED={"class","struct","enum","union","typedef","int","float","double","char","bool","void","return","if","else","for","while","switch","case","default","break","continue","const","static","extern","auto","new","delete","namespace","using","template","typename","public","private","protected","fn","let","mut","pub","mod","use","crate","self","Self","match","loop","move","async","await","where","type","impl","trait","true","false","None","True","False"}
class SpecificationError(ValueError): pass
def default_spec(name,language):
 return {"schema_version":1,"project":{"name":name,"language":language},"entities":[],"pages":[{"name":"home","title":"Home"}],"cli_commands":[{"name":"run","description":"Run the application"}],"validation_rules":[],"generation":{"safe_auto_fix":True,"max_retries":1,"auto_run":True}}
def _ident(v,label):
 if not isinstance(v,str) or not IDENT.fullmatch(v) or keyword.iskeyword(v) or v in RESERVED:
  raise SpecificationError(f"{label} harus identifier valid dan bukan keyword bahasa.")
 return v
def validate_spec(spec):
 if not isinstance(spec,dict) or spec.get("schema_version")!=1: raise SpecificationError("schema_version tidak didukung.")
 project=spec.get("project")
 if not isinstance(project,dict) or not isinstance(project.get("name"),str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}",project["name"]): raise SpecificationError("project.name tidak valid.")
 if project.get("language") not in LANGUAGE_TYPES: raise SpecificationError("Bahasa harus python, c, cpp, atau rust.")
 clean=copy.deepcopy(spec); index={}
 for key in ("entities","pages","cli_commands","validation_rules"):
  if not isinstance(clean.get(key,[]),list) or len(clean.get(key,[]))>100: raise SpecificationError(f"{key} harus array maksimal 100 item.")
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
   required=field.get("required",False)
   if not isinstance(required,bool): raise SpecificationError("Field required harus boolean.")
   field["required"]=required
  index[name]=names
 page_names=set()
 for page in clean.get("pages",[]):
  if not isinstance(page,dict): raise SpecificationError("Page harus object.")
  name=_ident(page.get("name"),"Page")
  if name in page_names: raise SpecificationError(f"Page duplikat: {name}.")
  page_names.add(name)
  if not isinstance(page.get("title"),str) or not SAFE_TEXT.fullmatch(page["title"]): raise SpecificationError("Judul page hanya boleh teks sederhana tanpa kutip/baris baru.")
  page_entities=page.get("entities",[])
  if not isinstance(page_entities,list) or len(page_entities)>100 or any(not isinstance(item,str) for item in page_entities) or len(set(page_entities))!=len(page_entities): raise SpecificationError("Page entities harus array unik.")
  if any(entity_name not in index for entity_name in page_entities): raise SpecificationError("Page merujuk entity yang tidak dikenal.")
 command_names=set()
 for cmd in clean.get("cli_commands",[]):
  if not isinstance(cmd,dict): raise SpecificationError("CLI command harus object.")
  name=_ident(cmd.get("name"),"CLI command")
  if name in command_names: raise SpecificationError(f"CLI command duplikat: {name}.")
  command_names.add(name)
  if not isinstance(cmd.get("description",""),str) or not SAFE_TEXT.fullmatch(cmd.get("description","")): raise SpecificationError("Deskripsi CLI hanya boleh teks sederhana tanpa kutip/baris baru.")
 seen_rules=set(); numeric_bounds={}
 for rule in clean.get("validation_rules",[]):
  if not isinstance(rule,dict) or rule.get("rule") not in {"required","min","max","unique"}: raise SpecificationError("Aturan validasi tidak dikenal.")
  en=_ident(rule.get("entity"),"Entity aturan"); fn=_ident(rule.get("field"),"Field aturan")
  if en not in index or fn not in index[en]: raise SpecificationError(f"Field aturan tidak ditemukan: {en}.{fn}.")
  identity=(en,fn,rule["rule"])
  if identity in seen_rules: raise SpecificationError(f"Aturan duplikat: {en}.{fn}:{rule['rule']}.")
  seen_rules.add(identity)
  field_type=next(field["type"] for entity in clean.get("entities",[]) if entity["name"]==en for field in entity["fields"] if field["name"]==fn)
  if rule["rule"] in {"min","max"}:
   value=rule.get("value")
   if not isinstance(value,(int,float)) or isinstance(value,bool) or not __import__("math").isfinite(value): raise SpecificationError("Aturan min/max membutuhkan angka finite.")
   if field_type not in {"integer","decimal"}: raise SpecificationError("Aturan min/max hanya untuk field angka.")
   numeric_bounds.setdefault((en,fn),{})[rule["rule"]]=value
 for key,bounds in numeric_bounds.items():
  if "min" in bounds and "max" in bounds and bounds["min"]>bounds["max"]:
   raise SpecificationError(f"Batas minimum melebihi maksimum: {key[0]}.{key[1]}.")
 gen=clean.setdefault("generation",{})
 if not isinstance(gen,dict): raise SpecificationError("generation harus object.")
 retries=gen.get("max_retries",1)
 if not isinstance(retries,int) or isinstance(retries,bool) or not 0<=retries<=2: raise SpecificationError("max_retries harus 0..2.")
 auto_fix=gen.get("safe_auto_fix",False); auto_run=gen.get("auto_run",True)
 if not isinstance(auto_fix,bool) or not isinstance(auto_run,bool): raise SpecificationError("safe_auto_fix dan auto_run harus boolean.")
 gen["safe_auto_fix"]=auto_fix; gen["auto_run"]=auto_run
 return clean
