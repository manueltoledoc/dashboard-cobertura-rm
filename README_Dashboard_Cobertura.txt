
Dashboard de Cobertura - Region Metropolitana (Santiago de Chile)
================================================================

Incluye:
- streamlit_dashboard_cobertura.py  -> app de Streamlit con mapa y KPIs
- dashboard_cobertura_template.csv  -> plantilla CSV
- dashboard_cobertura_template.xlsx -> plantilla Excel

Requisitos minimos:
- Python 3.9+
- Paquetes: streamlit, pandas, numpy, pydeck, requests

Instalacion rapida:
1) python -m venv .venv
   # Activar:
   # Windows: .venv\Scripts\activate
   # Mac/Linux: source .venv/bin/activate
2) pip install streamlit pandas numpy pydeck requests
3) streamlit run streamlit_dashboard_cobertura.py

Uso de datos:
- Columnas: COMUNA, CLINICAS_TOTALES (opcional), CLINICAS_VISITADAS (opcional), COBERTURA (opcional, 0-1 o 0-100).
- Si entregas totales y visitadas, se calcula COBERTURA = visitadas/totales.
- Si entregas COBERTURA, se usa directamente.
- El mapa descarga GeoJSON de comunas y colorea segun la cobertura (rojo->amarillo->verde).
