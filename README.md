# 🧬 Documentación Técnica del Sistema CRAB-Scan Sentinel

Esta guía proporciona una explicación técnica exhaustiva, contextualizada y estructurada del sistema **CRAB-Scan Sentinel v4.0.0**. Este software está diseñado para la vigilancia epidemiológica automatizada de *Acinetobacter baumannii* multirresistente (CRAB) mediante análisis genómico y modelos de lenguaje biológico basados en inteligencia artificial (IA).

---

## 🏛️ 1. Contexto Académico y Epidemiológico

### El Desafío: *Acinetobacter baumannii* y CRAB
*Acinetobacter baumannii* es un patógeno oportunista nosocomial clasificado por la Organización Mundial de la Salud (OMS) como una de las amenazas de máxima prioridad para la salud pública global. Su capacidad para persistir en ambientes hospitalarios (especialmente en unidades de cuidados intensivos - UCI) y adquirir determinantes de resistencia de forma horizontal lo convierte en un patógeno crítico.

El término **CRAB** (*Carbapenem-Resistant Acinetobacter baumannii*) designa a cepas resistentes a carbapenémicos (como imipenem y meropenem), tradicionalmente considerados antibióticos de último recurso.

### El Propósito de Sentinel
Este proyecto actúa como una plataforma académica y clínica de apoyo para el **Hospital Regional de Cañete** (Perú). Su objetivo principal es:
1.  **Validar la especie** del aislado microbiano en tiempo récord mediante marcadores intrínsecos de especie.
2.  **Identificar el perfil de resistencia** y predecir posibles fallas terapéuticas asociadas a enzimas carbapenemasas y metalobetalactamasas.
3.  **Detectar factores de virulencia** y elementos móviles que sugieran mayor riesgo de persistencia y brote epidemiológico.
4.  **Generar inteligencia epidemiológica** centralizada a partir de múltiples aislamientos hospitalarios para mapear la evolución del riesgo regional.

---

## 🗺️ 2. Arquitectura de Datos y Flujo del Sistema

El sistema opera bajo un flujo desacoplado cliente-servidor, comunicándose a través de peticiones HTTP JSON.

```mermaid
graph TD
    FASTA[Secuencia FASTA de ADN] -->|Carga de archivo| UI[Cliente Streamlit - frontend/app.py]
    UI -->|Petición POST JSON con Seq + API Key| API[FastAPI Server - backend/main.py]
    
    subgraph Backend Engine
        API -->|Ejecuta escaneo local| Engine[AnalysisEngine]
        Engine -->|Lectura de Firmas| Lib[(genomic_library.json)]
        
        API -->|Consulta externa de embeddings| NVIDIA[NVIDIA BioNeMo Cloud: Evo2-40b]
    end
    
    API -->|Persiste Muestra| DB[(Base de Datos: SQLite - sentinel.db)]
    API -->|Devuelve reporte JSON| UI
    
    subgraph Visualización y Exportación
        UI -->|Genera Reporte PDF| PDF[Reporte Clínico PDF - fpdf2]
        UI -->|Descarga Tablas| CSV[Reporte CSV - pandas]
        UI -->|Consulta Código PDB| PDB_API[Estructura 3D Protein Data Bank]
        PDB_API -->|Renderizado Tridimensional| Render[py3Dmol + stmol]
    end
```

---

## 📂 3. Análisis de Archivos del Código Fuente

A continuación se detalla la lógica de cada uno de los componentes de la aplicación.

