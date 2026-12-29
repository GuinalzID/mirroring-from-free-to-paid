# Homologação da FT-002

Em 29 de dezembro de 2026 (UTC), o operador autorizado testou a biblioteca entre [GuinalzID/mirror-ft002](https://github.com/GuinalzID/mirror-ft002) e [Publicados/GuinalzID_mirror-ft002](https://github.com/Publicados/GuinalzID_mirror-ft002). Os dois repositórios permaneceram privados e independentes. A origem não tinha Pages. O [site do destino](https://publicados.github.io/GuinalzID_mirror-ft002/) era público, em modo GitHub Actions, sem domínio personalizado.

## Escopo

O par exclusivo usou os IDs 1515809541 e 1515809607. A revisão de acesso identificou um único escritor aprovado, ID 7952043. A autorização abrangeu apenas testes. O conteúdo sintético foi criado para o ensaio, sem materiais de terceiros, fontes de produto, autenticação, pagamentos ou dados pessoais. O código próprio passou a ser distribuído sob a [MPL-2.0](../LICENSE) na v0.0.11. O piloto não autorizou alterações em sites de produção nem contratação adicional.

O SHA-256 do motor foi `d4470b48748d2e1e3356b428b811e1cd8cf23f46acf228e64d6c0874bc24974a` nas duas pontas. O controle do destino ficou em `b871b16fcb6a8b4c83512e44b1530d5c60ebdc36`. O Pages associa a implantação a essa revisão do workflow. O nome da execução e o arquivo `mirror-version.txt` identificam o commit efetivamente servido.

## Evidências

| Etapa | Integração na origem | Árvore do destino | Réplica em gh-pages | Execução do destino | Implantação |
| --- | --- | --- | --- | --- | --- |
| A · main | [75f7e1c38454c7f51816c6374fa05a31f88c9bd4](https://github.com/GuinalzID/mirror-ft002/actions/runs/52425346693/attempts/1) | `4688dbdf1e9c415deca12ec584b60a66a520050c` | `02f47f9d06d40c394c1dd8c5ed61aba08b47db69` | [52425390833](https://github.com/Publicados/GuinalzID_mirror-ft002/actions/runs/52425390833) | 8919056467 |
| C · sem publicação | [a146958d2d6edbd3f593854d8c4e6bd5da8b239e](https://github.com/GuinalzID/mirror-ft002/actions/runs/52425758669) | `acde82ab7c522105885c6e46e8c0e1e310b223c1` | `d4f7c91719229b60a6c3d619af158dd3dae6e5ab` | Nenhuma | A permaneceu servida |
| B · master | [80d3e96c454d1d7ef179f3bd14880404d27182c6](https://github.com/GuinalzID/mirror-ft002/actions/runs/52425915994) | `48fa79c6f3eb75cde0a6dd8d4d69a3f634af9c04` | `3232c563cfadf93f718e16a3b8d78e6d5482b122` | [52425961812](https://github.com/Publicados/GuinalzID_mirror-ft002/actions/runs/52425961812) | 8919121598 |
| Retorno · main | [216341f1e0bbd233c5e3f54bfb4c69a0e2f2bc00](https://github.com/GuinalzID/mirror-ft002/actions/runs/52426167243/attempts/1) | `4688dbdf1e9c415deca12ec584b60a66a520050c` | `0145367c73a979a3f701dedeec4ba2651c0f6d31` | [52426212396](https://github.com/Publicados/GuinalzID_mirror-ft002/actions/runs/52426212396) | 8919151301 |

Cada atualização preservou o pai, a partir de `527e6ad7feb92144329cbb8e60b552fd2260a624`. O retorno foi um novo commit descendente de B. A árvore inicial de A e a restaurada são idênticas. As respostas do Pages foram comparadas com os bytes esperados sem autenticação.

| Recurso | A | B | Retorno |
| --- | --- | --- | --- |
| `/` e `index.html` | 200, 520 bytes | 200, 520 bytes | 200, 520 bytes |
| `estado.txt` | 200, A | 200, B | 200, A |
| `mirror-version.txt` | 200, SHA de A | 200, SHA de B | 200, novo SHA |
| `somente-b.txt` | 404 | 200, 22 bytes | 404 |
| JSON do par e `mirror.json` | 404 | 404 | 404 |

O SHA-256 do índice de A e do retorno foi `ea0d436e005bf95ef70a6fa3e5010597e666433ab40e2608ecf03eb634fca128`. Em B foi `ecbc03eff6750764af29b1b1728d62520aab52701011b0f837f99399d3bbfa7d`. O inventário completo de cada versão publicada coincidiu com os blobs previstos. A configuração foi comparada byte a byte com a da origem, fora do conteúdo do site. A única remoção autorizada foi `somente-b.txt`.

## Falhas e retomada

- [Repetição de A](https://github.com/GuinalzID/mirror-ft002/actions/runs/52425346693/attempts/2) manteve a mesma réplica e uma única implantação.
- [Revisão ultrapassada](https://github.com/GuinalzID/mirror-ft002/actions/runs/52425755717) falhou após dois avanços seguidos. Apenas C avançou a réplica. Na origem de teste, uma rotina temporária descartou a resposta de um PATCH real aceito. A releitura recuperou o SHA sem criar outro commit. Com `publicar=false`, o marcador e o estado HTTP continuaram em A. A rotina foi retirada antes de B e não integra o produto.
- O teste de `master` como substituta ocorreu apenas na origem temporária. Com ambas as branches presentes, os pushes fora da principal foram [ignorados em master](https://github.com/GuinalzID/mirror-ft002/actions/runs/52425902179) e [ignorados em main](https://github.com/GuinalzID/mirror-ft002/actions/runs/52426155690). Nenhum push em dev publicou. Ambos os repositórios terminaram com main como padrão.
- [CI da biblioteca](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/runs/52410416168) complementou o ensaio com 56 testes Python, três de hooks e validação dos workflows. Os casos de tag, PR, exclusão, dev como padrão, falha de build, transporte interrompido e parâmetros divergentes foram exercitados em testes automatizados. A [prova de volume](https://github.com/GuinalzID/mirroring-from-free-to-paid/actions/runs/52410416136) restaurou a árvore em Git temporário após transportar 425 arquivos.
- O GitHub confirmou a exclusão da credencial temporária restrita ao destino. Na [tentativa posterior à revogação](https://github.com/GuinalzID/mirror-ft002/actions/runs/52426167243/attempts/2), o motor falhou com HTTPError. O destino manteve três execuções, o mesmo SHA e o mesmo marcador HTTPS. O secret foi retirado da origem e os workflows de envio e implantação foram desativados. A última página sintética permanece acessível.

## Consumo e decisão

No resumo de uso do GitHub Actions filtrado por repositório para dezembro de 2026, a origem registrou 9 minutos Linux e o destino 6. Os valores brutos foram US$ 0,054 e US$ 0,036. O desconto registrado cobriu os 15 minutos, com valor líquido de **US$ 0,00** no momento da consulta. O resultado não prevê custos de execuções futuras.

A prova atende ao escopo de homologação das [issues #1](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/1) e [#3](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/3). O par permanece reservado a testes. A ativação de cada consumidor depende da revisão de permissões, conteúdo e custo pelos seus responsáveis.
