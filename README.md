# Espelhamento de documentação no GitHub Pages

Piloto para mantenedores de organizações distintas que publicam documentação própria. A origem mantém a gestão. O hub recebe somente arquivos públicos aprovados.

1. [Viabilidade, custos e termos](docs/01-analise-viabilidade-e-tos.md) fundamentam a decisão de restringir a finalidade.
2. [Arquitetura e segurança](docs/02-arquitetura-e-seguranca.md) comparam PAT e App e mapeiam incidentes.
3. [Entrega e reversão](docs/03-estrategia-ci-cd-e-espelhamento.md) descrevem provisionamento, concorrência e recuperação.

**ADR 1** · Enviar árvore positiva pela Git Data API. **ADR 2** · Isolar credenciais e provisionamento por destino. **ADR 3** · Recusar força na atualização e manter histórico independente.

## Outros repositórios e recuperação

A ferramenta aceita organizações e projetos distintos sem edição do motor. Para usar uma árvore de distribuição privada, em vez do perfil padrão de Pages, definir também "perfil" como "artefatos", "branch_origem" e "branch_destino" no JSON. Usar nomes simples de branch, registrar os mesmos nomes no chamador e manter o manifesto apontando para arquivos de dist/ nesse perfil. O destino aceita nome independente e deve ficar isolado de Pages e execução de código. Nunca enviar segredos. Limites de volume e revisão permanecem. Falha transitória da API aciona a [reconciliação e rota Git](docs/03-estrategia-ci-cd-e-espelhamento.md).

## Publicação configurável

No perfil pages o campo booleano publicar é verdadeiro por padrão. Após confirmar a réplica, o emissor aciona publish.yml no destino. Para somente copiar, acrescentar `"publicar": false` em destino.json e retirar Actions escrita. O modo de Pages deve permanecer GitHub Actions. O perfil artefatos dispensa Pages e rejeita publicação. Validar configuração antes de instalar e manter o repositório sem outros workflows despacháveis pelo token. O piloto continua inativo nesta árvore.

## Ensaio

Executar `python -B -m unittest -v` com Python 3.12 ou superior. O teste usa diretório temporário e API simulada. Antes do piloto confirmar direitos de publicação, custo e titularidade.

1. Criar no hub [Publicados](https://github.com/Publicados) um repositório privado independente para cada origem, com branch gh-pages inicializada contendo apenas .nojekyll vazio. Configurar Pages com origem GitHub Actions. Instalar [publish.yml](workflows/publish.yml) em .github/workflows/ na branch padrão protegida do destino e definir a variável MIRROR_BRANCH como gh-pages. Restringir os demais escritores. Não configurar publicação automática por push no destino.
2. Na origem privada, configurar MIRROR_TOKEN como secret de repositório para um único destino. No perfil Pages usar Contents escrita e Pages leitura. Com publicação habilitada acrescentar Actions escrita apenas no repositório isolado. Substituir os exemplos de `.github/guinalzid/destino.json` pelos nomes e IDs reais obtidos de GET /repos/{owner}/{repo}.

```json
{"origem":"Origem/Produto","origem_id":123,"destino":"Publicados/Origem_Produto","destino_id":456}
```

3. Versionar site/index.html e os demais arquivos revisados sob site/. Gerar mirror.json na raiz com caminhos relativos e SHA-256 de cada arquivo em hexadecimal. Para o menor exemplo, executar `python -c "import json,hashlib,pathlib; print(json.dumps({'index.html':hashlib.sha256(pathlib.Path('site/index.html').read_bytes()).hexdigest()}))"` e salvar o JSON em UTF-8. Usar LF estável. Nunca autorizar automaticamente toda a pasta.
4. Instalar [mirror.py](workflows/mirror.py) em .github/guinalzid/ e os arquivos [reutilizável](workflows/mirror-reusable.yml) e [chamador](workflows/push.yml) em .github/workflows/ com os nomes fornecidos. Conferir hashes, impedir colisões e proteger esses caminhos, site/, mirror.json e main. Um push em main passa a acionar a publicação.
5. Testar ponta desatualizada, token revogado, exclusão de arquivo, envio repetido e reversão. Confirmar conteúdo servido e status do Pages antes de registrar aceite. Para suspender, desabilitar o chamador e revogar o token.

O script limita o piloto a 100 arquivos, 1 MB por item, 10 MB no total e um job de dez minutos. CNAME e conteúdo dinâmico ficam fora. Uma ref atualizada não comprova publicação HTTP.

[Governança](AGENTS.md) · [Contrato](RCF.md) · [Frentes](handoff.md)

## Autoria, repositório e licença

[GuinalzID/mirroring-from-free-to-paid](https://github.com/GuinalzID/mirroring-from-free-to-paid). Autoria no histórico Git. Licença do produto pendente. A governança Axiotrel mantém MPL-2.0 e os componentes conservam seus avisos de origem.

## Destino manual e comandos oficiais

Criar o repositório **manualmente**. Para escolher o hub automaticamente, omitir somente o campo destino do exemplo. A origem precisa comprovar o papel maintain ou admin de jeanCarloEM. O nome será Publicados/Origem_Produto. Informar o ID do repositório existente mesmo nesse caso. Um destino explícito tem prioridade.

Para o [perfil com governança](docs/03-estrategia-ci-cd-e-espelhamento.md), usar os comandos oficiais do Axiotrel. Executar `npm run test:mirror`, `node --test test-hooks.cjs` e `npm run publish -- --check` sem credenciais. O último comando confere a sintaxe do transporte. Para usar o mesmo mecanismo em outra origem governada, integrar os dois hooks publish ao contrato local, preservar extensões existentes e configurar `governanca: true` em with do chamador. Proteger também package.json e a governança. Sem essa opção o workflow é independente do Node. Ambos exigem a política de origem descrita a seguir. Usar `npm run release` apenas na distribuição da biblioteca aprovada. O release não implanta o site.

## Origem privada no plano Free

A [proteção nativa de branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) não cobre repositórios privados Free. Para esse perfil retirar acesso de escrita de toda pessoa, equipe ou automação não autorizada a usar o secret. Somente após conferir essa restrição, definir a variável de repositório MIRROR_OPERATORS com os IDs numéricos dos operadores autorizados, separados por vírgulas sem espaços. O emissor exige push de um ID listado, com o mesmo ator em eventual reexecução. Sem regra nativa nem lista, o envio é recusado. A lista não isola o secret de quem puder mudar workflows. Sem confiança em todos os escritores suspender o piloto.
