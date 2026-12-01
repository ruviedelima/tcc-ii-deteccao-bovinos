"""Avaliação final v2 separada; bloqueada até autorização e referências congeladas.

Sem --executar, faz apenas pré-verificação documental e não abre fotografias.
Aceita adjudicação individual auditada; não aprova partição nem modifica o detector.
"""
import argparse
import csv
from datetime import datetime,timezone
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import re
from PIL import Image
from arquivos import RAIZ,sha256,caminho_seguro
from detector_claros import ConfiguracaoClaros
from detector_geometria import detectar
from detector_classico import ler_rgb
from avaliar_diagnostico import associar,metricas
from exportar_referencia_adjudicada import load_backup, audit, table

CODIGO=Path(__file__).resolve().parents[1]
IDS_TODOS=[f'IMG_{i:03d}' for i in range(1,53)]
IDS_TESTE=IDS_TODOS[37:]
CONFIRMACAO='AUTORIZO_AVALIACAO_FINAL_V2'
ARQUIVOS_VINCULADOS=['src/executar_avaliacao_final_adjudicada.py','src/exportar_referencia_adjudicada.py','src/detector_geometria.py','src/detector_claros.py',
    'src/detector_classico.py','src/avaliar_diagnostico.py','src/arquivos.py','src/restricoes_experimento.py',
    'configs/claros_v2_geometria.json','configs/detector_claros_v1.json','requirements.txt']


def exigir(condicao,mensagem):
    if not condicao:raise ValueError(mensagem)


def local(raiz,relativo):
    p=(raiz/relativo).resolve()
    exigir(p.is_relative_to(raiz.resolve()),'Caminho fora da raiz: '+str(relativo))
    return p


def json_ler(p):
    exigir(p.is_file(),'Arquivo obrigatório ausente: '+str(p))
    return json.loads(p.read_text(encoding='utf-8-sig'))


def tabela_ler(p,campos):
    exigir(p.is_file(),'Tabela obrigatória ausente: '+str(p))
    with p.open(encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f);header=r.fieldnames or []
        exigir(len(header)==len(set(header)) and set(campos)<=set(header),'Cabeçalho inválido: '+str(p))
        rows=list(r)
    exigir(all(None not in r and all(v is not None for v in r.values()) for r in rows),'CSV estruturalmente inválido.')
    return rows


def versoes():
    return dict(python=platform.python_version(),**{n:importlib.metadata.version(n) for n in ['Pillow','numpy','opencv-python']})


def data_valida(valor):
    exigir(isinstance(valor,str) and bool(valor.strip()),'Data de aprovação ausente.')
    try:d=datetime.fromisoformat(valor.replace('Z','+00:00'))
    except ValueError:raise ValueError('Data de aprovação inválida.')
    exigir(d.tzinfo is not None,'Data de aprovação deve informar fuso horário.')


