# mirroring-from-free-to-paid

[![Testes da main](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/ci.yml?query=branch%3Amain)
[![Release da biblioteca](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/workflows/release.yml/badge.svg?branch=dev)](https://github.com/GuinalzID/mirroring-from-free-to-paid/releases/latest)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)](.github/workflows/ci.yml)
[![GitHub Pages via Actions](https://img.shields.io/badge/Pages-GitHub%20Actions-24292f)](workflows/publish.yml)

A biblioteca replica arquivos selecionados entre repositórios privados após a integração na branch principal. A origem escolhe o que enviar. O destino pode compilar, transpilar, testar e publicar com os próprios hooks, em qualquer linguagem ou framework. O histórico de desenvolvimento fica na origem.

**[Transportar fontes e configurar hooks](docs/05-projetos.md)** · [Publicar no Pages](#instalação-para-pages) · [Preservar URLs e downloads](docs/05-projetos.md#preservar-urls-no-perfil-pages)

**Estado do piloto** · A [prova de volume](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/runs/52402252870) usa o ZIP real do Actions e Git isolado. A CI valida os downloads com HTTPS local no Linux. A [homologação entre organizações](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/1) depende de aprovação do par real. Os modelos em [workflows/](workflows/) ficam inativos nesta biblioteca. O site de documentação é público, mesmo quando os dois repositórios são privados.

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

## Instalação para Pages

Baixar os quatro arquivos da [release](https://github.com/GuinalzID/mirroring-from-free-to-paid/releases/latest) e conferir os SHA-256 no manifesto, em `dist/releases/v<versão>/release.json` da tag. Manter todos na mesma versão. Revisar diferenças antes de substituir instalações locais.

| Repositório | Arquivo da distribuição | Instalar em |
| --- | --- | --- |
| Destino | [publish.yml](workflows/publish.yml) | `.github/workflows/publish.yml` na principal |
| Origem | [mirror.py](workflows/mirror.py) | `.github/guinalzid/mirror.py` |
| Origem | [mirror-reusable.yml](workflows/mirror-reusable.yml) | `.github/workflows/mirror-reusable.yml` |
| Origem | [push.yml](workflows/push.yml) | `.github/workflows/push.yml` por último |

1. **Destino** · Criar manualmente um repositório privado independente por origem. Para `Origem/Produto`, usar o nome `Origem_Produto`. Inicializar uma branch de distribuição separada, por padrão `gh-pages`, com `.nojekyll` vazio. Definir a variável `MIRROR_BRANCH` com esse nome. Após aprovação, configurar Pages em modo GitHub Actions e proteger o ambiente `github-pages`. Manter somente o workflow de implantação no destino.
2. **Acesso** · Reservar um token por destino. Conceder Contents com escrita, Pages com leitura e Actions com escrita para o despacho. Guardar como secret de repositório `MIRROR_TOKEN` na origem. Não conceder administração. Revisar todos os escritores, permissões, visibilidade, licença, orçamento e conteúdo antes do primeiro envio.
3. **Identidade** · Consultar os IDs com `gh api repos/Origem/Produto --jq .id` e o equivalente do destino. Salvar a configuração revisada em `.github/guinalzid/destino.json` na origem, substituindo os valores de exemplo.

```json
{
  "origem": "Origem/Produto",
  "origem_id": 123,
  "destino": "Publicados/Origem_Produto",
  "destino_id": 456
}
```

4. **Conteúdo** · Manter `site/index.html` e os demais arquivos públicos em `site/`. Versionar `mirror.json` na raiz com os caminhos relativos a essa pasta e o SHA-256 hexadecimal de cada arquivo. Preservar os bytes entre máquinas, inclusive as quebras de linha. A próxima réplica remove itens omitidos do manifesto. Revisar explicitamente cada inclusão.
5. **Principal** · Proteger a configuração, os workflows, o motor, o manifesto e a principal. O push resultante da integração em `main` inicia o envio. Em consumidor com `master` formalmente aprovada como padrão, ajustar o filtro do push e `branch_origem` no chamador e no JSON. A ref, a política, o evento e a API precisam concordar. PR, tag, exclusão, push forçado, agenda e disparo manual na origem ficam bloqueados.

Sem proteção nativa, restringir a escrita a operadores de confiança e cadastrar seus IDs numéricos em `MIRROR_OPERATORS`, separados por vírgulas sem espaços. A reexecução exige o mesmo ator. Quem altera workflows consegue acessar o secret. Suspender o piloto se a exclusividade de escrita estiver em dúvida.

### Perfis e opções

| Opção no JSON | Comportamento |
| --- | --- |
| `"perfil": "projeto"` | Lê `projeto/`. Usa a branch `mirror-project` e o hook opcional do destino [publish-project.yml](docs/05-projetos.md). |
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

O [exemplo de promoção](docs/04-build.md) substitui o chamador simples. Um job sem o token do destino produz o ZIP no mesmo push. O motor confere o artefato do GitHub Actions, o manifesto e as duas pontas. A geração, o cache, o domínio e a divulgação ficam no consumidor.

Para a publicação no Pages, o workflow retorna `origem`, `arvore`, `replica`, `execucao` e `verificado`. Condicionar o próximo job a `needs.promover.outputs.verificado == 'true'` e usar `replica` como chave de idempotência. O valor só passa a verdadeiro após sucesso de `publish.yml` e leitura HTTPS do marcador e do índice esperado. Uma cópia sem implantação retorna falso e execução vazia.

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
