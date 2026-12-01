"""Baseline clássico: candidatos por cor/contraste, morfologia e geometria.

Não lê anotações humanas. Parâmetros iniciais não calibrados em fotografias reais.
Coordenadas, kernels e áreas referem-se aos pixels originais, sem redimensionamento.
"""
from dataclasses import asdict, dataclass, field
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


@dataclass
class Configuracao:
    suavizacao_px: int = 3
    fundo_px: int = 51
    contraste_min: float = 12.0
    abertura_px: int = 3
    fechamento_px: int = 3
    area_min_px: int = 25
    area_max_px: int = 2500
    alongamento_max: float = 4.5
    ocupacao_min: float = 0.2
    intervalos_hsv: list = field(default_factory=lambda: [
        {'nome': 'claros', 'min': [0, 0, 150], 'max': [179, 90, 255]},
        {'nome': 'escuros', 'min': [0, 0, 0], 'max': [179, 200, 85]},
        {'nome': 'castanhos', 'min': [0, 50, 50], 'max': [25, 255, 210]},
    ])

    def validar(self):
        for nome in ('suavizacao_px', 'fundo_px', 'abertura_px', 'fechamento_px'):
            valor = getattr(self, nome)
            if type(valor) is not int or valor < 1 or valor % 2 != 1:
                raise ValueError(f'{nome} deve ser inteiro positivo ímpar (1 desativa a operação).')
        for nome in ('area_min_px', 'area_max_px'):
            if type(getattr(self, nome)) is not int or getattr(self, nome) < 1:
                raise ValueError(f'{nome} deve ser inteiro positivo.')
        for nome in ('contraste_min', 'alongamento_max', 'ocupacao_min'):
            valor = getattr(self, nome)
            if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
                raise ValueError(f'{nome} deve ser número finito.')
        if self.area_max_px < self.area_min_px or self.alongamento_max < 1:
            raise ValueError('Limites geométricos inconsistentes.')
        if not 0 <= self.ocupacao_min <= 1 or not 0 <= self.contraste_min <= 255:
            raise ValueError('Ocupação deve estar em [0,1] e contraste em [0,255].')
        if not isinstance(self.intervalos_hsv, list) or not self.intervalos_hsv:
            raise ValueError('Informe pelo menos um intervalo HSV.')
        for faixa in self.intervalos_hsv:
            if not isinstance(faixa, dict) or set(faixa) != {'nome', 'min', 'max'}:
                raise ValueError('Cada intervalo requer nome, min e max.')
            if not isinstance(faixa['nome'], str) or not faixa['nome'].strip():
                raise ValueError('Intervalo HSV sem nome.')
            for limite in ('min', 'max'):
                valores = faixa[limite]
                if not isinstance(valores, list) or len(valores) != 3:
                    raise ValueError('Limites HSV devem conter três inteiros.')
                if any(type(v) is not int or not 0 <= v <= m for v, m in zip(valores, (179, 255, 255))):
                    raise ValueError('HSV do OpenCV: H em [0,179], S/V em [0,255].')
            if any(a > b for a, b in zip(faixa['min'], faixa['max'])):
                raise ValueError('Intervalo HSV invertido; use dois intervalos para cruzar H=0.')
        return self

    def como_dict(self):
        return asdict(self)


def carregar_configuracao(caminho):
    dados = json.loads(Path(caminho).read_text(encoding='utf-8-sig'))
    if not isinstance(dados, dict):
        raise ValueError('Configuração deve ser um objeto JSON.')
    try:
        return Configuracao(**dados).validar()
    except TypeError as erro:
        raise ValueError(f'Campo de configuração desconhecido: {erro}') from erro


def ler_rgb(caminho):
    """Pillow mantém Unicode, quadro principal e orientação idênticos à GUI."""
    with Image.open(caminho) as imagem:
        imagem.seek(0)
        return np.array(imagem.convert('RGB'))