def prevalidar(raiz,lock_path,particao_path,referencia_path,autorizacao_path,*,somente_integridade=False):
    """Lê somente código/configurações e tabelas. Nunca abre nem hasheia fotos."""
    raiz=Path(raiz).resolve()
    paths={k:local(raiz,p) for k,p in dict(lock=lock_path,particao=particao_path,referencia=referencia_path,autorizacao=autorizacao_path).items()}
    auth=json_ler(paths['autorizacao'])
    pendencias=[]
    exigir(type(auth.get('autoriza_avaliacao_final')) is bool,'Estado de autorização inválido.')
    if not auth['autoriza_avaliacao_final']:
        exigir(somente_integridade,'Execução não autorizada explicitamente.')
        pendencias.append('Autorização explícita de execução pendente.')
    exigir(auth.get('ids')==IDS_TESTE,'Autorização deve nomear exatamente os 15 IDs de teste.')
    exigir(isinstance(auth.get('responsavel'),str) and bool(auth['responsavel'].strip()),'Responsável pela autorização ausente.')
    data_valida(auth.get('aprovado_em') if auth['autoriza_avaliacao_final'] else auth.get('preparado_em'))
    for k in ['lock','particao','referencia']:
        exigir(paths[k].is_file(),'Arquivo obrigatório ausente: '+k)
        exigir(auth.get('sha256_'+k)==sha256(paths[k]),'Autorização não corresponde ao arquivo: '+k)
    lock=json_ler(paths['lock'])
    exigir(lock.get('variante')=='claros_v2_geometria' and lock.get('raio_associacao_px')==30,'Lock incompatível com a v2/raio 30.')
    exigir(lock.get('tipo_referencia_permitido')=='referencia_humana_adjudicada','Contrato de referência ausente no lock.')
    exigir(type(lock.get('exige_validacao_orientador')) is bool,'Política documental do orientador ausente no lock.')
    orientador=auth.get('validacao_orientador',{})
    documentos=[]
    if not lock['exige_validacao_orientador']:
        exigir(lock.get('politica_autorizacao')=='pesquisador_responsavel','Política de autorização do pesquisador ausente.')
        dispensa=auth.get('dispensa_validacao_previa',{})
        exigir(isinstance(dispensa.get('documento'),str),'Registro da dispensa ausente.')
        documento=local(raiz,dispensa['documento'])
        exigir(documento.is_file() and sha256(documento)==dispensa.get('sha256'),'Registro da dispensa ausente ou alterado.')
        decisao_dispensa=json_ler(documento)
        exigir(decisao_dispensa.get('dispensa_validacao_previa_orientador') is True and decisao_dispensa.get('responsavel')==auth['responsavel'],'Dispensa não autorizada pelo pesquisador responsável.')
        exigir(orientador.get('aprovada') is False,'Dispensa não equivale a aprovação do orientador.')
        data_valida(decisao_dispensa.get('registrado_em'))
        documentos.append(documento)
    else:
        if orientador.get('aprovada') is not True:
            exigir(somente_integridade,'Validação do orientador pendente conforme protocolo documentado.')
            pendencias.append('Validação do orientador sobre o escopo metodológico pendente.')
        else:
            exigir(bool(str(orientador.get('responsavel') or '').strip()),'Responsável pela validação do orientador ausente.')
            data_valida(orientador.get('aprovado_em'))
            documento=local(raiz,orientador.get('documento',''))
            exigir(documento.is_file() and sha256(documento)==orientador.get('sha256'),'Registro da validação do orientador ausente ou alterado.')
            documentos.append(documento)
    exigir(set(lock['codigo_config_sha256'])==set(ARQUIVOS_VINCULADOS),'Lock de código incompleto.')
    for rel,h in lock['codigo_config_sha256'].items():
        exigir(sha256(local(CODIGO,rel))==h,'Código/configuração congelada divergiu: '+rel)
    exigir(lock['versoes']==versoes(),'Dependências/Python diferentes do ambiente congelado.')
    v2=lock['parametros_v2'];base=lock['parametros_segmentacao']
    exigir(v2['comprimento_min_px']==25 and v2['raio_interno_min_px']==5 and v2['centro']=='centroide','Parâmetros v2 inválidos.')
    atual=json_ler(CODIGO/'configs/claros_v2_geometria.json')
    exigir(v2==atual and base==json_ler(CODIGO/'configs/detector_claros_v1.json'),'Parâmetros do lock não correspondem às configurações protegidas.')
    manifesto_path=raiz/'dados/metadados/dataset.csv'
    exigir(sha256(manifesto_path)==lock['manifesto_sha256'],'Manifesto diferente do congelado.')
    original_path=raiz/'dados/metadados/particao_experimental.csv'
    exigir(sha256(original_path)==lock['particao_original_sha256'],'Partição original diferente do registro aprovado.')
    manifesto=tabela_ler(manifesto_path,['id_imagem','caminho_relativo','sha256','largura_px','altura_px'])
    exigir(len(manifesto)==52 and {r['id_imagem'] for r in manifesto}==set(IDS_TODOS),'Manifesto incompleto/duplicado.')
    mm={r['id_imagem']:r for r in manifesto}
    original=tabela_ler(original_path,['id_imagem','grupo_captura','conjunto'])
    final=tabela_ler(paths['particao'],['id_imagem','grupo_captura','conjunto','situacao'])
    exigir(len(final)==52 and {r['id_imagem'] for r in final}==set(IDS_TODOS),'Partição final incompleta/duplicada.')
    exigir(len(original)==52 and {r['id_imagem'] for r in original}==set(IDS_TODOS),'Partição original inválida.')
    om={r['id_imagem']:r for r in original};grupos={}
    for r in final:
        id_=r['id_imagem'];esperado='teste' if id_ in IDS_TESTE else 'desenvolvimento'
        exigir(r['conjunto']==esperado and r['conjunto']==om[id_]['conjunto'] and r['grupo_captura']==om[id_]['grupo_captura'],'Não alterar distribuição/grupos da partição.')
        exigir(r['situacao'] in ['definitiva','definitiva_com_limitacoes'],'Partição ainda provisória.')
        grupos.setdefault(r['grupo_captura'],set()).add(r['conjunto'])
    exigir(all(len(g)==1 for g in grupos.values()),'Grupo dividido entre conjuntos.')
    exigir(auth.get('particao_aprovada') is True and bool(auth.get('justificativa_particao','').strip()),'Aprovação/justificativa da partição ausente.')
    if any(r['situacao']=='definitiva_com_limitacoes' for r in final):
        exigir(auth.get('aceita_limitacao_espacial') is True,'Limitação espacial não reconhecida na aprovação.')
    decisao_reg=auth.get('decisao_particao',{})
    exigir(isinstance(decisao_reg,dict) and isinstance(decisao_reg.get('caminho'),str),'Registro da decisão de partição ausente.')
    decisao_path=local(raiz,decisao_reg['caminho'])
    exigir(decisao_path.is_file() and sha256(decisao_path)==decisao_reg.get('sha256'),'Registro da decisão de partição alterado/ausente.')
    decisao=json_ler(decisao_path)
    exigir(decisao.get('particao_original_sha256')==sha256(original_path) and decisao.get('particao_final_sha256')==sha256(paths['particao']),'Decisão não corresponde à partição.')
    documentos.append(decisao_path)
    ref=json_ler(paths['referencia'])
    exigir(ref.get('tipo')=='referencia_humana_adjudicada' and ref.get('estado')=='congelado','Referência não é adjudicada congelada.')
    exigir(isinstance(ref.get('versao'),str) and bool(ref['versao'].strip()),'Versão da referência ausente.')
    exigir(ref.get('revisores_adjudicacao')==1 and bool(str(ref.get('responsavel') or '').strip()),'Adjudicação requer um responsável identificado.')
    exigir(ref.get('avaliadores_iniciais')==['avaliador_01','avaliador_02'],'Anotações iniciais não identificadas.')
    data_valida(ref.get('congelado_em'))
    base_ref=paths['referencia'].parent
    hashes=ref.get('arquivos_sha256',{})
    obrigatorios={'pontos_referencia.csv','status_referencia.csv','ocorrencias_auditoria.json','auditoria.json',
                  'resumo_52_imagens.csv','fontes/revisao.sqlite3','fontes/manifesto.json',
                  'fontes/dados/anotações/ground_truth.csv','fontes/dados/anotações/status_anotacoes.csv',
                  'fontes/dados/metadados/dataset.csv','fontes/dados/metadados/particao_experimental.csv',
                  'fontes/resultados/revisao_humana/concordancia_20261119/index.html'}
    exigir(isinstance(hashes,dict) and obrigatorios<=set(hashes),'Referência sem arquivos obrigatórios de rastreabilidade.')
    arquivos=[]
    for rel,h in hashes.items():
        arq=local(base_ref,rel)
        exigir(arq.is_file() and sha256(arq)==h,'Arquivo adjudicado ausente ou alterado: '+rel)
        arquivos.append(arq)
    # O snapshot, não o banco de revisão mutável, é a origem da referência congelada.
    state,data=load_backup(base_ref/'fontes')
    exigir(state['versao']==ref.get('versao_banco'),'Versão do banco fonte divergente.')
    exigir(state['rapida']['responsavel']==ref['responsavel'],'Responsável divergente da revisão.')
    exigir(state['rapida']['regra_parciais']==ref.get('regra_parciais'),'Regra de inclusão divergente.')
    exigir(sha256(base_ref/'fontes/dados/metadados/dataset.csv')==sha256(manifesto_path),'Manifesto da referência diferente do experimento.')
    exigir(sha256(base_ref/'fontes/dados/metadados/particao_experimental.csv')==sha256(original_path),'Partição de origem divergente.')
    report,expected,summary,conclusions=audit(state,data,manifesto,
        table(base_ref/'fontes/dados/anotações/ground_truth.csv'),table(base_ref/'fontes/dados/anotações/status_anotacoes.csv'))
    exigir(report['aprovada'],'Referência inconsistente: '+'; '.join(report['inconsistencias']))
    exigir(report==json_ler(base_ref/'auditoria.json'),'Relatório de auditoria divergente.')
    exigir(state['rapida']==json_ler(base_ref/'ocorrencias_auditoria.json'),'Decisões adjudicadas divergentes do snapshot.')
    exigir(ref.get('imagens')==52 and ref.get('bovinos_confirmados')==len(expected),'Totais do descritor divergentes.')
    pontos=tabela_ler(base_ref/'pontos_referencia.csv',['id_imagem','id_ocorrencia','x','y','origem','ids_originais'])
    exigir(len(pontos)==len(expected) and len({(r['id_imagem'],r['id_ocorrencia']) for r in pontos})==len(pontos),'IDs de pontos duplicados ou quantidade divergente.')
    expected_map={(r['id_imagem'],r['id_ocorrencia']):r for r in expected}
    por_imagem={i:[] for i in IDS_TODOS}
    for r in pontos:
        key=(r['id_imagem'],r['id_ocorrencia']);exigir(key in expected_map,'Ponto não corresponde a ocorrência mantida.')
        original=expected_map[key]
        exigir((float(r['x']),float(r['y']))==(original['x'],original['y']) and r['origem']==original['origem']
               and json.loads(r['ids_originais'])==json.loads(original['ids_originais']),'Coordenadas/origem alteradas em relação à adjudicação: '+str(key))
        # Alias interno para manter a avaliação existente; não reescreve o CSV adjudicado.
        por_imagem[r['id_imagem']].append(dict(r,id_bovino=r['id_ocorrencia']))
    for nome,expected_rows in [('status_referencia.csv',conclusions),('resumo_52_imagens.csv',summary)]:
        rows=tabela_ler(base_ref/nome,list(expected_rows[0]))
        normal=lambda rs:sorted([{k:str(v) for k,v in r.items()} for r in rs],key=lambda r:r['id_imagem'])
        exigir(normal(rows)==normal(expected_rows),'Conclusões/contagens divergentes: '+nome)
    # A verificação de preparação não autoriza inferência: executar() usa o modo estrito.
    return dict(raiz=raiz,paths=paths,autorizacao=auth,lock=lock,referencia=ref,manifesto=mm,pontos=por_imagem,
        pendencias=pendencias,
        hashes_entradas={str(p.relative_to(raiz)):sha256(p) for p in [*paths.values(),manifesto_path,original_path,*arquivos,*documentos]})


