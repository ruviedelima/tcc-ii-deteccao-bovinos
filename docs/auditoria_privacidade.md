# Auditoria de privacidade e integridade

## Auditoria histórica da seleção inicial

- Revisão de uma lista explícita de Python, JSON, CSV, Markdown e arquivos de controle do Git. Varredura textual por padrões de credenciais, chaves, e-mails, caminhos pessoais e campos de geolocalização. Os CSVs selecionados foram inspecionados pelos cabeçalhos e finalidade; ficam ausentes coordenadas, nomes originais de fotografias e datas de captura. A checagem estática é limitada a conteúdo e padrões examinados.
- As coordenadas de anotação são locais à imagem. Com as fotos, localizam ocorrências individuais em cena. O inventário original possui campos geográficos e de captura e poderia, em conjunto com as imagens, vincular as anotações a lugares e datas. Os pontos ficam no local original para decisão específica. Foram selecionadas contagens por ID e hashes.
- O descritor original da referência contém caminho pessoal de backup. A cópia oferece extrato por campos e mantém seu hash. O diagnóstico contém caminho para uma fonte de sistema Windows, documentado por ser uma dependência de renderização.
- Nenhum banco operacional, backup, cache, temporário ou binário de imagem foi selecionado. A auditoria de EXIF/XMP/IPTC continua aplicável a futuras imagens autorizadas. A seleção inicial era inteiramente textual.
- Todos os arquivos ficam abaixo de 25 MiB por arquivo e, portanto, também abaixo do limite de 100 MiB para arquivos em repositórios comuns. [Limites de arquivos do GitHub](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)

## Integridade e documentação científica

- codigo config — 11 de 11 hashes históricos conferidos no original.
- referencia — 20 de 20 hashes históricos conferidos no original.
- entradas teste — 28 de 28 hashes históricos conferidos no original.
- entradas diagnostico — 28 de 28 hashes históricos conferidos no original.
- saidas teste — 35 de 35 hashes históricos conferidos no original.
- entrega artigo — 75 de 75 hashes históricos conferidos no original.
- executor diagnostico — 1 de 1 hashes históricos conferidos no original.

- O SHA-256 do descritor adjudicado coincide com o arquivo lateral e com o registro definitivo. As partições originais coincidem com os hashes registrados e têm a mesma distribuição por ID. O resumo adjudicado confirma 739 + 196 = 935 ocorrências.
- A versão do ambiente e o raio de 30 px foram conferidos nos dois registros de execução. IDs, totais e métricas arquivadas foram comparados com os registros disponibilizados, com o teste reservado e o diagnóstico retrospectivo documentados separadamente.
- A sintaxe Python, o JSON, os vínculos Markdown locais e os hashes da cópia foram verificados. O código e os resultados selecionados em cópia integral mantêm seus bytes. A preparação ocorreu por leitura, cópia e verificações estáticas, sem reexecutar inferência, recalcular as métricas ou escrever em bancos.

## Registro anterior de 30/11/2026 · segregação inicial

A autorização localizada refere-se à execução experimental. A busca no projeto não confirmou autorização de compartilhamento das imagens e dos pontos com os colaboradores pretendidos. Os dados foram copiados para uma pasta fora do OneDrive e da árvore destinada ao GitHub, com ACL do Windows restrita à conta atual, ao sistema e aos administradores locais.

- Os 52 arquivos JPG são MPO com imagem principal de 4.000 × 2.250 pixels e um quadro secundário embutido. Foram examinados EXIF, XMP, indicadores IPTC, comentários e marcadores de metadados do quadro secundário.
- Os 52 arquivos têm campos EXIF de latitude e longitude. Em 27 há pares numéricos válidos e não nulos; em 25 as frações armazenadas são inválidas. As coordenadas válidas podem revelar a posição da captura e, junto ao conteúdo visual, a localização de propriedades. Os 52 também trazem data e hora, marca e modelo, número de série do corpo e campos de altitude. Há campos descritivos de texto. Nas verificações feitas não foram identificados campos padronizados preenchidos de autoria ou contato nem campos IPTC de localização. A análise de metadados não certifica ausência de terceiros identificáveis no conteúdo das cenas nem identifica os titulares das propriedades.
- O CSV de referência preserva todos os pontos, sua origem e os identificadores de anotações associados. Com as fotos, permite localizar cada ocorrência anotada. Os valores de GPS, os números de série, os nomes originais dos arquivos e as coordenadas de anotação ficaram na área restrita.
- As 37 fotos de desenvolvimento somam **151.585.989 bytes** e as 15 de teste somam **61.173.738 bytes**. O CSV tem **91.479 bytes**. O menor arquivo de imagem tem **3.953.920 bytes** e o maior, **4.283.879 bytes**. Todos ficam abaixo de 25 MiB por arquivo. Nenhum precisa de Git LFS pelo tamanho. [Limites de arquivos do GitHub](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)
- Os 52 hashes são distintos. Foram conferidos com o inventário e com as duas rodadas. Todos os 20 hashes de arquivos da referência congelada conferiram no original, inclusive o CSV de pontos copiado. A conferência confirmou 739 pontos de desenvolvimento e 196 de teste, totalizando 935. Todos os pontos têm ID de imagem válido e coordenadas dentro dos limites em pixels. Nenhuma rodada foi executada.

## Composição atual para GitHub privado

Por decisão do responsável, os 52 originais e o CSV adjudicado integram a pasta do repositório privado. Os metadados e coordenadas descritos no registro anterior estão presentes nos arquivos incluídos. A unificação usou as cópias já verificadas e reconferiu os hashes, sem repetir a análise de metadados.
