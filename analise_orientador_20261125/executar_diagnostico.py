"""Diagnóstico complementar autorizado em 25/11/2026; não é avaliação final.
Somente IMG_001–037. Reutiliza código congelado sem modificar qualquer função.
"""
from pathlib import Path
from datetime import datetime,timezone
import sys,json,csv,hashlib,argparse
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from executar_avaliacao_final_adjudicada import prevalidar,agregar,csv_salvar,versoes
from detector_claros import ConfiguracaoClaros
from detector_geometria import detectar
from detector_classico import ler_rgb
from avaliar_diagnostico import associar,metricas,pintar
from restricoes_experimento import exigir_desenvolvimento
from arquivos import sha256,caminho_seguro
IDS=[f'IMG_{i:03d}' for i in range(1,38)]
HIST=['IMG_004','IMG_010','IMG_018','IMG_024','IMG_032']
OUT=ROOT/'resultados/diagnostico_complementar/dev_v2_20261125_rodada01'
def jsonout(p,x):
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def validar_ids(ids):
    if ids!=IDS:raise ValueError('Seleção deve ser exatamente IMG_001–037, em ordem; teste proibido.')
def reservar_saida(p):p.mkdir(parents=True,exist_ok=False)
def inferir_dev(ids,manifesto,parametros,v2,saida):
    """Sem referência humana como argumento ou leitura de anotações."""
    validar_ids(ids);exigir_desenvolvimento(ROOT,ids)
    cfg=ConfiguracaoClaros(**parametros).validar();detectados={};hashes={};filtros=[]
    for id_ in ids:
        row=manifesto[id_];foto=caminho_seguro(ROOT,row['caminho_relativo'])
        if sha256(foto)!=row['sha256']:raise ValueError('Hash da fotografia divergente: '+id_)
        rgb=ler_rgb(foto)
        if rgb.shape[:2]!=(int(row['altura_px']),int(row['largura_px'])):raise ValueError('Dimensões inválidas')
        seg,morf,cs,fs=detectar(rgb,cfg,v2['comprimento_min_px'],v2['raio_interno_min_px'])
        Image.fromarray(seg).save(saida/'mascaras'/f'{id_}_segmentacao.png');Image.fromarray(morf).save(saida/'mascaras'/f'{id_}_morfologia.png')
        detectados[id_]=cs;hashes[id_]=sha256(foto);filtros.extend(dict(id_imagem=id_,**f) for f in fs)
        print('INFERÊNCIA DEV',id_,len(cs),flush=True)
    return detectados,hashes,filtros
