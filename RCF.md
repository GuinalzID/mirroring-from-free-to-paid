# Espelhamento entre repositórios privados

No piloto de documentação pública, a [demanda nº 2](https://github.com/GuinalzID/RCF-transversal/issues/2) requer estudo antes de ativação. Aceitar somente origem privada, push na principal protegida por regra nativa ou escrita exclusiva de operadores aprovados, espelho privado independente e exclusivo, autorização por destino e artefato público verificado. Impedir transporte de código privado, histórico, credenciais, metadados de gestão ou configuração executável. Comparar a ponta da origem imediatamente antes do envio, serializar, falhar em divergência e preservar recuperação por novo commit. Validar limites, termos, permissões, idempotência e retorno. Ativação condicionada a revisão do conteúdo e ensaio em duas organizações.

O piloto coordenado pela issue nº 2 destina-se a [Publicados](https://github.com/Publicados). Manter a ferramenta genérica e parametrizar o destino no perfil revisado. O mandato atual não inclui provisionar essa organização.

## Recuperação e portabilidade

[Adendo de 27/12](https://github.com/GuinalzID/RCF-transversal/issues/2#issuecomment-8133017370). Aplicar a qualquer par cadastrado por IDs, nomes e branches. O perfil Pages usa a regra de nome original. O perfil de artefatos admite outras convenções, sem vínculo com organização ou produto. Replicar apenas a árvore de distribuição autorizada. Nunca transferir histórico de gestão. Em indisponibilidade transitória da Git Data API, conferir a referência e tentar Git HTTPS com o mesmo escopo e árvore. Falha de confirmação exige releitura. Alteração concorrente, integridade, permissão recusada ou identidade incerta bloqueiam o efeito. Preservar a última revisão publicada e permitir retomada idempotente.

## Publicação após réplica

O [segundo comentário](https://github.com/GuinalzID/RCF-transversal/issues/2#issuecomment-8133133025) define publicação automática por padrão no perfil Pages. Usar Pages apenas em modo GitHub Actions, independente da branch de distribuição. Disparar publish no destino pela revisão replicada, excluir execuções concorrentes e recusar revisão substituída. A opção booleana publicar=false impede o disparo. Confirmar um envio e uma implantação são estados diferentes. O perfil artefatos nunca aciona Pages.

## Manutenção e distribuição

A [criação manual](https://github.com/GuinalzID/RCF-transversal/issues/2#issuecomment-8133403158) prevalece sobre o estudo de provisionamento. Com destino omitido, usar Publicados somente se jeanCarloEM tiver papel efetivo maintain ou admin na origem. Exigir IDs distintos previamente cadastrados. Manter o destino explícito para os demais. Vincular [release e publish](https://github.com/GuinalzID/RCF-transversal/issues/2#issuecomment-8133435144) aos hooks oficiais sem editar o núcleo instalado. A aprovação de conteúdo, licença, custo e ativação compete aos responsáveis do par manual.

## Contrato da biblioteca 0.0.1

[REQ-003](.ia.rules/state/requests/REQ-003/registro.txt) · [FT-003](.ia.rules/state/fronts/FT-003.ia) · [FT-004](.ia.rules/state/fronts/FT-004.ia). Os requisitos seguintes especializam o piloto e preservam os adendos acima.

### Origem e integração

A [issue #3](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/3) restringe os gatilhos da [#2](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/2). Somente push de avanço na principal efetiva DEVE autorizar a promoção, inclusive após merge, squash ou fast-forward. Exigir igualdade entre política (`main` ou substituta explícita `master`), chamador, evento, API da origem privada e ref completa. Vincular ID, nome e SHA atual. Rejeitar exclusão, força, tag, PR, dev mesmo padrão, agenda e seleção manual. Preservar proteção ou IDs de operadores com escrita exclusiva e mesmo ator na reexecução. Revalidar identidade e ponta antes da atualização e antes do despacho. Nenhum hook amplia essa permissão. [d495cb7]

### Artefato e custo

O motor DEVE aceitar a árvore revisada do checkout ou ZIP imutável produzido em job anterior do mesmo push, identificado por ID, origem, execução, SHA e SHA-256 conferidos com o provedor e os bytes. Gerador, seleção editorial, cache e calendário pertencem ao consumidor sem credencial do destino. O motor não executa o pacote nem versiona o build na origem. Exigir manifesto positivo de hashes, arquivos regulares, caminhos relativos inequívocos e recusa de links, segredos detectáveis, fontes indevidas, comandos e excedentes. [d495cb7]

O perfil padrão DEVE preservar limites de 100 arquivos, 1.000.000 bytes por item e 10.000.000 no total. Apenas o perfil Pages optativo de volume permite até 500 arquivos, 3.000.000 por item e 64.000.000 no total, inclusive SVG, XML, JSON e MJS revisados. Usar Git HTTPS em lote nesse perfil, sem custo de uma mutação de API por blob. Provar 425 arquivos, 56.528.177 bytes, 16 acima de 1 MB e máximo de 2.606.569 bytes. [d495cb7]

### Resultado e retomada

Após confirmar as duas pontas, o motor DEVE correlacionar SHA integrado, árvore, commit de distribuição, execução de publish.yml e implantação no destino. Somente sucesso da execução correspondente e leitura HTTPS da versão esperada no Pages liberam o pós-processamento do consumidor. Diferenciar réplica isolada, despacho, falha, espera limitada e conteúdo verificado. Em resposta perdida reconciliar antes de repetir, reutilizar árvore e execução válidas e interromper diante de ambiguidade. Testar falha de build, transporte, corrida, revogação, timeout, reexecução e reversão por avanço. [d495cb7]

A [issue #1](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/1) e a prova externa da #3 permanecem na [FT-002](.ia.rules/state/fronts/FT-002.ia). O piloto DEVE exigir par privado manual em organizações distintas, credencial exclusiva por destino, revisão de visibilidade, responsáveis, licença, conteúdo e orçamento. Excluir autenticação, pagamento e aplicação comercial. Registrar hashes, custo, execução, resposta HTTP, desligamento e retorno reais antes de ativar. Distribuir a biblioteca não provisiona o par nem implanta Pages na origem. [c468e3e]

### Distribuição

Neste repositório, `main` é sempre a branch padrão e a referência do produto. O projeto DEVE usar `dev` exclusivamente para desenvolvimento e preparação. A substituição por `master` acima restringe-se a origens consumidoras externas. Integrar o histórico de `dev` após validação. Iniciar em `0.0.1` e incrementar exclusivamente o patch em um a cada release subsequente, salvo solicitação explícita em contrário. Distribuir pelo orquestrador oficial, com testes automatizados, notas, documentação, integridade e conferência de tag e anexos. O README mantém exemplos reproduzíveis, requisitos, suporte, autoria e indicadores verificáveis, atualizados ou retirados quando a evidência mudar. [d495cb7]

## Caminhos e downloads públicos

A [issue #4](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/4), FT-005 e FT-006, especializa apenas Pages com a política de volume. O motor DEVE conservar a grafia original e aceitar diretórios com pontos internos, GIF e arquivos LICENSE ou LICENCE de bibliotecas. O perfil padrão mantém sua seleção. [d74d412]

A origem PODE declarar em destino.json a política exclusiva de versão 1, campo politica_publica, com arquivos por caminho exato, tipo, bytes e sha256. Exigir essa autorização individual para modelos ai, cdr e psd e diretórios históricos com dois-pontos internos. Estes últimos exigem Linux e ZIP sem extração na origem. Recusar ampliação pelo build, política desconhecida, item divergente ou excedente, travessia, unidade, link, oculto, colisão de caixa ou prefixo e extensão proibida antes de escrever ou despachar. Preservar manifesto, limites, integridade, credenciais e revisão prévia. Diagnosticar por classe sem expor dados. Demonstrar transporte, leitura HTTPS e retorno isolados com bytes idênticos. [d74d412]

## Projetos com transformação no destino

O transporte DEVE ser independente de linguagem, framework, gerador e hospedagem. O perfil optativo projeto aceita fontes e arquivos de build explicitamente selecionados em projeto/ pelo manifesto da origem, em disco ou ZIP, com os mesmos limites padrão e de volume, sem exigir índice HTML ou filtrar extensões por linguagem. Aplicar as mesmas garantias de principal, identidade, integridade, isolamento e retorno. Proibir segredo, gestão Git, workflows injetados e execução com o token. Manter as políticas estáticas restritas aos perfis anteriores. [d74d412]

O consumidor DEVE controlar por hooks a seleção na origem, a compilação ou transpilação, a validação e a publicação no destino. Em projeto, publicar é falso por padrão. Quando habilitado, despachar publish-project.yml da principal do destino com branch e revisão confirmadas. Reutilizar a execução correlacionada, exigir sucesso e pontas vigentes. Distinguir conclusão do hook de verificação HTTP do perfil Pages. A decisão de expor conteúdo e o aceite do produto pertencem ao destino. [d74d412]

## Identidade e privacidade do par

A [REQ-006](.ia.rules/state/requests/REQ-006/registro.txt) rege todos os perfis. Origem e destino DEVEM permanecer privados. O mesmo motor DEVE inferir o papel pelo nome completo e ID do repositório em execução, em acordo com evento, API e configuração única. Recusar identidade ambígua, alheia, pública ou divergente. Nunca enviar a partir do destino. Apenas a origem usa a credencial do par. A privacidade de um repositório não define a audiência do site. [c468e3e]

O motor DEVE compartilhar os mesmos bytes de destino.json na revisão privada com os arquivos autorizados, independentemente de framework. Reservar esse caminho ao motor, fora da entrada do build. Inferir a branch de distribuição da configuração, conferir a revisão e o perfil antes do hook e revalidar antes do Pages. Manter a configuração, o histórico e credenciais fora da publicação. Executar o controle apenas da principal confiável. Nenhum parâmetro de despacho pode substituir a política. [c468e3e]

## Instalação sem colisões

A [REQ-007](.ia.rules/state/requests/REQ-007/registro.txt) exige que o pacote de instalação DEVA ter raiz própria, versão e conteúdo determinístico. Na instalação, aninhar motor, política e entradas locais em .github/guinalzid/mirroring-from-free-to-paid/. Os workflows descobertos pelo GitHub DEVEM usar prefixo exclusivo diretamente em .github/workflows/. Os nomes anteriores de workflows neste contrato indicam a função do modelo e passam a receber o prefixo guinalzid-mirroring-from-free-to-paid- no consumidor. [1a42c47]

A instalação DEVE mesclar diretórios existentes, preservar conteúdo alheio, não criar configuração local automática, ignorar arquivos idênticos e recusar previamente conflitos, links e desvios de raiz sem sobrescrever. Manter o ZIP de build separado da instalação e permitir hooks do consumidor. Provar instalação limpa, coexistência, repetição, colisão e integridade do pacote. [1a42c47]

## Proteção contra perda de dados

Por [REQ-009](.ia.rules/state/requests/REQ-009/registro.txt), o motor DEVE conferir antes da transmissão a revisão anterior e seu inventário completo. Aceitar somente branch dedicada inicial vazia ou com .nojekyll vazio em commit raiz, ou revisão identificada pelo motor para aquele par, perfil, branch, árvore e pai. Recusar ocupação alheia, identidade incerta, inventário truncado, links, omissão de arquivo sem autorização por caminho exato na política compartilhada e divergência concorrente. Os dois transportes DEVEM preservar o pai e o histórico, sem força. Revalidar a ponta antes de avançar e a origem da revisão antes de publicar. [9384c74]

O instalador DEVE tornar cada arquivo visível somente com os bytes completos e sem substituir conteúdo existente. Demonstrar múltiplos ensaios de falha, retomada sem sobrescrita, concorrência, remoção bloqueada e restauração por novo avanço. Explicitar limites e procedimentos de recuperação no README. [9384c74]

## Homologação de fontes e transpilação

A [REQ-011](.ia.rules/state/requests/REQ-011/registro.txt) e a [issue #6](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/6) exigem que apenas o perfil projeto POSSA optar por projeto-amplo, com até 3.000 arquivos, 16 MB por item, 256 MB totais, manifesto de 4 MB e ZIP de 268 MB decimais. O motor DEVE validar o manifesto inteiro, preservar grafia NFC segura, recusar aliases, controles Git e segredos, manter inventário verificável, remoções explícitas, repetição idempotente e retorno por novo avanço. Dados auxiliares selecionados de .github DEVEM ficar inertes em mirror-auxiliar/github/, fora do controle ativo e da saída pública. [d6d5d76]

O ensaio DEVE preservar fontes e destino.json byte a byte no par privado, compilar a revisão confirmada no destino sem credenciais de transporte e entregar ao Pages apenas a saída validada do build. Comprovar conteúdo, ausência dos insumos pela internet, falha sem avanço parcial e reversão. O consumidor define os comandos e os testes do produto. [d6d5d76]

## Transição de uma implantação já pública

A [REQ-012](.ia.rules/state/requests/REQ-012/registro.txt) e a [issue #5](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/5) admitem uma única pré-publicação no destino privado ainda vazio. O operador DEVE capturar somente o artefato do Pages público aprovado, conferir organização, repositório, implantação ativa, execução, commit, ID, SHA-256, inventário e índice por HTTPS. O controle confiável no destino DEVE verificar a autorização exata, recusar ocupação ou repetição e entregar apenas a saída aprovada, sem executar o conteúdo. Admitir como vazio apenas o estado inicial comprovado, inclusive implantação exclusiva de .nojekyll vazio. O mecanismo permanente continua restrito ao par privado. [6d22fe4]

A biblioteca NÃO DEVE escrever na origem, alterar domínio, DNS ou visibilidade, revogar proteção ou reescrever histórico na transição. O operador DEVE manter o site original ativo até a validação da URL temporária e dispor de rota independente testada para cobrir a troca e o retorno. Sem continuidade comprovada, bloquear o corte. Exigir provas do conteúdo antigo e do novo por HTTPS, conservar os dados e permitir retomar conferências sem repetir uma publicação concluída. [6d22fe4]

Pela [REQ-013](.ia.rules/state/requests/REQ-013/registro.txt) e pela [issue #8](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/8), a reserva DEVE suportar o mesmo teto de 90 MB do ZIP autorizado. Usar Git HTTPS para criar exclusivamente a referência nova de um commit raiz, sem força nem atualização posterior. Conferir os dois blobs, a árvore, o pai ausente, o conteúdo remoto e a identidade do destino. Reconciliar resposta perdida por leitura, sem repetir o envio. Em caso de dúvida bloquear o despacho. [9f6c995]

A [REQ-014](.ia.rules/state/requests/REQ-014/registro.txt) exige que o controle da transição DEVE preservar integralmente o artifact.tar aprovado, inclusive estrutura, diretórios, formato e datas. Antes da publicação, validar o inventário completo, os limites, os metadados e a terminação. Bloquear arquivos concatenados, links, entradas duplicadas ou inseguras e qualquer alteração de bytes. Não extrair nem executar conteúdo. Preservar a reserva em toda retomada. [0edf713]

Conforme a [REQ-015](.ia.rules/state/requests/REQ-015/registro.txt) e a [issue #7](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/7), o par DEVE admitir espera explícita de 60 a 3600 segundos inteiros em projeto, com 600 por omissão e orçamento compatível no envio. Fila, execução e conferência contam. Exigir identidade, pontas vigentes e sucesso final no prazo. Retomar a mesma execução sem novo despacho. [f8d4eba]

Conforme a [REQ-015](.ia.rules/state/requests/REQ-015/registro.txt) e a [issue #9](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/9), Pages com volume DEVE aceitar webmanifest, o arquivo oculto exato .vite/manifest.json e arquivos até 16.000.000 bytes somente como exceções aprovadas por caminho, tipo, tamanho e SHA-256. Preservar padrões e teto agregado. Recusar links, controle, travessia e segredos. Isolar o inventário aprovado para upload e verificar também as exceções por HTTPS. [f8d4eba]

Conforme a [REQ-015](.ia.rules/state/requests/REQ-015/registro.txt) e a [issue #10](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/10), a atualização explícita DEVE prever novos, idênticos, oficiais anteriores e divergentes por componente. Conferir o conjunto antes da escrita e permitir recuperação de falha parcial e repetição segura. Preservar a instalação comum, configuração, hooks, chamadores e seleção de modelos. Atualizar o destino antes da origem sem ativar push implícito. [f8d4eba]

Conforme a [REQ-016](.ia.rules/state/requests/REQ-016/registro.txt) e a [issue #12](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/12), toda prova de conteúdo DEVE negociar Accept */* e Accept-Encoding identity, exigir HTTPS direto com tamanho e bytes aprovados e informar etapa e classe sanitizadas na divergência. Recusar inserção, remoção, alteração e redirecionamento. [8b87d29]

Conforme a [REQ-016](.ia.rules/state/requests/REQ-016/registro.txt) e a [issue #13](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/13), a atualização contínua DEVE depender de adesão explícita por par privado. Verificar versão estável, tag, commit, manifesto e integridade antes de planejar pelos componentes instalados. Serializar reconciliações, limitar espera e tentativas, bloquear downgrade, esquema incompatível e concorrência. Respeitar pausa, versão, aprovações, permissões segregadas e proteções. Promover destino antes da origem por avanço ou proposta, preservar particularidades e registrar evidências. Exigir testes, hooks isolados, validação da entrega prevista e retomada ou reversão segura por novo commit. [8b87d29]

Conforme a [REQ-017](.ia.rules/state/requests/REQ-017/registro.txt) e a [issue #14](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/14), o supervisor DEVE preservar todos os caminhos por padrão e permitir adesão restrita por ponta para sincronizar referências escalares de versão, SHA-256 do ZIP e componentes instalados. Exigir JSON regular sem credenciais, valores anteriores verificados e preservação dos demais bytes. Planejar, testar, promover e recuperar essas referências junto dos componentes na mesma revisão. Não escrever se nenhum componente selecionado mudou. [8f464d1]

Durante a transição autorizada pela [REQ-017](.ia.rules/state/requests/REQ-017/registro.txt), a manutenção optativa anterior à migração DEVE operar exclusivamente no controle de um destino privado por proposta com aprovação obrigatória e estado independente. Exigir seleção vazia na origem e ausência de entrega. Não consultar nem modificar a origem, acionar reservas, ativar publicação, mudar domínio ou visibilidade. A operação normal continua exigindo ambas as pontas privadas. [8f464d1]

A [REQ-017](.ia.rules/state/requests/REQ-017/registro.txt) exige que a exceção opcional de escrita linear em principal protegida DEVE recusar qualquer regra incompatível, consulta inconclusiva ou exigência de revisão. Exigir histórico linear, restrição aplicada a administradores e proibição de força e exclusão, sem modificar proteções. O diagnóstico por sessão local da CLI DEVE ser somente leitura, sem executar hooks, persistir credenciais ou permitir vigia ou aplicação. [8f464d1]

Na [REQ-017](.ia.rules/state/requests/REQ-017/registro.txt), o agente hospedado em GitHub Actions DEVE operar sem servidor externo, persistindo cada etapa em branch exclusiva fora da produção no repositório privado anfitrião. Validar identidade do anfitrião, evento, branch principal, inventário e revisão esperada. Bloquear se o estado não for confirmado e exigir serialização por par. Segregar a credencial de persistência das credenciais de atualização. [8f464d1]

A manutenção da [REQ-017](.ia.rules/state/requests/REQ-017/registro.txt), inclusive a [issue #15](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/15), DEVE ser iniciada, executada e custeada exclusivamente pelo consumidor. A biblioteca só distribui releases, sem cadastro, agendamento central ou despacho por par. Consultas sem diferenças não devem criar propostas ou disparar entregas. [8f464d1]

Para a [REQ-017](.ia.rules/state/requests/REQ-017/registro.txt) e a [issue #16](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/16), a consulta leve DEVE comparar versão elegível, metadados do anexo e tag efetiva com recibo íntegro, política, identidade e pontas. Sem diferença, não baixar o supervisor ou ZIP, gravar estado, criar commit ou publicar. Exigir reconciliação completa ou bloqueio para falha, mudança ou pendência e permitir auditoria manual. [8f464d1]

Pela [REQ-017](.ia.rules/state/requests/REQ-017/registro.txt) e a [issue #17](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/17), o instalador DEVE prover o workflow completo de adesão em Actions privado, sem checkout do consumidor. Fixar hashes do agente e das extensões, permitir simulação e repetição sem sobrescrever adaptações, inicialização manual exclusiva do estado, diagnóstico sem escrita, consentimento explícito, pausa, agendamento distribuído e retomada. Oferecer validação padrão sem hook personalizado e separar as credenciais de entrega. [8f464d1]

Em resposta à [REQ-017](.ia.rules/state/requests/REQ-017/registro.txt), o supervisor DEVE distinguir consultas de mutações GraphQL pela operação solicitada e informar falhas por lado, operação e motivo sanitizado. O diagnóstico não concede escrita, não revela credenciais e não pode usar erro de acesso como autorização para promover. [d75cb9b]

A [REQ-017](.ia.rules/state/requests/REQ-017/registro.txt) e a [issue #18](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/18) exigem que o avanço linear opcional DEVE admitir validação separada pelo operador da proteção clássica. Exigir atestado prévio na política revisada, vinculado ao par, à ponta lógica, à branch e ao contrato, com controle de integridade e sem credenciais. Consultar no agente as proteções visíveis, regras, acesso e revisão atual, recusar incompatibilidade e manter a decisão final no GitHub por commit condicionado à ponta exata. Nunca inferir autorização por falha de leitura, usar força, alterar proteções ou dar privilégios administrativos ao runner. Sem adesão explícita preservar a consulta completa. [d75cb9b]

Conforme a [REQ-018](.ia.rules/state/requests/REQ-018/registro.txt), a biblioteca pública DEVE adotar a MPL-2.0 no código próprio, fornecer o texto da licença na raiz e na distribuição, manter os avisos de terceiros e preservar o inventário aceito pelos supervisores existentes. [abcac71]

A [REQ-018](.ia.rules/state/requests/REQ-018/registro.txt) determina que a descoberta da fonte oficial pública DEVE dispensar segredo dedicado da biblioteca, usar a API no consumidor e evitar o catálogo completo no caminho comum. Validar nome e ID da fonte, visibilidade, tag, revisão, manifesto e digest. Conservar os filtros, o recibo, a retomada e as restrições das pontas privadas. Falha de leitura impede alterações. [abcac71]

A [REQ-019](.ia.rules/state/requests/REQ-019/registro.txt) e a [issue #19](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/19) exigem que o diagnóstico manual DEVE consultar sem escrita o diário do anfitrião e usar a mesma base da reconciliação, incluindo pendências e referências efetivas. Só admitir a versão inicial antes da criação confirmada do ramo ou com diário inicial íntegro. Recusar falha de acesso, inconsistência e corrupção. Documentar a conferência local equivalente. [697ffd4]

Conforme a [REQ-020](.ia.rules/state/requests/REQ-020/registro.txt) e a [issue #20](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/20), o instalador DEVE gerar apenas workflow_dispatch por padrão, inclusive ao migrar a agenda implícita das versões até 0.0.12. A agenda horária distribuída exige opção explícita e reversível pelo instalador. Preservar essa escolha nas atualizações posteriores, as quatro ações manuais, as condições de segurança e a pausa. Habilitar a execução não cria agenda. Manter política, atestado, hooks, diário, credenciais e gatilhos da aplicação intactos. Recusar controle divergente e tornar a repetição sem efeito. [PENDENTE-CODIGO]
