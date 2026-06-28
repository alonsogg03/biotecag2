import sys
import os

# Añadir el directorio actual al path para importar backend
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.services.analysis_engine import AnalysisEngine

def test_engine():
    lib_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend', 'data', 'genomic_library.json'))
    engine = AnalysisEngine(lib_path)
    
    # Caso 1: Acinetobacter con OXA-23
    seq1 = "ATGAATAAATATTTC" # blaOXA-23 signature
    res1 = engine.analyze(seq1)
    print(f"Test 1 (OXA-23 Only): Risk {res1['risk_score']}%, Genes: {res1['detected_genes']}")
    
    # Caso 2: Acinetobacter baumannii Confirmado con Colistina y Virulencia
    seq2 = "TAATGCTTTGATCG TACCAGATTATCGGT GCTGGTGTTAGTTAC" 
    res2 = engine.analyze(seq2)
    print(f"Test 2 (Full MDR): Risk {res2['risk_score']}%, Genes: {res2['detected_genes']}")
    print(f"Is Acinetobacter? {res2['is_acinetobacter']}")
    
    # Caso 3: Secuencia con mutación de un solo nucleótido (SNP A -> C) en blaOXA-23
    # Firma original: ATGAATAAATATTTC
    # Firma mutada:   ATGAATACATATTTC  (posición 8 cambiada de A a C)
    seq3 = "ATGAATACATATTTC"
    res3 = engine.analyze(seq3)
    print(f"Test 3 (Mutated blaOXA-23): Risk {res3['risk_score']}%, Genes: {res3['detected_genes']}")
    
    assert res1['risk_score'] == 45
    assert res2['risk_score'] == 100 # 0 + 85 + 15 = 100
    assert res2['is_acinetobacter'] == True
    assert res3['risk_score'] == 45 # Debe detectarse debido al alineamiento aproximado (similitud > 85%)
    print("Verification Successful!")

if __name__ == "__main__":
    test_engine()
