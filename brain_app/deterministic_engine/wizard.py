"""Deterministic multi-step Q&A wizard that builds the neutral JSON spec."""
import re
from .specification import default_spec,validate_spec,SpecificationError,LANGUAGE_TYPES,ABSTRACT_TYPES

QUESTIONS={
 "project_name":"Nama aplikasi apa? (contoh: inventory)",
 "language":"Bahasa target? Pilih python, c, cpp, atau rust.",
 "entities":"Definisikan entitas opsional: Product(title:text!,price:decimal); Customer(name:text!). Ketik skip jika belum perlu.",
 "pages":"Daftar halaman: home:Home,products:Products:Product. Entity untuk halaman dipisahkan tanda +. Ketik skip jika hanya CLI.",
 "cli_commands":"Daftar perintah CLI: run:Run the app,list:List items. Ketik skip jika tidak perlu.",
 "validation_rules":"Aturan opsional: Product.price:min=0;Product.title:required. Ketik skip jika belum perlu.",
 "generation":"Kebijakan: auto_run=true;safe_auto_fix=true;max_retries=1.",
}
STEPS=list(QUESTIONS)


def start_wizard():
 return {"step":"project_name","question":QUESTIONS["project_name"],
         "spec":{"schema_version":1,"project":{},"entities":[],"pages":[],
                 "cli_commands":[],"validation_rules":[],
                 "generation":{"auto_run":True,"safe_auto_fix":True,"max_retries":1}}}


def _parse_named_list(answer,label):
 result=[]
 if not answer.strip() or answer.strip().lower()=="skip": return result
 for item in answer.split(","):
  name,sep,details=item.strip().partition(":")
  if not sep or not details.strip(): raise SpecificationError(f"Format {label}: nama:judul.")
  title,entity_sep,entity_names=details.partition(":")
  if not title.strip(): raise SpecificationError(f"Format {label}: judul wajib diisi.")
  entry={"name":name.strip(),"title":title.strip()}
  if entity_sep:
   entry["entities"]=[value.strip() for value in entity_names.split("+") if value.strip()]
  result.append(entry)
 return result


def _parse_entities(answer):
 result=[]
 if not answer.strip() or answer.strip().lower()=="skip": return result
 for raw in answer.split(";"):
  match=re.fullmatch(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(([^()]*)\)\s*",raw)
  if not match: raise SpecificationError("Format entity: Product(title:text!,price:decimal); pisahkan entity dengan titik koma.")
  name,raw_fields=match.groups(); fields=[]
  for part in raw_fields.split(","):
   field=re.fullmatch(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(text|integer|decimal|boolean|date)(!)?\s*",part)
   if not field: raise SpecificationError("Format field: nama:text! atau harga:decimal.")
   fname,kind,required=field.groups()
   fields.append({"name":fname,"type":kind,"required":bool(required)})
  result.append({"name":name,"fields":fields})
 return result


def _parse_cli(answer):
 result=[]
 if not answer.strip() or answer.strip().lower()=="skip": return result
 for part in answer.split(","):
  name,sep,description=part.strip().partition(":")
  if not sep: raise SpecificationError("Format CLI: run:Run the application.")
  result.append({"name":name.strip(),"description":description.strip()})
 return result


def _parse_rules(answer):
 result=[]
 if not answer.strip() or answer.strip().lower()=="skip": return result
 for part in answer.split(";"):
  match=re.fullmatch(r"\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*):(required|unique|min|max)(?:=(-?\d+(?:\.\d+)?))?\s*",part)
  if not match: raise SpecificationError("Format aturan: Product.price:min=0 atau Product.title:required.")
  entity,field,rule,value=match.groups()
  item={"entity":entity,"field":field,"rule":rule}
  if value is not None: item["value"]=float(value) if "." in value else int(value)
  result.append(item)
 return result


def answer_wizard(step,spec,answer):
 if step not in STEPS: raise SpecificationError("Langkah wizard tidak dikenal.")
 if not isinstance(answer,str) or len(answer)>3000: raise SpecificationError("Jawaban wajib teks maksimal 3000 karakter.")
 clean=dict(spec or {})
 if step=="project_name":
  name=answer.strip()
  if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}",name): raise SpecificationError("Nama aplikasi harus diawali huruf dan maksimal 48 karakter.")
  clean["project"]={"name":name}
 elif step=="language":
  language=answer.strip().lower()
  if language not in LANGUAGE_TYPES: raise SpecificationError("Pilih python, c, cpp, atau rust.")
  clean.setdefault("project",{})["language"]=language
 elif step=="entities": clean["entities"]=_parse_entities(answer)
 elif step=="pages": clean["pages"]=_parse_named_list(answer,"halaman")
 elif step=="cli_commands": clean["cli_commands"]=_parse_cli(answer)
 elif step=="validation_rules": clean["validation_rules"]=_parse_rules(answer)
 elif step=="generation":
  values={}
  for part in answer.split(";"):
   key,sep,value=part.strip().partition("=")
   if not sep: raise SpecificationError("Gunakan key=value dipisahkan titik koma.")
   values[key.strip()]=value.strip().lower()
  allowed={"auto_run","safe_auto_fix","max_retries"}
  if set(values)-allowed: raise SpecificationError("Kebijakan generation tidak dikenal.")
  gen=clean.setdefault("generation",{})
  for key,value in values.items():
   if key in {"auto_run","safe_auto_fix"}:
    if value not in {"true","false"}: raise SpecificationError(f"{key} harus true/false.")
    gen[key]=value=="true"
   else:
    if not value.isdigit() or int(value)>2: raise SpecificationError("max_retries harus 0..2.")
    gen[key]=int(value)
  clean.setdefault("generation",{}).setdefault("auto_run",True)
  clean["generation"].setdefault("safe_auto_fix",True)
  clean["generation"].setdefault("max_retries",1)
  return {"done":True,"step":None,"question":"Spesifikasi selesai. Tinjau JSON lalu buat plan.",
          "spec":validate_spec(clean)}
 next_step=STEPS[STEPS.index(step)+1]
 return {"done":False,"step":next_step,"question":QUESTIONS[next_step],"spec":clean}
