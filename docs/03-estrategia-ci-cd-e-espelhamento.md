# 3 · Entrega e operação

| Estratégia | Benefício | Custo e limite |
| --- | --- | --- |
| Estático revisado na origem | Reprodutível, sem executar fonte no hub | Um job de envio, commits dos arquivos públicos |
| Compilação na origem | Fonte privada permanece com a marca | Build mais envio na franquia de origem. Isolar build sem secret e verificar atestado e artefato antes de promover |
| Compilação no hub | Concentra ferramentas | Transferência de fonte ou leitura privada entre organizações e execução de código alheio. Fora do piloto |
| repository_dispatch | Centraliza fila e execução | Exige evento autenticado e workflow no destino, validação de origem, revisão e permissão de leitura. Fora do piloto |

Exemplo hipotético por 500 envios, assumindo um minuto faturado de transporte e três de build por envio. Estático usa 500 min na origem. Compilação local usa 2.000 min. Compilação no hub distribui 500 na origem e 1.500 no hub, antes de retentativas e da implantação. Não confundir reutilização do YAML com troca da conta faturada. [Reuso, permissões e cobrança](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations) · [eventos](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#repository_dispatch).

## Crescimento

Provisionar antes do primeiro envio. Se houver demanda por provisionamento no primeiro push, uma fila administrativa separada deve validar cadastro e colisões, consultar o destino e usar [POST /orgs/{org}/repos](https://docs.github.com/en/rest/repos/repos#create-an-organization-repository) com private=true e Administration escrita somente no provisionador. Tratar 404 ambíguo como bloqueio até provar permissão e ausência. Em 422 reler e comparar proprietário, nome, ID e privacidade. Inicializar gh-pages com .nojekyll, proteger branches, configurar Pages, limitar instalação, registrar IDs e repetir o envio. O publicador jamais cria repositórios.

Um [workflow reutilizável](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations) privado não é automaticamente acessível entre organizações independentes. Instalar cópia revisada por origem, conferir hashes e atualizar em lote por revisão. Se a política permitir compartilhamento, fixar chamada remota por SHA completo e passar apenas o secret nomeado. Manter o script no chamador fixado e protegido. Não usar secrets herdados.

## Concorrência e retorno

A [concorrência](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) serializa por origem sem interromper o job em andamento. A fila pode substituir envios intermediários e não garante ordem. A unidade é o estado mais recente de main. Se todas as revisões precisarem ser publicadas individualmente, exigir fila durável antes de ativar. Comparar a ponta da origem antes de mover a ref, criar [árvore integral](https://docs.github.com/en/rest/git/trees) sem base para retirar arquivos obsoletos, [commit](https://docs.github.com/en/rest/git/commits) com pai atual e [atualização sem force](https://docs.github.com/en/rest/git/refs). Sem alterações, não criar novo commit. Nunca executar git push --mirror ou --force.

Em timeout, 409, 422 ou limite, reler ponta e estado de Pages antes de reexecutar a revisão atual. Blobs ou commits órfãos não constituem publicação. Verificar URL, TLS, conteúdo esperado e ausência de arquivos retirados. Se o Pages falhar após mover a ref, suspender o fluxo, reapresentar o último manifesto aprovado com os arquivos correspondentes em novo commit de origem, verificar nova publicação e só então liberar a fila. Registrar revisão, ID do run, duração, bytes, destino e resultado sem tokens. Falha repetida exige intervenção. A prova de ponta não substitui teste HTTP do site.
