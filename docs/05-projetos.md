# Fontes, hooks e downloads aprovados

## Compilar ou transpilar no destino

O perfil `projeto` replica os arquivos escolhidos pela origem. A biblioteca não escolhe linguagem, gerador, extensão, comando de build ou hospedagem. A árvore pode incluir fontes, recursos, descritores de dependências e instruções de compilação. A origem deve autorizar a transferência desses arquivos ao destino privado e revisar a presença de dados confidenciais.

1. Criar um par privado exclusivo e inicializar uma branch separada no destino, por padrão `mirror-project`. Proteger a principal, confiar apenas nos operadores e impedir que pushes na branch de entrada ativem builds ou deploys automáticos. Se houver Pages, usar o modo workflow e conceder Pages leitura para essa verificação.
2. Na origem, instalar o motor e o envio reutilizável com `--reutilizavel` para ZIP ou `--envio` para o chamador padrão do [README](../README.md). Preparar a seleção no checkout ou em job sem credenciais do destino. No checkout, usar `projeto/` e `mirror.json` dentro de `.github/guinalzid/mirroring-from-free-to-paid/entrada/`, com chaves relativas a `projeto/`. No ZIP, manter ambos na raiz do artefato. Por exemplo, `projeto/src/app.ts` com chave `src/app.ts` chegará a `src/app.ts`. Para ZIP, seguir o [contrato do produtor](04-build.md) e conferir se o gerador incluiu todos os caminhos selecionados, inclusive arquivos ocultos intencionais.
3. Adotar a configuração abaixo em `.github/guinalzid/mirroring-from-free-to-paid/destino.json` com as identidades reais. Omitir `publicar` ou usar `false` para somente replicar. Habilitar o despacho apenas depois de instalar o hook e conceder Actions escrita para o destino.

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

### Projetos maiores

Para habilitar a política na configuração compartilhada, mantenha `"perfil": "projeto"` e altere `"politica"` para `"projeto-amplo"`. Atualize o motor na origem e no controle do destino antes de promover. Essa opção conserva o limite de 256.000 bytes para destino.json. O limite de remoções explícitas passa a 3.000 nomes, sempre dentro do tamanho máximo do JSON.

| Limite decimal | Máximo |
| --- | ---: |
| Blobs do produtor | 3.000 |
| Bytes por blob | 16.000.000 |
| Bytes de conteúdo descompactado | 256.000.000 |
| Bytes do manifesto | 4.000.000 |
| Bytes do ZIP clássico sem comentário | 268.000.000 |
| Bytes do diretório central | 2.000.000 |

O motor preserva a grafia. Aceita também letras Unicode em NFC sem transformação de compatibilidade NFKC. Recusa nomes equivalentes após casefold, componentes de dispositivo reservados, separadores inseguros e caracteres invisíveis. Limites de 255 bytes por componente e 512 bytes pelo caminho em UTF-8. Os arquivos chegam como blobs regulares, modo 100644. Invoque scripts pelo interpretador. O manifesto precisa listar inclusive os arquivos ocultos aprovados. Use `include-hidden-files: true` somente numa pasta preparada e conferida pelo produtor, nunca sobre o checkout inteiro.

Quando o build precisar de dados de `.github/`, o produtor deve selecionar arquivos individualmente e mapear, por exemplo, `.github/build-impact.yml` para `mirror-auxiliar/github/build-impact.yml` antes de calcular o manifesto. Recuse colisões com esse prefixo. Armazene definições históricas apenas como dados. O mesmo vale para descritores Git que precisem ser arquivados sob nome inerte. Nunca restaure workflows, ações ou controle Git em caminhos ativos. Leia apenas a configuração auxiliar revisada ou copie-a para um diretório de trabalho descartável no job sem privilégios. Reserve o caminho do destino.json ao motor.

O [transporte incremental](11-eficiencia.md) usa a API para alterações pequenas. Quando necessário, o lote Git usa arquivos temporários numéricos e confere cada ID de blob antes de formar a árvore Git. Dimensione disco para o repositório temporário e o lote descompactado, além de memória para o ZIP e os dados expandidos. O transporte não divide pacotes nem avança a branch quando a validação falha. Mudanças no job de implantação devem ter revisão própria no destino. Um site ativo na origem pública exige planejar a transição antes de torná-la privada.

### Contrato do destino

