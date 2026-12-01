# Reprodutibilidade

## Inspeção do código

1. Identifique `claros_v2_geometria` em [detector_geometria.py](../src/detector_geometria.py) e [claros_v2_geometria.json](../configs/claros_v2_geometria.json). A segmentação clara preexistente é uma dependência direta e está em [detector_claros.py](../src/detector_claros.py) e [detector_claros_v1.json](../configs/detector_claros_v1.json).
2. No HSV do OpenCV, os limites são H 0–179, S 0–60 e V 160–255. A suavização é de 3 px, a janela de fundo é de 51 px e o contraste mínimo é 12. A abertura é de 3 px e o fechamento de 5 px, com reconstrução de regiões e preenchimento de buracos. Os filtros da segmentação usam área de 25–35.000 px², alongamento máximo 4,5 e ocupação mínima 0,2. O filtro geométrico final exige comprimento mínimo de 25 px e raio interno mínimo de 5 px. O centro é o centroide.
3. O [arquivo de controle da rodada](../configs/avaliacao_final_v2_pesquisador_20261120.lock.json) registra raio de associação de 30 px. Em [avaliar_diagnostico.py](../src/avaliar_diagnostico.py), a associação por caminhos aumentantes maximiza a quantidade de pares 1:1 dentro do raio. A ordem de distâncias orienta a busca. VP são pares, FP são detecções sem par e FN são referências sem par. Precisão = VP/(VP+FP), revocação = VP/(VP+FN), F1 = 2VP/(2VP+FP+FN). O erro absoluto é a diferença absoluta entre as contagens por imagem. A média desses erros é o MAE. O agregador está em [executar_avaliacao_final_adjudicada.py](../src/executar_avaliacao_final_adjudicada.py).

## Auditoria dos resultados registrados

- Confira as versões nos extratos de [teste](../resultados/avaliacao_final/final_v2_20261120_rodada01/execucao_extrato.json) e [diagnóstico](../resultados/diagnostico_complementar/dev_v2_20261125_rodada01/execucao_extrato.json), e as dependências no [requirements.txt](../requirements.txt).
- Confira a [partição pública](../dados/metadados/particao_publica.csv) e os [hashes das partições originais](../dados/metadados/integridade_particao.json). O CSV público preserva os 52 IDs e a atribuição a cada conjunto. O agrupamento temporal por data fica restrito ao projeto original.
- Consulte os [agregados do teste](../resultados/avaliacao_final/final_v2_20261120_rodada01/agregados.json), a [tabela por imagem](../resultados/avaliacao_final/final_v2_20261120_rodada01/metricas_por_imagem.csv) e a [auditoria arquivada](../resultados/avaliacao_final/final_v2_20261120_rodada01/artigo/auditoria_resultados.json).
- Consulte os [agregados do diagnóstico](../resultados/diagnostico_complementar/dev_v2_20261125_rodada01/agregados.json) e a [tabela por imagem](../resultados/diagnostico_complementar/dev_v2_20261125_rodada01/metricas_por_imagem.csv). O extrato documenta os 37 IDs processados e a lista vazia de IDs do teste.
- Compare o [manifesto da referência](../dados/referencia_adjudicada/v1_20261120/manifesto_integridade.json), os [hashes brutos do teste](../resultados/avaliacao_final/final_v2_20261120_rodada01/artigo/hashes_dados_brutos.json) e o [manifesto da entrega](../resultados/avaliacao_final/final_v2_20261120_rodada01/artigo/manifesto_entrega.json). Esses documentos preservam hashes de arquivos sob guarda do pesquisador, inclusive dos artefatos ausentes da cópia.

Para verificar o [manifesto da cópia](manifesto_sha256.csv) no PowerShell, execute na raiz do repositório. O CSV descreve todos os demais arquivos e fica fora da própria lista.

```powershell
foreach ($entrada in Import-Csv -LiteralPath docs/manifesto_sha256.csv) {
    if (-not (Test-Path -LiteralPath $entrada.arquivo -PathType Leaf)) {
        throw "Arquivo ausente: $($entrada.arquivo)"
    }
    $arquivo = Get-Item -LiteralPath $entrada.arquivo -Force
    $hash = (Get-FileHash -LiteralPath $arquivo.FullName -Algorithm SHA256).Hash
    if ($hash -ne $entrada.sha256 -or $arquivo.Length -ne [long]$entrada.bytes) {
        throw "Arquivo divergente: $($entrada.arquivo)"
    }
}
"Manifesto conferido."
```