def avaliar(ids,pontos,detectados,raio=30):
    validar_ids(ids);results=[];ass=[];centros=[];sens=[]
    for id_ in ids:
        hs=sorted(pontos[id_],key=lambda r:r['id_bovino']);ds=sorted(detectados[id_],key=lambda r:r['id_deteccao'])
        hp=[(float(r['x']),float(r['y'])) for r in hs];dp=[(float(r['x']),float(r['y'])) for r in ds]
        pp=associar(hp,dp,raio);m=metricas(len(hs),len(ds),len(pp));results.append(dict(id_imagem=id_,contagem_manual=len(hs),contagem_automatica=len(ds),**m))
        uh={h for h,d,z in pp};ud={d for h,d,z in pp}
        ass.extend(dict(id_imagem=id_,classe='VP',id_bovino=hs[h]['id_bovino'],id_deteccao=ds[d]['id_deteccao'],distancia_px=z) for h,d,z in pp)
        ass.extend(dict(id_imagem=id_,classe='FN',id_bovino=h['id_bovino'],id_deteccao='',distancia_px='') for i,h in enumerate(hs) if i not in uh)
        ass.extend(dict(id_imagem=id_,classe='FP',id_bovino='',id_deteccao=d['id_deteccao'],distancia_px='') for i,d in enumerate(ds) if i not in ud)
        centros.extend(dict(id_imagem=id_,**d) for d in ds)
        for t in [20,30,40]:sens.append(dict(id_imagem=id_,raio_px=t,contagem_manual=len(hs),contagem_automatica=len(ds),**metricas(len(hs),len(ds),len(associar(hp,dp,t)))))
    return results,ass,centros,sens
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--executar',action='store_true');args=parser.parse_args()
    ctx=prevalidar(ROOT,'configs/avaliacao_final_v2_pesquisquisador_20261120.lock.json'.replace('pesquisquisador','pesquisador'),'dados/metadados/particao_final.csv','dados/referencia_adjudicada/v1_20261120/referencia_congelada.json','aprovacoes/autorizacao_definitiva_v2_20261120.json')
    validar_ids(IDS);exigir_desenvolvimento(ROOT,IDS)
    assert sum(map(len,ctx['pontos'].values()))==935 and sum(len(ctx['pontos'][i]) for i in IDS)==739
    if OUT.exists():raise FileExistsError('Sobrescrita proibida: '+str(OUT))
    print('PRÉ-VALIDAÇÃO: aprovada; 37 IDs DEV; 739 referências; nenhuma foto de teste.',flush=True)
    if not args.executar:return
    reservar_saida(OUT);(OUT/'mascaras').mkdir();(OUT/'comparacoes').mkdir()
    reg=dict(finalidade='avaliacao_diagnostica_complementar_desenvolvimento',status='em_execucao',ids=IDS,ids_teste_processados=[],inicio_utc=datetime.now(timezone.utc).isoformat(),autorizacao='Solicitação explícita do pesquisador em 25/11/2026: diagnóstico das 37 imagens, sem alterar seleção ou parâmetros.',raio_px=30,versoes=versoes(),hashes_entradas=ctx['hashes_entradas'],parametros_v2=ctx['lock']['parametros_v2'],parametros_segmentacao=ctx['lock']['parametros_segmentacao'],codigo_congelado=ctx['lock']['codigo_config_sha256'],executor_sha256=sha256(Path(__file__)))
    jsonout(OUT/'prevalidacao.json',reg)
    try:
        detections,hashes,filters=inferir_dev(IDS,ctx['manifesto'],ctx['lock']['parametros_segmentacao'],ctx['lock']['parametros_v2'],OUT)
        rs,ass,cs,sens=avaliar(IDS,ctx['pontos'],detections)
        for name,records in [('metricas_por_imagem',rs),('associacoes',ass),('centros',cs),('filtros_v2',filters),('sensibilidade_secundaria',sens)]:csv_salvar(OUT/(name+'.csv'),records,list(records[0]))
        agg=agregar(rs);hist=agregar([r for r in rs if r['id_imagem'] in HIST]);jsonout(OUT/'agregados.json',agg);jsonout(OUT/'cinco_historicas_adjudicadas.json',hist)
        font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',21)
        for id_ in IDS:
            hs=sorted(ctx['pontos'][id_],key=lambda r:r['id_bovino']);ds=sorted(detections[id_],key=lambda r:r['id_deteccao']);hp=[(float(r['x']),float(r['y'])) for r in hs];dp=[(float(r['x']),float(r['y'])) for r in ds]
            with Image.open(caminho_seguro(ROOT,ctx['manifesto'][id_]['caminho_relativo'])) as im:rgb=im.convert('RGB')
            img=pintar(rgb,hp,dp,associar(hp,dp,30));img.thumbnail((1600,900));canvas=Image.new('RGB',(1600,980),'white');canvas.paste(img,(0,80));d=ImageDraw.Draw(canvas);m=next(x for x in rs if x['id_imagem']==id_)
            d.text((12,8),f'{id_} | diagnóstico complementar — desenvolvimento | raio 30 px',font=font,fill='black');d.text((12,40),f"Ref {len(hs)} | Det {len(ds)} | TP verde {m['vp']} | FP X vermelho {m['fp']} | FN ciano {m['fn']}",font=font,fill='black');canvas.save(OUT/'comparacoes'/f'{id_}.jpg',quality=94)
        for p,h in ctx['hashes_entradas'].items():assert sha256(ROOT/p)==h,p
        for p,h in ctx['lock']['codigo_config_sha256'].items():assert sha256(ROOT/p)==h,p
        for id_,h in hashes.items():assert sha256(caminho_seguro(ROOT,ctx['manifesto'][id_]['caminho_relativo']))==h
        # Centros e máscaras das cinco históricas devem reproduzir a v2 preservada.
        with (ROOT/'resultados/comparacoes/claros_v2_geometria/centros.csv').open(encoding='utf-8-sig') as f:old=list(csv.DictReader(f))
        invariance={}
        for id_ in HIST:
            oldc=sorted((float(x['x']),float(x['y'])) for x in old if x['id_imagem']==id_);newc=sorted((x['x'],x['y']) for x in detections[id_]);assert oldc==newc,id_
            for suffix in ['segmentacao','morfologia']:assert sha256(OUT/'mascaras'/f'{id_}_{suffix}.png')==sha256(ROOT/'resultados/mascaras/claros_v2_geometria'/f'{id_}_{suffix}.png')
            invariance[id_]='centros idênticos; máscaras SHA-256 idênticas'
        reg.update(status='concluida',hashes_fotografias=hashes,agregados=agg,cinco_historicas_adjudicadas=hist,reproducao_cinco_historicas=invariance,fim_utc=datetime.now(timezone.utc).isoformat())
        jsonout(OUT/'execucao.json',reg);jsonout(OUT/'hashes_saidas.json',{p.relative_to(OUT).as_posix():sha256(p) for p in OUT.rglob('*') if p.is_file()})
        print(json.dumps(dict(dev37=agg,dev5=hist),indent=2),flush=True)
    except Exception as e:
        reg.update(status='falha',erro=repr(e));jsonout(OUT/'falha.json',reg);raise
if __name__=='__main__':main()
