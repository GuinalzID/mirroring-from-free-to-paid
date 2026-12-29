# 11 · Transporte, permissões e custo por modalidade

O objetivo é evitar trabalho antes de contratar mais capacidade. O [motor](../workflows/mirror.py) conserva duas fronteiras. A origem decide o conteúdo e o destino decide a entrega. Uma comparação só é segura depois de confirmar o par, a revisão gerenciada, o inventário completo e os caminhos removidos.

## Escolha da rota

| Necessidade | Operação escolhida | Por que manter essa operação |
| --- | --- | --- |
| Histórico já compartilhado | [Atualização de referência](https://docs.github.com/en/rest/git/refs#update-a-reference) com `force: false` no fork privado | Um avanço sobre objetos já acessíveis não precisa copiar arquivos. [Sync Fork](https://docs.github.com/en/rest/branches/branches#sync-a-fork-branch-with-the-upstream-repository) não recebe o SHA exato aprovado para a origem. Não criaremos rede ou merge por conveniência. |
| Instantâneo de projeto com histórico independente | `perfil: projeto` e manifesto de todos os arquivos aprovados | Enviar a referência de origem também compartilharia ancestrais, arquivos apagados e potencialmente controles executáveis. O instantâneo admite arquivos regulares dentro dos limites do perfil. Não é uma cópia de todas as refs nem preserva modos executáveis. |
| Seleção de diretórios ou arquivos | Manifesto por caminho com SHA-256, entrada local ou ZIP do mesmo run | A lista positiva permite excluir segredos e revisar exclusões. Exportar o diretório inteiro sem inventário mudaria essa autorização. |
| Distribuição sem site | `artefatos` ou `publicar: false` | Encerra após conferir a réplica. Nenhum despacho ou job de implantação. |
| Build na origem | Artefato imutável do job sem credenciais de escrita | O motor confere proveniência e digest e lê o ZIP em memória. Não extrai nem recompila. O ZIP ainda precisa ser baixado para verificar a seleção. |
| Build no destino | Projeto e hook próprio na principal confiável | Apenas fontes aprovadas viajam. O consumidor escolhe compilador, cache, testes e saída. Sem framework obrigatório. O build é evitado quando a execução correspondente já existe na janela de pesquisa. |
| Site pronto | Upload e deploy oficiais do Pages | A preparação separa controles do conteúdo público. Jobs separados limitam escrita e OIDC à implantação. A conferência HTTPS detecta cache antigo mesmo quando o deploy terminou. |

### Histórico compartilhado

A [política de forks do GitHub](https://docs.github.com/en/pull-requests/reference/forks) condiciona criação e acesso à rede. A organização Free não pode **receber** um fork privado. A política do proprietário pode impedir o fork mesmo em Team. Ter um colaborador comum não concede permissão para compartilhar histórico.

Somente para uma rede **já compartilhada e autorizada**, use um arquivo local revisado com os IDs reais. Não substitua o controle de um par independente. A referência de destino já deve existir e ser dedicada, sem publicação ou automações acionadas por push. Revise o histórico inteiro, inclusive remoções e dados antigos, e mantenha backup. Execute o motor confiável do pacote fora de Actions.

```json
{
  "origem": "Equipe/Projeto",
  "origem_id": 101,
  "destino": "Outra/Projeto",
  "destino_id": 202,
  "perfil": "projeto",
  "publicar": false,
  "branch_destino": "copia-revisada",
  "remocoes": []
}
```

```sh
python -I -B workflows/mirror.py --fork-privado par.json --de "$SHA_ATUAL" --aprovar-historico-ate "$SHA_REVISADO"
```

O operador fornece dois SHAs completos. A origem deve ser a raiz privada direta do fork. A candidata precisa estar visível no destino. A operação não cria refs, não usa a principal do fork, não integra PR nem habilita Pages. Recusa Pages ativo, workflows nas árvores, modos incompatíveis, inventário truncado, exclusões ausentes de `remocoes` e ponta inesperada. O servidor exige avanço sem força. Após uma resposta incerta, confira a referência antes de repetir. O comando não desfaz histórico compartilhado nem o torna independente. Testado com respostas simuladas. Não converter um par isolado para experimentar esta rota.

## Acesso mínimo

- **Operador com acesso comum**. O comando de fork usa a sessão local de `gh api` em github.com, sem copiar o token. Leitura de Contents na origem e escrita no destino. A plataforma decide a autorização efetiva em cada consulta e no avanço, inclusive regras de branch e política da organização.
- **Acesso parcial ou separado**. Para o comando local, defina apenas `ORIGIN_TOKEN` ou `MIRROR_TOKEN` para a ponta que requer outra autorização, ou ambos para identidades distintas. Nunca registre credenciais no JSON ou nos logs. Se o acesso necessário não existir, pare. Não há elevação automática.
- **Actions do par independente**. O [GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token) está limitado ao repositório do workflow. Use o token nativo na origem e nos jobs do destino. Só o emissor exige acesso complementar ao outro privado, por token granular ou de instalação autorizado. Contents escrita para a réplica, Actions escrita apenas para despacho, Pages leitura se houver Pages. A permissão de um colaborador verificada na convenção de nomes não substitui esse acesso. Prefira destino explícito para dispensar a consulta de convenção.
- **Isolamento**. O bloqueio de forks no transporte seletivo, na transição e no supervisor é regra do produto. A visibilidade e o ciclo de vida da rede não são independentes. Apenas o comando acima aceita compartilhamento explícito. Não aprove uma atualização com poderes sobre uma rede inteira.

## O que ainda consome recursos

1. **Entrada e autenticação**. O checkout raso usa seleção esparsa do motor e JSON, mais `entrada/` quando não há ZIP. A governança opcional requer o checkout de trabalho. O destino lê só o motor da principal e materializa o site uma vez. Preserve o isolamento do job que recebe o secret. Não rode código do build ali.
2. **Igualdade**. IDs Git são calculados sobre os bytes validados. Caminho e objeto iguais em todo o inventário dispensam escrita e transporte Git ao destino. A conferência final de identidade e pontas evita confirmar uma revisão superada. A verificação de origem continua usando o manifesto SHA-256.
3. **Diferenças**. A [Git Trees API](https://docs.github.com/en/rest/git/trees#create-a-tree) aceita `base_tree`, conteúdo textual ou SHA e remoção explícita com SHA nulo. Reutilize blobs presentes na árvore, mesmo depois de uma renomeação. Só envie cada conteúdo novo uma vez. Textos UTF-8 de uso único cabem numa janela agregada de 600.000 bytes JSON. Os demais usam blobs. Ao trocar arquivo por diretório ou vice-versa, liste a árvore final com os IDs já conhecidos para evitar comandos sobrepostos. Confira a árvore retornada antes do commit.
4. **Lote**. Em `volume` e `projeto-amplo`, mais de oito objetos fora da janela ou mais de 1 MB desses dados selecionam Git. São heurísticas locais para conter chamadas e expansão base64, não limites da plataforma ou garantia de preço mínimo. O [fetch filtrado](https://git-scm.com/docs/git-fetch) pede só uma revisão sem blobs. Git pode buscar objetos necessários ou ignorar o filtro em servidor incompatível. O índice temporário parte da árvore existente, incorpora as mudanças e envia por push sem força. Sem checkout ou histórico da origem. A recuperação de escrita incerta só troca de transporte se o pai ainda coincidir.
5. **Publicação e retomada**. O despacho consulta as últimas 100 execuções do workflow e reutiliza a da revisão. Após falha, cancelamento ou timeout confirmado, corrija a causa e use **Re-run jobs** na origem vigente. A tentativa superior a 1 permite um novo despacho da mesma réplica. Na perda da resposta, o motor procura a execução nova sem repetir o POST. Fora da janela de pesquisa, confira o histórico manualmente. Não há deduplicação ilimitada.
6. **Espera**. O padrão mantém a prova síncrona exigida pelas integrações antigas. Após conclusão, não consulta novamente o run enquanto aguarda HTTPS. Com `aguardar: false`, somente o destino aguarda o deploy e verifica o site. O emissor entrega `execucao`, com `verificado` e `hook_concluido` falsos. Use a conclusão no destino para prosseguir. Isso evita uma credencial de retorno entre organizações. Pode haver breve sobreposição no despacho. O supervisor com prova de entrega ainda espera o recibo.
7. **Manutenção e recuperação**. O [supervisor](10-agente-actions.md) é manual por padrão e confere a release pública antes de baixar um ZIP. O diário privado sustenta retomada após queda do runner. A [reserva de migração](08-transicao.md) preserva o TAR original para recuperação. Não repetir captura ou transpilação a cada consulta. A biblioteca não executa um agendador por cliente.

## Medição reproduzível

Ensaio de 29/12/2026 em dois repositórios privados exclusivos, origem Free e destino Team com colaborador comum. Execução local via GitHub CLI, duas branches inéditas, sem modificar as principais. Base v0.0.13 e candidato da FT-046. O cenário contém três arquivos de 1.024 bytes, JSON e marcador vazio. Dados sintéticos injetados na entrada de `publicar()` com a referência verdadeira da origem. O ensaio não mede checkout, obtenção de artefato nem publicação de site.

| Caso | Chamadas ao destino | Bytes enviados | Bytes recebidos | Duração total em segundos |
| --- | ---: | ---: | ---: | ---: |
| Inicial | 17 → 12 | 5585 → 4075 | 24225 → 23365 | 19,77 → 15,19 |
| Igual | 15 → 8 | 5212 → 0 | 24564 → 20254 | 15,91 → 10,12 |
| Unitária | 17 → 12 | 5585 → 1514 | 26360 → 25500 | 19,24 → 14,89 |
| Inclusão | 18 → 12 | 7098 → 1518 | 27000 → 25968 | 21,45 → 14,70 |
| Remoção | 17 → 12 | 5585 → 492 | 26594 → 25734 | 21,92 → 14,50 |
| Renomeação | 17 → 12 | 5588 → 587 | 26366 → 25506 | 23,58 → 14,47 |
| Massa | 17 → 12 | 5588 → 3685 | 26369 → 25509 | 20,51 → 14,76 |
| Recusa | 5 → 5 | 0 → 0 | 11876 → 11876 | 5,81 → 5,98 |
| **Total** | **123 → 85** | **40241 → 11871** | **193354 → 183712** | **148,19 → 104,61** |

Cada coluna mostra antes → depois. No conjunto, o destino recebeu **70,5% menos bytes de corpo**. A origem usou 30 leituras, 0 bytes de corpo enviado e 106.680 recebidos em cada série. O tempo inclui os dois lados e inicialização dos processos locais de CLI. Os bytes são corpos JSON de requisição e saída da CLI, sem cabeçalhos, TLS ou compressão HTTP. Não extrapole uma execução para outra rede.

| Recurso no ensaio | Origem Free | Destino Team |
| --- | --- | --- |
| Credencial e instalação | Uma sessão local do operador já autorizado, leitura do par | Mesma sessão, escrita em referências de laboratório. Sem novo secret, instalação ou rotação |
| Jobs e minutos Actions do transporte local | 0 jobs e 0 minutos | 0 jobs e 0 minutos. Não houve despacho para Pages |
| Armazenamento por série | Nenhuma gravação | Uma raiz e seis commits de réplica. Zero commits em igualdade e recusa. Sem artefato Actions. O tamanho físico de objetos compactados e eventuais órfãos não é inferido dos bytes JSON |
| Faturamento | Nenhum runner contratado pelo comando | Sem medição de fatura, tarifa do plano ou custo de máquina local. Não há afirmação de custo total zero |

Para estimar implantação, some os minutos faturáveis por job em cada proprietário e o armazenamento conforme retenção. Aplique a tarifa do runner e desconte a franquia ainda disponível da conta. Consulte os [exemplos e cotas no guia](../README.md#custos-e-limites) e a [cobrança oficial](https://docs.github.com/en/billing/concepts/product-billing/github-actions). Com espera síncrona, o tempo da fila do destino também pode ocupar a origem. O modo assíncrono reduz essa parcela, sem garantir economia de uma unidade inteira.

### Repetir

Use apenas laboratórios descartáveis privados sem automação de push ou Pages por branch. O [ensaio](../tools/ensaio_delta.py) cria e mantém duas branches com prefixo `ensaio21-`. Não use produção. Confira a tag v0.0.13, os planos, os colaboradores e as identidades antes de rodar.

```sh
python -B -m unittest test_delta test_preservacao test_promocao
python -B -m tools.ensaio_delta --origem "$ORIGEM" --origem-id "$ID_ORIGEM" --destino "$DESTINO" --destino-id "$ID_DESTINO" --criar-branches-de-teste
```

A saída mostra versão, caso, chamadas e bytes enviados/recebidos na origem, depois no destino, duração e indicador de avanço. O preparo e as provas de falha e disputa ficam fora da tabela. Nas duas séries, interromper antes do PATCH manteve o pai, retomar avançou uma vez e o GitHub recusou o segundo avanço concorrente com HTTP 422. A ponta vencedora permaneceu intacta.

### Verificação de colaboradores

Antes da medição, consulte os [colaboradores efetivos](https://docs.github.com/en/rest/collaborators/collaborators#list-repository-collaborators) de cada repositório, inclusive acesso por equipe, política da organização e proprietários. Uma comparação apenas de membros ou de colaboradores diretos pode omitir acessos. O comando abaixo lê todas as páginas, compara IDs numéricos e imprime apenas contagens. Exige a CLI `gh` com suporte a `--paginate --slurp`.

```sh
python -B -m tools.ensaio_delta --origem "$ORIGEM" --origem-id "$ID_ORIGEM" --destino "$DESTINO" --destino-id "$ID_DESTINO" --verificar-acessos --exigir-sem-colaborador-comum
```

Para apenas contar, omita `--exigir-sem-colaborador-comum`. Em um laboratório com titulares distintos, injete `ORIGIN_TOKEN` e `MIRROR_TOKEN` pelo ambiente protegido do operador, um por repositório. Sem a variável da ponta, a CLI usa a autenticação habitual. Nunca passe o valor como argumento. Para a matriz disjunta, substitua `--verificar-acessos` por `--criar-branches-de-teste` e mantenha a exigência. A ferramenta recusa acesso incompleto, lista vazia, IDs inválidos ou repetidos e interseção positiva. Reconfere os conjuntos após cada série. A prova vale para os instantes medidos. Não remova proprietários ou desative proteções para produzir o resultado.

### Prova hospedada com transporte local

Em 29/12/2026, com um colaborador comum, cada job de isolamento recebeu somente `contents: read`. O GET do próprio privado retornou 200 e o GET do outro retornou 404 nas duas direções. Isso comprova o limite dos [tokens nativos](https://docs.github.com/en/actions/concepts/security/github_token) naquele momento. A comparação das listas continuou indicando um colaborador comum.

Para repetir, preserve primeiro a revisão anterior e compare índice e marcador por HTTPS. Prepare em Actions uma entrada sintética com índice e arquivo de prova, com manifesto. Confira a procedência e o digest do ZIP via `validar_build`. Nesta rodada o operador local chamou `publicar` e `disparar` com a sessão da CLI. Os jobs oficiais de Pages rodaram no destino. Compare por versão a primeira gravação e a repetição, incluindo JSON e marcador vazio na réplica.

| Medida | v0.0.13 | v0.0.14 |
| --- | ---: | ---: |
| Origem por passagem, leituras e bytes recebidos | 4 / 14.224 | 4 / 14.224 |
| Destino inicial, chamadas e bytes enviados / recebidos | 16 e 2.835 / 23.674 | 12 e 2.114 / 22.986 |
| Destino na repetição, chamadas e bytes enviados / recebidos | 14 e 2.461 / 23.753 | 8 e 0 / 20.059 |
| Transporte local inicial / repetição, segundos | 19,31 / 15,64 | 14,86 / 9,74 |
| Conteúdo lógico da réplica, bytes | 1.363 | 1.384 |
| Job de preparo no Free, segundos / ZIP em bytes | 6 / 1.242 | 6 / 1.242 |
| Jobs de conferência e publicação no Team, segundos | 12 + 14 | 10 + 16 |
| Artefato de Pages, bytes | 1.090 | 1.090 |

A diferença de tamanho das réplicas corresponde à configuração assíncrona. A medição de transporte inclui apenas as chamadas de `publicar`. Não soma os checkouts, o download do ZIP, os despachos nem as sondagens externas. Houve uma execução por condição, insuficiente para estimar variabilidade. A repetição não criou novo commit em nenhuma versão. O tempo somado dos dois jobs de destino foi igual.

Na v0.0.14, despachar a revisão correta com a branch incompatível provocou falha na conferência e pulou a implantação. A versão anterior continuou acessível. Uma tentativa comum retornou `PUBLICACAO_FALHOU`. A retomada explícita usou a mesma revisão e conferiu HTTPS no destino. O operador verificou três respostas públicas e três caminhos privados com 404. A nova consulta devolveu a mesma execução. Ao final, implantar novamente a revisão original restaurou os bytes do índice e do marcador. As duas árvores de controle voltaram aos IDs iniciais por novos commits, sem força.

| Total desta rodada, incluindo isolamento e restauração | Free | Team |
| --- | ---: | ---: |
| Execuções / jobs iniciados | 3 / 3 | 5 / 8 |
| Tempo somado dos jobs | 16 s | 85 s |
| Artefatos criados | 2.484 bytes | 3.217 bytes |
| Estimativa com um minuto por job curto a US$ 0,006 | US$ 0,018 | US$ 0,048 |

A falha induzida usou 9 s e a restauração, 21 s. O [endpoint por execução](https://docs.github.com/en/rest/actions/workflow-runs#get-workflow-run-usage) indicou zero milissegundos faturáveis mesmo com jobs ativos. O [resumo diário](https://docs.github.com/en/rest/billing/usage#get-billing-usage-summary-for-an-organization) filtrado por laboratório mostrou valor líquido zero para computação na consulta, com outras cargas do dia e defasagem de contabilização. Esses dados não isolam o preço final da rodada. O esforço adicional incluiu dois testes manuais de acesso, validação do ZIP, alternância dos controles e restauração das árvores. Esta modalidade não instalou credencial externa no runner.

### Emissor oficial no Actions

Em 29/12/2026, o mesmo conteúdo sintético passou pelo fluxo completo de duas versões. O teste usou o perfil `pages` com publicação habilitada. A v0.0.13 aguardou a entrega. Na v0.0.14, `aguardar: false` liberou a origem 27 segundos antes do fim do último job do destino. O sucesso da origem nessa modalidade confirma o despacho. Confira a execução do destino e o marcador HTTPS para confirmar a publicação.

| Medição por versão | v0.0.13 | v0.0.14 |
| --- | ---: | ---: |
| Origem Free · primeiro job + repetição | 70 s + 24 s | 26 s + 13 s |
| Destino Team · dois jobs na entrega | 16 s + 16 s | 10 s + 17 s |
| Novos commits de réplica / implantações ao repetir | 0 / 0 | 0 / 0 |
| Réplica · soma dos quatro arquivos, incluindo configuração | 1.363 bytes | 1.384 bytes |
| Artefato enviado ao Pages | 1.090 bytes | 1.091 bytes |
| Estimativa bruta Free / Team | US$ 0,018 / 0,012 | US$ 0,012 / 0,012 |

**Como reproduzir**

1. Reserve um par de teste e guarde os IDs das árvores de controle, a revisão pública e os bytes do índice e do marcador. Use um ramo de réplica separado por versão, iniciado apenas com `.nojekyll`.
2. Instale os componentes oficiais de cada versão. Envie por push o mesmo índice e um arquivo de texto com seus hashes. Confira a configuração compartilhada byte a byte e o pai do novo commit de réplica.
3. Verifique o índice, o texto e `mirror-version.txt` por HTTPS. A configuração, o motor e o manifesto devem retornar 404. Repita a execução de origem sobre o mesmo SHA. Compare a ponta de réplica e o ID e a tentativa da publicação no destino.
4. Reimplante a revisão de referência e confira os bytes iniciais. O arquivo adicional deve retornar 404. Restaure os controles por avanço normal e compare os IDs das árvores com os iniciais.

As duas versões passaram nessas verificações. A reversão também passou e consumiu dois jobs adicionais de 10 e 11 segundos no destino, com 1.038 bytes enviados ao Pages. A tabela exclui essa reversão. Os tempos vêm de `started_at` e `completed_at` de cada job, incluindo todas as tentativas. O tamanho final vem do registro de upload, que permanece útil quando o artefato deixa de aparecer na listagem.

A estimativa arredonda cada job para minutos inteiros e supõe cobrança integral a US$ 0,006 por minuto. O endpoint de tempo faturável retornou zero para as execuções consultadas. O resumo diário por repositório inclui outras atividades e pode sofrer ajustes. A amostra de uma entrega e uma repetição por versão não isola a variação dos runners, o tráfego total, a franquia consumida ou a fatura final. As contagens de chamadas e corpos da matriz local acima se aplicam apenas àquela medição.

O fechamento da [#21](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/21) depende da matriz com listas disjuntas e de todas as evidências de aceite.

## Política de consumo nulo

A avaliação local de `instalar.py RAIZ --consumo diagnostico` considera as duas contas privadas. `--consumo zero` exige cobertura comprovada de todas as etapas. Antes de instalar, use a opção em **cada** chamada. A verificação não persiste uma preferência e não intercepta comandos externos ou workflows já habilitados. Não habilite o gatilho do consumidor se houver bloqueio. Para uma instalação existente, suspenda previamente o disparo no consumidor.

| Classe JSON | Interpretação | Decisão estrita |
| --- | --- | --- |
| `isenta` | Computação do runner padrão coberta pela isenção de Pages | Cobre apenas essa etapa |
| `franquia` | Uso possível de compute privado, armazenamento de artefatos ou cache | Bloquear |
| `incerta` | Não há garantia para a etapa, o hook ou o serviço externo | Bloquear |

O relatório lista `etapas`, `bloqueios` e `consumo_zero_comprovado`. O código 0 no modo diagnóstico indica que a análise terminou. No modo zero, o código 2 impede a instalação, inclusive com `--aplicar`. Configuração inválida também impede prosseguir. As contas são inferidas dos nomes configurados, sem consultar planos, saldos, faturas ou o conteúdo dos hooks. Etapas condicionais representam exposição possível, sem afirmar que foram executadas.

- **Origem** — o preparo no runner privado, a comparação e o envio podem consumir computação. O ZIP opcional pode consumir armazenamento antes da comparação. `aguardar: false` retira a espera após o despacho.
- **Destino** — o histórico da réplica e a API têm limites próprios. Com publicação, o build do projeto, os testes, o artefato e a confirmação HTTPS precisam de cobertura individual. Só a saída pública deve ir ao Pages.
- **Ambas as contas** — cache, serviços chamados pelos hooks e eventual supervisor precisam ser considerados. A consulta leve ainda pode ocupar runner. O diagnóstico não executa essas etapas.

A [documentação de cobrança do GitHub Actions](https://docs.github.com/en/billing/concepts/product-billing/github-actions) distingue computação de Pages, artefatos e cache. A isenção de uma etapa não cobre o fluxo inteiro. Para reduzir consumo, escolha réplica sem publicação quando suficiente, supervisor sob demanda e despacho assíncrono quando houver verificação no destino. Para **zero obrigatório**, mantenha o fluxo inativo. Uma nova rota só será classificada como integralmente isenta após demonstrar primeira entrega, repetição, alteração e retomada nas duas contas.

## Confirmação de projeto sem espera

Para o [hook de projeto](05-projetos.md), use `"perfil": "projeto", "publicar": true, "aguardar": false` em `destino.json`, sem `espera_segundos`. O envio continua entregando `origem`, `replica`, `arvore` e `execucao`. Conserve os quatro campos no diário privado da origem antes de prosseguir. Os dois booleanos do envio ficam falsos. Somente o novo recibo com `estado=confirmado` atesta site publicado. As integrações síncronas permanecem disponíveis.

### Antes de transportar

Execute na origem protegida sobre o SHA integrado, após autorizar o push e validar a seleção completa. No passo de leitura do motor instalado, configure `ORIGIN_TOKEN` da origem com Contents leitura e `MIRROR_READ_TOKEN` restrito ao destino com Contents e Actions leitura. Prefira destino explícito. O destino implícito ainda exige conferir o mantenedor. Não execute código do projeto com os tokens. Mantenha o token de transporte só no envio.

```sh
motor=.github/guinalzid/mirroring-from-free-to-paid/mirror.py
python3 -I "$motor" --comparar-projeto --origem "$SHA" --entrada preparado
```

`preparado/` contém `mirror.json` e `projeto/`. A consulta valida os arquivos selecionados, o controle integrado, as identidades, as pontas e o inventário recursivo da réplica. Em `enviar`, use o fluxo normal com todos os controles do ZIP. Em `igual`, reutilize árvore e réplica e pule o ZIP, upload e job de envio **apenas com execução recuperável**. Sem correspondência, reconcilie o histórico protegido ou use o fluxo normal após descartar despacho incerto. Não converta erro em igualdade. Evite criar um job só para essa consulta se a seleção ocorrer em contexto confiável e isolado. Se a seleção executar código do projeto, mantenha o isolamento mesmo com custo adicional.

### Prova do destino

No controle protegido de origem, versione `.github/guinalzid/mirroring-from-free-to-paid/publicacao.json` contendo apenas `{"url":"https://site.example/"}`. O endereço HTTPS canônico pode incluir subdiretórios simples. Não inclua consulta, porta, credenciais ou fragmento. O motor lê esse arquivo pelo SHA da origem. Não aceite URL, hash ou comando de evento externo.

O workflow fixo do destino mantém `publish-<replica>` e os controles de identidade e revisão. Reserve os nomes abaixo a jobs únicos de controle, sem matriz ou prefixo de workflow aninhado. O limite de consulta é de 100 jobs. Controle alterações desse workflow e de seus scripts na principal protegida. O sucesso deve exigir os testes do site, a implantação e as demais provas do consumidor.

1. Em ambiente isolado, compile sem credenciais de escrita ou acesso à origem. Em um job confiável de preparação com nome visível `mirror-package`, valide a saída final sem executá-la. Crie `mirror-version.txt` com os 40 caracteres da réplica, sem quebra de linha. Calcule o SHA-256 dos bytes de `index.html` não vazio, até 16.000.000 bytes. Publique exatamente essa saída imutável no passo chamado `mirror-upload`. Registre os outputs do próprio controle com o ID decimal do artefato retornado pelo upload, o hash minúsculo e a tentativa produtora. Não derive esses outputs do build sem validação.
2. Use no job de implantação o nome visível abaixo. Os campos vêm do job anterior, cujo ID neste exemplo é `pacote`. O passo chamado `mirror-deploy` deve implantar exclusivamente aquele artefato. Quando o provedor seleciona por nome, faça-o único por run e tentativa, confira o ID antes de implantar e recuse colisões ou substituição. Revalide as pontas depois de aprovações. Não conceda ao projeto a possibilidade de definir nomes de jobs ou substituir a saída validada.

```yaml
needs: pacote
name: mirror-deploy-${{ needs.pacote.outputs.tentativa }}-${{ needs.pacote.outputs.artefato }}-${{ needs.pacote.outputs.indice_sha256 }}
```

A prova usa os [jobs da tentativa exata](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt) e [outputs em nomes de jobs](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#context-availability). Atesta o que o controle protegido declarou e o conteúdo público observado. Não exige guardar um segundo artefato de recibo nem baixar o site inteiro. Não prova outros caminhos do site. Exija as verificações específicas do Blog no workflow. Para nova tentativa, reexecute também o empacotamento. Um deploy isolado com pacote de outra tentativa fica bloqueado.

### Retomada na origem

Use um operador ou supervisor autorizado na origem. Ao receber a conclusão do destino por um canal confiável já disponível, leia o diário e faça uma consulta. Sem canal entre contas, use a [retomada por agenda](#última-entrega-sem-novo-push), inclusive se não houver alterações. O evento de conclusão local de um workflow não atravessa repositórios. Conserve pendências sem prazo implícito de sucesso. Defina alerta antes de expirar o histórico de runs. Não mantenha runner dormindo, não instale cron frequente e nunca entregue ao destino uma credencial de escrita na origem.

```sh
python3 -I "$motor" --confirmar-projeto --origem "$SHA" --replica "$REPLICA" \
  --arvore "$ARVORE" --execucao "$RUN" --tentativa "$TENTATIVA"
```

A tentativa inicial é 1. Grave a tentativa aprovada no diário. Ao autorizar uma repetição, registre a nova tentativa de forma condicional e descarte eventos antigos. Nunca atualize a expectativa automaticamente a partir do último run observado. Se o SHA de origem for diferente do registrado no commit de réplica, acrescente `--entrada preparado` para provar a igualdade completa. Recrie essa seleção de forma determinística a partir da revisão vigente se necessário.

* Confira saída zero e o JSON de confirmação. O motor vincula par, origem, réplica, árvore, execução, tentativa, controle, artefato, hash do índice e URL. Revalida execução e pontas após ler marcador e índice por HTTPS sem seguir redirecionamentos. Pendente, falha, histórico ausente, alteração de controle, tentativa substituída ou divergência interrompem a consulta sem despacho. Recupere o run pelo ID, inclusive fora da janela de busca do emissor.
* Em `CONTROLE_SUPERADO`, preserve o recibo histórico válido. A tentativa antiga não pode certificar o controle novo. Revise o novo controle e autorize nova execução pelo workflow vigente para a réplica ainda atual, com novo ID no diário. Reexecutar o run antigo não atualiza o SHA do controle.
* Serialize por par, preserve o envio em curso e substitua somente candidatos ainda pendentes. Releia a ponta vigente e reconcilie **desde o último recibo publicado**, inclusive remoções e mudanças intermediárias. Não use apenas o diff do último push. Mantenha uma fila durável de divulgação na origem, com inclusão condicional por destino, réplica e canal. Envie a mesma chave ao serviço idempotente. Em resultado incerto sem suporte a idempotência, reconcilie antes de tentar novamente. O motor nunca divulga, agenda, grava o diário ou concede acesso. Uma nova tentativa, SHA equivalente ou revalidação não cria outra divulgação.

## Planejar franquias por conta

A política de consumo nulo da #22 continua bloqueando exposição a franquias. Para **zero cobrança adicional**, o uso das cotas incluídas é permitido. Projete por proprietário e confronte com o consumo real, os limites contratados e os bloqueios de gasto existentes antes de ativar. A estimativa não impõe teto, não altera orçamento e não garante ausência de excedente. Separe cada origem Free, o Team compartilhado, manutenção, cache, armazenamento e demais produtos.

No repositório da biblioteca, rode o estimador local abaixo. Cada valor em `--jobs` representa segundos de um job Linux padrão por tentativa. Some [minutos arredondados por job](https://docs.github.com/en/billing/reference/actions-runner-pricing), incluindo falhas e cancelamentos executados. Para ocupação média divida a soma de MiB × horas retidas dentro do ciclo pelas horas do ciclo, incluindo artefatos trazidos do mês anterior. Confira também picos e o [acúmulo horário](https://docs.github.com/en/billing/concepts/product-billing/github-actions). Use a menor retenção compatível com aprovações e recuperação. Um dia é uma hipótese para pacotes recriáveis. Preserve o diário além da retenção.

```sh
python3 -I tools/capacidade.py --jobs 42 121 45 --mib 90 --horas 24 --extras 31 --outros-min 200 --outros-mib 300
```

A simulação usa 10 sites × 31 entregas, 31 tentativas completas extras na conta e 31 dias. Inclua tentativas parciais e outras cargas nos totais adicionais. Com 20% de reserva sobre 3.000 min e 2.048 MiB, restam 2.400 min e 1.638,4 MiB médios. Sem extras ou outras cargas, isso equivale a 7,74 min por entrega e 163,84 MiB médios por site. Não há limite de entregas por site. O exemplo soma 1.905 min e 1.290 MiB médios. Com 341 tentativas e mais 78 min, 7 min por tentativa somam 2.465 min, ultrapassando a meta em 65 min. Com 6 min, são 2.124 min e sobram 276 min até a meta. Um job extra por tentativa pode consumir toda a margem. Meça o efeito na conta que executa cada etapa.

## Branches do destino e persistência

O perfil `projeto` publicado pelo workflow usa duas referências permanentes. Poucos commits na principal são esperados. O envio escreve na réplica, enquanto o [despacho](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch) e o controle da implantação usam a principal. O código de projeto não deve poder substituir o workflow que o valida. No Pages com Actions, a publicação usa o artefato preparado.

| Referência | Quando é necessária | O que preservar |
| --- | --- | --- |
| Principal protegida, normalmente `main` | Todo destino com o hook de publicação | Workflow e motor confiáveis. Manter a referência e o histórico. Mudar a ponta exige reconciliar confirmações em curso. |
| `mirror-project` ou branch dedicada configurada | Perfil projeto | Manter a cadeia de commits, a última árvore e o pai para deltas, remoções, confirmação e reversão por avanço. Nunca recriar a cada entrega. |
| `gh-pages` | Réplica padrão de Pages ou artefatos, ou dependência legada | Dispensável no contrato de projeto. Verificar transição, configuração do Pages e outros pares antes de decidir sobre eventual referência antiga. |
| `mirror-bootstrap` | [Transição](08-transicao.md) com reserva | Manter a reserva original na migração, retomada e janela de contingência. Após o aceite e a preservação das evidências, a entrega normal independe desse ramo. |
| `mirror-estado-<origem>-<destino>` e variante `-pre` | Apenas no anfitrião do [agente de atualização](10-agente-actions.md) | Estado durável de atualização, adoção e recuperação. Preservar enquanto houver vínculo, inclusive em pausa. A adoção pode reler o diário anterior. |
| `mirror-update-<versão>` ou proposta manual | [Atualização via PR](09-atualizacao.md) | Temporária até integração e reconciliação. O registro do PR, o SHA integrado, os inventários e o diário permanecem necessários. |
| `dev`, ensaios e ramos particulares | Desenvolvimento ou laboratório | Sem exigência no par de produção. Identificar o dono, dependências externas, revisões exclusivas, proteções e PRs ainda abertos. |

Na adoção, `contexto_adocao` em [atualizar.py](../atualizar.py) lê o SHA da proposta nos metadados do PR fechado. As conferências de ancestralidade e inventário usam commits e a principal protegida. A biblioteca dispensa manter a **referência de proposta** após adoção comprovada, sem pendência ou outro uso. A tabela não autoriza exclusões. Evite gatilhos amplos de push em ramos auxiliares. A quantidade de branches por si só não mede minutos de jobs.

## Diário local para o operador

A ferramenta [retomar_projeto.py](../tools/retomar_projeto.py) acompanha o repositório da biblioteca. Usa o contrato do motor de projeto da v0.0.16. As opções de agenda pertencem à ferramenta do repositório e não alteram o ZIP publicado. Escolha uma revisão confiável da biblioteca e execute com Python 3.12+ em modo isolado. A partir da raiz física da origem no SHA integrado, use um diretório absoluto privado, persistente, fora de qualquer checkout, protegido por permissões do operador (0700 em POSIX, ACL privada no Windows). Não use pasta pública, cache, disco efêmero do runner ou volume compartilhado sem garantias de bloqueio SQLite. Preserve backups consistentes com a ferramenta fechada.

1. No despacho, capture os quatro outputs reais do envio em canal confiável. Registre a tentativa autorizada imediatamente, inclusive se o destino ainda estiver rodando. Para um run novo use 1. Se o envio reutilizou um run anterior, confira seu histórico e a tentativa aprovada. Guarde a `chave` emitida. Perda dos outputs antes desse registro exige reconciliar o despacho antes de qualquer repetição.
2. Use `consultar` sem credencial para recuperar o último pedido, ou acrescente `--chave` para um registro anterior. A resposta `historico` pode conter um recibo antigo. Ela nunca libera divulgação.
3. Na conclusão sinalizada por canal existente, na próxima rotina autorizada ou manualmente, faça uma única confirmação com a chave esperada. Se necessário acrescente `--entrada preparado` conforme a [regra de equivalência](#retomada-na-origem). Para a última entrega, habilite a retomada por agenda abaixo ou use a confirmação manual.

```sh
ferramenta="$BIBLIOTECA/tools/retomar_projeto.py"
python3 -I -B "$ferramenta" --diario "$DIRETORIO_PRIVADO" registrar \
  --origem "$SHA" --replica "$REPLICA" --arvore "$ARVORE" --execucao "$RUN" --tentativa "$TENTATIVA"
python3 -I -B "$ferramenta" --diario "$DIRETORIO_PRIVADO" consultar
python3 -I -B "$ferramenta" --diario "$DIRETORIO_PRIVADO" confirmar --chave "$CHAVE"
```

Para avançar o diário já existente, acrescente `--anterior "$CHAVE_ATUAL"` ao registro seguinte **após** reconciliar a entrega anterior ou documentar sua substituição. Só o último pedido pode ser confirmado. Repetir o mesmo registro é idempotente. A chave detecta mudança de contexto, não autentica o remetente. Aceite parâmetros apenas do controle protegido. O banco guarda pedidos e recibos sem tokens, por par e em ordem. Um erro de rede, conteúdo antigo, tentativa trocada, alteração da política ou disputa impede aceitar a nova prova. Uma confirmação repetida **revalida** a execução e o HTTPS. O valor `novo` refere-se à gravação. Não use esse indicador como recibo de divulgação. Após interrupção, reconcilie a fila de divulgação por destino, réplica e canal.

### Última entrega sem novo push

Escolha **um** executor da origem. A agenda dá oportunidade de retomar mesmo depois da última publicação. Ela não prevê o instante de conclusão nem exige um processo à espera. Um disparo perdido deixa a pendência para o seguinte. Defina o intervalo abaixo da retenção mais curta de todas as provas obrigatórias, com margem para falhas e atraso de propagação. Monitore a idade das pendências e o funcionamento do agendador. Nunca transforme a expiração em sucesso.

**Operador com disco persistente.** No passo confiável que registra o despacho, acrescente `--automatico`. A autorização integra a chave desse registro. Mantenha `--anterior` para substituir um registro existente depois de reconciliá-lo. A tentativa seguinte exige sua própria autorização. Registros antigos continuam manuais. Se um registro manual ainda estiver pendente, revise os seus campos antes de registrá-los com `--automatico --anterior "$CHAVE_ATUAL"`. O diário recusa reabrir a mesma entrega já comprovada por simples troca de autorização.

```sh
# Primeiro despacho aprovado. Na atualização, informe também --anterior.
python3 -I -B "$ferramenta" --diario "$DIRETORIO_PRIVADO" registrar --automatico \
  --origem "$SHA" --replica "$REPLICA" --arvore "$ARVORE" --execucao "$RUN" --tentativa "$TENTATIVA"

# Comando do agendador, em outro processo, sem chave, ID externo ou novo push.
python3 -I -B "$ferramenta" --diario "$DIRETORIO_PRIVADO" processar
```

Configure uma vez a tarefa de recuperação no anfitrião que tem acesso ao mesmo diário. Inicie após o primeiro registro. Um banco ausente gera erro para não ocultar perda de estado. Use uma conta restrita, diretório de trabalho da origem protegida e executável e biblioteca em caminhos absolutos confiáveis. Forneça os dois tokens de leitura pelo mecanismo privado do executor. Nunca grave tokens nos argumentos, no crontab ou no repositório. Se a réplica vier de outro SHA, disponibilize também a entrada determinística aprovada daquela revisão com `processar --entrada /caminho/preparado`. Preserve a entrada até o recibo. Uma mudança de ponta exige a reconciliação normal.

Exemplo de crontab do operador em máquina persistente com ambiente de leitura já provisionado. O intervalo de uma hora é ilustrativo. No Agendador de Tarefas do Windows use a mesma linha de Python, o diretório da origem em **Iniciar em** e uma recorrência independente da publicação. Desative a sobreposição e configure a recuperação após indisponibilidade da máquina.

```cron
17 * * * * cd /srv/origem && /usr/bin/python3 -I -B /srv/biblioteca/tools/retomar_projeto.py --diario /srv/privado/mirror processar
```

| Resultado de `processar` | Comportamento |
| --- | --- |
| `manual` ou `sem_pendencia` | Sem trabalho autorizado. Se já havia recibo, não refaz a prova. Sem chamadas à rede quando o processo começa nesse estado. |
| `pendente` | O run esperado ainda não terminou. Sai após a consulta, sem gravar recibo. |
| `confirmado` | Prova completa, incluindo tentativa, controle vigente e HTTPS. Gravação condicional. A conclusão concorrente não emite dois resultados automáticos de confirmação. |
| Código de saída diferente de zero | A prova não foi aceita. Preserve o diário. Investigue falha, mudança de revisão, autorização, indisponibilidade ou evidência expirada. |

Somente `confirmado` atesta a entrega nesta chamada. Não dispare divulgação pelo código de saída zero. O recibo no diário sobrevive a uma interrupção depois da gravação. Recupere a fila de divulgação separadamente com sua chave idempotente. A opção `confirmar --chave` continua revalidando a pedido.

**Origem hospedada no GitHub Actions.** Quando o consumidor já tem diário persistente e rotina de confirmação, execute essa rotina no início da agenda da origem, antes de verificar se existem artigos ou alterações. Não use SQLite em um runner descartável. Não mantenha duas agendas para o mesmo par. O workflow precisa estar na principal protegida. Se ainda não há agenda, este fragmento adiciona uma oportunidade diária ao bloco `on` do workflow confiável da origem. Preserve os outros eventos e autorize explicitamente `schedule` no controle de confirmação, nunca no de envio.

```yaml
on:
  schedule:
    - cron: '17 3 * * *'
```

A agenda usa o diário da origem e o mesmo `--confirmar-projeto`. Confira o SHA, a execução e a tentativa registrados, o estado anterior e o recibo antes de persistir por comparação de revisão. Separe a leitura da escrita local à origem. Não passe uma credencial da origem ao projeto do destino. Um [evento agendado](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) pode atrasar ou ser descartado. Uma agenda diária nova com um job Linux de até 60 s por execução adiciona até 31 minutos em 31 execuções na conta de origem. Conte separadamente outros jobs e repetições. Reaproveite uma agenda existente quando possível.

### Permissões por fase

Somente `confirmar` e `processar` com pendência autorizada precisam dos tokens. Aplique estes mínimos também ao `--confirmar-projeto` da v0.0.16, limitando cada token ao repositório indicado.

| Lado | Leituras | Fundamentação |
| --- | --- | --- |
| Origem, `ORIGIN_TOKEN` | Metadata e Contents | [Repositório](https://docs.github.com/en/rest/repos/repos#get-a-repository), [arquivos](https://docs.github.com/en/rest/repos/contents#get-repository-content) e [ref](https://docs.github.com/en/rest/git/refs#get-a-reference). Com destino implícito, verificar também a [permissão do mantenedor](https://docs.github.com/en/rest/collaborators/collaborators#get-repository-permissions-for-a-user). |
| Destino, `MIRROR_READ_TOKEN` | Metadata, Contents e Actions | Repositório, refs, commit e árvore gerenciada, [run](https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run) e [jobs da tentativa](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt). |

A confirmação de projeto usa HTTPS público sem token para o marcador e o índice. Não consulta `/pages`. A fase de envio ainda consulta esse endpoint se o repositório indicar Pages habilitado. Mantenha as permissões específicas de envio e de implantação separadas da confirmação.

## Dez sites e 30% de tentativas adicionais

Use os valores do seu proprietário. O exemplo calcula 10 × 31 = 310 entregas, mais 93 tentativas completas e 300 minutos de outras cargas. O percentual é inteiro e arredondado para cima uma única vez na conta. Em uma origem Free com 31 entregas, a projeção conservadora separada é de 41 tentativas. Dez tetos individuais desse tipo dariam 410, enquanto a hipótese agregada do Team é 403.

```sh
python3 -I tools/capacidade.py --jobs 180 60 60 --extras-percentual 30 --outros-min 300 \
  --artefato 51221199 24 --artefato 326 48 --avulso 8271612 24 93 --limites --exigir-reserva
```

| Segundos por job | Minutos arredondados | Total mensal | Saldo até 3.000 | Margem até 2.400 |
| --- | --- | ---: | ---: | ---: |
| 339 + 28, amostra anterior | 6 + 1 | 3.121 | −121 | −721 |
| 240 + 60 + 60, meta intermediária | 4 + 1 + 1 | 2.718 | 282 | −318 |
| 180 + 60 + 60, meta com reserva | 3 + 1 + 1 | 2.315 | 685 | 85 |

Após as outras cargas, o teto médio por tentativa é 6,69 min na franquia integral e 5,21 min preservando 20%. Na hipótese de cinco minutos, há margem para 85 minutos adicionais ao longo do mês. Um segundo além de 60 em um job de todas as tentativas consome mais 403 minutos. Mire tempos abaixo dos degraus, meça a dispersão e contabilize todos os jobs do proprietário. Otimize o build sem misturar execução de fontes com controle de empacotamento ou permissão de deploy. Reuse a prova dos jobs existentes. Uma confirmação em operador local não abre job no Team. Antes do ZIP use a comparação integral quando a seleção for confiável. Reaproveite uma entrega igual só com comprovação vigente.

`--artefato BYTES HORAS` soma uma retenção por tentativa. `--avulso BYTES HORAS QUANTIDADE` cobre o total indicado no ciclo, por exemplo diagnósticos. A hipótese acima aloca Pages e recibo a todas as tentativas e um diagnóstico a cada extra, resultando em 658,70 MiB médios em 31 dias. Só inclua o recibo nessa conta se ele for armazenado ali. Some intermediários e outras ocupações reais com os mesmos parâmetros ou `--outros-mib`. O ZIP de origem de 153.502.913 bytes por 24 h pertence à respectiva Free e representa 193,61 MiB médios em 41 tentativas. Não some as cotas de organizações distintas. O cenário projeta consumo, não comprova a fatura nem a redução real dos tempos.

`--limites` informa os minutos por job, as retenções discriminadas em bytes, a margem até a meta e o saldo integral. `teto_mib_24h` é o volume total por tentativa equivalente a 24 h antes de descontar os artefatos recorrentes, já descontadas as outras cargas e retenções avulsas. `--exigir-reserva` retorna código 1 após imprimir a projeção fora da meta. Use na revisão de capacidade, nunca para interromper a confirmação de entregas já iniciadas. Sem esse parâmetro a saída continua informativa. A opção de consumo nulo permanece independente.