def agregar(rows):
    exigir(bool(rows),'Sem resultados completos.')
    n=sum(r['contagem_manual'] for r in rows);d=sum(r['contagem_automatica'] for r in rows);vp=sum(r['vp'] for r in rows)
    m=metricas(n,d,vp);m['erro_absoluto_dos_totais']=m.pop('erro_absoluto')
    return dict(imagens=len(rows),contagem_manual_total=n,contagem_automatica_total=d,**m,
                soma_erros_absolutos=sum(r['erro_absoluto'] for r in rows),mae=sum(r['erro_absoluto'] for r in rows)/len(rows))


def csv_salvar(p,rows,campos):
    with p.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=campos);w.writeheader();w.writerows(rows)


def inferir(raiz,manifesto,parametros,saida):
    """Inferência isolada: não recebe referência humana, status ou decisões."""
    cfg=ConfiguracaoClaros(**parametros).validar();detectados={};hashes={}
    for id_ in IDS_TESTE:
        r=manifesto[id_];foto=caminho_seguro(raiz,r['caminho_relativo'])
        exigir(sha256(foto)==r['sha256'],'Fotografia diverge do manifesto: '+id_)
        rgb=ler_rgb(foto)
        exigir(rgb.shape[:2]==(int(r['altura_px']),int(r['largura_px'])),'Dimensões divergentes: '+id_)
        seg,morf,cs,_=detectar(rgb,cfg,25,5)
        Image.fromarray(seg).save(saida/'mascaras'/f'{id_}_segmentacao.png')
        Image.fromarray(morf).save(saida/'mascaras'/f'{id_}_morfologia.png')
        detectados[id_]=cs;hashes[id_]=r['sha256']
    return detectados,hashes


