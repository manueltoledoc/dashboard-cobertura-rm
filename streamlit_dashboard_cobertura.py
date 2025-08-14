
import streamlit as st
import pandas as pd
import numpy as np
import json, requests
import pydeck as pdk

st.set_page_config(page_title="Dashboard Cobertura RM", layout="wide")

st.title("Dashboard - Cobertura de visitas a clinicas veterinarias (Region Metropolitana)")

st.markdown("""
Sube un CSV o Excel con columnas:
- COMUNA (texto)
- CLINICAS_TOTALES (numero, opcional)
- CLINICAS_VISITADAS (numero, opcional)
- COBERTURA (0-1 o 0-100, opcional)

Si entregas CLINICAS_TOTALES y CLINICAS_VISITADAS, la cobertura se calcula como visitadas/totales.
Si entregas solo COBERTURA, se usara directamente.
""")

# Sidebar uploader
with st.sidebar:
    st.header("Datos de entrada")
    uploaded = st.file_uploader("Cargar archivo (.csv / .xlsx)", type=["csv", "xlsx"])
    st.caption("Tambien puedes usar la plantilla de ejemplo.")
    paste = st.text_area("Pegar datos (CSV simple)", height=120, placeholder="COMUNA,CLINICAS_TOTALES,CLINICAS_VISITADAS,COBERTURA\nQuilicura,13,10,0.769\nRenca,12,7,0.5833")
    st.divider()
    st.header("Opciones del mapa")
    region_only = st.checkbox("Solo Region Metropolitana", value=True)
    st.caption("El mapa usa GeoJSON publico; requiere conexion a internet.")

def read_input(uploaded, paste):
    if uploaded is not None:
        if uploaded.name.lower().endswith(".csv"):
            df = pd.read_csv(uploaded)
        else:
            df = pd.read_excel(uploaded)
    elif paste.strip():
        from io import StringIO
        df = pd.read_csv(StringIO(paste))
    else:
        return None
    cols = {c.strip().upper(): c for c in df.columns}
    def getcol(name):
        for k in cols:
            if k == name:
                return cols[k]
        return None
    col_comuna = getcol("COMUNA")
    if not col_comuna:
        st.warning("No se encontro la columna COMUNA.")
        return None
    col_tot = getcol("CLINICAS_TOTALES")
    col_vis = getcol("CLINICAS_VISITADAS")
    col_cov = getcol("COBERTURA")
    out = pd.DataFrame({"COMUNA": df[col_comuna].astype(str).fillna("")})
    if col_tot: out["CLINICAS_TOTALES"] = pd.to_numeric(df[col_tot], errors="coerce")
    if col_vis: out["CLINICAS_VISITADAS"] = pd.to_numeric(df[col_vis], errors="coerce")
    if col_cov:
        cov = pd.to_numeric(df[col_cov].astype(str).str.replace(",", ".", regex=False).str.replace("%","", regex=False), errors="coerce")
        cov = np.where(cov>1.000001, cov/100.0, cov)
        out["COBERTURA"] = cov
    if "CLINICAS_TOTALES" in out.columns and "CLINICAS_VISITADAS" in out.columns:
        out["COBERTURA_CALC"] = out["CLINICAS_VISITADAS"] / out["CLINICAS_TOTALES"]
    else:
        out["COBERTURA_CALC"] = np.nan
    out["COBERTURA_FINAL"] = out["COBERTURA_CALC"].fillna(out.get("COBERTURA", np.nan))
    out["COBERTURA_FINAL"] = out["COBERTURA_FINAL"].clip(0,1)
    return out

