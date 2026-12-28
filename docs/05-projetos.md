# Fontes, hooks e downloads aprovados

## Compilar ou transpilar no destino

O perfil `projeto` replica os arquivos escolhidos pela origem. A biblioteca não escolhe linguagem, gerador, extensão, comando de build ou hospedagem. A árvore pode incluir fontes, recursos, descritores de dependências e instruções de compilação. A origem deve autorizar a transferência desses arquivos ao destino privado e revisar a presença de dados confidenciais.

1. Criar um par privado exclusivo e inicializar uma branch separada no destino, por padrão `mirror-project`. Proteger a principal, confiar apenas nos operadores e impedir que pushes na branch de entrada ativem builds ou deploys automáticos. Se houver Pages, usar o modo workflow e conceder Pages leitura para essa verificação.
2. Na origem, instalar o motor e os dois workflows de envio descritos no [README](../README.md). Preparar a seleção no checkout ou em job sem credenciais do destino. Usar `projeto/` e `mirror.json` com chaves relativas a essa pasta. Por exemplo, `projeto/src/app.ts` com chave `src/app.ts` chegará a `src/app.ts`. Para ZIP, seguir o [contrato do produtor](04-build.md) e conferir se o gerador incluiu todos os caminhos selecionados, inclusive arquivos ocultos intencionais.
3. Adotar a configuração abaixo em `.github/guinalzid/destino.json` com as identidades reais. Omitir `publicar` ou usar `false` para somente replicar. Habilitar o despacho apenas depois de instalar o hook e conceder Actions escrita para o destino.

```json
{
  "origem": "Equipe/Projeto",
  "origem_id": 123,
  "destino": "Entrega/Aplicacao",
  "destino_id": 456,
  "perfil": "projeto",
  "politica": "volume",
  "branch_destino": "mirror-project",
  "publicar": true
}
```

A política padrão e a de volume têm os mesmos orçamentos dos perfis de Pages. A origem não precisa de `index.html`. A regra de URLs históricas pertence ao perfil Pages. O perfil de projeto aceita nomes ASCII com letras, números, espaços internos, ponto, vírgula, hífen, sublinhado, arroba e sinal de mais. Exclui links, segredos conhecidos, caminhos de controle Git e `.github/`. Manter hooks, credenciais de implantação e políticas no destino protegido. A detecção de padrões não substitui a revisão do manifesto.

### Contrato do destino

Instalar `.github/workflows/publish-project.yml` na principal protegida do destino e definir `MIRROR_BRANCH`. Preservar o nome de execução e os dois parâmetros abaixo. Este exemplo delega a preparação a uma ação local do próprio destino, em `.github/actions/preparar/action.yml`. O consumidor escolhe como implementá-la ou substitui esse passo pelos próprios jobs. Não ativar o exemplo sem definir o hook.

```yaml
name: Entrega do projeto
run-name: publish-${{ inputs.revisao }}
on:
  workflow_dispatch:
    inputs:
      branch:
        required: true
        type: string
      revisao:
        required: true
        type: string
permissions:
  contents: read
concurrency:
  group: entrega-projeto
  cancel-in-progress: false
jobs:
  preparar:
    runs-on: ubuntu-24.04
    timeout-minutes: 8
    steps:
      - name: Conferir a execução e a ponta recebida
        env:
          GH_TOKEN: ${{ github.token }}
          PRINCIPAL: ${{ github.event.repository.default_branch }}
          PRIVADO: ${{ github.event.repository.private }}
          BRANCH: ${{ inputs.branch }}
          APROVADA: ${{ vars.MIRROR_BRANCH }}
          SHA: ${{ inputs.revisao }}
        run: |
          set -euo pipefail
          [[ "$PRIVADO" == true && "$GITHUB_REF" == "refs/heads/$PRINCIPAL" ]]
          [[ "$BRANCH" =~ ^[a-zA-Z0-9_-]+$ && "$BRANCH" == "$APROVADA" && "$BRANCH" != "$PRINCIPAL" ]]
          [[ "$SHA" =~ ^[0-9a-f]{40}$ ]]
          test "$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/$BRANCH" --jq .object.sha)" = "$SHA"
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          path: controle
          persist-credentials: false
          ref: ${{ github.sha }}
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          path: entrada
          persist-credentials: false
          ref: ${{ inputs.revisao }}
      - uses: ./controle/.github/actions/preparar
        with:
          diretorio: entrada
          revisao: ${{ inputs.revisao }}
```

O exemplo termina na preparação. Para publicar, anexar os jobs de validação e implantação próprios, em runners separados. Revalidar a ponta após aprovações. Conceder a permissão de implantação somente ao job que recebe a saída validada. Nunca executar fontes com o token de transporte nem publicar a pasta de entrada diretamente. Fazer o workflow falhar se um hook obrigatório for omitido ou a entrega divergir. A decisão sobre conteúdo acessível, domínio e verificação final é do consumidor.

O motor distingue `replica` confirmada, `execucao` e `hook_concluido`. Este último informa sucesso do workflow correlacionado na revisão vigente. O campo `verificado` é exclusivo da prova HTTPS nativa do perfil Pages. Em projeto permanece falso. Para reverter, reapresentar os arquivos aprovados em um novo avanço e executar a política de retorno do destino.

## Preservar URLs no perfil Pages

Com `"politica": "volume"`, diretórios como `lib/2.0.4/`, GIF e nomes `LICENSE` ou `LICENCE` são aceitos pelo manifesto sem regra adicional. O perfil padrão permanece restrito. Em `destino.json`, fora do ZIP, a origem pode aprovar modelos AI, CDR e PSD ou diretórios históricos com dois-pontos internos. Cada exceção exige caminho exato, tipo, tamanho em bytes e SHA-256. O exemplo usa bytes sintéticos `abc` e `html` sem quebra final.

```json
{
  "perfil": "pages",
  "politica": "volume",
  "politica_publica": {
    "versao": 1,
    "arquivos": {
      "modelo.ai": {
        "tipo": "ai", "bytes": 3,
        "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
      },
      "p/serie:a/post/index.html": {
        "tipo": "html", "bytes": 4,
        "sha256": "e5e239560bc125a20ff2ac1fea50915bc198dd4f5b5256ec447a8a71e00132b3"
      }
    }
  }
}
```

Combinar com as identidades do [par configurado](../README.md). Conferir o conteúdo, o tipo real, os direitos de distribuição e os hashes em job sem secret. Usar o mesmo digest no manifesto positivo. A autorização vale apenas para os bytes indicados. Outro arquivo da mesma extensão exige uma entrada própria. Ao remover ou restaurar um item, ajustar também a política no mesmo commit.

Dois-pontos exigem ZIP no Linux, sem extrair o pacote na origem, e checkout compatível no destino. São permitidos somente dentro de segmentos de diretório e fora de prefixos de unidade. Manter o diretório de trabalho desse consumidor em Linux. Testar no domínio de publicação a URL exata e a versão retornada pelo provedor. Falhas como `CAMINHO`, `FORMATO`, `PLATAFORMA`, `AUTORIZACAO`, `COLISAO` e `INTEGRIDADE` bloqueiam o envio.

## Prova local sem credenciais

Executar `python -B -m unittest -v test_politica test_projeto` com Python 3.12+, Git e, no Linux, OpenSSL. O teste de HTTPS usa loopback, certificado temporário e confiança limitada ao cliente de teste. Confere o caminho histórico, o módulo, a licença, o GIF e os três downloads e restaura a árvore por novo commit. Essa prova não mede o roteamento do provedor Pages.
