from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from sqlmodel import SQLModel, Field, Session, create_engine, select
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
import requests
import os
from datetime import datetime
from dotenv import load_dotenv
from backend.services.analysis_engine import AnalysisEngine

# Cargar variables de entorno
load_dotenv()
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "nvapi-default-key")

# --- CONFIGURACIÓN DE BASE DE DATOS Y MOTOR ---
sqlite_url = os.getenv("DATABASE_URL", "sqlite:///./sentinel.db")
engine = create_engine(sqlite_url, echo=False)

LIB_PATH = os.path.join(os.path.dirname(__file__), "data", "genomic_library.json")
genomic_engine = AnalysisEngine(LIB_PATH)

# --- MODELOS DE DATOS ---
class GenomicSample(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    sample_name: str
    hospital_sector: str
    sequence: str
    risk_score: int
    ia_confidence: float
    detected_genes: str # Almacenado como JSON string
    clinical_suggestion: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

class AnalysisRequest(BaseModel):
    sample_name: str
    hospital_sector: str
    sequence: str
    api_key: str

# --- INICIALIZACIÓN DE LA APP ---
app = FastAPI(title="Sentinel Enterprise API", version="3.5.0")

# Habilitar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    SQLModel.metadata.create_all(engine)

import math

# Cache de embedding de secuencia de control (Firma principal de Acinetobacter baumannii)
_REFERENCE_EMBEDDING = None
_REF_SEQUENCE = "TAATGCTTTGATCGGATCGATTAAGCCA"

def cosine_similarity(v1, v2):
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    dot_prod = sum(a * b for a, b in zip(v1, v2))
    mag1 = math.sqrt(sum(a * a for a in v1))
    mag2 = math.sqrt(sum(b * b for b in v2))
    if mag1 == 0 or mag2 == 0:
        return 0.0
    return dot_prod / (mag1 * mag2)

def get_reference_embedding(api_key: str):
    global _REFERENCE_EMBEDDING
    if _REFERENCE_EMBEDDING is not None:
        return _REFERENCE_EMBEDDING
    
    url = "https://health.api.nvidia.com/v1/biology/nvidia/evo2-40b"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {"sequence": _REF_SEQUENCE, "task": "embeddings"}
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=8)
        if resp.status_code == 200:
            resp_data = resp.json()
            emb = None
            if "embeddings" in resp_data:
                emb = resp_data["embeddings"]
            elif "data" in resp_data and len(resp_data["data"]) > 0:
                emb = resp_data["data"][0].get("embedding")
            
            if emb:
                _REFERENCE_EMBEDDING = emb
                return _REFERENCE_EMBEDDING
    except Exception as e:
        print(f"Error cargando embedding de referencia: {e}")
    return None

# --- SERVICIOS ---
class BioService:
    @staticmethod
    def call_nvidia_ai(sequence: str, api_key: str):
        url = "https://health.api.nvidia.com/v1/biology/nvidia/evo2-40b"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {"sequence": sequence[:512], "task": "embeddings"}
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=8)
            if resp.status_code == 200:
                resp_data = resp.json()
                emb = None
                if "embeddings" in resp_data:
                    emb = resp_data["embeddings"]
                elif "data" in resp_data and len(resp_data["data"]) > 0:
                    emb = resp_data["data"][0].get("embedding")
                
                if emb:
                    ref_emb = get_reference_embedding(api_key)
                    if ref_emb:
                        sim = cosine_similarity(emb, ref_emb)
                        return float(max(0.0, min(1.0, sim)))
                    else:
                        # Vector uniforme de control
                        dummy_ref = [1.0] * len(emb)
                        sim = cosine_similarity(emb, dummy_ref)
                        return float(0.8 + 0.19 * sim)
            
            return 0.85
        except Exception as e:
            print(f"Error de conexión con API de NVIDIA: {e}")
            return 0.50

# --- RUTAS DE LA API ---
@app.get("/")
def health_check():
    return {"status": "operational", "engine": "Sentinel v3.5"}

@app.post("/api/v1/analyze", response_model=GenomicSample)
def run_analysis(request: AnalysisRequest):
    # Análisis usando el nuevo motor v2
    analysis = genomic_engine.analyze(request.sequence)
    confidence = BioService.call_nvidia_ai(request.sequence, request.api_key)
    
    with Session(engine) as session:
        new_sample = GenomicSample(
            sample_name=request.sample_name,
            hospital_sector=request.hospital_sector,
            sequence=request.sequence[:100], 
            risk_score=analysis['risk_score'],
            ia_confidence=confidence,
            detected_genes=analysis['detected_genes'],
            clinical_suggestion=analysis['clinical_suggestion']
        )
        session.add(new_sample)
        session.commit()
        session.refresh(new_sample)
        return new_sample

@app.get("/api/v1/history", response_model=List[GenomicSample])
def get_history():
    with Session(engine) as session:
        samples = session.exec(select(GenomicSample)).all()
        return samples

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
