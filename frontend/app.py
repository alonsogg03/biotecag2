import streamlit as st
import requests
import pandas as pd
from Bio import SeqIO
from io import StringIO
from stmol import showmol
import py3Dmol
import os
from datetime import datetime
from fpdf import FPDF

# --- CONFIGURACIÓN DE ENTORNO ---
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")
LOGO_PATH = r"C:\Users\alons\.gemini\antigravity\brain\0dcbdf96-eb30-442d-b3d3-f11eb90933ee\sentinel_logo_1776488541362.png"

st.set_page_config(
    page_title="Sentinel OS v4.0", 
    page_icon="🛡️", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- ESTILOS PROFESIONALES (Custom CSS) ---
st.markdown("""
    <style>
    [data-testid="stMetricValue"] { font-size: 1.8rem; color: #76b900; }
    .stTabs [data-baseweb="tab-list"] { gap: 24px; }
    .stTabs [data-baseweb="tab"] { height: 50px; white-space: pre-wrap; background-color: #1e2130; border-radius: 5px 5px 0 0; gap: 1px; padding-top: 10px; }
    .stTabs [aria-selected="true"] { background-color: #76b900; color: black; font-weight: bold; }
    .report-card { background-color: #161b22; padding: 20px; border-radius: 10px; border: 1px solid #30363d; margin-bottom: 20px; }
    </style>
    """, unsafe_allow_html=True)

# --- FUNCIONES DE SERVICIO ---
def get_history():
    try:
        response = requests.get(f"{BACKEND_URL}/api/v1/history")
        return response.json() if response.status_code == 200 else []
    except:
        return []

# --- SIDEBAR ---
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/2864/2864448.png", width=100)
    st.title("Sentinel OS")
    st.caption("v4.0.0 Enterprise Edition")
    st.divider()
    nv_key = st.text_input("NVIDIA API Key", type="password")
    st.divider()
    st.info(f"🟢 **Backend Node:** {BACKEND_URL}")
    st.success("📡 **Database Status:** Online")

# --- UI PRINCIPAL ---
tab_analysis, tab_history = st.tabs(["🔬 Análisis en Tiempo Real", "📊 Historial Epidemiológico"])

# --- PESTAÑA 1: ANÁLISIS ---
with tab_analysis:
    st.title("🛡️ Diagnóstico de Precisión")
    col_left, col_right = st.columns([1, 1.5], gap="large")

    with col_left:
        with st.form("pipeline_form"):
            st.markdown("### 🧬 Ingesta Genómica")
            sample_name = st.text_input("ID de Muestra / Paciente", placeholder="Ej: PAC-001-CAN")
            hospital_sector = st.selectbox("Sector del Hospital", ["UCI Adultos", "UCI Neonatal", "Emergencia", "Quemados", "Hospitalización"])
            file = st.file_uploader("Subir Archivo .FASTA", type=["fasta", "fa"])
            submit = st.form_submit_button("EJECUTAR ANÁLISIS GENÓMICO")

        if submit:
            if file and nv_key:
                with st.spinner("Procesando en Backend y NVIDIA Cloud..."):
                    # Leer secuencia
                    stringio = StringIO(file.getvalue().decode("utf-8"))
                    record = list(SeqIO.parse(stringio, "fasta"))[0]
                    
                    # Llamada a la API Profesional
                    payload = {
                        "sample_name": sample_name,
                        "hospital_sector": hospital_sector,
                        "sequence": str(record.seq),
                        "api_key": nv_key
                    }
                    res = requests.post(f"{BACKEND_URL}/api/v1/analyze", json=payload)
                    
                    if res.status_code == 200:
                        st.session_state.last_analysis = res.json()
                        st.balloons()
                    else:
                        st.error("Error en la conexión con el servidor de inferencia.")
            else:
                st.error("⚠️ Falta el archivo o la clave de NVIDIA.")

    with col_right:
        if "last_analysis" in st.session_state:
            data = st.session_state.last_analysis
            st.markdown(f"###  Reporte para: `{data['sample_name']}`")
            
            m1, m2, m3 = st.columns(3)
            m1.metric("Índice de Riesgo", f"{data['risk_score']}%", delta="CRÍTICO" if data['risk_score'] > 40 else "ESTABLE")
            m2.metric("Confianza IA", f"{data['ia_confidence']*100:.2f}%")
            m3.metric("Bases de ADN", f"{len(data['sequence'])} bp")

            if "blaOXA-51" in data['detected_genes']:
                st.success("✅ **Especie Confirmada:** *Acinetobacter baumannii* detectado (blaOXA-51).")

            st.markdown("<div class='report-card'>", unsafe_allow_html=True)
            st.write("**Marcadores de Resistencia Identificados:**")
            st.code(data['detected_genes'] if data['detected_genes'] else "No se detectaron genes de resistencia.")
            st.write("**Sugerencia Clínica:**")
            st.info(data['clinical_suggestion'])
            st.markdown("</div>", unsafe_allow_html=True)

            # Generación de Reportes
            df_export = pd.DataFrame([data])
            csv = df_export.to_csv(index=False).encode('utf-8')
            
            def generate_pdf_report(report_data):
                pdf = FPDF()
                pdf.add_page()
                
                # Diseño
                if os.path.exists(LOGO_PATH):
                    pdf.image(LOGO_PATH, x=10, y=8, w=25)
                    pdf.set_x(40)
                
                pdf.set_font('helvetica', 'B', 18)
                pdf.set_text_color(118, 185, 0) # NVIDIA Green
                pdf.cell(0, 15, "SENTINEL OS v4.0 - REPORTE CLINICO", align='C', new_x="LMARGIN", new_y="NEXT")
                pdf.ln(5)
                
                pdf.set_text_color(0, 0, 0)
                # Datos Generales
                pdf.set_font('helvetica', 'B', 12)
                pdf.cell(0, 8, f"Identificador: {report_data['sample_name']}", new_x="LMARGIN", new_y="NEXT")
                pdf.cell(0, 8, f"Sector Hospitalario: {report_data['hospital_sector']}", new_x="LMARGIN", new_y="NEXT")
                pdf.set_font('helvetica', '', 10)
                pdf.cell(0, 6, f"Fecha de Analisis: {datetime.now().strftime('%Y-%m-%d %H:%M')}", new_x="LMARGIN", new_y="NEXT")
                pdf.ln(5)
                
                # Cuadro de Métricas
                pdf.set_fill_color(240, 240, 240)
                pdf.set_font('helvetica', 'B', 11)
                pdf.cell(60, 10, "Indice de Riesgo", border=1, align='C', fill=True)
                pdf.cell(60, 10, "Confianza de IA", border=1, align='C', fill=True)
                pdf.cell(60, 10, "Base de ADN (bp)", border=1, align='C', fill=True, new_x="LMARGIN", new_y="NEXT")
                
                pdf.set_font('helvetica', '', 11)
                riesgo = f"{report_data['risk_score']}%"
                if report_data['risk_score'] > 40:
                    pdf.set_text_color(200, 0, 0)
                    riesgo += " (ALTO RIESGO)"
                else:
                    pdf.set_text_color(0, 100, 0)
                    riesgo += " (ESTABLE)"
                
                pdf.cell(60, 10, riesgo, border=1, align='C')
                pdf.set_text_color(0, 0, 0)
                pdf.cell(60, 10, f"{report_data['ia_confidence']*100:.2f}%", border=1, align='C')
                pdf.cell(60, 10, f"{len(report_data['sequence'])} bp", border=1, align='C', new_x="LMARGIN", new_y="NEXT")
                pdf.ln(10)
                
                # Hallazgos
                pdf.set_font('helvetica', 'B', 12)
                pdf.cell(0, 8, "Hallazgos de Resistencia Genomica:", new_x="LMARGIN", new_y="NEXT")
                pdf.set_font('helvetica', 'I', 11)
                genes = report_data['detected_genes'] if report_data['detected_genes'] else "No detectado."
                pdf.multi_cell(0, 8, genes)
                pdf.ln(5)

                # Sugerencia Clínica
                pdf.set_fill_color(230, 240, 255)
                pdf.set_font('helvetica', 'B', 12)
                pdf.cell(0, 10, "ORIENTACION CLINICA SUGERIDA:", border='T', fill=True, new_x="LMARGIN", new_y="NEXT")
                pdf.set_font('helvetica', '', 11)
                pdf.multi_cell(0, 8, report_data['clinical_suggestion'], border='B')
                pdf.ln(15)
                
                # Descargo de Responsabilidad
                pdf.set_font('helvetica', 'I', 8)
                pdf.set_text_color(120, 120, 120)
                disclaimer = "Este documento es una herramienta de apoyo a la investigacion epidemiologica generada por Sentinel OS (IA: NVIDIA Evo2). Todo resultado debe ser corroborado mediante pruebas microbiologicas convencionales (Antibiograma)."
                pdf.multi_cell(0, 5, disclaimer, align='C')
                
                return bytes(pdf.output())

            pdf_bytes = generate_pdf_report(data)

            dcol1, dcol2 = st.columns(2)
            dcol1.download_button("📥 Reporte CSV", csv, f"report_{data['sample_name']}.csv", "text/csv", width="stretch")
            dcol2.download_button("🖨️ Reporte PDF Clinico", pdf_bytes, f"report_{data['sample_name']}.pdf", "application/pdf", width="stretch")
            
            # Visualización 3D Dinámica
            if "OXA-23" in data['detected_genes']:
                pdb_code = "4JF4"
            elif "NDM-1" in data['detected_genes']:
                pdb_code = "3I0W"
            else:
                pdb_code = "1L2Y"
            
            st.divider()
            st.markdown(f"### 🧪 Modelado Proteómico ({pdb_code})")
            view = py3Dmol.view(query=f'pdb:{pdb_code}')
            view.setStyle({'cartoon': {'color': 'spectrum'}})
            view.addSurface(py3Dmol.VDW, {'opacity': 0.3, 'color': 'white'})
            view.spin(True)
            showmol(view, height=400, width=800)
        else:
            st.info("Cargue una muestra para generar el diagnóstico.")

# --- PESTAÑA 2: HISTORIAL ---
with tab_history:
    st.title("📊 Vigilancia Epidemiológica - Cañete")
    history_data = get_history()
    
    if history_data:
        df_history = pd.DataFrame(history_data)
        
        # Dashboard de Tendencias
        st.markdown("### 📈 Tendencia de Riesgo en Muestras Recientes")
        st.line_chart(df_history.set_index('created_at')['risk_score'])
        
        # Tabla Detallada
        st.markdown("### 📋 Registro Histórico Completo")
        st.dataframe(df_history[['id', 'sample_name', 'hospital_sector', 'risk_score', 'detected_genes', 'clinical_suggestion', 'created_at']], width="stretch")
        
        # Estadísticas Rápidas
        c1, c2 = st.columns(2)
        avg_risk = df_history['risk_score'].mean()
        c1.metric("Riesgo Promedio Regional", f"{avg_risk:.1f}%")
        c2.metric("Total Muestras Analizadas", len(df_history))
    else:
        st.warning("No hay registros en la base de datos central.")