Instalar `.github/workflows/guinalzid-mirroring-from-free-to-paid-publish-project.yml` na principal protegida do destino com o mesmo `mirror.py` da origem em `.github/guinalzid/mirroring-from-free-to-paid/`. O motor lê a configuração replicada pelo SHA e exige o perfil `projeto`. Preservar o nome de execução e os dois parâmetros abaixo. Este exemplo delega a preparação a uma ação local do próprio destino, em `.github/actions/preparar/action.yml`. O consumidor escolhe como implementá-la ou substitui esse passo pelos próprios jobs. Não ativar o exemplo sem definir o hook.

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
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          ref: ${{ github.sha }}
          persist-credentials: false
          path: controle
      - name: Conferir identidade, política e pontas privadas
        env:
          GITHUB_TOKEN: ${{ github.token }}
        run: python3 -I controle/.github/guinalzid/mirroring-from-free-to-paid/mirror.py
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          path: entrada
          persist-credentials: false
          ref: ${{ inputs.revisao }}
      - name: Separar controle privado do conteúdo
        run: mv entrada/.github controle-privado
      - uses: ./controle/.github/actions/preparar
        with:
          diretorio: entrada
          revisao: ${{ inputs.revisao }}
```

O exemplo termina na preparação. Para publicar, anexar os jobs de validação e implantação próprios, em runners separados. Revalidar a ponta após aprovações. Conceder a permissão de implantação somente ao job que recebe a saída validada. Nunca executar fontes com o token de transporte nem publicar a pasta de entrada diretamente. Fazer o workflow falhar se um hook obrigatório for omitido ou a entrega divergir. A decisão sobre conteúdo acessível, domínio e verificação final é do consumidor.

O motor distingue `replica` confirmada, `execucao` e `hook_concluido`. Este último informa sucesso do workflow correlacionado na revisão vigente. O campo `verificado` é exclusivo da prova HTTPS nativa do perfil Pages. Em projeto permanece falso. Para reverter, reapresentar os arquivos aprovados em um novo avanço e executar a política de retorno do destino.

## Espera e retomada

A opção `aguardar: false` em `destino.json` dispensa a espera e não aceita `espera_segundos`. O hook assume a prova da entrega no destino. Use o ID de execução e confira a conclusão antes de liberar operações dependentes. Para sites, adote o [recibo por tentativa e prova HTTPS](11-eficiencia.md#confirmação-de-projeto-sem-espera). A espera descrita abaixo é o padrão compatível.

Em `.github/guinalzid/mirroring-from-free-to-paid/destino.json`, combine `"perfil": "projeto"`, `"publicar": true` e, por exemplo, `"espera_segundos": 1800`. Reserve tempo para fila, build, testes, aprovação, implantação e confirmação. O orçamento é inteiro entre 60 e 3.600 segundos, com 600 por padrão. O job de envio permite 80 minutos para incluir transporte e conferências. Configure também o prazo de cada job do hook conforme seu custo.

A origem só libera `hook_concluido` após sucesso, identificação do workflow e conferência das pontas dentro do prazo. A expiração não cancela o destino. Confira a execução `publish-<SHA da réplica>` e reexecute a origem ainda vigente. A mesma árvore reutiliza a réplica e o motor consulta os 100 despachos mais recentes do workflow antes de enviar. Se o run sair dessa janela, reconcilie o histórico manualmente antes de retomar. Para falha ou cancelamento, corrija o problema e reexecute o run correspondente no destino antes de retomar a origem. Uma revisão superada exige nova promoção.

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

### Exceções da v0.0.8

Somente em `pages` com `volume`, acrescente cada exceção em `politica_publica.arquivos` no mesmo formato do exemplo. Autorize `site.webmanifest` com tipo `webmanifest`, `.vite/manifest.json` com tipo `json` ou `previa/index.html` com tipo `html`. Informe em `bytes` o tamanho exato em bytes e em `sha256` o digest hexadecimal minúsculo calculado após o build revisado. Os valores precisam coincidir com os bytes do manifesto. Nunca aceite uma política proposta pelo próprio ZIP.

O teto comum é 3.000.000 bytes por item. Uma entrada individual pode aprovar até 16.000.000 bytes, dentro de 500 arquivos e 64.000.000 bytes somados. O único caminho oculto adicional é `.vite/manifest.json`. Confira se o produtor incluiu esse arquivo no ZIP e revise quaisquer referências internas antes de autorizá-lo. O destino reconstrói `publico/` a partir dos blobs aprovados e inclui `mirror-version.txt`. O upload inclui ocultos somente dessa pasta. A confirmação por HTTPS compara o índice, a revisão e os bytes de cada exceção. Conteúdo antigo ou inacessível impede o recibo.

## Prova local sem credenciais

Executar `python -B -m unittest -v test_politica test_projeto` com Python 3.12+, Git e, no Linux, OpenSSL. O teste de HTTPS usa loopback, certificado temporário e confiança limitada ao cliente de teste. Confere o caminho histórico, o módulo, a licença, o GIF e os três downloads e restaura a árvore por novo commit. Essa prova não mede o roteamento do provedor Pages.
