"""Associação 1:1 e métricas exploratórias, exclusivamente no desenvolvimento."""
import argparse
from collections import deque
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from arquivos import RAIZ, ler_csv, gravar_csv, caminho_seguro, sha256
from restricoes_experimento import exigir_desenvolvimento


def associar(humanos, detectados, tolerancia):
    """Máxima cardinalidade via caminhos aumentantes; não é pareamento guloso.

    Distâncias ordenam as arestas, mas não há promessa de distância total mínima.
    Empates seguem a ordem estável das entradas. Retorna (índice humano, detecção, distância).
    """
    if isinstance(tolerancia,bool) or not isinstance(tolerancia,(int,float)) or not math.isfinite(tolerancia) or tolerancia<=0:
        raise ValueError('Tolerância deve ser positiva e finita.')
    for ponto in list(humanos)+list(detectados):
        if len(ponto)!=2 or not all(math.isfinite(float(v)) for v in ponto):
            raise ValueError('Coordenadas devem ser finitas e bidimensionais.')
    adj=[]
    for x,y in humanos:
        vizinhos=[]
        for j,(dx,dy) in enumerate(detectados):
            dist=math.hypot(x-dx,y-dy)
            if dist<=tolerancia:vizinhos.append((dist,j))
        adj.append(sorted(vizinhos))
    mh,md={},{}
    for inicio in range(len(humanos)):
        fila=deque([inicio]);vistos_h={inicio};pais={};livre=None
        while fila and livre is None:
            h=fila.popleft()
            for _,d in adj[h]:
                if d in pais:continue
                pais[d]=h
                if d not in md:
                    livre=d;break
                outro=md[d]
                if outro not in vistos_h:
                    vistos_h.add(outro);fila.append(outro)
        if livre is not None:
            d=livre
            while True:
                h=pais[d];anterior=mh.get(h)
                mh[h]=d;md[d]=h
                if anterior is None:break
                d=anterior
    return [(h,d,math.dist(humanos[h],detectados[d])) for h,d in sorted(mh.items())]


def metricas(n_humanos,n_detectados,n_pares):
    if any(type(v) is not int or v<0 for v in (n_humanos,n_detectados,n_pares)) or n_pares>min(n_humanos,n_detectados):
        raise ValueError('Contagens inconsistentes.')
    vp=n_pares;fp=n_detectados-vp;fn=n_humanos-vp
    return dict(vp=vp,fp=fp,fn=fn,precisao=vp/n_detectados if n_detectados else None,
                revocacao=vp/n_humanos if n_humanos else None,
                f1=2*vp/(2*vp+fp+fn) if 2*vp+fp+fn else None,
                erro_absoluto=abs(n_detectados-n_humanos))


def pintar(rgb,humanos,detectados,pares):
    im=rgb.copy();d=ImageDraw.Draw(im)
    hd={h for h,_,_ in pares};dd={i for _,i,_ in pares}
    for h,i,_ in pares:
        x,y=detectados[i];hx,hy=humanos[h]
        d.line((hx,hy,x,y),fill='lime',width=2)
        d.ellipse((x-12,y-12,x+12,y+12),outline='black',width=7)
        d.ellipse((x-12,y-12,x+12,y+12),outline='lime',width=3)
    for i,(x,y) in enumerate(detectados):
        if i not in dd:
            for cor,w in [('black',7),('red',3)]:
                d.line((x-9,y-9,x+9,y+9),fill=cor,width=w);d.line((x-9,y+9,x+9,y-9),fill=cor,width=w)
    for h,(x,y) in enumerate(humanos):
        if h not in hd:
            forma=[(x,y-15),(x+15,y),(x,y+15),(x-15,y),(x,y-15)]
            d.line(forma,fill='black',width=7);d.line(forma,fill='cyan',width=3)
    return im