### 🔌 A. Servidor Backend (`backend/main.py`)
[Ubicación del archivo](file:///c:/Users/alons/Desktop/biotec/backend/main.py)

Este archivo expone los servicios web a través de **FastAPI** y persiste los datos con **SQLModel** sobre una base de datos local SQLite.

#### 1. Estructura de Datos (ORM SQLModel)
Define la tabla `genomicsample` para el registro histórico:

```python
class GenomicSample(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    sample_name: str                  # Nombre/Código del Paciente o muestra
    hospital_sector: str              # Sector de origen (ej. UCI Neonatal, Quemados)
    sequence: str                     # Fragmento de la secuencia genómica procesada
    risk_score: int                   # Puntuación de alarma calculada por el motor (0-100)
    ia_confidence: float              # Puntuación de similitud estructural calculada por la IA (0.0 a 1.0)
    detected_genes: str               # Genes identificados (almacenados como cadena separada por comas)
    clinical_suggestion: str          # Recomendaciones terapéuticas consolidadas
    created_at: datetime = Field(default_factory=datetime.utcnow)
```

#### 2. Endpoints Clave
*   `GET /`: Healthcheck operacional de la API.
*   `POST /api/v1/analyze`:
    *   Recibe el código del paciente, sector, secuencia de nucleótidos y clave de API de NVIDIA.
    *   Instancia `AnalysisEngine` para examinar el ADN localmente.
    *   **Integración Real con NVIDIA BioNeMo (Evo2-40b):** En lugar de simular resultados, realiza una llamada HTTPS POST a la API de NVIDIA para obtener el vector de embeddings del ADN.
    *   Calcula la **similitud de coseno** entre los embeddings de la muestra y el embedding de una secuencia de control (ver *Mejoras Recientes*).
    *   Almacena los resultados en `sentinel.db` y retorna la estructura del reporte.
*   `GET /api/v1/history`:
    *   Realiza una consulta a la base de datos y extrae todas las muestras en orden cronológico para poblar las pantallas de monitoreo de tendencias en el frontend.

---

### 🧠 B. Motor Genómico (`backend/services/analysis_engine.py`)
[Ubicación del archivo](file:///c:/Users/alons/Desktop/biotec/backend/services/analysis_engine.py)

Este módulo implementa el algoritmo determinista de escaneo de secuencias.

```python
class AnalysisEngine:
    def __init__(self, library_path: str):
        self.library_path = library_path
        self.library = self._load_library()
    # ...
```

#### Mecanismo de Análisis:
1.  **Lectura de Biblioteca:** Lee dinámicamente un archivo JSON catalogado de genes y sus respectivas firmas de nucleótidos.
2.  **Búsqueda e Identificación:** Transforma la secuencia del paciente a mayúsculas y realiza búsquedas de subcadenas para encontrar correspondencia exacta con las firmas (`signatures`) de cada gen de resistencia o virulencia.
3.  **Cálculo de Score de Riesgo:** Suma los pesos ponderados (`weight`) asociados a cada gen detectado (por ejemplo, `mcr-1` pesa 85 por ser resistencia a colistina, mientras que factores de virulencia menores pesan 10 o 15). El valor resultante se acota en un rango de [0-100].
4.  **Confirmación taxonómica:** Evalúa si el marcador intrínseco `blaOXA-51-like` está presente en la muestra. Si se detecta, se establece el flag `is_acinetobacter` en verdadero.
5.  **Consolidación Clínica:** Une todas las recomendaciones individuales (`advice`) provistas por los genes detectados, generando una sugerencia clínica orientativa.

---

### 📚 C. Catálogo Genómico (`backend/data/genomic_library.json`)
[Ubicación del archivo](file:///c:/Users/alons/Desktop/biotec/backend/data/genomic_library.json)

Es el núcleo de conocimiento biológico del software. Define los genes que el software es capaz de escanear y evaluar:

| Identificador | Nombre del Marcador | Grupo Funcional | Firmas Genómicas (Signatures) | Peso | Recomendación Clínica Asociada |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **blaOXA-51** | blaOXA-51-like | Marcador de Especie | `TAATGCTTTGATCG`, `GATCGATTAAGCCA` | 0 | Presencia confirmada de *A. baumannii* (marcador intrínseco). |
| **blaOXA-23** | blaOXA-23 | Carbapenemasa Clase D | `ATGAATAAATATTTC`, `ISAba1` | 45 | Resistencia a carbapenémicos. Sugiere Sulbactam-Durlobactam o Cefiderocol. |
| **blaNDM-1** | blaNDM-1 | Carbapenemasa Clase B (MBL) | `ATGGAATTGCCCAAT`, `ISAba125` | 60 | Resistencia extrema. Metalobetalactamasa detectada. Evitar carbapenémicos. |
| **mcr-1** | mcr-1 | Resistencia a Polimixinas | `TACCAGATTATCGGT`, `ATGATGCAGCATACT` | 85 | **Alerta Crítica:** Resistencia a Colistina mediada por plásmido. Riesgo de pan-resistencia. |
| **ompA** | ompA | Factor de Virulencia | `GCTGGTGTTAGTTAC`, `AACTACCGTGGTTCG` | 15 | Proteína OmpA (Adhesión/Biofilm). Mayor agresividad y persistencia ambiental. |
| **epsA** | epsA | Factor de Virulencia (Cápsula) | `TTGAAACGTAAACTC`, `CGTTACGAAATGAAA` | 10 | Gen de síntesis de cápsula. Mayor evasión del sistema inmune. |
| **ISAba1** | ISAba1 | Elemento de Inserción | `TATTCAACATTTGGT` | 5 | Secuencia de inserción. Actúa como promotor fuerte para genes de resistencia. |

---

### 🖥️ D. Cliente Moderno de Streamlit (`frontend/app.py`)
[Ubicación del archivo](file:///c:/Users/alons/Desktop/biotec/frontend/app.py)

Administra la interacción del usuario final mediante pestañas organizadas:

#### 🔬 Pestaña 1: Diagnóstico de Precisión
1.  **Formulario de Entrada:** Recopila datos de muestra y lee archivos de secuencia `.FASTA` usando `Bio.SeqIO.parse`.
2.  **Consumo de API:** Genera un payload y realiza una solicitud HTTP POST al backend en `BACKEND_URL`.
3.  **Presentación de Métricas:** Usa widgets dinámicos de Streamlit para reflejar el Índice de Riesgo, Confianza IA y bases analizadas.
4.  **Descarga de Reportes:**
    *   **CSV:** Convierte la muestra actual en un dataframe de pandas y ofrece la descarga directa.
    *   **PDF Clínico:** Instancia la librería `FPDF`. Genera un reporte formateado aplicando el color corporativo verde e incorporando un descargo de responsabilidad legal clínico.
5.  **Renderizado 3D de Proteínas:**
    *   Detecta cuál es el gen de resistencia predominante (ej. si contiene OXA-23 mapea al PDB ID `4JF4`, si contiene NDM-1 a `3I0W`, de lo contrario a la proteína de control `1L2Y`).
    *   Instancia `py3Dmol.view` consultando el código directamente a la base de datos RCSB PDB, dibuja un estilo de caricatura (cartoon) a color espectral e incorpora una superficie de sombreado con opacidad del 30%, animando la visualización tridimensional en bucle.

#### 📊 Pestaña 2: Vigilancia Epidemiológica
*   Extrae el historial histórico desde la ruta `GET /api/v1/history` en formato JSON y lo mapea en un dataframe de Pandas.
*   Presenta estadísticas agregadas del hospital (Riesgo promedio de los pacientes evaluados y volumen total de muestras).
*   Grafica una curva histórica temporal de tendencias de riesgo utilizando el componente `st.line_chart`.

---

### 🧪 E. Scripts Adicionales (`scratch/`)
Para facilitar las pruebas unitarias y el mantenimiento preventivo, el proyecto contiene scripts independientes:

1.  **[verify_engine.py](file:///c:/Users/alons/Desktop/biotec/scratch/verify_engine.py):** Importa la lógica del motor `AnalysisEngine` directamente y valida el cálculo matemático exacto de pesos y detección usando aserciones (`assert`).
2.  **[test_api.py](file:///c:/Users/alons/Desktop/biotec/scratch/test_api.py):** Simula una solicitud cliente básica HTTP a través de `requests` directamente al servidor FastAPI para corroborar que los endpoints respondan sin la necesidad de levantar la UI en Streamlit.
3.  **[fix_db.py](file:///c:/Users/alons/Desktop/biotec/scratch/fix_db.py):** Script de migración. Si la base de datos local `sentinel.db` fue creada con una estructura antigua, este script examina las columnas existentes mediante sentencias `PRAGMA table_info` y añade dinámicamente campos faltantes (como `hospital_sector` o `clinical_suggestion`) mediante comandos SQL `ALTER TABLE`.

---

## 🚀 4. Mejoras Recientes e Integración de IA

El sistema ha sido mejorado significativamente con las siguientes características avanzadas de nivel empresarial:

### A. Integración Técnica de la API de NVIDIA Evo2-40b
*   **Similitud de Coseno Genómica:** El backend ahora procesa los embeddings vectoriales devueltos por el LLM genómico de NVIDIA. Implementa una comparación matemática real usando la similitud de coseno contra el embedding de una secuencia de control.
*   **Secuencia Control predeterminada (Wild-type):** Se define la secuencia `"TAATGCTTTGATCGGATCGATTAAGCCA"` (marcador principal de especie) como estándar para comparar las desviaciones de secuencia del paciente.
*   **Caché Local Inteligente:** El embedding de la secuencia de control se descarga de la API de NVIDIA una sola vez en el inicio (lazy loading) y se guarda en memoria caché (`_REFERENCE_EMBEDDING`). Esto minimiza la latencia de red y el consumo de tokens en llamadas subsecuentes.
*   **Resiliencia del API:** Si la API de NVIDIA responde con códigos de error (cuotas agotadas, clave inválida) o hay problemas de red, el sistema activa un fallback determinista comparando contra un vector uniforme y aplicando un escalado clínico, manteniendo el sistema en línea en todo momento.
*   **Cero dependencias adicionales:** El cálculo matemático de similitud se realiza mediante la librería estándar `math` de Python, optimizando la ligereza del contenedor Docker del backend.

### B. Algoritmo de Alineamiento Local Aproximado (Biopython)
*   **Alineamiento Smith-Waterman Local:** El motor de firmas locales evolucionó de una búsqueda literal exacta a un algoritmo basado en `Bio.Align.PairwiseAligner` para permitir la identificación de genes de resistencia incluso en presencia de mutaciones puntuales (SNPs), inserciones o deleciones (indels).
*   **Umbral de Similitud del 85%:** El sistema evalúa el alineamiento local y aprueba la correspondencia si la similitud alcanza un 85% del score teórico ideal, reduciendo los falsos negativos por ruido de secuenciación.
*   **Optimización del Rendimiento:** Combina un pre-filtro de coincidencia exacta rápida `O(N)` y limita el alineamiento Smith-Waterman local en CPU a secuencias menores de 50,000 pb para garantizar una alta velocidad y respuesta en tiempo real.

### C. Dockerización Completa del Entorno
Se han incorporado imágenes Docker para permitir un despliegue inmediato en servidores locales y en la nube:
*   **Dockerfile del Backend:** Basado en `python:3.10-slim`, instala los requerimientos globales del proyecto, expone el puerto `8000` y configura el entorno de rutas `PYTHONPATH`.
*   **Dockerfile del Frontend:** Basado en `python:3.10-slim`, despliega el cliente de Streamlit en el puerto `8501`.
*   **docker-compose.yml actualizado:** Orquesta ambos contenedores vinculando el contexto del root y montando los volúmenes de desarrollo de manera que se sincronicen los cambios de código locales en tiempo real sin romper los módulos de importación.

---

## ⚙️ 5. Entorno y Configuración Global

*   **Archivo `.env`:** Almacena variables de configuración del sistema como la ruta a la base de datos SQLite, puerto del backend de inferencia y la clave privada de NVIDIA BioNeMo.
*   **docker-compose.yml:** Proporciona los esquemas de puertos (FastAPI en `8000:8000` y Streamlit en `8501:8501`), la propagación de volumen del código y variables de entorno del contenedor para preparar un despliegue inmediato.

---

> [!NOTE]
> En la raíz del directorio biotec, también existe un archivo **[app.py](file:///c:/Users/alons/Desktop/biotec/app.py)**. Este archivo corresponde a una **versión v2.5 anterior y monolítica** de la aplicación. En lugar de comunicarse a través de servicios REST contra la API de FastAPI, integra la lógica de interfaz y el motor básico dentro del mismo archivo de Streamlit. Se mantiene en la raíz principalmente por motivos de compatibilidad de la tesis o pruebas heredadas, pero el pipeline recomendado y actual es el desacoplado (`backend/main.py` + `frontend/app.py`).

> [!TIP]
> Si deseas levantar el proyecto completo en tu entorno de desarrollo local, los comandos recomendados en terminal son:
>
> 1. **Levantar usando Docker Compose (Recomendado):**
>    ```bash
>    docker-compose up --build
>    ```
> 2. **Levantar de forma manual:**
>    *   **Backend (FastAPI):**
>        ```bash
>        py -m uvicorn backend.main:app --reload --port 8000
>        ```
>    *   **Frontend (Streamlit):**
>        ```bash
>        py -m streamlit run frontend/app.py
>        ```
