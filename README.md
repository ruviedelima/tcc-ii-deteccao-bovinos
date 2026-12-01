# Detecção e contagem de gado de corte em imagens aéreas utilizando técnicas clássicas de visão computacional

Trabalho de Conclusão de Curso II do Bacharelado em Ciência da Computação do Instituto Federal Farroupilha (IFFar), Campus Frederico Westphalen. Autor: Ruvie Schaefer de Lima. Orientador: Igor Yepes.

O estudo investiga a detecção e a contagem de bovinos em fotografias aéreas. A configuração final é `claros_v2_geometria`.

`Imagem → HSV → contraste local → morfologia → componentes conectados → geometria → centroides → contagem`

## Dados e resultados

As 52 fotografias foram divididas temporalmente em 37 de desenvolvimento (IMG_001–037) e 15 de teste reservado (IMG_038–052). Duas anotações humanas independentes foram seguidas de adjudicação por um responsável. A referência congelada `v1_20261120` contém 935 ocorrências confirmadas, com 739 no desenvolvimento e 196 no teste. As correspondências entre centros e referência foram estabelecidas um a um, até 30 pixels de distância euclidiana. A independência espacial entre as partições não foi comprovada.

| Experimento | Imagens | VP (TP) | FP | FN | Precisão | Revocação | F1 | MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Teste definitivo, 20/11/2026 | 15 | 181 | 21 | 15 | 89,60% | 92,35% | 90,95% | 1,73 |
| Diagnóstico no desenvolvimento, 25/11/2026 (horário local) | 37 | 646 | 352 | 93 | 64,73% | 87,42% | 74,38% | 7,97 |

O diagnóstico complementar foi realizado após o teste definitivo, por solicitação do orientador, nas imagens usadas no desenvolvimento. Seus números caracterizam esse conjunto e têm caráter retrospectivo.

## Ambiente

Python **3.11.9**, pacote `opencv-python` **4.13.0.92**, NumPy **2.4.2** e Pillow **11.3.0**, conforme os registros das duas rodadas. As três bibliotecas são essenciais e estão fixadas em [requirements.txt](requirements.txt). O conjunto selecionado dispensa bibliotecas opcionais. SQLite é parte da biblioteca padrão do Python e é usado pelo executor para leitura da referência congelada em uma reprodução integral.

## Conteúdo

| Pasta | Conteúdo |
| --- | --- |
| [src/](src/) | Detector final e módulos usados na inferência, associação e avaliação definitiva. |
| [configs/](configs/) | Configuração geométrica, configuração de segmentação herdada e arquivo de controle congelado da rodada. |
| [analise_orientador_20261125/](analise_orientador_20261125/) | Executor original do diagnóstico complementar, disposto para resolver a raiz do repositório. |
| [imagens/](imagens/) | 52 fotografias originais organizadas em desenvolvimento e teste. |
| [dados/metadados/](dados/metadados/) | Partição pública por ID e hashes das partições originais. |
| [dados/referencia_adjudicada/v1_20261120/](dados/referencia_adjudicada/v1_20261120/) | CSV com 935 pontos adjudicados, resumo por imagem e manifesto de integridade. |
| [resultados/avaliacao_final/](resultados/avaliacao_final/) | Métricas do teste, tabelas do artigo, manifestos originais e extrato de execução. |
| [resultados/diagnostico_complementar/](resultados/diagnostico_complementar/) | Métricas de desenvolvimento e extrato de execução. |
| [docs/](docs/) | Reprodutibilidade, inventário, auditoria e pendências da publicação. |

Abra `agregados.json` e `metricas_por_imagem.csv` na rodada correspondente. Consulte [reprodutibilidade](docs/reprodutibilidade.md) para conferir o [manifesto da cópia](docs/manifesto_sha256.csv) e os hashes históricos. O pacote permite auditar os registros preservados e executar partes da implementação com as imagens incluídas.

## Fotografias e referência no repositório privado

As 37 fotos de [desenvolvimento](imagens/desenvolvimento/) (IMG_001–037) e as 15 de [teste](imagens/teste/) (IMG_038–052) mantêm nomes, bytes e metadados originais. O arquivo [pontos_referencia.csv](dados/referencia_adjudicada/v1_20261120/pontos_referencia.csv) contém as coordenadas dos 935 pontos congelados. Consulte o [manifesto SHA-256](docs/manifesto_sha256.csv) para relacionar cada nome de fotografia ao ID experimental e conferir o hash. A pasta destina-se a um repositório privado. A [reprodutibilidade](docs/reprodutibilidade.md) descreve os insumos adicionais exigidos pelos executores congelados.

## Referência bibliográfica

LIMA, Ruvie Schaefer de. *Detecção e contagem de gado de corte em imagens aéreas utilizando técnicas clássicas de visão computacional*. 2026. Trabalho de Conclusão de Curso (Bacharelado em Ciência da Computação) — Instituto Federal Farroupilha, Campus Frederico Westphalen, 2026. Orientador: Igor Yepes. Versão revisada em 30 de novembro de 2026.
