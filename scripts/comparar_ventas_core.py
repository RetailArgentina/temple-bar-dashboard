"""scripts/comparar_ventas_core.py — antes/después de la pestaña Ventas con datos reales.

Corre updateBannerKPI y buildLocalesTable de dos versiones de templates/dashboard.html
(la de una rama/commit base y la del working tree) sobre los MISMOS datos: los que el
pipeline inyectó en el HTML de producción. Recorre marca × período × nominal/real ×
métrica/orden de la tabla y compara todo lo que cada versión escribe en el DOM.

No escribe nada en GCS ni en BigQuery. No corre en el pipeline.

Uso:
    python -X utf8 scripts/comparar_ventas_core.py                       # baja prod de GCS (lectura)
    python -X utf8 scripts/comparar_ventas_core.py --prod tablero.html   # HTML ya bajado
    python -X utf8 scripts/comparar_ventas_core.py --base main --hoy 2026-12-21
    python -X utf8 scripts/comparar_ventas_core.py --funciones buildPlanAccion,buildObjetivosResumen,buildObjetivosPorMarca
Sale con código 1 si hay diferencias.
"""
import argparse
import datetime as dt
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLANTILLA = "templates/dashboard.html"
BUCKET, BLOB = "temple-bar-dashboard-cache", "super_dashboard_temple.html"
MARCADOR = re.compile(r"__[A-Z0-9_]+__")
FUNCIONES = ["updateBannerKPI", "buildLocalesTable"]

# DOM falso: getElementById devuelve un objeto por id; el resto son stubs que aceptan todo.
ARNES_PRE = r"""
const __RD = Date;
const __FIJO = %(ahora)s;
class __FD extends __RD { constructor(...a){ if(a.length) super(...a); else super(__FIJO); } static now(){ return __FIJO; } }
globalThis.Date = __FD;
const __stub = new Proxy(function(){}, {
  get:(t,k)=> k===Symbol.toPrimitive ? (()=>"") : k==="length" ? 0 : __stub,
  apply:()=>__stub, construct:()=>__stub, set:()=>true });
let _els = {};
function __el(id){ return {id, style:{}, innerHTML:"", textContent:"", className:"", value:"", title:"", disabled:false,
  dataset:{}, children:[], classList:{add(){},remove(){},toggle(){},contains(){return false;}},
  querySelectorAll(){return [];}, querySelector(){return null;}, addEventListener(){}, setAttribute(){},
  getAttribute(){return null;}, appendChild(){}, getContext(){return __stub;}, closest(){return null;} }; }
const document = {getElementById:id=>_els[id]||(_els[id]=__el(id)), querySelectorAll:()=>[], querySelector:()=>null,
  addEventListener(){}, createElement:()=>__el("_nuevo"), body:__el("body"), documentElement:__el("html"), readyState:"loading"};
const window = new Proxy({addEventListener(){}, location:{search:"",hash:"",href:""}, innerWidth:1400,
  matchMedia:()=>({matches:false,addEventListener(){}})}, {get:(t,k)=>k in t?t[k]:__stub, set:()=>true});
const localStorage = {getItem:()=>null, setItem(){}};
const sessionStorage = localStorage;
const navigator = __stub; const Chart = __stub; const fetch = ()=>new Promise(()=>{});
const setTimeout = ()=>0; const setInterval = ()=>0; const requestAnimationFrame = ()=>0;
"""

ARNES_POST = r"""
;(function(){
  const marcas = ["todas","Patagonia","Temple","Feriado"];
  const meses = [...new Set(MENSUAL.map(r=>r.mes))].sort();
  const ult = meses[meses.length-1];
  const periodos = Object.keys(PD).map(p=>[p,null,null]).concat([
    ["custom", meses[Math.max(0,meses.length-3)], ult],        // últimos 3 meses con el mes en curso
    ["custom", meses[Math.max(0,meses.length-13)], meses[Math.max(0,meses.length-13)]],  // un mes cerrado del año anterior
  ]);
  const salida = {};
  for (const marca of marcas) for (const [periodo,desde,hasta] of periodos)
  for (const real of [false,true]) for (const locMetric of ["fac","ord","tick"]) for (const locSort of ["real","pct"]) {
    const clave = [marca,periodo,desde||"",hasta||"",real?"real":"nominal",locMetric,locSort].join(" | ");
    _els = {};
    Object.assign(STATE, {marca, periodo, real: real && !!IPC, locMetric, locSort});
    if (desde) { STATE.fromMes = desde; STATE.toMes = hasta; }
    const r = {};
    for (const f of %(funciones)s) {
      try { eval(f+"()"); } catch(e) { r["ERROR "+f] = String(e && e.stack || e).split("\n").slice(0,2).join(" "); }
    }
    for (const [id,el] of Object.entries(_els)) {
      const v = {};
      for (const p of ["innerHTML","textContent","className"]) if (el[p]) v[p] = el[p];
      if (el.style && el.style.display) v.display = el.style.display;
      if (Object.keys(v).length) r[id] = v;
    }
    salida[clave] = r;
  }
  process.stdout.write(JSON.stringify(salida));
})();
"""


