"""Pós-filtro determinístico da v1; não lê anotações nem métricas."""
import math
import cv2
import numpy as np
from detector_claros import detectar as detectar_v1


def raio_interno(componente):
    if componente.ndim != 2 or not np.any(componente):
        raise ValueError('Componente bidimensional não vazio requerido.')
    # Fundo explícito também nas regiões que tocam a borda da fotografia.
    binaria = np.pad((componente > 0).astype(np.uint8), 1)
    return float(cv2.distanceTransform(binaria, cv2.DIST_L2, cv2.DIST_MASK_PRECISE).max())


def filtrar(mascara, candidatos, comprimento_min_px=25, raio_interno_min_px=5):
    for valor in (comprimento_min_px, raio_interno_min_px):
        if isinstance(valor, bool) or not isinstance(valor, (int,float)) or not math.isfinite(valor) or valor <= 0:
            raise ValueError('Limites devem ser positivos e finitos.')
    _, rotulos, stats, _ = cv2.connectedComponentsWithStats(mascara, connectivity=8)
    lookup = {tuple(map(int, s)): i for i,s in enumerate(stats) if i}
    aceitos, auditoria = [], []
    for c in candidatos:
        x,y,w,h,a = [int(c[k]) for k in ('caixa_x','caixa_y','largura_px','altura_px','area_px')]
        chave = (x,y,w,h,a)
        if chave not in lookup: raise ValueError('Candidato não corresponde à máscara.')
        rotulo = lookup[chave]
        raio = raio_interno(rotulos[y:y+h,x:x+w] == rotulo)
        comprimento = max(w,h)
        motivos = []
        if comprimento < comprimento_min_px: motivos.append('comprimento_abaixo_minimo')
        if raio < raio_interno_min_px: motivos.append('raio_interno_abaixo_minimo')
        if not motivos: aceitos.append(dict(c))
        auditoria.append(dict(**c, comprimento_px=comprimento, raio_interno_px=raio,
            comprimento_min_px=comprimento_min_px, raio_interno_min_px=raio_interno_min_px,
            mantido=not motivos, motivo=';'.join(motivos), rotulo=rotulo))
    return aceitos, auditoria


def detectar(rgb, configuracao_v1, comprimento_min_px=25, raio_interno_min_px=5):
    segmentacao, morfologia, candidatos = detectar_v1(rgb, configuracao_v1)
    aceitos, auditoria = filtrar(morfologia, candidatos, comprimento_min_px, raio_interno_min_px)
    return segmentacao, morfologia, aceitos, auditoria