def avaliar(raiz,execucao,config_path):
    if not execucao.replace('_','').replace('-','').isalnum():raise ValueError('Nome de execução inválido.')
    pasta=raiz/'resultados/comparacoes'/execucao
    registro=json.loads((pasta/'execucao.json').read_text(encoding='utf-8'))
    ids=registro['ids'];exigir_desenvolvimento(raiz,ids)
    if registro['status']!='concluida':raise ValueError('Rodada não concluída sem erros.')
    cfg=json.loads(Path(config_path).read_text(encoding='utf-8'))
    avaliador=cfg['avaliador'];raios=[cfg['tolerancia_px']]+cfg.get('sensibilidade_px',[])
    for raio in raios:associar([],[],raio)
    contagens,_=ler_csv(pasta/'contagens.csv',['id_imagem','status','contagem_automatica'])
    deteccoes,_=ler_csv(pasta/'centros.csv',['id_imagem','id_deteccao','x','y'])
    if len(contagens)!=len(ids) or {r['id_imagem'] for r in contagens}!=set(ids) or any(r['status']!='ok' for r in contagens):
        raise ValueError('CSV de contagens inconsistente com a rodada.')
    if any(r['id_imagem'] not in ids for r in deteccoes):raise ValueError('Detecção fora da seleção.')
    if len({(p['id_imagem'],p['id_deteccao']) for p in deteccoes})!=len(deteccoes):raise ValueError('Detecções duplicadas.')
    gt_path=raiz/'dados/anotações/ground_truth.csv';st_path=raiz/'dados/anotações/status_anotacoes.csv'
    gt,_=ler_csv(gt_path,['avaliador','id_imagem','id_bovino','x','y'])
    estados,_=ler_csv(st_path,['avaliador','id_imagem','status'])
    concluidas={r['id_imagem'] for r in estados if r['avaliador']==avaliador and r['status']=='concluida'}
    if not set(ids)<=concluidas:raise ValueError('Há imagens não concluídas pelo avaliador.')
    if len({(p['avaliador'],p['id_imagem'],p['id_bovino']) for p in gt})!=len(gt):raise ValueError('Pontos humanos duplicados.')
    m,_=ler_csv(raiz/'dados/metadados/dataset.csv',['id_imagem','caminho_relativo','sha256','largura_px','altura_px'])
    m={p['id_imagem']:p for p in m}
    saida=raiz/'resultados/metricas'/execucao;saida.mkdir(parents=True,exist_ok=False)
    visuais=saida/'visuais';visuais.mkdir()
    resultados=[];sensibilidade=[];associacoes=[]
    try:fonte=ImageFont.truetype('arial.ttf',22)
    except OSError:fonte=ImageFont.load_default()
    for id_ in ids:
        hp=sorted([p for p in gt if p['avaliador']==avaliador and p['id_imagem']==id_],key=lambda p:p['id_bovino'])
        dp=sorted([p for p in deteccoes if p['id_imagem']==id_],key=lambda p:p['id_deteccao'])
        hs=[(float(p['x']),float(p['y'])) for p in hp];ds=[(float(p['x']),float(p['y'])) for p in dp]
        if len(dp)!=int(next(r['contagem_automatica'] for r in contagens if r['id_imagem']==id_)):raise ValueError('Contagem difere dos centros.')
        for x,y in hs+ds:
            if not (0<=x<int(m[id_]['largura_px']) and 0<=y<int(m[id_]['altura_px'])):raise ValueError('Coordenada fora da imagem.')
        pares=associar(hs,ds,raios[0]);met=metricas(len(hs),len(ds),len(pares))
        resultados.append(dict(id_imagem=id_,avaliador=avaliador,tolerancia_px=raios[0],contagem_manual=len(hs),contagem_automatica=len(ds),**met))
        for raio in raios:
            pp=pares if raio==raios[0] else associar(hs,ds,raio)
            sensibilidade.append(dict(id_imagem=id_,tolerancia_px=raio,**metricas(len(hs),len(ds),len(pp))))
        humanos_usados={h for h,_,_ in pares};deteccoes_usadas={i for _,i,_ in pares}
        for h,i,dist in pares:associacoes.append(dict(id_imagem=id_,classe='VP',id_bovino=hp[h]['id_bovino'],id_deteccao=dp[i]['id_deteccao'],distancia_px=dist))
        for i,p in enumerate(dp):
            if i not in deteccoes_usadas:associacoes.append(dict(id_imagem=id_,classe='FP',id_bovino='',id_deteccao=p['id_deteccao'],distancia_px=''))
        for h,p in enumerate(hp):
            if h not in humanos_usados:associacoes.append(dict(id_imagem=id_,classe='FN',id_bovino=p['id_bovino'],id_deteccao='',distancia_px=''))
        foto=caminho_seguro(raiz,m[id_]['caminho_relativo'])
        if sha256(foto)!=m[id_]['sha256']:raise ValueError('Hash da imagem divergente.')
        with Image.open(foto) as im:rgb=im.convert('RGB')
        desenhada=pintar(rgb,hs,ds,pares)
        # Legenda fora dos pixels da fotografia; imagem sem legenda também preservada.
        desenhada.save(visuais/f'{id_}_pontos.png')
        desenhada.thumbnail((1600,900));painel=Image.new('RGB',(1600,980),'white')
        painel.paste(desenhada,(0,80));d=ImageDraw.Draw(painel)
        d.text((12,8),f'{id_} | {execucao} | diagnostico desenvolvimento | raio {raios[0]}px',font=fonte,fill='black')
        d.text((12,40),f"VP: circulo verde {met['vp']} | FP: X vermelho {met['fp']} | FN: losango ciano {met['fn']}",font=fonte,fill='black')
        painel.save(visuais/f'{id_}_painel.jpg',quality=94)
        print(id_,met,flush=True)
    gravar_csv(saida/'metricas.csv',resultados,list(resultados[0]))
    gravar_csv(saida/'sensibilidade.csv',sensibilidade,list(sensibilidade[0]))
    gravar_csv(saida/'associacoes.csv',associacoes,['id_imagem','classe','id_bovino','id_deteccao','distancia_px'])
    micro=metricas(sum(r['contagem_manual'] for r in resultados),sum(r['contagem_automatica'] for r in resultados),sum(r['vp'] for r in resultados))
    (saida/'avaliacao.json').write_text(json.dumps(dict(finalidade='diagnostico_nao_avaliacao_final',
        status='concluida',configuracao=cfg,ids=ids,micro=micro,
        algoritmo='maxima_cardinalidade_por_caminhos_aumentantes; distancias ordenam arestas; nao minimiza soma global',
        indefinidos='precisao/recall sem denominador: null; F1 com ambos conjuntos vazios: null',
        hashes={'ground_truth':sha256(gt_path),'status':sha256(st_path),'centros':sha256(pasta/'centros.csv'),'particao':sha256(raiz/'dados/metadados/particao_experimental.csv'),'codigo':sha256(Path(__file__))}),ensure_ascii=False,indent=2),encoding='utf-8')
    return resultados


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execucao',required=True)
    parser.add_argument('--config',type=Path,default=RAIZ/'configs/avaliacao_diagnostica.json')
    args=parser.parse_args()
    avaliar(RAIZ,args.execucao,args.config)
