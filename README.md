# mirroring-from-free-to-paid

[![Testes da main](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/ci.yml?query=branch%3Amain)
[![Artefato e reversão Git](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/homologacao.yml/badge.svg?branch=main)](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/homologacao.yml?query=branch%3Amain)
[![Release da biblioteca](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/release.yml/badge.svg?branch=dev)](https://github.com/GuinalzID/mirroring-from-free-to-paid/releases/latest)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)](.github/workflows/ci.yml)
[![Licença do produto](https://img.shields.io/badge/licen%C3%A7a-MPL--2.0-blue)](LICENSE)

Espelhe fontes ou artefatos entre **dois repositórios privados** de organizações diferentes. Uma equipe pode desenvolver no GitHub Free e usar os recursos do plano do destino para compilar, testar e publicar. O consumidor escolhe a linguagem, o framework e os comandos de entrega.

[Perfis](#qual-perfil-usar) · [Gatilhos](#gatilhos) · [Instalação](#instalação) · [Configuração](#configuração) · [Exemplo](#primeiro-envio) · [Recuperação](#proteção-e-recuperação) · [Testes](#testes)

> [!IMPORTANT]
> O espelho é unidirecional. O motor recusa repositórios públicos e não muda a visibilidade deles. **Um site do Pages pode ser público mesmo com os dois repositórios privados.** Revise o conteúdo, os direitos de publicação, os operadores e o orçamento antes de ativá-lo.

## Diferenciais

- **Uma configuração para o par.** O mesmo motor identifica o lado pelo nome e ID do repositório. O JSON viaja com a revisão privada. O destino não envia arquivos de volta.
- **Seleção verificável.** Um manifesto lista os caminhos e o SHA-256 dos arquivos autorizados. O histórico de desenvolvimento, os segredos e os workflows da origem ficam fora do espelho.
- **Entrega sob controle do consumidor.** Use o checkout ou um ZIP do mesmo push. O destino pode executar um hook próprio, inclusive para transpilar fontes.
- **Proteção de dados.** O motor confere a árvore anterior, bloqueia remoções sem autorização e preserva o histórico. Repetir uma árvore idêntica mantém a revisão existente.
- **Instalação isolada.** O instalador combina pastas existentes, simula as mudanças e recusa colisões sem sobrescrever arquivos.
- **Atualização coordenada.** Com [adesão opcional no GitHub Actions](docs/10-agente-actions.md), o próprio consumidor verifica a release e os componentes, simula a mudança e promove o destino antes da origem. Suporta propostas por PR e retomada por inventário.

## Qual perfil usar

| Preciso de | `perfil` | Pasta de entrada | Branch padrão da réplica | Resultado padrão |
| --- | --- | --- | --- | --- |
| Compilar ou transpilar no destino | `projeto` | `projeto/` | `mirror-project` | Replica fontes. [Hook opcional](docs/05-projetos.md) |
| Entregar arquivos sem publicação | `artefatos` | `dist/` | `gh-pages` | Apenas replica. Não habilite Pages nessa branch |
| Publicar um site já gerado | `pages` | `site/` | `gh-pages` | Publica e confere o índice e a revisão por HTTPS |

## Migrar um site ativo

Use a v0.0.7 ou posterior. Ela preserva os bytes do TAR original e valida as entradas antes da implantação. A v0.0.5 pode receber HTTP 422 na escrita por API. A [correção por Git HTTPS](docs/08-transicao.md#atualizar-a-transição-da-v005) preserva a aprovação original.

Se a origem pública ainda serve o domínio, **mantenha-a no ar**. O [guia de transição](docs/08-transicao.md) explica como instalar `--transicao` apenas no destino privado, preservar a última implantação aprovada e comparar a prévia por HTTPS. A biblioteca não altera DNS, domínio ou visibilidade. O corte depende de contingência independente validada.

## Gatilhos

| Evento | Onde | O que acontece |
| --- | --- | --- |
| `push` na principal | [Origem](workflows/push.yml) | Um avanço em `main`, inclusive após merge, squash ou fast-forward, inicia o envio. `master` só é aceita quando configurada e efetivamente padrão no consumidor. |
| `workflow_call` | [Motor reutilizável](workflows/mirror-reusable.yml) | Recebe o push do chamador, valida identidade, revisão e arquivos, depois atualiza a réplica. [Um job anterior pode gerar o ZIP](docs/04-build.md). |
| `workflow_dispatch` | [Destino](workflows/publish.yml) | Após a réplica, a origem envia `branch` e `revisao` ao workflow da principal do destino, se `publicar` estiver ativo. O motor revalida o perfil e as pontas antes da entrega. |
| `workflow_dispatch` de manutenção | [Supervisor no consumidor](docs/10-agente-actions.md) | Sob demanda por padrão. Escolha `diagnostico`, `iniciar`, `reconciliar` ou `retomar`. |
| `schedule` de manutenção | [Adesão opcional](docs/10-agente-actions.md#agenda-do-supervisor) | Somente com `--agenda horaria`. A consulta leve confere se há uma atualização elegível. |
| `workflow_dispatch` de transição | [Destino privado](workflows/transicao.yml) | Pré-publicação única da saída pública aprovada. Exige reserva por SHA e hash do inventário. Recusa destino ocupado. |
| Reexecução | Actions da origem | Repete as verificações da revisão vigente e procura a execução correspondente no destino antes de solicitar outra. |

`dev`, branches auxiliares, tags, PR sem integração, agenda, exclusão, push forçado e acionamento manual na origem não autorizam o envio. A entrega da biblioteca tem [gatilhos próprios](#testes).

## Instalação

Este guia acompanha a [v0.0.13](https://github.com/GuinalzID/mirroring-from-free-to-paid/releases/tag/v0.0.13). Use o pacote `guinalzid-mirroring-from-free-to-paid-0.0.13.zip`. A [homologação entre organizações](docs/06-homologacao.md) confirmou publicação, reexecução e reversão por HTTPS. A [prova de transpilação](docs/07-transpilacao.md) preservou 819 arquivos e a configuração compartilhada no par privado e publicou apenas o resultado renderizado. Os gatilhos de teste estão desativados. Para instalações anteriores, consulte o [guia da v0.0.7](https://github.com/GuinalzID/mirroring-from-free-to-paid/tree/v0.0.7).

1. Prepare dois repositórios privados independentes, com GitHub Actions e escrita restrita. Para Pages, use o nome `Origem_Produto` no destino de `Origem/Produto`. Em **Settings → Pages**, selecione **GitHub Actions** e proteja o ambiente `github-pages`.
2. Crie no destino uma branch exclusiva de distribuição com um commit raiz vazio ou somente `.nojekyll` vazio. Não a derive da principal. Para preparar um exemplo em um **clone limpo** do destino, execute os comandos abaixo. Se a branch já existir, pare e confira o histórico.

```sh
git switch --orphan gh-pages
git commit --allow-empty -m "Inicia a distribuição"
git push origin gh-pages
git switch main
```

3. Use Python 3.12+ e Git. Na raiz do [código da biblioteca](https://github.com/GuinalzID/mirroring-from-free-to-paid/tree/main) ou na pasta extraída do ZIP de instalação, substitua os caminhos abaixo pelas raízes dos clones. Confira o SHA-256 do ZIP em `dist/releases/v<versão>/release.json` da tag antes de extrair fora do consumidor.

```sh
# Simule as duas instalações para Pages.
python -I -B instalar.py /caminho/destino --pages
python -I -B instalar.py /caminho/origem --envio

# Revise o plano e crie os arquivos ausentes.
python -I -B instalar.py /caminho/destino --pages --aplicar
python -I -B instalar.py /caminho/origem --envio --aplicar
```

Para `projeto` ou `artefatos`, omita `--pages` e prepare a branch escolhida. Sem opções de modelo, o [instalador](instalar.py) copia só o motor. As opções determinam os arquivos instalados. A identidade do GitHub determina o papel em execução. Integre primeiro o controle do destino. O instalador não cria repositórios, commits ou credenciais.

### Atualizar uma instalação

Para acompanhar releases pelo próprio GitHub, use [o agente instalável no Actions](docs/10-agente-actions.md). A instalação padrão é **sob demanda**. Use **Actions → Atualizar biblioteca de espelhamento → Run workflow**. Apenas `--agenda horaria` inclui consultas periódicas. A atualização de componentes pode incluir as referências de integridade do consumidor no mesmo commit. Para uma atualização pontual, use o procedimento abaixo.

Confira o ZIP da [v0.0.13](https://github.com/GuinalzID/mirroring-from-free-to-paid/releases/tag/v0.0.13) e extraia fora dos clones. Pause os envios e parta de clones limpos com diretório `.git` local. A atualização é opcional e funciona sem rede. O catálogo do instalador identifica os componentes oficiais da v0.0.3 à v0.0.12 por nome e SHA-256.

```sh
# Destino Pages. Para um hook de projeto, omita --pages.
python -I -B instalar.py /caminho/destino --atualizar --pages
python -I -B instalar.py /caminho/destino --atualizar --pages --aplicar

# Só depois de revisar, testar e integrar o destino, atualize a origem com build ZIP.
python -I -B instalar.py /caminho/origem --atualizar --reutilizavel
python -I -B instalar.py /caminho/origem --atualizar --reutilizavel --aplicar
```

Selecione somente os modelos em uso. `--reutilizavel` também instala do zero o motor e o workflow reutilizável sem criar push. Para o envio padrão, use `--envio`. Durante uma atualização, o instalador omite o modelo de push ausente. `--transicao` sozinho atualiza somente a transição. Preserve `destino.json` e os hooks do projeto em seus próprios caminhos. Para personalizações de modelos oficiais, compare e integre manualmente em uma branch de revisão.

A simulação lista itens novos, idênticos, oficiais anteriores e divergentes. Divergências ou vínculos impedem a aplicação. Sem `--atualizar`, até uma versão oficial diferente bloqueia a instalação. Confira `git diff` e `git status` antes de integrar. Repita a simulação até obter zero alterações.

O instalador guarda os originais em `.git/mirror-backup-*/` antes das trocas e tenta restaurá-los em ordem inversa se houver falha. Após interrupção abrupta ou conflito, suspenda a integração, confira os hashes dos originais no catálogo `ANTERIORES` e compare cada caminho com o commit inicial. Restaure os arquivos atingidos da reserva preservando a hierarquia. Guarde alterações concorrentes à parte. Retire somente arquivos novos confirmados pela simulação e pelo hash `ATUAIS`. Revalide as duas pontas antes de retomar os envios.

## Configuração

A árvore reúne os dois lados. A origem mantém a única cópia editável do JSON do par. O destino lê o arquivo pelo SHA da réplica e separa a pasta de controle do material publicado.

```text
.github/
├── guinalzid/mirroring-from-free-to-paid/
│   ├── mirror.py                 # ambos
│   ├── destino.json              # configurar na origem
│   └── entrada/                  # origem, quando usa o checkout
│       ├── mirror.json           # manifesto de hashes
│       └── site/                 # ou projeto/ ou dist/
└── workflows/
    ├── guinalzid-mirroring-from-free-to-paid-push.yml             # origem
    ├── guinalzid-mirroring-from-free-to-paid-mirror-reusable.yml  # origem
    └── guinalzid-mirroring-from-free-to-paid-publish.yml          # destino Pages
```

### Par e opções

Salve em `.github/guinalzid/mirroring-from-free-to-paid/destino.json`. Substitua os nomes e IDs pelos valores retornados por `gh api repos/Origem/Produto --jq .id` e pelo comando equivalente no destino.

```json
{
  "origem": "Origem/Produto",
  "origem_id": 123,
  "destino": "Publicados/Origem_Produto",
  "destino_id": 456,
  "perfil": "pages",
  "branch_origem": "main",
  "branch_destino": "gh-pages",
  "publicar": false
}
```

| Campo | Como usar |
| --- | --- |
| `origem`, `destino` | Nomes completos `organização/repositório`. Prefira destino explícito. Se omitido, o [destino derivado](docs/03-estrategia-ci-cd-e-espelhamento.md) é `Publicados/Origem_Produto` apenas se a API confirmar `maintain` ou `admin` de jeanCarloEM na origem. |
| `origem_id`, `destino_id` | IDs numéricos obrigatórios e distintos. |
| `perfil` | `pages` por padrão, `projeto` ou `artefatos`. |
| `branch_origem` | `main` por padrão. Deve coincidir com o evento e a principal efetiva. |
| `branch_destino` | Branch exclusiva e diferente da principal. `main`, `master` e `dev` são reservadas. O perfil `projeto` também recusa `gh-pages`. |
| `publicar` | Booleano. O padrão é `true` em Pages e `false` nos demais. `artefatos` exige `false`. |
| `politica` | `padrao` para até 100 arquivos, 1 MB por item e 10 MB no total. `volume` em Pages ou projeto usa Git em lote para até 500 arquivos, 3 MB por item e 64 MB totais. Só o perfil `projeto` aceita [`projeto-amplo`](docs/05-projetos.md#projetos-maiores) para 3.000 arquivos, 16 MB por item e 256 MB totais. Valores decimais. |
| `espera_segundos` | Somente `projeto`. Inteiro de 60 a 3.600, padrão 600. [Dimensione a espera e retome o hook](docs/05-projetos.md#espera-e-retomada). |
| `politica_publica` | Somente Pages com volume. [Autorize arquivos de até 16 MB, `webmanifest`, `.vite/manifest.json`, downloads especiais e caminhos históricos](docs/05-projetos.md#preservar-urls-no-perfil-pages) por caminho, tipo, tamanho e hash. |
| `remocoes` | Lista de caminhos exatos relativos à raiz da réplica. Vazia por padrão. Sem curingas. Consulte [proteção e recuperação](#proteção-e-recuperação). |

### Representação verificada

O Pages e a transição usam HTTPS sem redirecionamentos com `Accept: */*`, `Accept-Encoding: identity` e `Cache-Control: no-cache`. A prova compara bytes exatos nessa representação. Confira separadamente o comportamento de navegadores, CDN e links absolutos.

### Segredos e permissões

Na **origem**, abra **Settings → Secrets and variables → Actions**. Proteja a principal, o motor e os workflows. Quem altera o workflow pode acessar o secret.

| Local | Nome | Valor |
| --- | --- | --- |
| Secrets | `MIRROR_TOKEN` | Token com validade curta restrito ao único destino. Conceda Contents escrita, Actions escrita para despacho e Pages leitura quando houver Pages. Nunca conceda administração. |
| Variables | `MIRROR_OPERATORS` | Sem proteção nativa, restrinja todos os escritores a operadores aprovados e liste os IDs numéricos separados por vírgulas, sem espaços. A reexecução exige o mesmo ator. |

O destino usa o token do próprio job. Não copie o secret para o destino, para o JSON ou para o build.

## Primeiro envio

Com o JSON acima, faça primeiro uma réplica sem implantação. Na raiz da origem, execute o exemplo Python em uma entrada nova. Ele cria o índice e registra o hash dos bytes exatos que serão enviados.

```python
import hashlib
import json
from pathlib import Path

entrada = Path(".github/guinalzid/mirroring-from-free-to-paid/entrada")
entrada.mkdir(parents=True, exist_ok=False)
(entrada / "site").mkdir()
pagina = b"<!doctype html><title>Exemplo</title><h1>Publicado</h1>"
(entrada / "site/index.html").write_bytes(pagina)
manifesto = {"index.html": hashlib.sha256(pagina).hexdigest()}
(entrada / "mirror.json").write_text(json.dumps(manifesto), encoding="utf-8")
```

1. Revise e integre o motor, os workflows, o JSON e a entrada na principal da origem. Confira no Actions os identificadores da origem, árvore e réplica. No destino, verifique o conteúdo da branch de distribuição.
2. Para ativar Pages, confirme as permissões, mude `publicar` para `true` e integre essa alteração. O destino recebe a revisão privada e remove a pasta de controle antes do upload.
3. Aguarde `verificado=true`. O motor compara `mirror-version.txt` com o SHA da réplica e `index.html` com os bytes esperados por HTTPS. Em `projeto`, `hook_concluido=true` indica sucesso do workflow do consumidor. A verificação do produto cabe a ele.

Para usar a estrutura atual das fontes, [gere um artefato no mesmo push](docs/04-build.md). No ZIP, coloque `mirror.json` e a pasta de entrada na raiz. No chamador, informe `build: true`, `artefato` e `digest`. A opção `governanca: true` exige os hooks de publicação instalados. As saídas são `origem`, `arvore`, `replica`, `execucao`, `hook_concluido` e `verificado`.

## Proteção e recuperação

| Situação | Ação segura |
| --- | --- |
| Instalação interrompida | Repita a simulação. Arquivos idênticos são ignorados. Cada gravação usa um arquivo temporário e um vínculo físico exclusivo. Em caso de colisão, compare os arquivos e preserve as adaptações locais. |
| Branch ocupada ou editada fora do motor | Suspenda o envio e inspecione o histórico. Prepare uma branch exclusiva nova. Não apague nem reinicialize a antiga. |
| Remoção intencional | Retire o caminho do manifesto e inclua, por exemplo, `"remocoes": ["antigo.txt"]` no JSON da mesma integração. Remova a permissão após conferir a entrega. Ela permanece válida enquanto estiver no JSON. |
| Resposta perdida | Confira `publish-<SHA da réplica>` no destino. O motor pesquisa as 100 execuções recentes. Corrija uma falha confirmada no destino antes de retomar a origem. |
| Site desatualizado | Confira a URL HTTPS, o cache, o marcador e o índice. A verificação aguarda até dez minutos, além de chamadas em curso. |
| Reversão ou desligamento | Restaure a seleção e os bytes aprovados por **novo commit**. Autorize as remoções necessárias. Para suspender, desabilite o chamador e revogue o token. |

A atualização das duas organizações e a implantação são etapas separadas. Uma réplica pode avançar enquanto o site conserva a versão anterior. O registro da revisão ajuda a detectar edições externas e depende de escrita restrita. Mantenha backups independentes. Reverter não retira conteúdo já copiado por terceiros.

**Migração da v0.0.2.** Suspenda o chamador antigo. Prepare uma branch de distribuição nova, instale primeiro o destino e depois a origem. Migre o JSON e a seleção para a pasta isolada. Preserve a estrutura interna do ZIP de build. Atualize as referências aos workflows e desative somente os modelos antigos do produto. A variável `MIRROR_BRANCH` deixou de ser necessária.

## Testes

Na raiz da biblioteca, use Git, Python 3.12+, Node.js 24 e npm. O motor usa somente a biblioteca padrão do Python. Os testes locais dispensam tokens e contas de Pages.

```sh
python -B -m unittest -v
node --test test-hooks.cjs
npm run publish -- --check
```

A [CI](.github/workflows/ci.yml) valida pushes em `main` e `dev`, pull requests e chamadas reutilizáveis. A [prova de volume](.github/workflows/homologacao.yml) usa um artefato real do Actions e Git isolado quando o motor ou os arquivos do ensaio mudam em `main`. A [release](.github/workflows/release.yml) depende do gatilho `release` em `dev`. Esses fluxos não publicam o site do consumidor.

## Documentação

- [Viabilidade e custos](docs/01-analise-viabilidade-e-tos.md) cobre os limites do piloto.
- [Arquitetura e segurança](docs/02-arquitetura-e-seguranca.md) explica permissões e isolamento.
- [Entrega e reversão](docs/03-estrategia-ci-cd-e-espelhamento.md) detalha API, Git HTTPS e hooks.
- [Build em CI](docs/04-build.md) mostra o produtor do ZIP e a promoção do artefato.
- [Projetos e downloads](docs/05-projetos.md) cobre transpilação, políticas e URLs.
- [Homologação](docs/06-homologacao.md) reúne hashes, execuções, resultados HTTP, custos e revogação.
- [RCF](RCF.md) define o contrato. [AGENTS.md](AGENTS.md) rege a operação. [Frentes em andamento](handoff.md) registra pendências.

## Contribuição e suporte

`main` é a referência do produto. Desenvolver em `dev`, incluir testes e conferir a CI antes da integração. O fluxo oficial de release usa `npm run release -- <versão> --primary main`. A partir de `0.0.1`, incrementar o patch em uma unidade por versão, salvo decisão explícita. Para ensaiar, acrescentar `--dry-run`. A release distribui a biblioteca sem publicar sites.

Abrir [issues](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues) com revisão, etapa e reprodução sanitizada. Comunicar vulnerabilidades em canal privado aos mantenedores. Revogar imediatamente credenciais expostas.

## Descoberta de releases públicas

**Migração para uso sob demanda.** Até a v0.0.12 o workflow incluía uma agenda fixa. Pause com `MIRROR_ATUALIZAR=false` e [atualize o supervisor](docs/10-agente-actions.md#agenda-do-supervisor) com `--supervisor-anterior`. Confira a ausência de `schedule` na principal antes de reabilitar a aplicação manual. A instalação do motor por si só não altera a agenda.

O [agente do consumidor](docs/10-agente-actions.md) consulta a [última release estável](https://github.com/GuinalzID/mirroring-from-free-to-paid/releases/latest) na API do GitHub. A partir do supervisor v0.0.11, a fonte oficial dispensa o secret `ATUALIZAR_FONTE`. O Actions usa o token temporário do próprio job. Os acessos às pontas privadas continuam separados.

Se versão, tag, digest, política e revisões coincidirem com o recibo confirmado, a consulta horária opcional termina sem baixar o ZIP, gravar estado ou publicar. Para adotar esse comportamento em um par já instalado, atualize o supervisor com o instalador oficial. A atualização do motor preserva o supervisor de confiança. A v0.0.12 permite [diagnosticar pelo diário do anfitrião](docs/10-agente-actions.md#diagnóstico-com-o-diário-do-anfitrião) em um runner novo ou na sessão local.

## Autoria, repositório e licença

[GuinalzID](https://github.com/GuinalzID) · [Repositório](https://github.com/GuinalzID/mirroring-from-free-to-paid) · [Histórico de contribuições](https://github.com/GuinalzID/mirroring-from-free-to-paid/graphs/contributors). A biblioteca é de código aberto sob a [Mozilla Public License 2.0](LICENSE). O comentário do ZIP contém a licença integral para preservar a compatibilidade com supervisores anteriores. A governança Axiotrel mantém a [MPL-2.0](https://www.mozilla.org/MPL/2.0/) e seus avisos de origem.