def executar(raiz,lock_path,particao_path,referencia_path,autorizacao_path,nome,confirmacao=None):
    exigir(confirmacao==CONFIRMACAO,'Bloqueado: confirmação explícita de execução ausente.')
    exigir(re.fullmatch(r'[A-Za-z0-9_-]+',nome) is not None,'Nome de rodada inválido.')
    ctx=prevalidar(raiz,lock_path,particao_path,referencia_path,autorizacao_path)
    saida=ctx['raiz']/'resultados/avaliacao_final'/nome
    exigir(not saida.exists(),'Rodada existente: sobrescrita proibida.')
    saida.mkdir(parents=True);(saida/'mascaras').mkdir()
    registro=dict(finalidade='avaliacao_final_teste_reservado',status='em_execucao',ids=IDS_TESTE,variante='claros_v2_geometria',
        inicio_utc=datetime.now(timezone.utc).isoformat(),versoes=versoes(),parametros=ctx['lock'],
        autorizacao=ctx['autorizacao'],referencia=ctx['referencia'],hashes_entradas=ctx['hashes_entradas'],raio_px=30)
    registro_path=saida/'execucao.json'
    registro_path.write_text(json.dumps(registro,ensure_ascii=False,indent=2),encoding='utf-8')
    try:
        detectados,hashes=inferir(ctx['raiz'],ctx['manifesto'],ctx['lock']['parametros_segmentacao'],saida)
        # A avaliação inicia somente após terminar todas as inferências.
        rows=[];pares_rows=[];centros=[]
        for id_ in IDS_TESTE:
            hs=sorted(ctx['pontos'][id_],key=lambda r:r['id_bovino']);ds=sorted(detectados[id_],key=lambda r:r['id_deteccao'])
            pares=associar([(float(r['x']),float(r['y'])) for r in hs],[(r['x'],r['y']) for r in ds],30)
            m=metricas(len(hs),len(ds),len(pares));rows.append(dict(id_imagem=id_,contagem_manual=len(hs),contagem_automatica=len(ds),**m))
            uh={h for h,d,dist in pares};ud={d for h,d,dist in pares}
            for h,d,dist in pares:pares_rows.append(dict(id_imagem=id_,classe='VP',id_bovino=hs[h]['id_bovino'],id_deteccao=ds[d]['id_deteccao'],distancia_px=dist))
            for h,r in enumerate(hs):
                if h not in uh:pares_rows.append(dict(id_imagem=id_,classe='FN',id_bovino=r['id_bovino'],id_deteccao='',distancia_px=''))
            for d,r in enumerate(ds):
                if d not in ud:pares_rows.append(dict(id_imagem=id_,classe='FP',id_bovino='',id_deteccao=r['id_deteccao'],distancia_px=''))
            centros.extend(dict(id_imagem=id_,**r) for r in ds)
        for rel,h in ctx['hashes_entradas'].items():exigir(sha256(ctx['raiz']/rel)==h,'Entrada alterada durante execução: '+rel)
        for id_,h in hashes.items():exigir(sha256(caminho_seguro(ctx['raiz'],ctx['manifesto'][id_]['caminho_relativo']))==h,'Fotografia alterada durante execução.')
        csv_salvar(saida/'metricas_por_imagem.csv',rows,list(rows[0]))
        csv_salvar(saida/'associacoes.csv',pares_rows,['id_imagem','classe','id_bovino','id_deteccao','distancia_px'])
        campos=['id_imagem','id_deteccao','x','y','area_px','caixa_x','caixa_y','largura_px','altura_px','alongamento','ocupacao']
        csv_salvar(saida/'centros.csv',centros,campos)
        (saida/'agregados.json').write_text(json.dumps(agregar(rows),indent=2),encoding='utf-8')
        registro.update(status='concluida',hashes_fotografias=hashes,fim_utc=datetime.now(timezone.utc).isoformat())
    except Exception as e:
        registro.update(status='falha_na_execucao',erro=str(e),fim_utc=datetime.now(timezone.utc).isoformat())
        raise
    finally:registro_path.write_text(json.dumps(registro,ensure_ascii=False,indent=2),encoding='utf-8')
    return saida


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raiz',type=Path,default=RAIZ)
    p.add_argument('--lock',default='configs/avaliacao_final_v2_adjudicada.lock.json')
    p.add_argument('--particao',required=True);p.add_argument('--referencia',required=True);p.add_argument('--autorizacao',required=True)
    p.add_argument('--verificar-integridade',action='store_true',help='Audita artefatos mesmo com autorização pendente; nunca executa inferência.')
    p.add_argument('--executar',action='store_true');p.add_argument('--confirmar');p.add_argument('--rodada')
    a=p.parse_args()
    try:
        exigir(not(a.executar and a.verificar_integridade),'Não combinar execução com verificação de preparação.')
        if a.executar:
            exigir(bool(a.rodada),'Informe nome novo da rodada.')
            print(executar(a.raiz,a.lock,a.particao,a.referencia,a.autorizacao,a.rodada,a.confirmar))
        else:
            ctx=prevalidar(a.raiz,a.lock,a.particao,a.referencia,a.autorizacao,somente_integridade=a.verificar_integridade)
            print(json.dumps(dict(integridade='aprovada',pendencias=ctx['pendencias'],avaliacao_executada=False),ensure_ascii=False,indent=2))
        return 0
    except (ValueError,OSError,KeyError,TypeError) as e:
        print('BLOQUEADO:',e);return 1


if __name__=='__main__':raise SystemExit(main())