def segmentar(rgb, config):
    suavizada = cv2.GaussianBlur(rgb, (config.suavizacao_px,) * 2, 0)
    hsv = cv2.cvtColor(suavizada, cv2.COLOR_RGB2HSV)
    cinza = cv2.cvtColor(suavizada, cv2.COLOR_RGB2GRAY)
    fundo = cv2.GaussianBlur(cinza, (config.fundo_px,) * 2, 0)
    contraste = cv2.absdiff(cinza, fundo)
    cor = np.zeros(rgb.shape[:2], dtype=np.uint8)
    for faixa in config.intervalos_hsv:
        selecionada = cv2.inRange(hsv, np.array(faixa['min'], dtype=np.uint8),
                                  np.array(faixa['max'], dtype=np.uint8))
        cor = cv2.bitwise_or(cor, selecionada)
    return np.where((cor > 0) & (contraste >= config.contraste_min), 255, 0).astype(np.uint8)


def limpar_mascara(mascara, config):
    resultado = mascara.copy()
    for tamanho, operacao in ((config.abertura_px, cv2.MORPH_OPEN),
                              (config.fechamento_px, cv2.MORPH_CLOSE)):
        if tamanho > 1:
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (tamanho, tamanho))
            resultado = cv2.morphologyEx(resultado, operacao, kernel)
    return resultado


def extrair_candidatos(mascara, config):
    quantidade, _, estatisticas, centros = cv2.connectedComponentsWithStats(mascara, connectivity=8)
    candidatos = []
    for indice in range(1, quantidade):  # componente 0 é o fundo
        x, y, largura, altura, area = map(int, estatisticas[indice])
        alongamento = max(largura, altura) / min(largura, altura)
        ocupacao = area / (largura * altura)
        if not (config.area_min_px <= area <= config.area_max_px
                and alongamento <= config.alongamento_max and ocupacao >= config.ocupacao_min):
            continue
        cx, cy = map(float, centros[indice])
        candidatos.append(dict(x=cx, y=cy, area_px=area, caixa_x=x, caixa_y=y,
                               largura_px=largura, altura_px=altura,
                               alongamento=alongamento, ocupacao=ocupacao))
    candidatos.sort(key=lambda c: (c['y'], c['x']))
    for indice, candidato in enumerate(candidatos, 1):
        candidato['id_deteccao'] = f'D{indice:03d}'
    return candidatos


def detectar(rgb, config):
    config.validar()
    if not isinstance(rgb, np.ndarray) or rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3 or min(rgb.shape[:2]) < 1:
        raise ValueError('A imagem deve ser uma matriz RGB uint8 não vazia.')
    segmentacao = segmentar(rgb, config)
    morfologia = limpar_mascara(segmentacao, config)
    return segmentacao, morfologia, extrair_candidatos(morfologia, config)


def desenhar_deteccoes(rgb, candidatos):
    resultado = rgb.copy()
    for c in candidatos:
        x, y, w, h = (c[k] for k in ('caixa_x', 'caixa_y', 'largura_px', 'altura_px'))
        centro = (round(c['x']), round(c['y']))
        cv2.rectangle(resultado, (x, y), (x + w - 1, y + h - 1), (0, 0, 0), 5)
        cv2.rectangle(resultado, (x, y), (x + w - 1, y + h - 1), (255, 255, 0), 2)
        cv2.circle(resultado, centro, 5, (255, 0, 0), -1)
        posicao = (x, max(14, y - 6))
        for cor, espessura in [((0, 0, 0), 4), ((255, 255, 0), 1)]:
            cv2.putText(resultado, c['id_deteccao'], posicao, cv2.FONT_HERSHEY_SIMPLEX, .55, cor, espessura)
    cv2.putText(resultado, f'Candidatos: {len(candidatos)} (nao validados)', (15, 35),
                cv2.FONT_HERSHEY_SIMPLEX, .8, (0, 0, 0), 5)
    cv2.putText(resultado, f'Candidatos: {len(candidatos)} (nao validados)', (15, 35),
                cv2.FONT_HERSHEY_SIMPLEX, .8, (255, 255, 0), 2)
    return resultado
