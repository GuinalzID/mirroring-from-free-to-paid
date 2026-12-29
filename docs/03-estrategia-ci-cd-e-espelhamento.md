# 3 · Entrega e operação

| Estratégia | Benefício | Custo e limite |
| --- | --- | --- |
| Estático revisado na origem | Reprodutível, sem executar fonte no hub | Um job de envio, commits dos arquivos públicos |
| Compilação na origem | Fonte privada permanece com a marca | Build mais envio na franquia de origem. Isolar build sem secret e verificar atestado e artefato antes de promover |
| Compilação no hub | Concentra ferramentas | Transferência de fonte ou leitura privada entre organizações e execução de código alheio. Fora do piloto |
| repository_dispatch | Centraliza fila e execução | Exige evento autenticado e workflow no destino, validação de origem, revisão e permissão de leitura. Fora do piloto |

Exemplo hipotético por 500 envios, assumindo um minuto faturado de transporte e três de build por envio. Estático usa 500 min na origem. Compilação local usa 2.000 min. Compilação no hub distribui 500 na origem e 1.500 no hub, antes de retentativas e da implantação. Não confundir reutilização do YAML com troca da conta faturada. [Reuso, permissões e cobrança](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations) · [eventos](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#repository_dispatch).

## Crescimento

A criação é exclusivamente manual antes do primeiro envio. O [endpoint de criação estudado](https://docs.github.com/en/rest/repos/repos#create-an-organization-repository) exigiria autoridade administrativa e foi descartado pelo [adendo de escopo](https://github.com/GuinalzID/RCF-transversal/issues/2#issuecomment-8133403158). Não conceder Administration. Em 404, parar e conferir existência e permissão. O operador inicializa gh-pages com .nojekyll, protege branches, configura Pages, limita a instalação, registra os IDs e repete o envio.

Um [workflow reutilizável](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations) privado não é automaticamente acessível entre organizações independentes. Instalar cópia revisada por origem, conferir hashes e atualizar em lote por revisão. Se a política permitir compartilhamento, fixar chamada remota por SHA completo e passar apenas o secret nomeado. Manter o script no chamador fixado e protegido. Não usar secrets herdados.

## Concorrência e retorno

A [concorrência](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) serializa por origem sem interromper o job em andamento. A fila pode substituir envios intermediários e não garante ordem. A unidade é o estado mais recente de main. Se todas as revisões precisarem ser publicadas individualmente, exigir fila durável antes de ativar. Comparar a ponta da origem antes de mover a ref, aplicar [diferenças sobre a árvore validada](https://docs.github.com/en/rest/git/trees) com exclusões autorizadas, [commit](https://docs.github.com/en/rest/git/commits) com pai atual e [atualização sem force](https://docs.github.com/en/rest/git/refs). Sem alterações, não criar novo commit. Nunca executar git push --mirror ou --force.

Em timeout, 409, 422 ou limite, reler ponta e estado de Pages antes de reexecutar a revisão atual. Blobs ou commits órfãos não constituem publicação. Verificar URL, TLS, conteúdo esperado e ausência de arquivos retirados. Se o Pages falhar após mover a ref, corrigir e reexecutar o emissor vigente. Para reverter, suspender o fluxo e reapresentar o último manifesto aprovado com os arquivos correspondentes em novo commit de origem, verificar nova publicação e só então liberar a fila. Registrar revisão, ID do run, duração, bytes, destino e resultado sem tokens. Falha repetida exige intervenção. A prova de ponta não substitui teste HTTP do site.

Veja [modos de transporte e recuperação](11-eficiencia.md) para distinguir espera, despacho e retomada.

## Recuperação em duas rotas

```mermaid
flowchart TD
  A["Git Data API"] --> B{"Avanço confirmado?"}
  B -->|Sim| E["Verificar entrega"]
  B -->|Erro transitório| C["Reler origem, privacidade, IDs e destino"]
  C --> D{"Ponta do destino"}
  D -->|Commit pretendido| E
  D -->|Pai original| F["Git HTTPS sem checkout nem força"]
  D -->|Outra| G["Interromper e reconciliar"]
  F --> H{"Push ou leitura confirma?"}
  H -->|Sim| E
  H -->|Não| G
  B -->|Recusa ou falha definitiva| G
```

O [transporte](../workflows/mirror.py) repete apenas leituras transitórias com intervalos de 1 s e 2 s. Se uma escrita expirar, confere o estado antes de decidir. O segundo método inicializa Git vazio temporário, busca a ponta esperada com filtro de blobs, grava só objetos novos e atualiza o índice pelas diferenças, evita commit sem diferença e usa [push de avanço rápido](https://git-scm.com/docs/git-push). Em resposta perdida confere com [ls-remote](https://git-scm.com/docs/git-ls-remote). Nunca transfere o histórico da origem. O erro final não imprime credenciais. Se não for possível comprovar a identidade, a privacidade ou a ponta, nenhuma alternativa de escrita é segura. A agenda de reexecução continua sob controle do operador.

O perfil artefatos exige ramo dedicado e destino privado sem automação de execução nem Pages. Não aceita caminhos ocultos, links ou arquivos fora do manifesto. A aprovação deve cobrir a distribuição inteira, pois arquivos omitidos saem da próxima árvore. A recuperação de versões prévias é feita por novo commit revisado.

## Publicar com controle explícito

```mermaid
sequenceDiagram
  participant O as Origem
  participant D as Destino
  participant P as Pages
  O->>D: Confirmar árvore e revisão
  alt Somente réplica
    O->>O: Encerrar sem dispatch
  else Pages habilitado
    O->>D: Conferir modo workflow e execuções recentes
    O->>D: Disparar guinalzid-mirroring-from-free-to-paid-publish.yml para revisão confirmada
    D->>D: Conferir branch permitida, ponta e artefato
    D->>P: Implantar com permissões do destino
    P-->>D: Resultado da implantação
  end
```

O [dispatch](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event) precisa de Actions escrita no destino e workflow na branch padrão. A autorização permite disparar outros workflows, logo restringir o repositório a essa finalidade. A consulta do [modo de Pages](https://docs.github.com/en/rest/pages/pages#get-a-github-pages-site) usa Pages leitura. O [workflow do destino](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) concede pages:write e id-token:write apenas ao job de implantação. Usar ambiente github-pages protegido. Nunca confiar em payload como prova da ponta.

A origem verifica as últimas 100 execuções de dispatch. Se a revisão já está em andamento ou obteve sucesso nessa janela, evita novo disparo. Em timeout de POST consulta novamente e, sem confirmação, interrompe sem repetir a mutação. Execuções simultâneas e evicção da janela não garantem unicidade global. A fila pages e a conferência da branch antes da implantação evitam promoção de revisão superada já conhecida. Verificar no destino a conclusão e a URL antes do aceite. Falha de publicação não desfaz a réplica.

## Destino e integração da governança

```mermaid
flowchart TD
  A[Push protegido] --> B{Destino explícito?}
  B -->|Sim| C[Conferir IDs e privacidade]
  B -->|Não| D{Mantenedor comprovado?}
  D -->|Sim| E[Publicados com nome derivado]
  E --> C
  D -->|Não ou incerto| F[Interromper antes do envio]
  C -->|Divergência| F
  C -->|Confere| G[Replicar e reler pontas]
  G -->|Divergência| F
  G -->|Pages autorizado| H[Disparar publish da revisão]
  F --> I[Corrigir manualmente e reexecutar]
  I --> A
```

Por [permissão efetiva do colaborador](https://docs.github.com/en/rest/collaborators/collaborators#get-repository-permissions-for-a-user), a API mapeia maintain para write no campo permission. Conferir role_name e login com Metadata leitura. Exigir admin ou maintain inclusive por equipe. Papéis personalizados requerem destino explícito. A ausência de destino_id impede a execução nos dois modos.

O [adendo dos hooks](https://github.com/GuinalzID/RCF-transversal/issues/2#issuecomment-8133435144) separa a distribuição da biblioteca do envio do site. O [hook de release](../.ia.rules/hooks/release.js) exige a suíte antes de montar e remonta o ZIP isolado para comparar os bytes e o hash do pacote com o manifesto. O [pré-requisito](../.ia.rules/hooks/publish.pre.js) impede disparo manual e o [hook de publicação](../.ia.rules/hooks/publish.js) usa o mesmo transporte do executor avulso. A verificação local não movimenta refs. No destino a implantação aceita a revisão exata e usa o ambiente github-pages.

## Homologação do par privado

Executar o mesmo motor nas duas organizações e cadastrar o par somente na origem. No destino, comparar o SHA-256 de `.github/guinalzid/mirroring-from-free-to-paid/destino.json` com o da origem na integração. Verificar a privacidade por ID na API e conferir que a pasta de controle está ausente do artefato e da resposta HTTP. Testar uma segunda revisão com um arquivo exclusivo e reverter por avanço. A árvore deve voltar ao hash original e o marcador deve apontar para o novo commit. Medir as execuções nas duas organizações e provar o desligamento por revogação da credencial exclusiva. Consulte o [registro da FT-002](06-homologacao.md) para os resultados reais, as falhas induzidas e os limites da prova.

## Atualização de uma árvore gerenciada

Use um commit raiz vazio ou com apenas `.nojekyll` vazio na primeira instalação. Escolha uma branch nova para migrar uma distribuição antiga. O motor verifica o pai, a árvore e o inventário completo antes de qualquer escrita. O registro `mirror-v1` relaciona IDs do par, branch, perfil, árvore, pai e SHA da origem. Quem pode escrever diretamente na branch pode fabricar esse registro. Restrinja a escrita e guarde cópias independentes.

A lista `remocoes` no JSON aceita somente caminhos exatos. Uma omissão sem autorização interrompe a promoção. Em caso de incidente, preserve a referência atual antes de investigar. Não use push forçado. Se a referência já mudou, reavalie o estado vigente. Um timeout durante a transmissão pode deixar objetos sem referência. Não é evidência de perda ou sucesso. Confira a árvore e a execução correspondente antes de repetir.
