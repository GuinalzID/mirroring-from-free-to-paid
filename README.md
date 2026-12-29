# mirroring-from-free-to-paid

<a href="guinalz/simbolo-cor.svg">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="guinalz/guinalzid-inversa.svg">
    <img alt="GuinalzID" src="guinalz/guinalzid-cor.svg" width="180">
  </picture>
</a>

[Identidade oficial](https://github.com/GuinalzID/marca#consumo-nos-projetos) · [Revisão adotada](marca.json)

[![Testes da main](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/ci.yml?query=branch%3Amain)
[![Artefato e reversão Git](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/homologacao.yml/badge.svg?branch=main)](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/homologacao.yml?query=branch%3Amain)
[![Release da biblioteca](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/release.yml/badge.svg?branch=dev)](https://github.com/GuinalzID/mirroring-from-free-to-paid/releases/latest)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)](.github/workflows/ci.yml)
[![Licença do produto](https://img.shields.io/badge/licen%C3%A7a-MPL--2.0-blue)](LICENSE)

Espelhe fontes ou artefatos entre **dois repositórios privados** de organizações diferentes. A origem escolhe o que enviar. O destino pode guardar a réplica, compilar o projeto ou publicar o resultado no GitHub Pages. Cada equipe define linguagem, framework e testes.

[Escolher perfil](#qual-perfil-usar) · [Fluxo](#como-funciona) · [Responsabilidades](#quem-executa-o-quê) · [Custos](#custos-e-limites) · [Gatilhos](#gatilhos) · [Instalação](#instalação) · [Configuração](#configuração) · [Primeiro envio](#primeiro-envio) · [Manutenção](#manutenção-da-biblioteca) · [Recuperação](#proteção-e-recuperação)

> [!IMPORTANT]
> O espelho é unidirecional. O motor exige as duas pontas privadas e não muda sua visibilidade. **O site do Pages pode ser público.** Revise a saída, as licenças e o acesso dos operadores antes da primeira publicação.

**Primeiros passos.** Para testar sem publicar, use [o exemplo com `publicar: false`](#primeiro-envio). Se o site depende de compilação no destino, escolha [`projeto`](docs/05-projetos.md). Para um domínio já em uso, siga a [transição](#migrar-um-site-ativo).

## Como funciona

A origem envia **somente os arquivos selecionados**. O manifesto `mirror.json` relaciona os caminhos aos hashes SHA-256 da revisão. O histórico Git não é copiado. O motor acrescenta a configuração compartilhada `destino.json` e identifica seu papel pelo nome e ID do repositório em execução.

```mermaid
flowchart TB
    accTitle: Da revisão privada ao resultado da entrega
    accDescr: A origem seleciona os arquivos. O destino mantém a réplica privada e, se autorizado, executa Pages ou o hook do projeto. Divergências bloqueiam o avanço.
    A["Origem privada<br/>Push na principal"] --> B["Checkout ou ZIP<br/>da mesma revisão"]
    B --> C{"Identidades, hashes<br/>e remoções válidos?"}
    C -->|Não| X["Parar e revisar"]
    C -->|Sim| T{"Árvore idêntica?"}
    T -->|Sim| K["Reutilizar revisão"]
    T -->|Não| D["Enviar diferenças<br/>e avançar sem força"]
    K --> E
    D --> E{"Publicar?"}
    E -->|Não| R["Só réplica"]
    E -->|Sim · pages| F["Validar site pronto<br/>Excluir controles"]
    E -->|Sim · projeto| G["Hook do projeto<br/>Compilar e testar"]
    F --> H["Pages<br/>Só saída aprovada"]
    G -->|Pages| H
    G -->|Outra entrega| I["Serviço do projeto"]
    H --> J["Conferir por HTTPS"]
    classDef origemCor fill:#e0f2fe,stroke:#0369a1,color:#082f49
    classDef privado fill:#ede9fe,stroke:#6d28d9,color:#2e1065
    classDef fim fill:#dcfce7,stroke:#15803d,color:#052e16
    classDef erro fill:#ffe4e6,stroke:#be123c,color:#4c0519
    class A,B,C origemCor
    class T,K,D,E,F,G privado
    class R,H,I,J fim
    class X erro
```

Quando os caminhos e os objetos coincidem, o motor não envia arquivos, não cria commits e não abre uma sessão Git com o destino. Ele ainda confere as pontas e, quando há publicação, procura a execução anterior. Com `aguardar: false`, o emissor termina após obter o identificador da execução. A conclusão deve ser conferida no destino. Para sites no perfil `projeto`, [compare a entrada antes do ZIP e confirme a publicação por leitura](docs/11-eficiencia.md#confirmação-de-projeto-sem-espera). O recibo exige a execução exata e a prova HTTPS. Para [confirmar a última entrega sem novo push](docs/11-eficiencia.md#última-entrega-sem-novo-push), use a agenda da origem ou autorize o [diário local](docs/11-eficiencia.md#diário-local-para-o-operador) com `registrar --automatico` e agende `processar`. A principal protegida e a réplica têm [funções distintas](docs/11-eficiencia.md#branches-do-destino-e-persistência).

Se houver divergência de identidade, remoção sem autorização ou edição externa da réplica, a operação é bloqueada. Uma falha **após** o avanço da réplica pode deixar o site na versão anterior. [Como recuperar](#proteção-e-recuperação).

## Quem executa o quê

| Responsável | Onde executa | Competência e resultado |
| --- | --- | --- |
| Mantenedores da biblioteca | [Repositório público](https://github.com/GuinalzID/mirroring-from-free-to-paid), `main` | Testam e distribuem motor, instalador e workflows. `dev` serve ao desenvolvimento e à preparação da release. A biblioteca não agenda tarefas por consumidor. |
| Equipe da origem | Principal privada, normalmente `main` | Mantém fontes, JSON e manifesto. Produz o ZIP opcional em job separado. O emissor valida o push, escreve a réplica com acesso restrito ao destino e acompanha a entrega por padrão. |
| Equipe do destino | Principal privada de controle | Mantém os workflows confiáveis, o hook de projeto e as permissões de publicação. Revalida a revisão recebida antes de entregá-la. |
| Emissor executado na origem | Escreve em branch exclusiva **no destino** | Grava a seleção e o JSON por avanço de histórico. Não envia arquivos de volta. Não edite essa branch à mão. |
| Operador do par | Um único anfitrião privado escolhido para o supervisor | Autoriza manutenção, protege o ambiente, revisa PRs e conserva o diário. É responsável por domínio, contingência e eventual reversão. |

## Qual perfil usar

| Objetivo | `perfil` | Entrada → branch padrão | Efeito de `publicar` |
| --- | --- | --- | --- |
| Transpilar no destino | `projeto` | `projeto/` → `mirror-project` | `false` por padrão. `true` chama o [workflow do projeto](docs/05-projetos.md) na principal do destino. |
| Guardar uma distribuição | `artefatos` | `dist/` → `gh-pages` | Somente `false`. Não configure essa branch como fonte do Pages. |
| Publicar um site pronto | `pages` | `site/` → `gh-pages` | `true` por padrão. `false` permite conferir a réplica antes de implantar. |

**Exemplo de transpilação.** Em `projeto`, a entrada `projeto/src/app.ts` vira `src/app.ts` na réplica privada. O hook `guinalzid-mirroring-from-free-to-paid-publish-project.yml` compila essa revisão, testa o resultado e envia **só a pasta gerada** ao Pages. O próprio hook deve validar as URLs. Em `pages`, o motor já verifica o índice, o marcador de revisão e as exceções declaradas.

**Histórico completo.** Os três perfis acima mantêm histórico independente. Para um fork privado já autorizado a compartilhar todo o histórico, há um [comando local separado](docs/11-eficiencia.md#histórico-compartilhado). Ele só avança uma referência dedicada e não publica sites.

## Custos e limites

No [ensaio privado Free → Team](docs/11-eficiencia.md#medição-reproduzível), repetir cinco arquivos idênticos reduziu as chamadas ao destino de 15 para 8 e o corpo das requisições de 5.212 para 0 bytes. Foram chamadas locais à API. Isso não mede minutos ou preços de um workflow completo.

No [ensaio completo no Actions](docs/11-eficiencia.md#emissor-oficial-no-actions), o primeiro job da origem durou 70 s com espera na v0.0.13 e 26 s com `aguardar: false` na v0.0.14. A entrega continuou no destino. Nas duas versões, repetir a mesma revisão preservou a réplica e evitou nova publicação. Uma rodada não garante economia na fatura.

Na [prova com Pages](docs/11-eficiencia.md#prova-hospedada-com-transporte-local), o destino levou 26 segundos de jobs nas duas versões. Para distinguir o isolamento de tokens da ausência de usuários em comum, [confira os colaboradores efetivos](docs/11-eficiencia.md#verificação-de-colaboradores) antes de medir.

Cada proprietário responde pelo consumo dos jobs em seus repositórios. [Simule tentativas adicionais, retenções e saldo do plano](docs/11-eficiencia.md#dez-sites-e-30-de-tentativas-adicionais) antes de ativar. O plano do destino não amplia a franquia da origem. Um envio pode ocupar minutos **nos dois lados ao mesmo tempo**. Na origem, conte o build opcional e o tempo do emissor aguardando o destino. No destino, some validação, compilação e implantação. Na manutenção, conte o job no anfitrião escolhido. [Cobrança do Actions](https://docs.github.com/en/billing/concepts/product-billing/github-actions).

| Recurso | Referência para planejar | Impacto prático |
| --- | --- | --- |
| Actions em repositórios privados | [Franquias por plano](https://docs.github.com/en/billing/reference/product-usage-included) de organização Free e Team. A referência mensal de computação é US$ 12 e US$ 18, respectivamente. Armazenamento incluído de 500 MB e 2 GB. | A cota é compartilhada com outras cargas da conta. ZIPs, artefatos de implantação, retenção e novas tentativas aumentam o uso. |
| Runner hospedado | [Linux x64 de 2 núcleos](https://docs.github.com/en/billing/reference/actions-runner-pricing) a US$ 0,006/min como referência. | 30 entregas com 5 minutos faturáveis na origem e 3 no destino consomem 150 e 90 minutos. Equivalem a US$ 0,90 e US$ 0,54 antes de descontar as franquias. |
| Supervisor opcional | Sob demanda por padrão. Uma agenda horária prevê 720 consultas em 30 dias ou 744 em 31 dias. | A consulta leve ainda usa runner e API. Sem novidade e com recibo válido, evita baixar o ZIP e gravar estado. |
| [API REST](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) | Referências usuais de 60 requisições/h por IP anônimo, 5.000/h por usuário autenticado e 1.000/h por repositório com `GITHUB_TOKEN`. | Inventários, consultas de execução e repetição consomem cota. Há limites secundários e exceções. Falha de acesso bloqueia o ciclo. |
| [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) | Em organizações, Pages com repositório privado exige plano compatível, como Team ou Enterprise. Site de até 1 GB, implantação em até 10 min e referência flexível de 100 GB/mês de tráfego. | O limite flexível de 10 builds/h não se aplica ao build e à publicação por workflow próprio do Actions. |

O valor faturado depende da conta, da plataforma e das franquias disponíveis. Confira o plano e o saldo de cada organização, monitore o crescimento do histórico Git e configure alertas de orçamento. Os [limites do motor](#limites-do-motor) são independentes das cotas do GitHub.

### Verificação antes do primeiro job

Para um par privado com política de consumo nulo, execute no computador do operador, a partir do ZIP oficial extraído fora do projeto. Faça isso **antes** de instalar ou habilitar qualquer gatilho nas duas contas.

```sh
python -I -B instalar.py /caminho/da/origem --consumo diagnostico
python -I -B instalar.py /caminho/da/origem --consumo zero --envio --aplicar
```

O primeiro comando só lê `.github/guinalzid/mirroring-from-free-to-paid/destino.json` e emite JSON por conta e etapa. Sem o arquivo, inclui também os cenários opcionais. O segundo **sai com código 2, sem instalar**, se houver etapa sujeita a franquia ou incerta. A avaliação funciona sem rede, credenciais, upload ou execução de hooks. Não a coloque em um job do Actions, pois a alocação já teria ocorrido.

Hoje nenhuma rota privada completa tem isenção comprovada. Saldo disponível permite consumir a franquia. Bloquear excedentes limita a cobrança. Nenhum dos dois comprova consumo nulo. A opção vale para aquela chamada e não desliga instalações existentes. Aplique a mesma exigência em cada nova instalação ou ativação e mantenha os gatilhos suspensos enquanto houver bloqueio. [Etapas, alternativas e limites da avaliação](docs/11-eficiencia.md#política-de-consumo-nulo).

## Migrar um site ativo

Se a origem pública ainda atende o domínio, mantenha-a no ar. A [transição opcional](docs/08-transicao.md) usa `--transicao` apenas no destino privado. O operador confere a última saída pública aprovada e a reserva `mirror-bootstrap`. Informe o SHA da reserva em `revisao` e o SHA-256 do inventário em `aprovacao`. Compare a prévia por HTTPS, inclusive links absolutos. Se a origem avançou antes do corte, há [uma renovação opcional da prévia](docs/08-transicao.md#renovar-a-prévia-antes-do-corte) com nova aprovação. A biblioteca não muda DNS, domínio ou visibilidade. Só faça o corte com contingência independente validada.

## Gatilhos

| Evento | Onde | O que acontece |
| --- | --- | --- |
| `push` na principal | [Origem](workflows/push.yml) | Um avanço em `main`, inclusive após merge, squash ou fast-forward, inicia o envio. `master` só é aceita quando configurada e efetivamente padrão no consumidor. |
| `workflow_call` | [Motor reutilizável](workflows/mirror-reusable.yml) | Recebe o push do chamador, valida identidade, revisão e arquivos, depois atualiza a réplica. [Um job anterior pode gerar o ZIP](docs/04-build.md). |
| `workflow_dispatch` | [Destino](workflows/publish.yml) | Após a réplica, a origem envia `branch` e `revisao` ao workflow da principal do destino, se `publicar` estiver ativo. O motor revalida o perfil e as pontas antes da entrega. |
| `workflow_dispatch` de manutenção | [Supervisor no consumidor](docs/10-agente-actions.md) | Sob demanda por padrão. Escolha `diagnostico`, `iniciar`, `reconciliar` ou `retomar`. |
| `schedule` de manutenção | [Adesão opcional](docs/10-agente-actions.md#agenda-do-supervisor) | Somente com `--agenda horaria`. A consulta leve confere se há uma atualização elegível. |
| `workflow_dispatch` de transição | [Destino privado](workflows/transicao.yml) | Prévia por reserva e hash do inventário. Uma única sucessora exige vínculo com a prévia ativa. Recusa outras ocupações. |
| Reexecução | Actions da origem | Repete as verificações da revisão vigente e procura a execução correspondente no destino antes de solicitar outra. |

`dev`, branches auxiliares, tags, PR sem integração, agenda, exclusão, push forçado e acionamento manual na origem não autorizam o envio. A entrega da biblioteca tem [gatilhos próprios](#testes).

## Instalação

Baixe o ZIP de instalação na [última release estável](https://github.com/GuinalzID/mirroring-from-free-to-paid/releases/latest). Confira tamanho e SHA-256 em `dist/releases/v<versão>/release.json` da mesma tag antes de extrair fora dos clones. Use Git e Python 3.12 ou superior. Para manutenção local com `--diagnostico-gh`, instale e autentique a CLI `gh`. O build é opcional e usa as ferramentas escolhidas pelo consumidor.

1. Prepare dois repositórios privados independentes, com GitHub Actions e escrita restrita. Proteja as branches principais. Para Pages, use o nome `Origem_Produto` no destino de `Origem/Produto`. Em **Settings → Pages**, selecione **GitHub Actions** e proteja o ambiente `github-pages`.
2. Crie no destino uma branch exclusiva de distribuição com um commit raiz vazio ou somente `.nojekyll` vazio. Não a derive da principal. Para preparar um exemplo em um **clone limpo** do destino, execute os comandos abaixo. Para `projeto`, use `mirror-project` no lugar de `gh-pages`. Se a branch já existir, pare e confira o histórico.

```sh
git switch --orphan gh-pages
git commit --allow-empty -m "Inicia a distribuição"
git push origin gh-pages
git switch main
```

3. Na pasta extraída, substitua os caminhos pelos clones locais. Simule, revise e só então aplique.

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

Para manutenção no GitHub, veja o [supervisor sob demanda](#manutenção-da-biblioteca). Para a atualização local abaixo, use o ZIP conferido, pause os envios e parta de clones limpos com diretório `.git` local. A comparação com versões oficiais desde a v0.0.3 usa hashes e funciona sem rede.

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

A árvore abaixo mostra a instalação para Pages. A origem mantém a única cópia editável do JSON do par. O destino lê o arquivo pelo SHA da réplica e separa a pasta de controle do material publicado.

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
| `politica` | `padrao` por omissão. `volume` e `projeto-amplo` também admitem lotes grandes por Git. Veja os [limites por perfil](#limites-do-motor). |
| `aguardar` | Só com publicação habilitada. `true` por padrão mantém o recibo síncrono. `false` libera o emissor após o despacho. Atualize primeiro o destino. Nenhuma saída de sucesso da entrega será marcada na origem. |
| `espera_segundos` | Somente `projeto` com espera ativa. Inteiro de 60 a 3.600, padrão 600. [Dimensione a espera e retome o hook](docs/05-projetos.md#espera-e-retomada). |
| `politica_publica` | Só em `pages` com `volume`. Use `versao: 1` e `arquivos` por caminho com `tipo`, `bytes` e `sha256`. [Autorize arquivos de até 16 MB, `webmanifest`, `.vite/manifest.json`, downloads especiais e caminhos históricos](docs/05-projetos.md#preservar-urls-no-perfil-pages). |
| `remocoes` | Lista de caminhos exatos relativos à raiz da réplica. Vazia por padrão. Sem curingas. Até 500 nomes ou 3.000 em `projeto-amplo`. Consulte [proteção e recuperação](#proteção-e-recuperação). |

### Limites do motor

<!-- limites:inicio -->
<!-- produto: 8fc47d3e34803979ef6197977a988657405095871cc5a7a037d03abc5b88c97b -->

| Política | Perfis | Arquivos | Por arquivo | Total |
| --- | --- | ---: | ---: | ---: |
| `padrao` | `pages`, `projeto`, `artefatos` | 100 | 1 MB | 10 MB |
| `volume` | `pages`, `projeto` | 500 | 3 MB | 64 MB |
| `projeto-amplo` | `projeto` | 3000 | 16 MB | 256 MB |

<!-- limites:fim -->

O motor compara o inventário antes do transporte. A API recebe apenas as alterações, agrupa textos pequenos e reutiliza objetos em renomeações. Lotes maiores podem usar Git filtrado sem checkout do destino. Veja os [critérios de escolha](docs/11-eficiencia.md). Os valores em MB são decimais. O teto por arquivo se aplica antes das exceções explícitas de `politica_publica`. As exceções não aumentam o total permitido. O manifesto aceita até 256.000 bytes ou 4.000.000 em `projeto-amplo`. O JSON do par permanece limitado a 256.000 bytes. O envio não contorna limites de Git, Actions ou Pages.

### Representação verificada

O Pages e a transição usam HTTPS sem redirecionamentos com `Accept: */*`, `Accept-Encoding: identity` e `Cache-Control: no-cache`. A prova compara bytes exatos nessa representação. Confira separadamente o comportamento de navegadores, CDN e links absolutos.

Nas provas públicas de Pages e de projetos, o motor usa `User-Agent: guinalzid-mirror/1`, o mesmo identificador da API GitHub, sem enviar tokens ou cookies. O cabeçalho identifica o cliente e não comprova autorização. Um bloqueio HTTP 403 interrompe a prova. Confira os registros do proxy e preserve a exigência de HTTP 200, do marcador e do índice corretos. A opção `aguardar: false` vale para o envio. O [supervisor de atualização](docs/09-atualizacao.md) conserva a comprovação síncrona definida pela política de manutenção.

### Segredos e permissões

Na **origem**, abra **Settings → Secrets and variables → Actions**. Proteja a principal, o motor e os workflows. Quem altera o workflow pode acessar o secret.

| Local | Nome | Valor |
| --- | --- | --- |
| Secrets | `MIRROR_TOKEN` | Token com validade curta restrito ao único destino. Conceda Contents com escrita e Actions com escrita se houver despacho. Conceda leitura de Pages quando o destino usa Pages, inclusive no perfil `pages` com `publicar: false`. Nunca conceda administração. |
| Variables | `MIRROR_OPERATORS` | Sem proteção nativa, restrinja todos os escritores a operadores aprovados e liste os IDs numéricos separados por vírgulas, sem espaços. A reexecução exige o mesmo ator. |

O destino usa o token do próprio job. Não copie o secret para o destino, para o JSON ou para o build.

### Entradas do workflow reutilizável

| Entrada | Padrão e efeito |
| --- | --- |
| `branch_origem` | `main`. Precisa coincidir com a principal e a configuração do par. |
| `build` | `false` lê o checkout. `true` exige o ZIP gerado na mesma execução. |
| `artefato`, `digest` | Vazios por padrão. Para o ZIP, envie o ID do artefato e seu digest de upload para validar origem e conteúdo. |
| `governanca` | `false` chama o motor diretamente. `true` usa Node.js 24 e `npm run publish`, exigindo os hooks de publicação instalados. |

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
3. Com a espera padrão, aguarde `verificado=true`. O motor compara `mirror-version.txt` com o SHA da réplica e `index.html` com os bytes esperados por HTTPS. Em `projeto`, `hook_concluido=true` indica sucesso do workflow do consumidor. A verificação do produto cabe a ele.

Para dispensar a espera, instale primeiro o motor e o workflow do destino atualizados. Depois configure `"aguardar": false` na origem sem `espera_segundos`. Use `execucao` para acompanhar o destino. Em Pages, ele verifica o site após a implantação. Em projeto, o hook deve emitir o próprio recibo. Não libere etapas dependentes com base no sucesso do despacho.

Para usar a estrutura atual das fontes, [gere um artefato no mesmo push](docs/04-build.md). No ZIP, coloque `mirror.json` e a pasta de entrada na raiz. As saídas são `origem`, `arvore`, `replica`, `execucao`, `hook_concluido` e `verificado`.

## Manutenção da biblioteca

A distribuição é pública. A manutenção é executada **no consumidor**, em um único anfitrião privado. O supervisor consulta a [release estável](https://github.com/GuinalzID/mirroring-from-free-to-paid/releases/latest) e verifica a fonte, a tag, o manifesto e os hashes. O motor e o supervisor são instalados separadamente.

```mermaid
sequenceDiagram
    accTitle: Atualização coordenada pelo consumidor
    accDescr: O supervisor consulta a biblioteca pública, verifica o diário e, havendo mudança autorizada, atualiza o destino antes da origem.
    participant S as Supervisor privado
    participant L as Biblioteca pública
    participant D as Destino
    participant O as Origem
    S->>L: Consultar a release estável
    L-->>S: Versão e hashes
    S->>S: Conferir política, diário e revisões
    alt Consulta leve com recibo válido e sem novidade
        S->>S: Encerrar sem ZIP e sem escrita
    else Atualização autorizada
        S->>L: Obter pacotes necessários
        S->>S: Validar inventário, plano e hooks
        S->>D: Atualizar controle ou propor PR
        opt Par privado com mudança na origem
            S->>O: Após confirmar o destino, atualizar ou propor PR
        end
        S->>S: Conferir entrega exigida e registrar recibo
    end
```

O supervisor só propõe ou aplica diferenças nos componentes selecionados. Em modo PR, aguarda a integração antes de continuar. Um push na origem pode acionar a entrega normal. Em pré-migração, limita-se ao controle privado do destino, sem consulta à origem pública.

### Operar sob demanda

1. Escolha o anfitrião e prepare a [política de exemplo](docs/10-agente-actions.md#política-de-exemplo). Simule com `python -I -B instalar.py /clone/privado --supervisor --politica /operacao/par.json`. Revise e acrescente `--aplicar` para instalar. Integre o controle na principal protegida.
2. Restrinja o ambiente `mirror-atualizacao` à principal. Em **Actions → Atualizar biblioteca de espelhamento → Run workflow**, use `diagnostico` para simular sem escrita e `iniciar` para criar o diário na primeira adesão. Não reinicialize o diário após atualizações.
3. Habilite `MIRROR_ATUALIZAR=true` para `reconciliar` ou `retomar`. A primeira ação aplica a política e a segunda revisita uma pendência. Para suspender ambas, defina a variável como `false` e aguarde o job ativo. O diagnóstico e a inicialização manual continuam sujeitos às verificações do par.

| Onde configurar | Opções e efeitos |
| --- | --- |
| Instalador | `--agenda manual` é o padrão novo. `--agenda horaria` acrescenta o cron no anfitrião. `--hooks` indica a pasta de extensões confiáveis. |
| Ambiente de manutenção | `ATUALIZAR_DESTINO` e `ATUALIZAR_ORIGEM` são acessos separados. A pré-migração dispensa o segundo. `ATUALIZAR_ESTADO` usa o token nativo do job. `ATUALIZAR_FONTE` é necessário apenas para outra fonte. |
| `supervisor/politica.json` | `esquema: 1`, `ativo: true` e `pausa: false` permitem operação. `modo: pr` ou `aprovacao: true` requerem revisão. `automatico` com `aprovacao: false` admite avanço condicionado à ponta e às regras da branch. |
| Versão e escopo | `fonte` identifica a biblioteca. `instalada` informa a base da adesão. Use `canal: estavel` e `incompativel: bloquear`. `fixar` escolhe uma versão, `permitir` limita candidatas e `bloquear` exclui versões. Não há downgrade automático. |
| `origem` e `destino` na política | `repo`, `id`, `branch` e `componentes` delimitam cada ponta. `integridade` sincroniza campos autorizados no mesmo commit. `protecao_linear` e `atestado_linear` permitem [conferência restrita de regras](docs/10-agente-actions.md). |
| Comprovação | `entrega` aceita `controle`, `replica` ou `publicacao`. Confira apenas o controle, a réplica ou também a publicação, respectivamente. `pre_migracao: true` exige PR, aprovação e `controle`, só para scripts do destino. |
| Extensões e espera | `hooks` admite `pre`, `migrar`, `testar`, `pos` e `recuperar`. `espera` limita cada hook e a entrega a 60–3.600 s. `intervalo` de 60–86.400 s só rege o modo local `--vigiar`. |

A política instalada fica em `.github/guinalzid/mirroring-from-free-to-paid/supervisor/politica.json`. O diário fica em `estado.json` na branch `mirror-estado-<id-origem>-<id-destino>`, com sufixo `-pre` na pré-migração. Para ler a mesma base localmente use `--diagnostico-gh --diario-de origem` ou `destino` no [comando de diagnóstico](docs/10-agente-actions.md#diagnóstico-com-o-diário-do-anfitrião).

**Troca do supervisor.** Pause o job e simule com `--supervisor-anterior` apontando para o pacote instalado. Se a política mudou, informe `--politica-anterior`. Até a v0.0.12 havia cron implícito. A [migração](docs/10-agente-actions.md#agenda-do-supervisor) o remove por padrão. Verifique a principal antes de reabilitar a execução. Atualizar o motor não substitui o supervisor.

### Adoção de PR manual

Se o controle de pré-migração recebeu por PR uma versão oficial enquanto o agente estava suspenso, preserve o diário. Use a [adoção verificada](docs/10-agente-actions.md#adoção-verificada-de-pr-manual) no computador do operador. Informe `--diario-de destino --adotar-pr NUMERO --revisao SHA_DO_MERGE --versao VERSAO` com a política instalada. Confira a simulação e só depois repita com `--aplicar --aprovar-adocao HASH`. O único commit possível é no diário. O comando não reativa agenda, publica site ou lê a origem pública. Divergências continuam bloqueadas no diagnóstico comum.

## Proteção e recuperação

O motor recusa repositórios com identidade ambígua e respostas da API com chaves JSON repetidas. A leitura aceita até 3.000.000 bytes por resposta ou 12.000.000 na consulta de árvores Git. No perfil Pages, um `index.html` vazio ou com apenas espaços em branco interrompe a entrega antes do envio. Confira a saída do build e o manifesto. Esse requisito de conteúdo não se aplica aos perfis de fontes e artefatos.

| Situação | Ação segura |
| --- | --- |
| Instalação interrompida | Repita a simulação. Arquivos idênticos são ignorados. Cada gravação usa um arquivo temporário e um vínculo físico exclusivo. Em caso de colisão, compare os arquivos e preserve as adaptações locais. |
| Branch ocupada ou editada fora do motor | Suspenda o envio e inspecione o histórico. Prepare uma branch exclusiva nova. Não apague nem reinicialize a antiga. |
| Remoção intencional | Retire o caminho do manifesto e inclua, por exemplo, `"remocoes": ["antigo.txt"]` no JSON da mesma integração. Remova a permissão após conferir a entrega. Ela permanece válida enquanto estiver no JSON. |
| Resposta perdida | Confira `publish-<SHA da réplica>` no destino. O motor pesquisa as 100 execuções recentes. Não duplique uma execução ativa. Após falha, cancelamento ou expiração, corrija a causa e reexecute o emissor do push ainda vigente. Ele pode despachar novamente a mesma revisão sem commit de réplica. |
| Site desatualizado | Confira a URL HTTPS, o cache, o marcador e o índice. A verificação aguarda até dez minutos na origem ou cinco no destino assíncrono, além de chamadas em curso. |
| Reversão ou desligamento | Restaure a seleção e os bytes aprovados por **novo commit**. Autorize as remoções necessárias. Para suspender, desabilite o chamador e revogue o token. |

A atualização das duas organizações e a implantação são etapas separadas. Uma réplica pode avançar enquanto o site conserva a versão anterior. O registro da revisão ajuda a detectar edições externas e depende de escrita restrita. Mantenha backups independentes. Reverter não retira conteúdo já copiado por terceiros.

**Migração da v0.0.2.** Suspenda o chamador antigo. Prepare uma branch de distribuição nova, instale primeiro o destino e depois a origem. Migre o JSON e a seleção para a pasta isolada. Preserve a estrutura interna do ZIP de build. Atualize as referências aos workflows e desative somente os modelos antigos do produto. A variável `MIRROR_BRANCH` deixou de ser necessária.

## Testes

Na raiz da biblioteca, use Git, Python 3.12+, Node.js 24 e npm. O motor usa somente a biblioteca padrão do Python. O verificador do README roda no job da biblioteca, sem criar jobs ou dependências para o consumidor. Os testes locais dispensam tokens e contas de Pages.

```sh
python -B -m unittest -v
node --test test-hooks.cjs
npm run publish -- --check
```

O preparo da release reserva até três minutos para a suíte Python no Windows e 90 segundos no Linux. A [CI](.github/workflows/ci.yml) valida pushes em `main` e `dev`, pull requests e chamadas reutilizáveis. A [prova de volume](.github/workflows/homologacao.yml) usa um artefato real do Actions e Git isolado quando o motor ou os arquivos do ensaio mudam em `main`. O ensaio aceita apenas a biblioteca pública oficial por nome, ID e revisão. Os pares de espelhamento continuam privados. Depois do ensaio, inclusive em caso de falha, um job isolado sem checkout usa `actions: write` para apagar o volume sintético pelo ID. Confere repositório, execução, tentativa produtora, revisão, nome e SHA-256. Não conserva cópias anteriores. Se a limpeza falhar, o volume expira em um dia. Para repetir a prova após o descarte, execute novamente **todos** os jobs da homologação. Esse job adicional pertence somente à biblioteca e preserva os anexos das releases e os artefatos dos consumidores.

A [release](.github/workflows/release.yml) depende do gatilho `release` em `dev`. Esses fluxos não publicam o site do consumidor.

## Documentação

- [Viabilidade e custos](docs/01-analise-viabilidade-e-tos.md) cobre os limites do piloto.
- [Arquitetura e segurança](docs/02-arquitetura-e-seguranca.md) explica permissões e isolamento.
- [Eficiência e medições](docs/11-eficiencia.md) compara as rotas, as permissões e os custos por organização.
- [Entrega e reversão](docs/03-estrategia-ci-cd-e-espelhamento.md) detalha API, Git HTTPS e hooks.
- [Build em CI](docs/04-build.md) mostra o produtor do ZIP e a promoção do artefato.
- [Projetos e downloads](docs/05-projetos.md) cobre transpilação, políticas e URLs.
- [Homologação](docs/06-homologacao.md) reúne hashes, execuções, resultados HTTP, custos e revogação.
- [Transpilação](docs/07-transpilacao.md) mostra como verificar uma entrega a partir das fontes.
- [Transição](docs/08-transicao.md) explica a reserva, a prévia e o retorno de um site ativo.
- [Atualização](docs/09-atualizacao.md) detalha os modos, os hooks e os critérios de entrega.
- [Supervisor no Actions](docs/10-agente-actions.md) reúne política, instalação, migração e diagnóstico.
- [RCF](RCF.md) define o contrato. [AGENTS.md](AGENTS.md) rege a operação. [Frentes em andamento](handoff.md) registra pendências.

## Contribuição e suporte

**Mudou o produto, atualize este guia na mesma entrega.** Revise fluxos e responsabilidades, opções e efeitos, custos, riscos, exemplos, links e badges. Execute `python -I -B tools/readme.py --atualizar` para gerar os limites e registrar no Markdown a assinatura dos arquivos do produto. Confira o diff. Para validar sem escrever, use `python -I -B tools/readme.py`. A CI compara o texto com a base do push ou PR. Só atualizar a assinatura, os espaços ou a versão não basta. O [verificador](tools/readme.py) acompanha o código Python da raiz, exceto testes, os modelos, os workflows da biblioteca, os hooks, a licença e o manifesto, exceto o incremento automático de versão. A revisão humana confirma a clareza e a precisão do texto e dos diagramas.

`main` é a referência do produto. Desenvolver em `dev`, incluir testes e conferir a CI antes da integração. O fluxo oficial de release usa `npm run release -- <versão> --primary main`. A partir de `0.0.1`, incrementar o patch em uma unidade por versão, salvo decisão explícita. Para ensaiar, acrescentar `--dry-run`. A release distribui a biblioteca sem publicar sites.

Abrir [issues](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues) com revisão, etapa e reprodução sanitizada. Comunicar vulnerabilidades em canal privado aos mantenedores. Revogar imediatamente credenciais expostas.

## Autoria, repositório e licença

[GuinalzID](https://github.com/GuinalzID) · [Repositório](https://github.com/GuinalzID/mirroring-from-free-to-paid) · [Histórico de contribuições](https://github.com/GuinalzID/mirroring-from-free-to-paid/graphs/contributors). A biblioteca é de código aberto sob a [Mozilla Public License 2.0](LICENSE). O comentário do ZIP contém a licença integral para preservar a compatibilidade com supervisores anteriores. A governança Axiotrel mantém a [MPL-2.0](https://www.mozilla.org/MPL/2.0/) e seus avisos de origem.