def normalize_name(s):
    import unicodedata, re
    s = str(s or "").strip().lower()
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.replace("’","").replace("'","")
    s = re.sub(r"[^a-z0-9\s-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

RM_SET = set(map(normalize_name, [
  "Cerrillos","Cerro Navia","Conchali","El Bosque","Estacion Central","Huechuraba","Independencia",
  "La Cisterna","La Florida","La Granja","La Pintana","La Reina","Las Condes","Lo Barnechea","Lo Espejo",
  "Lo Prado","Macul","Maipu","Nunoa","Pedro Aguirre Cerda","Penalolen","Providencia","Pudahuel","Quilicura",
  "Quinta Normal","Recoleta","Renca","Santiago","San Joaquin","San Miguel","San Ramon","Vitacura",
  "Puente Alto","Pirque","San Jose de Maipo","Colina","Lampa","Tiltil","San Bernardo","Buin","Calera de Tango",
  "Paine","Melipilla","Alhue","Curacavi","Maria Pinto","San Pedro","Talagante","El Monte","Isla de Maipo",
  "Padre Hurtado","Penaflor"
]))

@st.cache_data(show_spinner=False)
def load_geojson(region_only=True):
    urls = [
        "https://raw.githubusercontent.com/jlhonora/geo/master/region_metropolitana_de_santiago/all.geojson",
        "https://raw.githubusercontent.com/fcortes/Chile-GeoJSON/master/comunas.geojson"
    ]
    gj = None
    for url in urls:
        try:
            r = requests.get(url, timeout=20)
            if r.ok:
                gj = r.json()
                break
        except Exception:
            continue
    if gj is None:
        st.error("No fue posible cargar la capa GeoJSON desde internet.")
        return None
    if not region_only:
        return gj
    feats = gj.get("features", [])
    if not feats:
        return gj
    props_keys = list(feats[0].get("properties", {}).keys())
    name_key = None
    preferred = ["NOM_COM", "COMUNA", "name", "NOMBRE", "NOM_COMUNA", "Comuna", "NOM_COMU", "Nom_Com"]
    for k in preferred:
        if k in props_keys:
            name_key = k
            break
    if name_key is None:
        best_key, best = None, -1
        for k in props_keys:
            score = sum(1 for f in feats if isinstance(f["properties"].get(k,""), str) and normalize_name(f["properties"][k]) in RM_SET)
            if score > best:
                best, best_key = score, k
        name_key = best_key or props_keys[0]
    new_feats = []
    for f in feats:
        nm = normalize_name(f["properties"].get(name_key, ""))
        if nm in RM_SET:
            new_feats.append(f)
    return {"type":"FeatureCollection","features":new_feats}

def color_for(value):
    if value is None or np.isnan(value):
        return [210,210,210]
    v = float(np.clip(value, 0, 1))
    if v < 0.5:
        t = v / 0.5
        r = 230 + (241-230)*t
        g = 76 + (196-76)*t
        b = 60 + (15-60)*t
    else:
        t = (v-0.5)/0.5
        r = 241 + (46-241)*t
        g = 196 + (204-196)*t
        b = 15 + (113-15)*t
    return [int(r), int(g), int(b)]

df = read_input(uploaded, paste)
if df is None:
    st.info("Carga un archivo o pega datos para ver el dashboard.")
    st.stop()

df["COMUNA_NORM"] = df["COMUNA"].apply(normalize_name)
has_totals = "CLINICAS_TOTALES" in df.columns and df["CLINICAS_TOTALES"].notna().any()
has_visits = "CLINICAS_VISITADAS" in df.columns and df["CLINICAS_VISITADAS"].notna().any()

total_comunas = df["COMUNA"].nunique()
avg_simple = df["COBERTURA_FINAL"].mean(skipna=True)*100 if df["COBERTURA_FINAL"].notna().any() else np.nan
if has_totals and has_visits:
    weights = df["CLINICAS_TOTALES"].fillna(0)
    weighted = (df["COBERTURA_FINAL"]*weights).sum() / weights.replace(0, np.nan).sum()
    avg_weighted = weighted*100
else:
    avg_weighted = np.nan
total_visitadas = df["CLINICAS_VISITADAS"].sum() if has_visits else np.nan
total_clinicas = df["CLINICAS_TOTALES"].sum() if has_totals else np.nan

c1, c2, c3, c4 = st.columns(4)
c1.metric("Comunas con datos", int(total_comunas))
c2.metric("Cobertura promedio (simple)", f"{avg_simple:0.1f}%" if not np.isnan(avg_simple) else "—")
c3.metric("Cobertura promedio (ponderada)", f"{avg_weighted:0.1f}%" if not np.isnan(avg_weighted) else "—")
c4.metric("Clinicas visitadas / totales",
          f"{int(total_visitadas) if not np.isnan(total_visitadas) else '—'} / {int(total_clinicas) if not np.isnan(total_clinicas) else '—'}")

geo = load_geojson(region_only=region_only)
if geo is None or not geo.get("features"):
    st.stop()

props_keys = list(geo["features"][0].get("properties", {}).keys())
name_key = None
for k in ["NOM_COM", "COMUNA", "name", "NOMBRE", "NOM_COMUNA", "Comuna", "NOM_COMU", "Nom_Com"]:
    if k in props_keys:
        name_key = k
        break
if name_key is None:
    name_key = props_keys[0]

cov_by_name = {normalize_name(r["COMUNA"]): r["COBERTURA_FINAL"] for _, r in df.iterrows()}
for f in geo["features"]:
    nm = normalize_name(f["properties"].get(name_key, ""))
    cov = cov_by_name.get(nm, np.nan)
    f["properties"]["cov"] = None if (pd.isna(cov) or cov is None) else float(cov)
    f["properties"]["cov_pct"] = None if (pd.isna(cov) or cov is None) else round(float(cov)*100, 1)

rows = []
for f in geo["features"]:
    name = f["properties"].get(name_key, "")
    cov = f["properties"].get("cov")
    cov_pct = f["properties"].get("cov_pct")
    rows.append({"COMUNA": name, "COBERTURA_%": cov_pct})
df_geo = pd.DataFrame(rows).sort_values(by=["COBERTURA_%","COMUNA"], ascending=[False, True])

view_state = pdk.ViewState(latitude=-33.45, longitude=-70.66, zoom=9.5)

for f in geo["features"]:
    c = color_for(f["properties"].get("cov"))
    f["properties"]["fill_color"] = c

layer = pdk.Layer(
    "GeoJsonLayer",
    data=geo,
    pickable=True,
    stroked=True,
    filled=True,
    extruded=False,
    get_line_color=[60,60,60],
    lineWidthMinPixels=1,
    get_fill_color="properties.fill_color",
    auto_highlight=True
)

tooltip = {"html": "<b>{properties.""" + name_key + """}</b><br/>Cobertura: {properties.cov_pct}%",
           "style": {"backgroundColor": "white", "color": "black"}}

st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view_state, tooltip=tooltip,
                         map_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json"))

st.subheader("Ranking por cobertura")
st.dataframe(df_geo, use_container_width=True)

st.download_button("Descargar dataset procesado (CSV)",
                   data=df.to_csv(index=False).encode("utf-8-sig"),
                   file_name="cobertura_procesado.csv",
                   mime="text/csv")

st.caption("Mapa basado en poligonos comunales desde fuentes publicas GeoJSON.")
