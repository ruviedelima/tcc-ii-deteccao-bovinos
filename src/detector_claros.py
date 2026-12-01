"""Variante experimental de regiões claras; não usa pontos humanos."""
from dataclasses import dataclass
import json
from pathlib import Path
import cv2
import numpy as np
from detector_classico import Configuracao, limpar_mascara, extrair_candidatos


@dataclass
class ConfiguracaoClaros(Configuracao):
    reconstruir_regioes: bool = True
    preencher_buracos: bool = True

    def validar(self):
        super().validar()
        if type(self.reconstruir_regioes) is not bool or type(self.preencher_buracos) is not bool:
            raise ValueError('Opções de reconstrução/preenchimento devem ser booleanas.')
        return self


def carregar_configuracao(caminho):
    dados = json.loads(Path(caminho).read_text(encoding='utf-8-sig'))
    if not isinstance(dados,dict): raise ValueError('Configuração deve ser um objeto.')
    try: return ConfiguracaoClaros(**dados).validar()
    except TypeError as erro: raise ValueError(str(erro)) from erro


def preencher(mascara):
    """Preenche apenas fundo enclausurado; a borda adicionada protege objetos na borda."""
    ampliada = cv2.copyMakeBorder(mascara,1,1,1,1,cv2.BORDER_CONSTANT,value=0)
    inundada = ampliada.copy()
    cv2.floodFill(inundada,None,(0,0),255)
    return cv2.bitwise_or(ampliada,cv2.bitwise_not(inundada))[1:-1,1:-1]


def segmentar_claros(rgb, config):
    suave = cv2.GaussianBlur(rgb,(config.suavizacao_px,)*2,0)
    hsv = cv2.cvtColor(suave,cv2.COLOR_RGB2HSV)
    cinza = cv2.cvtColor(suave,cv2.COLOR_RGB2GRAY)
    fundo = cv2.GaussianBlur(cinza,(config.fundo_px,)*2,0)
    contraste = cinza.astype(np.int16)-fundo.astype(np.int16)
    cor = np.zeros(rgb.shape[:2],np.uint8)
    for faixa in config.intervalos_hsv:
        cor |= cv2.inRange(hsv,np.array(faixa['min'],np.uint8),np.array(faixa['max'],np.uint8))
    sementes = (cor>0)&(contraste>=config.contraste_min)
    if not config.reconstruir_regioes:
        return sementes.astype(np.uint8)*255
    n,rotulos = cv2.connectedComponents(cor,connectivity=8)
    manter = np.zeros(n,dtype=bool)
    manter[np.unique(rotulos[sementes])] = True
    manter[0] = False
    return manter[rotulos].astype(np.uint8)*255


def detectar(rgb, config):
    config.validar()
    if not isinstance(rgb,np.ndarray) or rgb.dtype!=np.uint8 or rgb.ndim!=3 or rgb.shape[2]!=3 or min(rgb.shape[:2])<1:
        raise ValueError('Imagem RGB uint8 não vazia requerida.')
    segmentacao = segmentar_claros(rgb,config)
    limpa = limpar_mascara(segmentacao,config)
    if config.preencher_buracos: limpa = preencher(limpa)
    return segmentacao,limpa,extrair_candidatos(limpa,config)
