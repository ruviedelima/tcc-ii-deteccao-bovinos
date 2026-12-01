"""Bloqueios explícitos para trabalho diagnóstico somente no desenvolvimento."""
from arquivos import ler_csv


def exigir_desenvolvimento(raiz, ids):
    linhas, _ = ler_csv(raiz / 'dados/metadados/particao_experimental.csv',
                       ['id_imagem', 'conjunto'])
    if len({r['id_imagem'] for r in linhas}) != len(linhas):
        raise ValueError('Partição com IDs duplicados.')
    permitidos = {r['id_imagem'] for r in linhas if r['conjunto'] == 'desenvolvimento'}
    if not ids or len(set(ids)) != len(ids) or not set(ids) <= permitidos:
        raise ValueError('Seleção diagnóstica deve conter IDs únicos somente do desenvolvimento.')