## Reprodução parcial

Use Python 3.11.9 em um ambiente virtual e instale com `python -m pip install -r requirements.txt`. Na raiz da cópia, execute este exemplo em um console Python apontando para uma imagem de uso autorizado, fora do conjunto de teste. Ele lê os parâmetros preservados e imprime a contagem em memória.

```python
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path("src").resolve()))
from detector_classico import ler_rgb
from detector_claros import carregar_configuracao
from detector_geometria import detectar

config = json.loads(Path("configs/claros_v2_geometria.json").read_text(encoding="utf-8"))
segmentacao = carregar_configuracao(config["configuracao_segmentacao"])
rgb = ler_rgb(Path("caminho/para/imagem_autorizada.jpg"))
_, _, candidatos, _ = detectar(
    rgb, segmentacao, config["comprimento_min_px"], config["raio_interno_min_px"]
)
print(len(candidatos))
```

As funções `associar` e `metricas` aceitam pontos sintéticos para examinar o pareamento e as métricas.

## Reprodução integral

O executor definitivo é [executar_avaliacao_final_adjudicada.py](../src/executar_avaliacao_final_adjudicada.py). Aceita uma raiz de trabalho explícita por `--raiz`. O modo `--verificar-integridade` é destinado à conferência das entradas em um ambiente privado completo. Ele exige a partição original e a final, o inventário original, os registros de autorização e decisão, o descritor adjudicado e os arquivos congelados exigidos por seus hashes, entre eles o snapshot SQLite de referência. A reprodução da inferência requer também as fotografias originais nos caminhos do inventário e autorização aplicável à execução. Os valores arquivados correspondem à rodada de 20/11/2026.

O executor do diagnóstico é [executar_diagnostico.py](../analise_orientador_20261125/executar_diagnostico.py). No projeto de origem ele fica junto aos materiais do artigo. Aqui está no primeiro nível de pastas para a raiz inferida por `parents[1]` coincidir com a raiz do repositório. Os bytes são idênticos. Além das entradas validadas pelo executor definitivo, usa as fotografias de desenvolvimento e confronta cinco casos históricos com centroides e máscaras já preservados. Para montar painéis, o código contém a dependência de fonte de sistema `C:/Windows/Fonts/arial.ttf`. Preserve a disposição das pastas esperadas em um ambiente privado de trabalho.

Esta cópia permite examinar código, partição, evidências numéricas, imagens originais e pontos de referência. A reprodução integral exige os insumos adicionais e o ambiente descritos acima. As proteções do executor e o código científico foram preservados.

### Conferência das fotografias e da referência incluídas

O repositório contém os [37 originais de desenvolvimento](../imagens/desenvolvimento/), os [15 originais de teste](../imagens/teste/) e o [CSV congelado de pontos](../dados/referencia_adjudicada/v1_20261120/pontos_referencia.csv). O manifesto do pacote relaciona os 52 IDs da partição aos nomes originais e registra os tamanhos e hashes dos 53 insumos. Os hashes das fotos coincidem com o inventário congelado e com os registros de execução das duas rodadas. O CSV de 935 pontos coincide com o manifesto da referência. Os pontos correspondem às contagens por imagem e estão dentro das dimensões registradas.

Com acesso autorizado, esses insumos permitem examinar as cenas e os pontos e planejar uma conferência independente do detector. Para usar os executores congelados integralmente ainda é necessário reconstruir a estrutura privada esperada. As fotos devem estar nos caminhos de `dados/dataset_fotos_gado/` indicados no inventário original. Também são necessários o inventário congelado, os CSVs integrais da partição, a autorização experimental e a decisão associada, o descritor e os demais artefatos da referência, incluindo o snapshot SQLite. O diagnóstico exige ainda as máscaras e os centroides históricos que compara. A associação publicada em resumo pode ser inspecionada no código. Para auditar pares individuais da rodada arquivada também são necessários os registros detalhados de centroides e associações, que permanecem no projeto original.
