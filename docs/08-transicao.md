# Transição de um Pages ativo para o destino privado

Use a pré-publicação da [issue #5](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/5) **antes** de tornar a origem privada. A origem continua servindo o site enquanto o destino testa a última saída aprovada em sua URL temporária. O procedimento não troca domínio, DNS, certificado, visibilidade ou verificações de propriedade. O espelhamento permanente continua exclusivo de pares privados.

> [!CAUTION]
> Uma prévia funcionando não garante continuidade no domínio real. [Domínios verificados restringem o uso por outras organizações](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/verifying-your-custom-domain-for-github-pages) e [mudanças de DNS podem demorar](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site). Sem uma rota independente já testada que mantenha o endereço público atendendo durante a transferência, **pare antes do corte**. Não desative a origem para testar o destino.

## Preservação do TAR na v0.0.7

Se a implantação anterior falhou durante a sincronização, verifique o histórico e a URL temporária. A v0.0.7 conserva o arquivo artifact.tar completo dentro do ZIP aprovado. O controle confere a estrutura, os arquivos e a terminação sem extrair ou executar o pacote. Também recusa dados anexados, nomes duplicados e permissões especiais. A escrita final é exclusiva e verificada pelo hash do TAR original.

Para migrar da v0.0.5 ou v0.0.6, revise e atualize apenas o transicao.py da biblioteca na main do destino e use o comando local da v0.0.7. O motor permanente, o YAML e os dados da reserva permanecem compatíveis. Havendo reserva, reconcilie com o mesmo SHA e a mesma aprovação. Se nenhuma implantação completou e o destino continua vazio, use um novo despacho manual na main atualizada. Uma reexecução do workflow antigo usaria o controle antigo.

## Atualizar a transição da v0.0.5

A [issue #8](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/8) corrigiu o HTTP 422 em ZIPs grandes. Desde a v0.0.6, instale Git e GitHub CLI. O operador usa Git HTTPS com a credencial do gh para o destino. O workflow usa o token de leitura do próprio runner. O envio cria um commit raiz em Git temporário, sem checkout ou força. A confirmação lê a ponta e recupera os blobs por Git em vez de depender de respostas grandes da API REST.

Se a instalação anterior existe, compare `workflows/transicao.py` da release verificada com o arquivo instalado no destino. Revise e integre somente a atualização desse arquivo da biblioteca em `.github/guinalzid/mirroring-from-free-to-paid/transicao.py` na main do destino antes de reservar. A instalação comum recusa versões diferentes. Desde a v0.0.8, simule `--atualizar --transicao` para atualizar apenas os componentes oficiais da transição e confira o [procedimento de recuperação](../README.md#atualizar-uma-instalação). O YAML e o motor permanente não mudaram. Use também o comando local da release atual. Mantenha o ZIP original e o plano aprovado se a implantação continua vigente. Se a v0.0.5 falhou sem criar a referência, revalide e use reservar. Se a referência já existe, nunca a substitua.

Quando a resposta se perde, a ferramenta consulta o servidor sem repetir o push. Para retomar uma confirmação interrompida, execute a consulta abaixo com o SHA impresso antes do envio. Exija sucesso antes de despachar o workflow.

```sh
python -I workflows/transicao.py reconciliar Publicados/Equipe_Aplicacao SHA_DA_RESERVA SHA256_APROVADO
```

O [ensaio em repositório privado](https://github.com/Publicados/GuinalzID_mirror-ft002/actions/runs/52437718426) conferiu os 425 arquivos de um ZIP de 49.353.902 bytes e um pacote sintético de 89.979.002 bytes com token de leitura no Actions. A reserva e a recuperação não exigem transmitir o payload em Base64.

## 1. Preparar e preservar

- Confirme a origem pública em GitHub Pages por Actions, domínio próprio com HTTPS e uma implantação bem-sucedida de `main`. Registre o ID de implantação, a execução e o SHA servido. Uma ponta mais recente de main pode ainda não ter sido publicada.
- Guarde cópias verificadas dos repositórios, arquivos de publicação, registros DNS, configuração de Pages, permissões e proteção do domínio. Inventarie dependências como CDN, subdomínios, tarefas agendadas e APIs. Pause promoções concorrentes durante a janela, mantendo a leitura dos sites.
- Prepare um destino privado independente `Organizacao/Equipe_Aplicacao` para `Equipe/Aplicacao`, com Pages público em modo GitHub Actions, sem domínio associado. Proteja main, limite escritores e exija revisão para o ambiente github-pages. A principal só deve conter controles em .github e, opcionalmente, README.md, LICENSE ou .gitignore. As branches opcionais gh-pages e mirror-project devem ser raízes vazias ou conter apenas .nojekyll vazio. Uma implantação automática da semente gh-pages é admitida mediante conferência do histórico, origem dinâmica e HTTP 404. Uma implantação real anterior bloqueia a primeira reserva. Veja abaixo a exceção para renovar a própria prévia.
- Use GitHub CLI autenticada no computador do operador, Python 3.12+ e o ZIP verificado da release. São necessárias leituras de metadados, Actions, conteúdo, implantações e Pages dos dois lados. A reserva exige Contents escrita apenas no destino. A instalação do workflow ocorre pelo processo de revisão do destino. Não grave credenciais nem a biblioteca na origem pública.

## 2. Instalar só no destino

A partir da pasta extraída, indique a raiz física do clone privado. A primeira chamada simula. A segunda cria dois arquivos sem substituir o motor anterior.

```sh
python -I instalar.py /clone/destino --transicao
python -I instalar.py /clone/destino --transicao --aplicar
```

Revise e integre em main do destino `.github/guinalzid/mirroring-from-free-to-paid/transicao.py` e `.github/workflows/guinalzid-mirroring-from-free-to-paid-transicao.yml`. Nenhuma alteração é necessária no destino.json do mecanismo permanente.

## 3. Conferir o que está no ar

Na pasta extraída da release, use o ID numérico do artefato chamado github-pages. O ID da execução é diferente. Substitua os exemplos. Escolha para o backup uma pasta **nova, fora de qualquer site ou checkout publicado**.

```sh
gh api repos/Equipe/Aplicacao/deployments?environment=github-pages
gh api repos/Equipe/Aplicacao/actions/runs/123456/artifacts
python -I workflows/transicao.py capturar Equipe/Aplicacao Publicados/Equipe_Aplicacao 789012 /backup/versao
```

A captura cruza identidades, implantação, URL do job, execução e SHA da revisão publicada. Verifica o digest do ZIP, a estrutura do TAR, o inventário e o índice em HTTPS. Para usar uma cópia preservada com metadados da implantação ainda disponíveis no GitHub, acrescente `--zip /backup/original.zip`. Se a referência expirou e não há cópia comprovada, obtenha outra implantação aprovada **na origem ainda ativa** e refaça a captura.

O limite é 90 MB para o ZIP com artifact.tar, 3.000 arquivos regulares, 32 MB individuais e 256 MB totais. Links, colisões, caminhos reservados e dados de controle bloqueiam a operação. Não há execução de código da entrada. O operador deve revisar todos os caminhos e SHA-256 de `aprovacao.json`, inclusive arquivos ocultos, mapas e downloads históricos. Rejeite qualquer insumo não destinado à publicação. A aprovação cobre os bytes exatos do último build. Para remover um arquivo indevido, corrija o build original e capture a nova implantação.

## 4. Reservar e publicar a prévia uma vez

Use o SHA-256 do próprio aprovacao.json após a revisão. Preserve pages.zip e aprovacao.json. Confira o hash por um canal independente. Restrinja alterações e eliminação da branch de reserva.

```sh
python -I workflows/transicao.py reservar /backup/versao SHA256_APROVADO
gh workflow run guinalzid-mirroring-from-free-to-paid-transicao.yml --repo Publicados/Equipe_Aplicacao --ref main -f revisao=SHA_DA_RESERVA -f aprovacao=SHA256_APROVADO
```

A reserva cria apenas uma referência nova, `mirror-bootstrap`, com um commit raiz contendo os dois arquivos. Nunca envia o histórico da origem. Não a use como branch de Pages ou de espelhamento. O workflow lê o commit exato, confere o controle de main e a identidade privada, conserva o TAR original validado e revalida as condições antes de entregar ao Pages. Só o job de implantação recebe permissão de publicação. O último job compara o índice das duas URLs por HTTPS. Confira também rotas críticas, arquivos e navegação.

```sh
python -I workflows/transicao.py verificar /backup/versao SHA256_APROVADO --rota assets/app.js --rota artigos/exemplo/index.html
python -I workflows/transicao.py verificar /backup/versao SHA256_APROVADO --rota assets/app.js --contingencia https://reserva.exemplo.org/
```

As rotas são nomes reais do inventário, sem barra inicial. A conferência compara tamanho e hash, sem seguir redirecionamentos. Uma prévia em subpasta pode responder 200 mesmo que links absolutos apontem para a raiz errada. Valide também em navegador numa rota que reproduza o domínio final.

### Renovar a prévia antes do corte

Use esta opção **uma única vez** se a origem publicou outra revisão enquanto a primeira prévia ainda atende na URL temporária. Mantenha a origem pública e o destino privado sem domínio próprio. Pause promoções concorrentes. Preserve a primeira pasta, a branch `mirror-bootstrap`, a implantação e a execução originais. Proteja também `mirror-bootstrap-next` contra substituição e exclusão. As duas reservas permanecem no Git do destino, independentemente da expiração dos artefatos do Actions.

1. Simule `python -I instalar.py /clone/destino --atualizar --transicao`. Revise, aplique com `--aplicar` e integre os componentes oficiais na `main` protegida antes de capturar. Use a mesma versão local. Não mantenha branches de trabalho no destino durante a transição.
2. Confira o SHA da primeira reserva e o SHA-256 do primeiro `aprovacao.json` nos registros aprovados. Identifique o ID da **implantação da prévia no destino** pelo histórico de Pages. O primeiro argumento numérico de captura é o ID do **novo artefato da origem**. Use outra pasta.
3. Confira todos os arquivos e aprove separadamente o novo SHA-256. O plano de versão 2 inclui os três valores de `--anterior` e a revisão atual de `main` no destino. Uma mudança do controle invalida a aprovação.

```sh
python -I workflows/transicao.py capturar Equipe/Aplicacao Publicados/Equipe_Aplicacao 789013 /backup/nova --anterior SHA_PRIMEIRA SHA256_PRIMEIRO 456789
python -I workflows/transicao.py reservar /backup/nova SHA256_NOVO
```

A ferramenta confere o par, os dois arquivos da primeira raiz, a implantação bem-sucedida do workflow de transição e a execução ligada ao SHA da primeira reserva. Exige outra implantação, revisão, artefato, digest e índice na origem. Antes do envio e novamente no workflow, compara a raiz e `index.html` em HTTPS com os inventários respectivos. Não transforma respostas da CDN. Outro conteúdo, outra ocupação ou histórico incompleto interrompe o procedimento.

O envio cria `mirror-bootstrap-next` como raiz independente, sem força. Se a resposta se perder, use `reconciliar` com o SHA novo impresso e a nova aprovação. Não repita o envio. No despacho da etapa 4, use **somente o novo SHA e a nova aprovação** nos campos existentes. O workflow identifica a branch pelo commit aprovado. Não reexecute a implantação antiga.

Após o sucesso, use `verificar` com a pasta nova, o novo hash e as rotas críticas. A verificação exige a implantação da sucessora e o sucesso do despacho correspondente, além das provas HTTPS. Se a prévia já mudou e a verificação falhou, preserve as duas raízes, confira o histórico e interrompa o corte. Não existe terceira reserva nem retorno automático. A prova de contingência e o ensaio de retorno continuam obrigatórios.

## 5. Continuidade, corte e retorno

1. Prove que o endereço de contingência serve os mesmos bytes. Em uma camada de entrega independente já autorizada, teste o roteamento do domínio de produção, TLS, caminho, consulta e retorno com o backend anterior indisponível. O comando verifica conteúdo. A independência do roteamento e o certificado do domínio real exigem ensaio operacional separado.
2. Mantenha um monitor externo no domínio real, raízes, CDN, rotas históricas e recursos críticos. Não altere a proteção de uma raiz compartilhada para liberar um único subdomínio sem resolver o impacto em todos os demais. Sem cobertura comprovada, mantenha a publicação original.
3. Somente com a contingência atendendo, o operador autorizado pode transferir o domínio. Confirme domínio, certificado e conteúdo no novo serviço antes de retirar a contingência. Em falha, volte o tráfego para a cópia verificada, restaure a configuração registrada e confira as rotas antes de prosseguir. Não dependa de uma nova compilação ou da propagação de DNS para recuperar o atendimento.
4. Com a entrega estável, conclua a privatização autorizada, ative o fluxo permanente na origem privada e teste uma integração em main. No [perfil projeto](05-projetos.md), confirme os fontes e destino.json somente na réplica privada e confronte a saída do build com o Pages. Mantenha backup e contingência até concluir a validação. Desative o workflow opcional e conserve a referência de reserva e as evidências.

## Diagnóstico sem perda de dados

| Situação | Resposta |
| --- | --- |
| Erro antes de criar a referência | A origem continua intacta. Confira novamente a implantação e o inventário. Objetos sem referência não substituem a árvore vigente. |
| Resposta perdida após a criação | Leia `gh api repos/Publicados/Equipe_Aplicacao/git/ref/heads/mirror-bootstrap`. Compare o SHA com a revisão impressa antes da escrita. Se coincidir, prossiga com a reserva existente. Nunca force o envio. |
| Falha anterior à implantação | Corrija a causa no controle confiável. Confira o histórico de implantações e o domínio. Reutilize apenas a mesma reserva se o destino continuar vazio e a origem vigente. |
| Falha depois de implantar ou demora de cache | Execute apenas `verificar` para repetir as leituras. Não republique nem apague o histórico. |
| Conteúdo divergente, destino ocupado ou site já privado | Pare. Preserve o serviço atual. Use o fluxo normal de pares privados para atualizações e retorno por novo commit. |

## Resultado da homologação

Em 29/12/2026 UTC, a [execução 52439943089](https://github.com/Publicados/jeancarloem-com_www/actions/runs/52439943089) reutilizou a reserva protegida `10763d0a53e821e1ca2a8b33494f3af61a0ec333` com o controle da v0.0.7. As duas tentativas anteriores falharam na sincronização do Pages. A origem permaneceu ativa. A preservação integral do TAR GNU resolveu a incompatibilidade observada, sem determinar qual diferença de metadados causou a falha.

A implantação 8920758493 preservou os 425 arquivos do blog e 56.528.177 bytes de conteúdo. A [prova HTTPS](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/11#issuecomment-8172865151) confirmou o inventário, inclusive URLs históricas e arquivos ocultos. A consulta posterior à implantação bloqueou o reuso com `OCUPADO`.

O navegador confirmou que links absolutos no índice original podem apontar fora da subpasta de prévia. Por isso a conferência de hashes deve ser complementada pela navegação em uma raiz equivalente antes da troca do domínio. O ensaio terminou com a publicação original preservada.

## HTML variável em CDN

Desde a v0.0.8, todas as provas da captura à contingência pedem `Accept: */*` e `Accept-Encoding: identity` com `Cache-Control: no-cache` e `User-Agent: Pages-Continuity/1`. Apenas a representação escolhida é validada. Confira à parte o carregamento real em navegadores. Uma CDN pode injetar scripts conforme o cliente. Em `HTTPS_DIVERGENTE_CAPTURA_RAIZ`, por exemplo, a resposta da raiz não confere com o índice aprovado na captura. O código informa etapa e classe (raiz, índice ou rota), sem revelar o caminho privado. Não remova scripts, normalize HTML ou altere o hash de referência para passar na prova. Compare a resposta sem seguir redirecionamentos e corrija a origem da variação antes de reservar.
