import json
import os
from typing import List, Dict, Any
from Bio.Align import PairwiseAligner

class AnalysisEngine:
    def __init__(self, library_path: str):
        self.library_path = library_path
        self.library = self._load_library()
        
        # Configuración del alineador local aproximado (Smith-Waterman)
        self.aligner = PairwiseAligner()
        self.aligner.mode = 'local'
        self.aligner.match_score = 1.0
        self.aligner.mismatch_score = -1.0
        self.aligner.open_gap_score = -2.0
        self.aligner.extend_gap_score = -1.0

    def _load_library(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.library_path):
            return []
        with open(self.library_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def _is_approximate_match(self, sequence: str, signature: str) -> bool:
        signature = signature.upper()
        sig_len = len(signature)
        if sig_len == 0:
            return False
            
        # Coincidencia exacta rápida (O(N) pre-filtro)
        if signature in sequence:
            return True
            
        # Si la secuencia es manejable (< 50,000 pb), realizamos alineamiento local aproximado
        if len(sequence) < 50000:
            try:
                alignments = self.aligner.align(sequence, signature)
                if alignments:
                    best_alignment = alignments[0]
                    # Score máximo teórico es sig_len.
                    # Se permite un umbral del 85% de coincidencia (tolerancia a pequeños SNPs o gaps)
                    threshold = sig_len * 0.85
                    if best_alignment.score >= threshold:
                        return True
            except Exception:
                pass
        return False

    def analyze(self, sequence: str) -> Dict[str, Any]:
        sequence = sequence.upper()
        detected_features = []
        total_risk_score = 0
        clinical_insights = []
        
        # Escaneo de la secuencia por cada elemento de la biblioteca
        for item in self.library:
            found_signatures = []
            for sig in item['signatures']:
                if self._is_approximate_match(sequence, sig):
                    found_signatures.append(sig)
            
            if found_signatures:
                # El elemento fue detectado
                detected_features.append({
                    "id": item['id'],
                    "name": item['name'],
                    "group": item['group'],
                    "signatures_found": found_signatures
                })
                total_risk_score += item['weight']
                clinical_insights.append(item['advice'])

        # Normalización y Limpieza
        risk_score = min(total_risk_score, 100)
        
        # Determinar si es Acinetobacter baumannii
        is_acinetobacter = any(f['id'] == 'blaOXA-51' for f in detected_features)
        
        # Generar sugerencia final consolidada
        if not clinical_insights:
            final_suggestion = "No se detectaron genes de resistencia o virulencia críticos. Seguir protocolos estándar."
        else:
            final_suggestion = " | ".join(clinical_insights)

        return {
            "is_acinetobacter": is_acinetobacter,
            "risk_score": risk_score,
            "detected_genes": ", ".join([f['name'] for f in detected_features]),
            "detected_groups": list(set([f['group'] for f in detected_features])),
            "clinical_suggestion": final_suggestion,
            "details": detected_features
        }