def leer_prod(ruta):
    if ruta:
        with open(ruta, encoding="utf-8") as f:
            return f.read()
    from google.cloud import storage  # solo lectura
    blob = storage.Client().bucket(BUCKET).blob(BLOB)
    return blob.download_as_bytes().decode("utf-8")


def plantilla_de(ref):
    if ref is None:
        with open(os.path.join(RAIZ, PLANTILLA), encoding="utf-8") as f:
            return f.read()
    return subprocess.run(["git", "show", f"{ref}:{PLANTILLA}"], cwd=RAIZ, check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout


def script_principal(html):
    bloques = re.findall(r"<script>(.*?)</script>", html, re.S)
    return max(bloques, key=len)


def valores_de_prod(plantilla_js, prod_js):
    """Para cada línea de la plantilla con marcadores, busca la línea de prod que la completa
    y devuelve {marcador: texto}. Todas las líneas tienen que aparecer: si no, falla."""
    prod_lineas = prod_js.split("\n")
    valores = {}
    for linea in plantilla_js.split("\n"):
        if not MARCADOR.search(linea):
            continue
        partes = MARCADOR.split(linea)
        nombres = MARCADOR.findall(linea)
        patron = re.compile("^" + "(.*?)".join(re.escape(p) for p in partes) + "$")
        for pl in prod_lineas:
            m = patron.match(pl)
            if m:
                for n, v in zip(nombres, m.groups()):
                    valores.setdefault(n, v)
                break
        else:
            raise SystemExit(f"No encontré en producción la línea de la plantilla: {linea.strip()[:100]}")
    return valores


def armar(plantilla_html, valores, ahora_ms, funciones=FUNCIONES):
    js = script_principal(plantilla_html)
    js = MARCADOR.sub(lambda m: valores.get(m.group(0), "null"), js)
    return (ARNES_PRE % {"ahora": ahora_ms} + js
            + ARNES_POST % {"funciones": json.dumps(funciones)})


def correr(js, nombre, carpeta):
    ruta = os.path.join(carpeta, nombre + ".js")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(js)
    r = subprocess.run(["node", "--max-old-space-size=4096", ruta], capture_output=True, text=True,
                       encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit(f"Node falló con la versión {nombre}:\n{r.stderr[-2000:]}")
    return json.loads(r.stdout)


def diferencias(antes, despues, mostrar):
    n = 0
    for clave in sorted(set(antes) | set(despues)):
        a, d = antes.get(clave, {}), despues.get(clave, {})
        for el in sorted(set(a) | set(d)):
            if a.get(el) == d.get(el):
                continue
            n += 1
            if n <= mostrar:
                print(f"\n✗ {clave} → #{el}")
                for p in sorted(set(a.get(el, {})) | set(d.get(el, {}))):
                    va, vd = str(a.get(el, {}).get(p, "")), str(d.get(el, {}).get(p, ""))
                    if va != vd:
                        for l in list(difflib.unified_diff(va.split("><"), vd.split("><"), lineterm="", n=0))[2:12]:
                            print("   ", p, l[:200])
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--prod", help="HTML de producción ya bajado (si no, se baja de GCS en solo lectura)")
    ap.add_argument("--base", default="main", help="rama o commit de la versión 'antes' (default: main)")
    ap.add_argument("--hoy", default=dt.date.today().isoformat(), help="fecha simulada AAAA-MM-DD (default: hoy)")
    ap.add_argument("--mostrar", type=int, default=15, help="cuántas diferencias detallar")
    ap.add_argument("--funciones", default=",".join(FUNCIONES),
                    help="funciones de dibujo a comparar, separadas por coma (default: banner y tabla). "
                         "Objetivos: buildPlanAccion,buildObjetivosResumen,buildObjetivosPorMarca")
    args = ap.parse_args()
    funciones = [f.strip() for f in args.funciones.split(",") if f.strip()]

    prod_js = script_principal(leer_prod(args.prod))
    hoy = dt.date.fromisoformat(args.hoy)
    ahora_ms = f"new __RD({hoy.year},{hoy.month - 1},{hoy.day},12,0,0).getTime()"

    p_antes, p_despues = plantilla_de(args.base), plantilla_de(None)
    with tempfile.TemporaryDirectory() as tmp:
        antes = correr(armar(p_antes, valores_de_prod(script_principal(p_antes), prod_js), ahora_ms, funciones),
                       "antes", tmp)
        despues = correr(armar(p_despues, valores_de_prod(script_principal(p_despues), prod_js), ahora_ms, funciones),
                         "despues", tmp)

    errores = [(k, e) for k, v in despues.items() for e in v if e.startswith("ERROR")]
    errores_antes = [(k, e) for k, v in antes.items() for e in v if e.startswith("ERROR")]
    n = diferencias(antes, despues, args.mostrar)
    print(f"\nCombinaciones: {len(antes)} · elementos distintos: {n} · "
          f"errores antes: {len(errores_antes)} · errores después: {len(errores)} · hoy simulado: {args.hoy}")
    if errores_antes:
        print("  primer error antes:", errores_antes[0])
    if errores:
        print("  primer error después:", errores[0])
    sys.exit(1 if n or errores else 0)


if __name__ == "__main__":
    main()
