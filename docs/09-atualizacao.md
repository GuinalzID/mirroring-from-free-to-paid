# Atualização coordenada de consumidores privados

Para adoção pronta sem servidor, use o [agente instalado no Actions](10-agente-actions.md). Este guia detalha o contrato e a operação local opcional. Ele funciona em um agente de operações confiável com Python 3.12+ e GitHub CLI, fora dos clones dos consumidores. Uma instância e um diretório persistente exclusivo atendem cada par. O supervisor não se autoatualiza. Instale a partir de um ZIP oficial cujo SHA-256 foi conferido fora do agente e mantenha o diretório extraído protegido contra escrita. Use uma conta de sistema dedicada.

## Adesão

1. Identifique a versão instalada nas duas pontas, as branches principais efetivas e os componentes oficiais que o par utiliza. Use o [instalador local](../README.md#atualizar-uma-instalação) para uniformizar uma base mista. O supervisor lê a política compartilhada da origem no caminho oficial. Não há segunda cópia editável de `destino.json`.
2. No agente, grave a política abaixo em um diretório privado, fora dos repositórios. Substitua os identificadores fictícios e o teste pelo comando de homologação do consumidor. Os dois repositórios devem ser privados, distintos da biblioteca e ter as branches informadas como padrão. Mantenha o fluxo de produção restrito ao push autorizado na principal da origem.
3. Injete as credenciais, defina `ativo` como `true` para consultar releases e confira a simulação. Somente `--aplicar` permite mudanças. Para exigir aprovação humana, use `modo: "pr"` ou `aprovacao: true`. Na simulação, uma política inativa ou pausada também não consulta a rede.

```json
{
  "esquema": 1,
  "ativo": false,
  "pausa": false,
  "modo": "pr",
  "aprovacao": true,
  "canal": "estavel",
  "intervalo": 3600,
  "espera": 900,
  "incompativel": "bloquear",
  "instalada": "0.0.7",
  "bloquear": [],
  "fonte": {"repo":"GuinalzID/mirroring-from-free-to-paid","id":1514350869},
  "destino": {"repo":"Hub/Equipe_Site","id":102,"branch":"main","componentes":["mirror.py","publish.yml"]},
  "origem": {"repo":"Equipe/Site","id":101,"branch":"main","componentes":["mirror.py","mirror-reusable.yml"]},
  "entrega": "publicacao",
  "hooks": {"testar":["/usr/bin/python3","-I","-B","/opt/operacao/testar.py"]}
}
```

```sh
python -I -B atualizar.py /etc/mirror/par.json /var/lib/mirror
python -I -B atualizar.py /etc/mirror/par.json /var/lib/mirror --aplicar
python -I -B atualizar.py /etc/mirror/par.json /var/lib/mirror --aplicar --vigiar
```

O padrão é sob demanda. Somente para acompanhamento contínuo por opção explícita, execute a terceira forma sob um gerenciador de serviços. Outra opção é agendar a segunda forma em um executor único com o mesmo volume persistente. Uma notificação de release pode motivar uma consulta manual. No Actions, use a [agenda opcional do supervisor](10-agente-actions.md#agenda-do-supervisor). O intervalo de consulta vai de 60 a 86.400 segundos. O campo `espera` vai de 60 a 3.600 segundos por hook e para acompanhar a entrega. Cada chamada da CLI tem limite de 60 segundos.

## Autoridade e credenciais

| Variável no agente | Escopo mínimo |
| --- | --- |
| `ATUALIZAR_FONTE` | Somente para outra fonte. Leitura de conteúdo, tags e releases. A fonte oficial pública dispensa segredo |
| `ATUALIZAR_DESTINO` | Somente o controle do destino. Conteúdo leitura para simular e escrita para promover. Actions e Pages leitura conforme a entrega |
| `ATUALIZAR_ORIGEM` | Somente a origem. Conteúdo leitura para simular e escrita para promover |

Metadados de leitura são necessários nas três identidades. Permita escrita em workflows apenas quando o plano indicar um YAML alterado, e em pull requests apenas no modo de proposta. Use credenciais separadas de curta duração, por exemplo tokens de instalação de GitHub App renovados pelo anfitrião. Para rotacionar, pause o serviço, injete os sucessores, simule e revogue as credenciais substituídas. Não reutilize `MIRROR_TOKEN` ou credenciais de implantação. Use identidades sem permissão de ignorar proteções. Um commit do supervisor pode acionar os gatilhos normais do consumidor. Não use um token que suprima os eventos esperados.

## Escolha do perfil e evidência

| Consumo | Componentes selecionados no destino | Entrega a exigir |
| --- | --- | --- |
| `pages` com ZIP | `["mirror.py","publish.yml"]` | `publicacao` exige réplica, JSON idêntico, workflow correspondente à revisão do controle, sucesso, marcador, índice e exceções por HTTPS |
| `projeto` com build próprio | `["mirror.py"]` | `publicacao` exige o hook de projeto concluído. O hook do projeto deve testar o resultado final e as URLs que lhe competem |
| `artefatos` ou `publicar=false` | `["mirror.py"]` | `replica` exige a réplica gerenciada e seu JSON, sem despacho de publicação |

Selecione `controle` **somente** se a manutenção não prevê envio, por exemplo com os gatilhos suspensos. Nesse modo a prova cobre as árvores Git e os hooks locais. O supervisor não despacha produção, não altera permissões e não instala modelos ausentes. Para observar uma entrega, o chamador já instalado precisa responder ao push na principal. Se o conteúdo resultar em réplica antiga sem referência à nova revisão de origem, a confirmação permanece bloqueada. Faça a reconciliação manual em vez de inferir sucesso. O modo de projeto delega o build e as provas de negócio ao consumidor. A transição só participa se os seus componentes forem selecionados e já existirem. Nunca há tentativa de reserva ou corte de domínio.

Na origem, inclua `push.yml` apenas se o modelo oficial já estiver em uso. Deixe chamadores ZIP personalizados fora da seleção. O motor é obrigatório nas duas pontas. Os campos optativos de integridade do agente são a única exceção à preservação de arquivos auxiliares. A seleção também admite `transicao.py` e `transicao.yml`. O supervisor recusa arquivo alterado, controle vinculado, árvore truncada ou base não reconhecida. Os hashes da árvore inteira antes e depois incluem a configuração, hooks próprios, referências de segredos e demais arquivos. O único delta permitido corresponde aos componentes selecionados. Não são alterados CNAME, políticas de Pages, DNS ou visibilidade.

## Versões, integridade e promoção

O canal estável consulta as 100 releases mais recentes e escolhe a maior versão elegível sem prefixo `v` na política. Use `"fixar":"0.0.8"` para uma versão exata, `"permitir":["0.0.8"]` como lista positiva ou `"bloquear":["0.0.9"]` para suspender uma versão. O supervisor converge para a versão elegível mais recente. Não reproduz eventos intermediários. A série inicial é 0.0.x desde 0.0.3. Outro major, minor, esquema ou protocolo exige migração revisada, preservando a versão anterior do agente, do estado e da configuração até a nova homologação. O protocolo 1 mantém o esquema e permite destino novo com origem anterior. Não há conversão automática de dados do consumidor.

A confiança vem do repositório autorizado por nome e ID, do acesso autenticado ao GitHub e da proteção de tags pelo mantenedor. A tag simples deve identificar o commit de gatilho. O manifesto em `dist/releases/v<VERSÃO>/release.json` deve indicar o commit de preparação duas gerações antes. O tamanho e SHA-256 do anexo devem coincidir com o GitHub e o manifesto. O catálogo histórico reconhece versões antigas. Desde 0.0.8, `componentes.json` vincula o conjunto fechado de caminhos, tamanhos e digests, inclusive os scripts. Nenhum candidato é importado pelo supervisor. O modelo pressupõe integridade do publicador, sem assinatura independente.

Em modo `automatico` e `aprovacao: false`, a API exige a ponta exata para cada commit. Em principal protegida prefira PR. A opção restrita de proteção linear está no guia do Actions. O modo PR propõe uma branch `mirror-update-<versão>` no destino e aguarda o merge com inventário exato antes de propor a origem. Branches auxiliares nunca entram no espelho. O agente não aprova ou mescla PRs. Um arquivo não selecionado, ausente ou idêntico não produz commit.

## Hooks e recuperação

Cada hook é uma lista de argumentos com executável absoluto e sem shell implícito. Recebe JSON por stdin com `fase` e `plano`, incluindo as revisões em `plano.pontas`, os hashes e os arquivos previstos. O diretório temporário contém os componentes candidatos pelos nomes curtos. O agente descarta stdout e stderr dos comandos. Código zero aprova apenas a etapa. Use `pre` para pré-condições, `migrar` para ensaiar compatibilidade em cópia, `testar` para testes obrigatórios, `pos` para pós-validação e `recuperar` para contingência. O hook de teste deve ser idempotente. Os hooks não recebem tokens por ambiente, mas o diretório temporário não é uma barreira de segurança. Execute somente comandos confiáveis. Isole builds de terceiros em runners próprios sem acesso ao agente.

O agente usa trava de sistema no diretório de estado. Não execute instâncias independentes em hosts com discos separados. O JSON de estado registra versão examinada e instalada, hashes, bases e progresso. O histórico JSONL elimina alertas consecutivos idênticos. Proteja e copie o estado. Não remova o diário para contornar um bloqueio.

Para pausar, defina `pausa: true` e aguarde o ciclo atual terminar. Restaure `false` para retomar. Para desligar, pare o serviço, revogue as credenciais e preserve o diário. Após interrupção, a próxima consulta reconcilia o inventário confirmado. Depois de três tentativas com atualização pendente, corrija a causa, simule e execute uma vez com `--aplicar --retomar`. Se o hook reprovar em modo direto de controle, o agente tenta devolver apenas os componentes alterados por novos commits em ordem inversa. Havendo concorrência, entrega incerta ou PR, conserve o último resultado válido e revise o histórico antes de retomar. Uma entrega que falhou exige recuperação pelo fluxo normal do consumidor. Nunca force a branch ou descarte alterações locais.

## Homologação da v0.0.8

A [CI Linux](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/runs/52444568786) executou 99 testes Python e os três testes dos hooks. A prova usou duas configurações sucessivas no único par privado reservado para testes, com controles preservados por inventário completo.

- **Sem publicação**, o supervisor aplicou a v0.0.7 sobre a v0.0.3 no [destino](https://github.com/Publicados/GuinalzID_mirror-ft002/commit/a1760eff542e3e1582277380d6b0d592f393cb65) e na [origem](https://github.com/GuinalzID/mirror-ft002/commit/1654aa6e0ccbe4a53620e1af3fccfe631144c6da). Repetir a consulta manteve ambas as pontas. A passagem de 0.0.6 para 0.0.7 sem o módulo de transição selecionado também manteve as pontas.
- **Com hook de projeto**, a atualização automática avançou o [destino](https://github.com/Publicados/GuinalzID_mirror-ft002/commit/6d25a18198de61cc5007f88ec9a91f58bae30c71) antes da [origem](https://github.com/GuinalzID/mirror-ft002/commit/2c9c469089eee62ae115c2e075e3464843c5942a). Um processo local de laboratório observou o avanço autorizado e transportou a fonte sintética e o JSON. A [execução 52444478918](https://github.com/Publicados/GuinalzID_mirror-ft002/actions/runs/52444478918) conferiu a réplica `222603c5a74ffae7265b0faccf2c49ad9e783579`, transpilou TypeScript e validou o resultado. A primeira tentativa havia bloqueado o recibo por erro de leitura do plano no hook de teste. A repetição corrigida confirmou também a pós-validação.
- A prova usou autenticação local do operador sem enviar a credencial ao runner. A separação por tokens de produção, as falhas e a espera de aprovação por PR foram exercitadas em testes controlados. Não houve adesão dos consumidores reais.
- No Pages, o [TAR aprovado](https://github.com/Publicados/GuinalzID_mirror-ft002/actions/runs/52442214504) continha somente o índice, o marcador e três exceções. SHA-256 `c63e92f550df815d64afdadb7e393e0cf4223c9c8bb4e111f370e24b15b1abe1`. As cinco URLs corresponderam aos bytes de origem. A [reversão por avanço](https://github.com/Publicados/GuinalzID_mirror-ft002/actions/runs/52442499934) manteve o índice e confirmou HTTP 404 nos três itens retirados.
