# Promover um build do mesmo push

Usar este modelo no lugar de `guinalzid-mirroring-from-free-to-paid-push.yml` após instalar o motor e o workflow reutilizável com `--reutilizavel`. No exemplo, o primeiro job cria o índice e monta uma lista positiva de um arquivo. Em produção, adaptar somente a geração e a seleção validada. Para sites maiores, revisar a política `volume` em `destino.json`.

```yaml
name: Documentação gerada
on:
  push:
    branches: [main, master]
permissions:
  contents: read
  actions: read
jobs:
  gerar:
    runs-on: ubuntu-24.04
    if: github.ref_name == github.event.repository.default_branch && github.event.repository.private
    outputs:
      id: ${{ steps.zip.outputs.artifact-id }}
      digest: ${{ steps.zip.outputs.artifact-digest }}
    steps:
      - name: Preparar somente arquivos públicos
        run: |
          mkdir -p pacote/site
          printf '<h1>Documentação</h1>' > pacote/site/index.html
          hash=$(sha256sum pacote/site/index.html | cut -d ' ' -f1)
          printf '{"index.html":"%s"}' "$hash" > pacote/mirror.json
      - id: zip
        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02
        with:
          name: site-${{ github.sha }}-${{ github.run_attempt }}
          path: pacote/
          if-no-files-found: error
          retention-days: 1
  promover:
    needs: gerar
    uses: ./.github/workflows/guinalzid-mirroring-from-free-to-paid-mirror-reusable.yml
    with:
      branch_origem: ${{ github.ref_name }}
      build: true
      artefato: ${{ needs.gerar.outputs.id }}
      digest: ${{ needs.gerar.outputs.digest }}
    secrets:
      MIRROR_TOKEN: ${{ secrets.MIRROR_TOKEN }}
  conferir:
    needs: promover
    if: needs.promover.outputs.verificado == 'true'
    runs-on: ubuntu-24.04
    steps:
      - name: Registrar a entrega confirmada
        env:
          REPLICA: ${{ needs.promover.outputs.replica }}
          EXECUCAO: ${{ needs.promover.outputs.execucao }}
        run: echo "Réplica $REPLICA disponível após execução $EXECUCAO"
```

A falha do gerador impede o job de promoção. Com `build: true`, a ausência de ID ou digest bloqueia a operação. O download usa os [metadados do artefato](https://docs.github.com/en/rest/actions/artifacts#get-an-artifact) da própria execução. O ZIP tem limite de um milhão de bytes além do orçamento total, para manifesto e estrutura. O manifesto admite até 256.000 bytes. Enviar arquivos regulares em `site/` ou `dist/` e `mirror.json` na raiz, sem entradas adicionais. O job de promoção verifica os bytes em memória.

O [workflow do destino](../workflows/publish.yml) gera `mirror-version.txt` com o SHA de distribuição no artefato implantado. O motor consulta a [execução do workflow](https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run) e compara o marcador e o índice da URL pública sem enviar tokens. Se o conteúdo não mudou, a origem pode avançar mantendo a mesma réplica. Para divulgação, registrar a última réplica processada no consumidor e impedir efeitos repetidos.

A opção `governanca: true` chama `npm run publish` com os [hooks locais](../.ia.rules/hooks/publish.js) e exige proteger também a configuração do npm, os hooks e a governança. Sem essa opção o mesmo motor roda diretamente com Python isolado. Os dois caminhos excluem credenciais do destino do job de geração.

## Registro para o piloto

Antes da ativação, identificar as duas organizações, os repositórios e responsáveis, a política de escrita, a licença, o conteúdo e o teto de custo aprovados. Para cada ensaio registrar origem, SHA-256 do ZIP, árvore, réplica, ID da execução, versão lida por HTTPS, bytes, duração e custo real. Testar concorrência, revogação, reexecução, desligamento e retorno por commit. Remover tokens e URLs assinadas das evidências. A aprovação do piloto continua na [FT-002](../.ia.rules/state/fronts/FT-002.ia).
