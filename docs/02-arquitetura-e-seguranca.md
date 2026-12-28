# 2 · Arquitetura e segurança

```mermaid
flowchart LR
  P["Push na main protegida"] --> V["Origem privada · manifesto + hashes"]
  V --> G{"Destino privado autorizado e ponta atual?"}
  G -->|Sim| C["Seleção e configuração privadas"]
  G -->|Não| F["Falhar sem mover a referência"]
  C --> R["gh-pages exclusiva"]
  R --> S["Pages · verificar site público"]
  S -->|Falha| B["Reverter publicação por novo commit"]
```

O repositório independente do hub chama-se OrganizaçãoOrigem_Produto. Para cada par, conferir nomes e IDs numéricos imutáveis. A API recebe a lista positiva, o JSON do par e metadados técnicos mínimos. O destino lê a política na revisão recebida e remove a pasta de controle antes do upload. Proteger a escrita das duas pontas e reservar a branch da réplica ao motor. A configuração replicada não autentica, sozinha, quem a escreveu. Nenhum histórico da origem, issue, PR, identidade de autor ou segredo integra o commit. A origem dispara a execução. O destino não escuta pushes externos por conta própria.

## Credenciais

Os [secrets de organização](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets) não chegam a repositórios privados Free. O piloto usa secret individual MIRROR_TOKEN em cada origem com [PAT fine-grained](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) do responsável autorizado, resource owner do hub, um único repositório, Contents escrita e metadados de leitura. Com Pages habilitado, todos os perfis exigem Pages leitura e modo workflow para impedir exposição automática de conteúdo. O despacho também exige Actions escrita no destino isolado. A implantação usa o token do próprio job no destino. Definir validade curta, aprovação, titular substituto e alerta de expiração. Rotacionar criando sucessor, testar, revogar anterior e verificar trilha. Em incidente, revogar imediatamente, suspender publicação, conferir histórico, site e caches e remover informação exposta também da origem. Uma reversão não apaga dados já publicados.

Para escala preferir [GitHub App](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app) com emissor isolado que valida identidade da execução, repositório, ref e revisão. Restringir instalação e token a um destino e permissões mínimas. Token expira em uma hora. Guardar a chave mestra fora dos runners consumidores. A App facilita desligamento de funcionários, ao custo de operar emissor, política, auditoria e rotação. Nunca fornecer chave multirrepositório às origens. O adaptador de App permanece pendente.

| Risco | Impacto | Prevenção e detecção | Risco residual |
| --- | --- | --- | --- |
| Workflow alterado ou PAT roubado | Escrita pública indevida | Proteger main e revisões de scripts, separar build, PAT único, vigiar referências | Administrador ou runner comprometido |
| Arquivo privado em pasta pública | Vazamento permanente | Revisão humana da lista, SHA-256, tipos e tamanho, varredura de segredos | HTML aprovado ainda pode incorporar dados |
| Mudança de dono ou colisão | Envio indevido | Nome derivado, IDs fixados e privacidade verificada antes do upload | Mudança administrativa durante o envio |
| Reescrita ou publicação atrasada | Regressão | Ponta atual, ref sem force, histórico e auditoria por SHA | Janela entre duas chamadas em organizações diferentes |
| Cota, rede ou provedor indisponível | Site defasado | Timeout, orçamento bloqueado, acompanhar build Pages e ref | Recuperação manual em falha persistente |

A origem privada Free precisa de um mecanismo de revisão realmente disponível na conta. Sem proteção suficiente, restringir escrita a operadores aprovados ou suspender o piloto. O código autorizado da origem tem acesso ao secret, inclusive se tentar ignorar este fluxo. A fronteira efetiva é a permissão do token.
