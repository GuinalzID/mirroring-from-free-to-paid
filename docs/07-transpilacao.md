# Transpilação no destino privado

Em 29/12/2026 UTC, a FT-014 validou o perfil `projeto` com a política `projeto-amplo` da [issue #6](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/6). A [página de prova](https://publicados.github.io/GuinalzID_mirror-ft002/) mostra os valores calculados durante o build. O ensaio usou duas revisões públicas de main no par privado exclusivo de homologação. Os domínios de produção e a visibilidade dos projetos originais ficaram sob responsabilidade de seus mantenedores. A [transição de sites ativos](https://github.com/GuinalzID/mirroring-from-free-to-paid/issues/5) permanece separada.

## O que foi executado

| Projeto e revisão | Entrada conferida | Execução no destino |
| --- | --- | --- |
| [Livra.me](https://github.com/livra-me/livra.me/tree/b013452813ace33555c804de9e1f19c7052a6969) | 140 arquivos, 2.099.907 bytes | npm ci com scripts desativados, build original, verificação de tipos, Vite com 49 módulos e distribuição. O módulo formato.ts compilado calculou +25,00% de variação. |
| [Blog](https://github.com/jeancarloem-com/www/tree/a408d970a3a38e18876b9d1a7add799a53095970) | 679 arquivos, 87.215.859 bytes | npm ci com scripts desativados e compilação TypeScript pelo tsconfig.json original. O módulo cover-layout.ts calculou 675 px em 780 px disponíveis. |

O ensaio cobre a aplicação Livra e a etapa TypeScript do blog. A geração Jekyll integral, a troca de DNS e a migração dos repositórios de produção ficam fora deste resultado. Os arquivos selecionados vieram das árvores Git fixadas, com verificação de cada blob. A seleção inclui recursos e descritores. A configuração auxiliar jekyll-build-impact.yml foi preservada em mirror-auxiliar/github/, fora dos controles ativos. Nenhum código dessas aplicações faz parte do instalador.

1. A [origem de ensaio](https://github.com/GuinalzID/mirror-ft002/actions/runs/52430962899) produziu o ZIP da revisão `b5145180114e343fdfc2da18a95752b193ba0f8c` em 15 s. A promoção foi assistida pelo operador local, com os métodos de validação, transporte e despacho do motor. A credencial local não foi colocada nos runners. O disparo automático entre pares privados tem [prova separada](06-homologacao.md).
2. A branch mirror-project recebeu [a réplica](https://github.com/Publicados/GuinalzID_mirror-ft002/commit/a6e325e59d922a6480cceca01aa7806fbf57f0b7) com árvore `014f7c1ff82ed87b5716e9121786664fe57aef39`. Conferimos todos os 819 blobs e os 258 bytes de destino.json. A configuração compartilhada ficou idêntica à da origem de ensaio.
3. O [hook](https://github.com/Publicados/GuinalzID_mirror-ft002/actions/runs/52431364957) executou em 55 s na revisão de controle `44cde81b2dd77cd737aada0f286266a743ff27d8`. O job de build verificou os 820 SHA-256 antes de compilar. O job com permissão de implantação revalidou a revisão e publicou o resultado renderizado. Ambos os gatilhos de teste foram desativados depois da prova.
4. A implantação 8919749310 continha exatamente dois arquivos regulares. O índice (1.075 bytes) e mirror-version.txt (40 bytes) coincidiram byte a byte com o HTTPS anônimo. A raiz serviu o mesmo índice. Treze consultas a caminhos de fontes, configurações, manifesto, mapa e arquivos antigos deram 404.

## Inventário integral verificado localmente

Outra verificação submeteu cada árvore de main indicada acima ao validador de pacotes em memória, com conferência dos IDs de blob e dos hashes do manifesto. Os caminhos .github/ foram mapeados para mirror-auxiliar/github/ e .gitattributes para mirror-auxiliar/git/attributes.txt. O Livra passou com 424 arquivos e 6.353.894 bytes. O blog passou com 1.904 arquivos e 176.033.405 bytes. Esse teste mediu a compatibilidade de transporte. O par privado recebeu somente a seleção de 819 arquivos descrita acima. Cada consumidor deve revisar sua própria seleção antes de ativar o envio.

## Integridade

| Objeto | SHA-256 |
| --- | --- |
| Motor | `fef400aa8292bb8af8c3a7469c90fc6243a1422d33e208f1fd5ecea42e620c7f` |
| Manifesto | `edf01eb4a8d2e310f477957b74cf54ec5fd44c28a6172829a800272617213e0c` |
| ZIP de entrada, 80.942.430 bytes | `59f87676e331f2ca116a7a696141f41949ebe666959f7bae5353f1eb52845eaf` |
| ZIP do Pages | `aa150fe65d248e534c845b503a2eb654b3d689fc0a5c128817f4bcd8e3da859c` |
| Índice servido | `aed7144f2eea418eec4778404a769fe7a66ad50a200aead833a4413419426ba0` |

O teste local com 16 blocos altamente compressíveis atingiu 256.000.000 bytes expandidos. O tracemalloc mediu pico de 288.406.688 bytes de alocações Python. O mesmo lote foi recusado ao reduzir o teto em um byte. O pico não estima o consumo de um ZIP incompressível. Os testes em Git temporário confirmaram idempotência, interrupção sem avanço e retorno à árvore original por novo commit.

Na consulta de faturamento de dezembro, os dois repositórios de ensaio acumulavam US$ 0,108 brutos e US$ 0,00 líquidos em Actions, incluindo o [piloto anterior](06-homologacao.md). Essa medição não é garantia de preço para consumidores.
