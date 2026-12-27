# Espelhamento de documentação pública

A [demanda nº 2](https://github.com/GuinalzID/RCF-transversal/issues/2) requer estudo antes de ativação. Aceitar somente origem privada, push na principal protegida por regra nativa ou escrita exclusiva de operadores aprovados, espelho privado independente e exclusivo, autorização por destino e artefato público verificado. Impedir transporte de código privado, histórico, credenciais, metadados de gestão ou configuração executável. Comparar a ponta da origem imediatamente antes do envio, serializar, falhar em divergência e preservar recuperação por novo commit. Validar limites, termos, permissões, idempotência e retorno. Ativação condicionada a revisão do conteúdo e ensaio em duas organizações.

O piloto coordenado pela issue nº 2 destina-se a [Publicados](https://github.com/Publicados). Manter a ferramenta genérica e parametrizar o destino no perfil revisado. O mandato atual não inclui provisionar essa organização.

## Recuperação e portabilidade

[Adendo de 27/12](https://github.com/GuinalzID/RCF-transversal/issues/2#issuecomment-8133017370). Aplicar a qualquer par cadastrado por IDs, nomes e branches. O perfil Pages usa a regra de nome original. O perfil de artefatos admite outras convenções, sem vínculo com organização ou produto. Replicar apenas a árvore de distribuição autorizada. Nunca transferir histórico de gestão. Em indisponibilidade transitória da Git Data API, conferir a referência e tentar Git HTTPS com o mesmo escopo e árvore. Falha de confirmação exige releitura. Alteração concorrente, integridade, permissão recusada ou identidade incerta bloqueiam o efeito. Preservar a última revisão publicada e permitir retomada idempotente.

## Publicação após réplica

O [segundo comentário](https://github.com/GuinalzID/RCF-transversal/issues/2#issuecomment-8133133025) define publicação automática por padrão no perfil Pages. Usar Pages apenas em modo GitHub Actions, independente da branch de distribuição. Disparar publish no destino pela revisão replicada, excluir execuções concorrentes e recusar revisão substituída. A opção booleana publicar=false impede o disparo. Confirmar um envio e uma implantação são estados diferentes. O perfil artefatos nunca aciona Pages.

## Manutenção e distribuição

A [criação manual](https://github.com/GuinalzID/RCF-transversal/issues/2#issuecomment-8133403158) prevalece sobre o estudo de provisionamento. Com destino omitido, usar Publicados somente se jeanCarloEM tiver papel efetivo maintain ou admin na origem. Exigir IDs distintos previamente cadastrados. Manter o destino explícito para os demais. Vincular [release e publish](https://github.com/GuinalzID/RCF-transversal/issues/2#issuecomment-8133435144) aos hooks oficiais sem editar o núcleo instalado. A aprovação de conteúdo, licença, custo e ativação compete aos responsáveis do par manual.
