# mirroring-from-free-to-paid

[![Testes da main](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/ci.yml?query=branch%3Amain)
[![Release da biblioteca](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/release.yml/badge.svg?branch=dev)](https://github.com/GuinalzID/mirroring-from-free-to-paid/releases/latest)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)](.github/workflows/ci.yml)
[![GitHub Pages via Actions](https://img.shields.io/badge/Pages-GitHub%20Actions-24292f)](workflows/publish.yml)

**A origem e o destino permanecem privados.** Após a integração na principal, a biblioteca replica os arquivos selecionados e a configuração do par. Se um dos repositórios se tornar público, a próxima verificação interrompe a operação. A ferramenta não altera a visibilidade nem torna privado um site publicado. A origem escolhe o que enviar. O destino pode compilar, transpilar, testar e publicar com os próprios hooks, em qualquer linguagem ou framework. O histórico de desenvolvimento fica na origem.

**[Transportar fontes e configurar hooks](docs/05-projetos.md)** · [Publicar no Pages](#instalação-para-pages) · [Preservar URLs e downloads](docs/05-projetos.md#preservar-urls-no-perfil-pages)

**Estado do piloto** · A [prova de volume](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/runs/52402252870) usa o ZIP real do Actions e Git isolado. A CI valida os downloads com HTTPS local no Linux. A [homologação entre organizações](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/1) está em andamento em um par privado exclusivo de testes. Os modelos em [workflows/](workflows/) ficam inativos nesta biblioteca. O site de documentação é público, mesmo quando os dois repositórios são privados.

[Ensaio local](#ensaio-local) · [Instalação para Pages](#instalação-para-pages) · [Build gerado](#build-gerado-em-ci) · [Diagnóstico](#diagnóstico-e-retorno) · [Referências](#referências)

## Ensaio local

Usar Python 3.12 ou superior e Git. A biblioteca Python usa apenas a biblioteca padrão. Para a governança e a CI, usar também Node.js 24 e npm. Os testes dispensam tokens, instalação de pacotes e acesso a Pages.

```sh
git clone https://github.com/GuinalzID/mirroring-from-free-to-paid.git
cd mirroring-from-free-to-paid
python -B -m unittest -v
node --test test-hooks.cjs
npm run publish -- --check
```

O último comando verifica a sintaxe do motor e a cadeia dos hooks. Para experimentar o manifesto mínimo, executar o trecho a seguir na raiz da biblioteca. O exemplo usa uma pasta temporária.

```python
import hashlib, json, tempfile
from pathlib import Path
from workflows.mirror import pacote

with tempfile.TemporaryDirectory() as pasta:
    raiz = Path(pasta)
    (raiz / "site").mkdir()
    pagina = b"<h1>Documentacao</h1>"
    (raiz / "site/index.html").write_bytes(pagina)
    manifesto = {"index.html": hashlib.sha256(pagina).hexdigest()}
    (raiz / "mirror.json").write_text(json.dumps(manifesto), encoding="utf-8")
    assert pacote(raiz)["index.html"] == pagina
```

## Uma configuração para os dois lados

Defina o par uma vez em `.github/guinalzid/mirroring-from-free-to-paid/destino.json` na origem. O mesmo `mirror.py` identifica o repositório pela combinação de nome e ID numérico do GitHub Actions. A cópia do JSON acompanha cada revisão privada, byte a byte. Nunca salve credenciais nesse arquivo.

| Onde o motor roda | Decisão |
| --- | --- |
| Origem privada | Confere o push na principal e a ponta atual. Envia a seleção e o JSON ao destino autorizado. |
| Destino privado | Lê o JSON da revisão recebida pelo SHA. Confere perfil, workflow e pontas antes do hook. Um push no destino não inicia um envio de volta. |
| Outro repositório ou identidade divergente | Recusa a operação. |

O espelho mantém os mesmos bytes dos arquivos selecionados. Os históricos Git, secrets e controles de implantação ficam separados. Só a principal confiável fornece o motor executado. No Pages, o workflow retira a pasta de controle antes de montar o artefato público. Para fontes e transpilação, use [o perfil de projeto](docs/05-projetos.md).

## Instalação para Pages

A partir da v0.0.3, baixe o ZIP `guinalzid-mirroring-from-free-to-paid-<versão>.zip` na [release](https://github.com/GuinalzID/mirroring-from-free-to-paid/releases/latest). Confira o SHA-256 em `dist/releases/v<versão>/release.json` da tag e extraia o pacote fora do consumidor. Entre na pasta extraída. Use Python 3.12 ou superior.

```sh
# Simule primeiro. Substitua os dois caminhos pelas raízes Git locais.
python -I -B instalar.py /caminho/destino --pages
python -I -B instalar.py /caminho/origem --envio

# Depois de revisar o plano, crie os arquivos ausentes.
python -I -B instalar.py /caminho/destino --pages --aplicar
python -I -B instalar.py /caminho/origem --envio --aplicar
```

O [instalador](instalar.py) acrescenta arquivos às pastas existentes sem substituir `.github`, configurações, workflows ou arquivos do consumidor. Sem as opções de modelos, instala apenas o motor. As opções escolhem quais integrações copiar. O papel em execução vem do JSON e da identidade do GitHub. O instalador não cria commits, credenciais ou o par remoto.

```text
.github/
├── guinalzid/mirroring-from-free-to-paid/
│   ├── mirror.py
│   ├── destino.json                 # definido uma vez na origem
│   └── entrada/                     # opcional para arquivos do checkout
│       ├── mirror.json
│       └── site/                    # ou projeto/ ou dist/
└── workflows/
    ├── guinalzid-mirroring-from-free-to-paid-push.yml
    ├── guinalzid-mirroring-from-free-to-paid-mirror-reusable.yml
    └── guinalzid-mirroring-from-free-to-paid-publish.yml
```

A árvore acima reúne as duas instalações. O GitHub descobre os workflows diretamente em `.github/workflows/`. Por isso os modelos têm prefixo próprio. Uma repetição ignora arquivos idênticos. Se houver conteúdo divergente, outra grafia de pasta, links ou diretórios incompatíveis, a conferência para antes de criar arquivos. Compare com a versão distribuída e mescle manualmente as personalizações. Não substitua a pasta inteira.

1. **Destino** · Criar manualmente um repositório privado independente por origem. Para `Origem/Produto`, usar o nome `Origem_Produto`. Inicializar uma branch de distribuição separada, por padrão `gh-pages`, com `.nojekyll` vazio. Após aprovação, configurar Pages em modo GitHub Actions e proteger o ambiente `github-pages`. Instalar o motor na principal de ambos e manter apenas o workflow de implantação no destino.
2. **Acesso** · Reservar um token por destino. Conceder Contents com escrita, Pages com leitura e Actions com escrita para o despacho. Guardar como secret de repositório `MIRROR_TOKEN` na origem. Não conceder administração. Revisar todos os escritores, permissões, visibilidade, licença, orçamento e conteúdo antes do primeiro envio.
3. **Identidade** · Consultar os IDs com `gh api repos/Origem/Produto --jq .id` e o equivalente do destino. Salvar a configuração revisada em `.github/guinalzid/mirroring-from-free-to-paid/destino.json` na origem, substituindo os valores de exemplo.

```json
{
  "origem": "Origem/Produto",
  "origem_id": 123,
  "destino": "Publicados/Origem_Produto",
  "destino_id": 456
}
```

4. **Conteúdo** · Em `.github/guinalzid/mirroring-from-free-to-paid/entrada/`, manter o índice e os arquivos aprovados em `site/`. Versionar `entrada/mirror.json` ao lado dessa pasta com os caminhos relativos a essa pasta e o SHA-256 hexadecimal de cada arquivo. Preservar os bytes entre máquinas, inclusive as quebras de linha. A próxima réplica remove itens omitidos do manifesto. Revisar explicitamente cada inclusão.
5. **Principal** · Proteger a configuração, os workflows, o motor, o manifesto e a principal. O push resultante da integração em `main` inicia o envio. Em consumidor com `master` formalmente aprovada como padrão, definir `branch_origem` como `master` somente no JSON. O modelo usa a ref do push e a confere com a principal efetiva. A ref, a política, o evento e a API precisam concordar. PR, tag, exclusão, push forçado, agenda e disparo manual na origem ficam bloqueados.

Sem proteção nativa, restringir a escrita a operadores de confiança e cadastrar seus IDs numéricos em `MIRROR_OPERATORS`, separados por vírgulas sem espaços. A reexecução exige o mesmo ator. Quem altera workflows consegue acessar o secret. Suspender o piloto se a exclusividade de escrita estiver em dúvida.

### Atualização a partir da v0.0.2

Suspender o chamador antigo. Instalar primeiro o destino e depois a origem. Mover apenas o JSON do par para a pasta nova. Para envios do checkout, copiar o manifesto e a seleção para `entrada/`. Para builds, preservar a estrutura interna do ZIP. Migrar referências personalizadas e desativar os modelos antigos do produto antes do primeiro push. Preservar os arquivos de outros projetos. A versão nova dispensa a variável `MIRROR_BRANCH`. A primeira promoção inclui o JSON na árvore privada e gera uma revisão mesmo quando o site é idêntico. Para reverter o conteúdo, promover novamente os bytes aprovados com a configuração revisada. Não despachar uma revisão antiga sem o JSON.

### Perfis e opções

| Opção no JSON | Comportamento |
| --- | --- |
| `"perfil": "projeto"` | Lê `projeto/`. Usa a branch `mirror-project` e o hook opcional do destino [guinalzid-mirroring-from-free-to-paid-publish-project.yml](docs/05-projetos.md). |
| `"perfil": "pages"` | Padrão. Requer `index.html` e Pages em modo workflow. Inclui `.nojekyll`. |
| `"publicar": false` | Somente réplica. Retirar Actions escrita do token. |
| `"perfil": "artefatos"` | Lê `dist/`, admite destino com nome próprio, sem Pages nem execução. Proíbe `publicar: true`. |
| `"branch_destino": "gh-pages"` | Branch de distribuição. Deve ser diferente da principal do destino. |
| `"politica": "volume"` | Optativa para Pages e projeto. Usa Git HTTPS em lote. |

Omitir `destino` seleciona `Publicados/Origem_Produto` somente quando a API confirma o papel `maintain` ou `admin` de jeanCarloEM na origem. O ID do destino é obrigatório em todos os casos.

| Política | Arquivos | Bytes por arquivo | Bytes totais | Formatos de Pages |
| --- | ---: | ---: | ---: | --- |
| Padrão | 100 | 1.000.000 | 10.000.000 | HTML, CSS, JS, WebP, PNG, JPG, WOFF2, ICO, TXT |
| Volume | 500 | 3.000.000 | 64.000.000 | Os anteriores, GIF, SVG, XML, JSON, MJS e licenças |

No perfil de projeto os limites de volume valem sem restrição de linguagem. No Pages, o índice entra na contagem. Reservar `mirror-version.txt` para a prova do deploy. A validação recusa links, caminhos ocultos, arquivos excedentes no ZIP e padrões conhecidos de credenciais. A revisão humana continua essencial, sobretudo em JS, SVG e JSON. Manter fontes privadas, CNAME, autenticação, pagamento e aplicações comerciais fora do piloto.

## Build gerado em CI

O ZIP de build usa `mirror.json` na raiz do próprio artefato. Ele permite manter a estrutura de fontes do consumidor intacta. O [exemplo de promoção](docs/04-build.md) substitui o chamador simples. Um job sem o token do destino produz o ZIP no mesmo push. O motor confere o artefato do GitHub Actions, o manifesto e as duas pontas. A geração, o cache, o domínio e a divulgação ficam no consumidor.

Para a publicação no Pages, o workflow retorna `origem`, `arvore`, `replica`, `execucao` e `verificado`. Condicionar o próximo job a `needs.promover.outputs.verificado == 'true'` e usar `replica` como chave de idempotência. O valor só passa a verdadeiro após sucesso de `guinalzid-mirroring-from-free-to-paid-publish.yml` e leitura HTTPS do marcador e do índice esperado. Uma cópia sem implantação retorna falso e execução vazia.

## Diagnóstico e retorno

- **Envio recusado** · Conferir evento, SHA, branch padrão, IDs, proteção, operador, permissões e validade do artefato.
- **Despacho incerto** · Consultar a execução `publish-<SHA da réplica>` no destino. O motor consulta as 100 execuções recentes. Evitar repetir uma mutação de resultado desconhecido. Em falha confirmada, corrigir e reexecutar o job do destino antes de retomar a origem.
- **Versão antiga** · Conferir URL HTTPS sem redirecionamento, cache e bytes de `index.html`. A espera de verificação é de até dez minutos, além das operações em curso. O job de envio tem limite de 25 minutos.
- **Reversão** · Restaurar a seleção e os bytes aprovados por um novo commit na principal. Conferir nova revisão, HTTP e remoções. Para desligar, desabilitar o chamador e revogar o token. Nunca forçar a ref.

## Referências

- [Viabilidade e custos](docs/01-analise-viabilidade-e-tos.md) apresenta o estudo do piloto.
- [Arquitetura e segurança](docs/02-arquitetura-e-seguranca.md) explica credenciais e isolamento.
- [Entrega e reversão](docs/03-estrategia-ci-cd-e-espelhamento.md) detalha a API, Git HTTPS e hooks. A opção `governanca: true` exige a governança instalada e os hooks de publicação revisados na origem.
- [RCF](RCF.md) define o contrato. [AGENTS.md](AGENTS.md) rege a operação. [Frentes em andamento](handoff.md) registra pendências.

## Contribuição e suporte

`main` é a referência do produto. Desenvolver em `dev`, incluir testes e conferir a CI antes da integração. O fluxo oficial de release usa `npm run release -- <versão> --primary main`. A partir de `0.0.1`, incrementar o patch em uma unidade por versão, salvo decisão explícita. Para ensaiar, acrescentar `--dry-run`. A release distribui a biblioteca sem publicar sites.

Abrir [issues](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues) com revisão, etapa e reprodução sanitizada. Comunicar vulnerabilidades em canal privado aos mantenedores. Revogar imediatamente credenciais expostas.

## Autoria, repositório e licença

[GuinalzID](https://github.com/GuinalzID) · [Repositório](https://github.com/GuinalzID/mirroring-from-free-to-paid) · [Histórico de contribuições](https://github.com/GuinalzID/mirroring-from-free-to-paid/graphs/contributors). O [manifesto do produto](package.json) declara `UNLICENSED`. A governança Axiotrel mantém a [MPL-2.0](https://www.mozilla.org/MPL/2.0/) e seus avisos de origem.
