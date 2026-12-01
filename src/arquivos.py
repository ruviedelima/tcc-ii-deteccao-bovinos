"""Caminhos portáveis e leitura/escrita conservadora dos arquivos de controle."""
import csv
import hashlib
import io
import os
import re
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
IMAGENS = Path('dados/dataset_fotos_gado')
METADADOS = Path('dados/metadados')
ANOTACOES = Path('dados/anotações')
EXTENSOES = {'.jpg', '.jpeg', '.mpo', '.png', '.tif', '.tiff', '.bmp', '.webp'}
ALTITUDES = ['id_imagem', 'nome_arquivo', 'altitude_manual_m']
GROUND_TRUTH = ['id_imagem', 'id_bovino', 'x', 'y']


def sha256(caminho):
    with caminho.open('rb') as arquivo:
        return hashlib.file_digest(arquivo, 'sha256').hexdigest()


def descobrir(raiz):
    pasta = raiz / IMAGENS
    if not pasta.is_dir():
        raise ValueError(f'Diretório de imagens inexistente: {pasta}')
    arquivos = sorted((p for p in pasta.rglob('*') if p.is_file()),
                      key=lambda p: p.relative_to(raiz).as_posix())
    return ([p for p in arquivos if p.suffix.lower() in EXTENSOES],
            [p for p in arquivos if p.suffix.lower() not in EXTENSOES])


def ler_csv(caminho, obrigatorias):
    if not caminho.exists():
        return [], list(obrigatorias)
    with caminho.open(encoding='utf-8-sig', newline='') as arquivo:
        leitor = csv.DictReader(arquivo)
        campos = leitor.fieldnames or []
        if len(campos) != len(set(campos)) or not set(obrigatorias) <= set(campos):
            raise ValueError(f'Cabeçalho inválido em {caminho}')
        linhas = list(leitor)
        if any(None in linha or any(v is None for v in linha.values()) for linha in linhas):
            raise ValueError(f'Linha incompleta ou colunas excedentes em {caminho}')
    return linhas, campos


def conferir_ids(linhas, campos_unicos=('id_imagem',)):
    for campo in campos_unicos:
        valores = [r[campo] for r in linhas]
        if any(not v for v in valores) or len(set(valores)) != len(valores):
            raise ValueError(f'Valores vazios ou duplicados: {campo}')
    for linha in linhas:
        if not re.fullmatch(r'IMG_[0-9]{3,}', linha['id_imagem']):
            raise ValueError(f"ID inválido: {linha['id_imagem']}")


def caminho_seguro(raiz, relativo):
    caminho = (raiz / relativo).resolve()
    if not caminho.is_relative_to((raiz / IMAGENS).resolve()):
        raise ValueError(f'Caminho fora do dataset: {relativo}')
    return caminho


def gravar(caminho, conteudo):
    """Substituição atômica por arquivo, com backup por conteúdo antes de atualizar."""
    dados = conteudo.encode('utf-8')
    if caminho.exists():
        anterior = caminho.read_bytes()
        if anterior == dados:
            print(f'Sem alteração: {caminho.name}')
            return
        backups = caminho.parent / '.backups'
        backups.mkdir(exist_ok=True)
        backup = backups / f'{caminho.name}.{hashlib.sha256(anterior).hexdigest()}.bak'
        if not backup.exists():
            backup.write_bytes(anterior)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    fd, temporario = tempfile.mkstemp(dir=caminho.parent, suffix='.tmp')
    try:
        with os.fdopen(fd, 'wb') as arquivo:
            arquivo.write(dados)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, caminho)
    finally:
        if os.path.exists(temporario):
            os.unlink(temporario)
    print(f'Gerado/atualizado: {caminho}')


def gravar_csv(caminho, linhas, campos):
    saida = io.StringIO(newline='')
    escritor = csv.DictWriter(saida, fieldnames=campos, lineterminator='\n')
    escritor.writeheader()
    escritor.writerows(linhas)
    gravar(caminho, saida.getvalue())
