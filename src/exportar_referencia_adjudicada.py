"""Audita um backup verificado e exporta referência adjudicada sem ler fotografias.

Não modifica revisão, anotações, partição ou detector. Saída nova, sem sobrescrita.
"""
import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import shutil
import sqlite3
import zlib


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def table(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def load_backup(folder):
    folder = Path(folder)
    manifest = json.loads((folder / 'manifesto.json').read_text(encoding='utf-8'))
    for rel, expected in manifest['arquivos_sha256'].items():
        p = (folder / rel).resolve()
        if not p.is_relative_to(folder.resolve()) or sha(p) != expected:
            raise ValueError('Backup divergente: ' + rel)
    with closing(sqlite3.connect((folder / 'revisao.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Banco inconsistente.')
        version, raw = db.execute('SELECT versao,ativo FROM revisoes ORDER BY versao DESC LIMIT 1').fetchone()
        state = json.loads(zlib.decompress(raw))
    if version != manifest['versao'] or state['versao'] != version:
        raise ValueError('Versão do backup divergente.')
    html = (folder / 'resultados/revisao_humana/concordancia_20261119/index.html').read_text(encoding='utf-8')
    data, _ = json.JSONDecoder().raw_decode(html[html.index('const DATA=') + len('const DATA='):])
    expected = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if state['dados_sha256'] != expected:
        raise ValueError('Material humano diferente do revisado.')
    return state, data


def audit(state, data, images, gt, statuses):
    issues = []
    def check(ok, message):
        if not ok:
            issues.append(message)
    mm = {r['id_imagem']: r for r in images}
    dm = {d['id']: d for d in data}
    ids = set(mm)
    check(len(images) == 52 and ids == {f'IMG_{i:03d}' for i in range(1, 53)}, 'Manifesto: IDs incompletos/duplicados')
    check(len(data) == len(ids) and set(dm) == ids, 'Material humano: IDs divergentes')
    q = state['rapida']; rule = q.get('regra_parciais') or {}
    check(bool(rule.get('codigo') and rule.get('texto') and rule.get('responsavel')), 'Regra não documentada')
    check(set(q.get('revisadas', {})) == ids, 'Conclusões: IDs incompletos/divergentes')
    check(bool(q.get('responsavel')), 'Responsável da adjudicação ausente')
    originals = {}; status_map = {}
    for r in gt:
        key = (r['avaliador'], r['id_imagem'], r['id_bovino'])
        check(key not in originals, 'Anotação original duplicada: ' + str(key))
        check(r['id_imagem'] in ids and r['avaliador'] in ['avaliador_01', 'avaliador_02'], 'Origem inválida: ' + str(key))
        originals[key] = (float(r['x']), float(r['y']))
    for r in statuses:
        key = (r['avaliador'], r['id_imagem'])
        check(key not in status_map, 'Status original duplicado: ' + str(key))
        status_map[key] = r['status']
    expected_status = {(av, im) for av in ['avaliador_01', 'avaliador_02'] for im in ids}
    check(set(status_map) == expected_status and all(v == 'concluida' for v in status_map.values()), 'Conclusões A1/A2 incompletas')
    sources = {}
    for im, d in dm.items():
        if im not in mm:
            continue
        w, h = int(mm[im]['largura_px']), int(mm[im]['altura_px'])
        check((w, h) == (4000, 2250) and (d['largura'], d['altura']) == (w, h), im + ': dimensões divergentes')
        pts = {}
        for alias, av, points in [('A1', 'avaliador_01', d['a']), ('A2', 'avaliador_02', d['b'])]:
            for p in points:
                key = alias + ':' + p['id']; xy = (p['x'], p['y'])
                check(key not in pts, im + ': fonte duplicada ' + key)
                check(originals.get((av, im, p['id'])) == xy, im + ': fonte diverge do CSV ' + key)
                check(all(math.isfinite(v) for v in xy) and 0 <= xy[0] < w and 0 <= xy[1] < h, im + ': fonte fora dos limites ' + key)
                pts[key] = xy
            check(len(points) == sum(k[0] == av and k[1] == im for k in originals), im + ': número de fontes divergente ' + av)
        sources[im] = pts
    seen_ids = set(); used = Counter(); coordinates = set(); points = []
    for o in q['ocorrencias']:
        im, oid = o['imagem'], o['id']; label = im + '/' + oid
        check(bool(oid) and oid not in seen_ids, label + ': ID duplicado/vazio'); seen_ids.add(oid)
        check(im in ids, label + ': imagem desconhecida')
        check(o.get('estado') in ['mantido', 'descartado'], label + ': pendente/inconclusivo')
        fs = o.get('fontes', []); check(len(fs) == len(set(fs)), label + ': fonte repetida')
        check(len(fs) <= 2 and (len(fs) != 2 or {f.split(':')[0] for f in fs} == {'A1', 'A2'}), label + ': agrupamento atípico')
        for f in fs:
            check(f in sources.get(im, {}), label + ': fonte desconhecida ' + f); used[(im, f)] += 1
        origins = o.get('origem', [])
        origin_map = {r['avaliador'] + ':' + r['id']: (r['x'], r['y']) for r in origins}
        check(len(origins) == len(fs) and origin_map == {f: sources.get(im, {}).get(f) for f in fs}, label + ': rastreabilidade original divergente')
        xy = o.get('coordenadas', [])
        valid = len(xy) == 2 and all(type(x) in [int, float] and math.isfinite(x) for x in xy)
        if valid and im in mm:
            valid = 0 <= xy[0] < int(mm[im]['largura_px']) and 0 <= xy[1] < int(mm[im]['altura_px'])
        check(valid, label + ': coordenadas inválidas')
        check(bool(o.get('responsavel') and o.get('data')), label + ': autoria/data ausente')
        if o.get('estado') == 'mantido' and valid:
            key = (im, *xy); check(key not in coordinates, label + ': coordenadas finais exatamente duplicadas'); coordinates.add(key)
            origin = 'inclusao_manual' if not fs else 'A1+A2' if len(fs) == 2 else fs[0].split(':')[0]
            points.append(dict(id_imagem=im, id_ocorrencia=oid, x=xy[0], y=xy[1], origem=origin,
                               ids_originais=json.dumps(sorted(fs), ensure_ascii=False, separators=(',', ':'))))
    summaries = []; conclusions = []
    for im in sorted(ids):
        d = dm.get(im, {'a': [], 'b': []}); review = q.get('revisadas', {}).get(im, {})
        check(review.get('inspecao_integral') is True and review.get('schema') == 2 and review.get('tipo') == 'revisao_individual', im + ': conclusão inválida')
        check(bool(review.get('responsavel') and review.get('data')), im + ': conclusão sem autoria/data')
        check(all(review.get('regra_parciais', {}).get(k) == rule.get(k) for k in ['codigo', 'texto']), im + ': regra da conclusão divergente')
        for f in sources.get(im, {}):
            check(used[(im, f)] == 1, im + '/' + f + ': deve pertencer a exatamente uma ocorrência, encontrado ' + str(used[(im, f)]))
        rows = [o for o in q['ocorrencias'] if o['imagem'] == im]
        kept = [o for o in rows if o['estado'] == 'mantido']; discarded = [o for o in rows if o['estado'] == 'descartado']
        summaries.append(dict(id_imagem=im, pontos_a1=len(d['a']), pontos_a2=len(d['b']), bovinos_confirmados=len(kept),
            ocorrencias_descartadas=len(discarded), marcacoes_originais_descartadas=sum(len(o['fontes']) for o in discarded),
            inclusoes_manuais=sum(not o['fontes'] for o in kept), consolidadas_a1_a2=sum(len(o['fontes']) == 2 for o in kept),
            diferenca_final_a1=len(kept)-len(d['a']), diferenca_final_a2=len(kept)-len(d['b'])))
        conclusions.append(dict(id_imagem=im, status='concluida', contagem_referencia=len(kept),
            inspecao_integral=review.get('inspecao_integral'), responsavel=review.get('responsavel'), data=review.get('data')))
    return dict(aprovada=not issues, inconsistencias=issues, imagens=len(ids), bovinos_confirmados=len(points),
        ocorrencias=len(q['ocorrencias']), ocorrencias_descartadas=sum(r['ocorrencias_descartadas'] for r in summaries),
        inclusoes_manuais=sum(r['inclusoes_manuais'] for r in summaries),
        limite='Unicidade biológica depende da inspeção humana registrada; a auditoria verifica estrutura, rastreabilidade e duplicações exatas, sem consultar detector.'), points, summaries, conclusions


def save_csv(path, rows, fields):
    with path.open('x', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator='\n'); writer.writeheader(); writer.writerows(rows)


def export(backup, output):
    backup, output = Path(backup), Path(output)
    if output.exists():
        raise ValueError('Saída já existe; sobrescrita proibida.')
    state, data = load_backup(backup)
    report, points, summaries, conclusions = audit(state, data, table(backup/'dados/metadados/dataset.csv'),
        table(backup/'dados/anotações/ground_truth.csv'), table(backup/'dados/anotações/status_anotacoes.csv'))
    if not report['aprovada']:
        raise ValueError(json.dumps(report, ensure_ascii=False, indent=2))
    output.mkdir(parents=True, exist_ok=False)
    sources = output/'fontes'; sources.mkdir()
    backup_manifest = json.loads((backup/'manifesto.json').read_text(encoding='utf-8'))
    for rel in [*backup_manifest['arquivos_sha256'], 'manifesto.json']:
        dest = sources/rel; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(backup/rel, dest)
        if sha(dest) != sha(backup/rel):
            raise ValueError('Cópia de fonte divergente: ' + rel)
    shutil.copyfile(Path(__file__), sources/Path(__file__).name)
    save_csv(output/'pontos_referencia.csv', sorted(points, key=lambda p: (p['id_imagem'], p['id_ocorrencia'])),
             ['id_imagem','id_ocorrencia','x','y','origem','ids_originais'])
    save_csv(output/'resumo_52_imagens.csv', summaries, list(summaries[0]))
    save_csv(output/'status_referencia.csv', conclusions, list(conclusions[0]))
    (output/'auditoria.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    (output/'ocorrencias_auditoria.json').write_text(json.dumps(state['rapida'], ensure_ascii=False, indent=2), encoding='utf-8')
    files = {p.relative_to(output).as_posix(): sha(p) for p in sorted(output.rglob('*')) if p.is_file()}
    desc = dict(tipo='referencia_humana_adjudicada', estado='congelado', versao=output.name,
        congelado_em=datetime.now(timezone.utc).isoformat(), responsavel=state['rapida']['responsavel'],
        revisores_adjudicacao=1, avaliadores_iniciais=['avaliador_01','avaliador_02'], versao_banco=state['versao'],
        criterio='Somente ocorrências mantidas; IDs e coordenadas preservados; descartes excluídos; nenhuma previsão automática consultada.',
        regra_parciais=state['rapida']['regra_parciais'], imagens=report['imagens'], bovinos_confirmados=report['bovinos_confirmados'],
        backup_origem=str(backup.resolve()), arquivos_sha256=files,
        compatibilidade_executor='Executor congelado atual exige consenso bilateral; adaptação explícita ainda necessária. Não simular segundo revisor.',
        autoriza_avaliacao_final=False)
    with (output/'referencia_congelada.json').open('x', encoding='utf-8') as f:
        json.dump(desc, f, ensure_ascii=False, indent=2)
    with (output/'referencia_congelada.sha256').open('x', encoding='ascii') as f:
        f.write(sha(output/'referencia_congelada.json') + '  referencia_congelada.json\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup', required=True); parser.add_argument('--saida', required=True)
    args = parser.parse_args()
    print(json.dumps(export(args.backup, args.saida), ensure_ascii=False, indent=2))
