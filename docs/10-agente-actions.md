# Agente de atualização no GitHub Actions

A partir da v0.0.9 a instalação oficial inclui a automação completa. A biblioteca publica uma distribuição. Cada consumidor mantém o próprio estado e custos. Desde a v0.0.13 a consulta é **sob demanda por padrão**, sem gatilho periódico no YAML. Não há cadastro central nem computador que precise ficar ligado.

## Adesão

1. Escolha um único anfitrião privado na principal do par. Na pré-migração só o destino pode hospedar. Mantenha o consumidor em produção e confira a reserva, a política da branch, o inventário, os hooks e as respostas HTTPS antes de iniciar.
2. Confira o SHA-256 do ZIP no manifesto da tag confiável. Extraia fora do consumidor. Defina a política local a partir do exemplo abaixo e instale na raiz física do clone Git. O instalador simula por padrão. A seleção do supervisor é independente da instalação do motor.
3. Revise o diff e os novos arquivos. Integre pelo fluxo de aprovação do anfitrião. Não altere os workflows próprios, o domínio, a visibilidade ou o controle do Pages. Não execute o supervisor de um pull request.
4. Restrinja o ambiente `mirror-atualizacao` à principal. Configure os secrets abaixo, sem o token administrativo do operador ou de implantação. Deixe a variável de repositório `MIRROR_ATUALIZAR` ausente enquanto testa.
5. Em **Actions → Atualizar biblioteca de espelhamento → Run workflow**, selecione a principal. Use `diagnostico` para consultar o plano sem escrever. Use `iniciar` uma vez para preparar o diário. A inicialização manual aceita somente política ativa sem pausa e usa exclusivamente o token nativo para o estado. Repeti-la confere o diário existente sem redefini-lo. Reverta a adesão se a preparação ou a prova do site divergir.
6. Para autorizar a manutenção, defina `MIRROR_ATUALIZAR=true`. Execute `reconciliar` e verifique o inventário, o resultado, a entrega esperada e a continuidade do site. Repita para confirmar idempotência. Na instalação padrão, habilitar a variável não cria uma agenda. Com a variável ausente ou falsa, `diagnostico` e `iniciar` seguem disponíveis para preparação. `reconciliar` e `retomar` exigem a variável habilitada.

```sh
python -I -B instalar.py /clone/privado --supervisor --politica /operacao/par.json
python -I -B instalar.py /clone/privado --supervisor --politica /operacao/par.json --aplicar
```

A instalação combina `.github/workflows/guinalzid-mirroring-from-free-to-paid-atualizar.yml` com `.github/guinalzid/mirroring-from-free-to-paid/supervisor/`. O YAML fixa os SHA-256 dos arquivos de confiança. O job busca apenas os blobs necessários da revisão em execução. Não há checkout da aplicação. O agente não executa arquivos da nova distribuição. A validação interna confere o contrato e compila a sintaxe dos scripts sem executá-los.

## Agenda do supervisor

| Opção de instalação | Resultado no GitHub Actions |
| --- | --- |
| Sem `--agenda` | Instalação nova ou migração da v0.0.9 até a v0.0.12 somente com `workflow_dispatch`. Nas versões posteriores reconhece a escolha já gravada no workflow oficial. |
| `--agenda manual` | Remove o cron do supervisor. Mantém as quatro ações manuais e as proteções do ambiente. |
| `--agenda horaria` | Adiciona o evento `schedule` ao mesmo workflow. O minuto é calculado pelos IDs do par. Com a execução autorizada, a consulta leve ocorre a cada hora. |

A opção pertence ao instalador. Não edite o YAML nem a política. Alterar `intervalo` só afeta o processo local opcional `--vigiar`. A agenda de manutenção é independente da publicação da aplicação.

### Migrar sem reinicializar o diário

1. Defina `MIRROR_ATUALIZAR=false`, espere o job em andamento terminar e confira o diário. Essa pausa evita executar o job periódico antigo. Para remover o gatilho, integre o novo YAML.
2. Verifique os dois ZIPs e extraia-os em pastas distintas. Na pasta da distribuição nova, simule com a pasta da distribuição **efetivamente instalada do supervisor**. Use os mesmos arquivos de política e hooks. Omita `--hooks` quando não houver extensões.

```sh
python -I -B instalar.py /clone/privado --supervisor --politica /operacao/par.json --hooks /operacao/hooks --supervisor-anterior /release/anterior --agenda manual
```

3. Confira o plano e repita o comando com `--aplicar`. Para manter a agenda antiga por escolha expressa, troque `manual` por `horaria`. A instalação recusa alterações locais divergentes e mantém uma reserva em `.git`. A repetição sobre o mesmo resultado deve indicar zero arquivos.
4. Integre conforme as regras da principal. No modo manual, confira que a seção `on` do workflow de manutenção só contém `workflow_dispatch`. Execute `diagnostico` sem reinicializar o diário. Para permitir aplicação manual, defina `MIRROR_ATUALIZAR=true` após essa conferência. A política ativa e a ausência de pausa continuam obrigatórias.

Para mudar apenas a agenda usando a mesma versão instalada, repita o comando sem `--supervisor-anterior` e com a opção desejada. A mudança afeta somente o YAML de manutenção. Nas próximas atualizações, omitir `--agenda` preserva a escolha explícita reconhecida pela comparação integral do workflow.

## Diagnóstico com o diário do anfitrião

Desde o supervisor v0.0.12, `diagnostico` consulta a branch de estado do próprio par, inclusive no primeiro runner após uma atualização. Usa as versões efetivas, os hashes confirmados e eventuais pendências, sem alterar a política de adesão. Uma lista vazia de referências antes da inicialização ou o diário inicial vazio permite simular com a versão inicial. Se o acesso falhar, o ramo mudar, o inventário divergir ou o recibo for inválido, interrompa e confira o estado. Não apague nem reinicialize o diário.

Para obter o mesmo plano local com a sessão autorizada do GitHub CLI, indique o anfitrião. Use `destino` na pré-migração. O ponto ocupa o argumento posicional e não recebe arquivos.

```sh
python -I -B atualizar.py politica.json . --diagnostico-gh --diario-de origem
```

O comando lê o estado diretamente e não executa hooks, cria branches, altera o par ou grava checkpoints. Sem `--diario-de`, o diagnóstico local considera apenas a pasta indicada. Nas versões v0.0.9 a v0.0.11, o diagnóstico manual no Actions usava uma pasta vazia. Mantenha a versão inicial da política e atualize o supervisor pelo instalador.

## Política de exemplo

Substitua os valores fictícios. Informe uma base oficial comum aos componentes selecionados. Em produção, ative `entrega: publicacao` somente se o push já inicia a entrega pelo fluxo regular. Para um perfil sem publicação que deva replicar, use `replica`. Para manutenção apenas do controle com envio suspenso, use `controle`.

```json
{
  "esquema": 1, "ativo": true, "pausa": false,
  "modo": "pr", "aprovacao": true,
  "canal": "estavel", "instalada": "0.0.8", "incompativel": "bloquear",
  "intervalo": 3600, "espera": 1800, "entrega": "publicacao",
  "fonte": {"repo":"GuinalzID/mirroring-from-free-to-paid","id":1514350869},
  "origem": {"repo":"Equipe/Site","id":101,"branch":"main","componentes":["mirror.py","mirror-reusable.yml"]},
  "destino": {"repo":"Hub/Equipe_Site","id":102,"branch":"main","componentes":["mirror.py"]},
  "hooks": {}
}
```

| Credencial do ambiente | Uso |
| --- | --- |
| `ATUALIZAR_FONTE` | Dispensada na fonte oficial pública com supervisor v0.0.11 ou posterior. Para outra fonte, use somente leitura na biblioteca |
| `ATUALIZAR_DESTINO` | Conteúdo de leitura e escrita no destino. Pull requests com escrita no modo PR. Actions ou Pages com leitura quando a entrega exigir. Workflows com escrita somente para YAML selecionado |
| `ATUALIZAR_ORIGEM` | Conteúdo de leitura e escrita na origem privada. Workflows com escrita se houver troca de YAML. Pull requests com escrita no modo PR. Ausente na pré-migração |
| `ATUALIZAR_ESTADO` | O workflow associa automaticamente `github.token`, restrito ao anfitrião com escrita de conteúdo. Não crie esse secret |

O token nativo não dá acesso aos outros repositórios privados. A automação não presume que ele dispare um push de produção. Use identidades dedicadas sem administração, acesso mínimo e expiração definida. O workflow pronto lê secrets de ambiente, compatíveis com tokens granulares. Para tokens efêmeros de instalação de GitHub Apps, o operador deve fornecer a emissão e renovação no ambiente confiável antes da execução. Não salve tokens nos arquivos do agente. Rotacione com o agendamento pausado.

## Fonte oficial pública

O instalador reconhece o nome e o ID da fonte acima. O workflow gerado usa `github.token` para os GETs da biblioteca pública, inclusive quando um segredo antigo permanece no ambiente. Fora do Actions, o supervisor consulta a mesma API por HTTPS anônimo, sujeito à cota do IP. Com a opção explícita `--diagnostico-gh`, a leitura da fonte e das pontas usa a sessão local da CLI para evitar a cota anônima. Não há troca automática de identidade em caso de erro. Não há empréstimo de credenciais do par em caso de falha.

No caminho normal, o agente consulta `/releases/latest` e reutiliza os metadados do anexo. O catálogo continua disponível para políticas de seleção e fontes alternativas. A conferência do repositório, tag, manifesto, histórico e ZIP continua obrigatória para instalar. Uma fonte oficial privada, resposta incompatível ou erro de acesso bloqueia o ciclo.

Para migrar de v0.0.9 ou v0.0.10, siga o procedimento de troca do supervisor com o ZIP anterior. Preserve a política, hooks e diário. Confira no diff a ausência de `secrets.ATUALIZAR_FONTE`, rode o diagnóstico e duas reconciliações. Só depois desative o acesso antigo conforme a política do operador. O segredo ainda é necessário para restaurar o supervisor anterior.

## Compatibilidade e segurança

**Durante a migração**, acrescente `"pre_migracao":true`, `"modo":"pr"`, `"aprovacao":true` e `"entrega":"controle"`. Informe a identidade da origem com `"componentes":[]` e selecione no destino `["mirror.py"]` ou `["mirror.py","transicao.py"]`. A origem pode continuar pública. Não há consulta, escrita, secret ou execução na origem. A ação não toca em reservas ou no domínio. Sem alterações não há proposta. Use proteção de revisão na principal para impor aprovações no GitHub. Para a fase definitiva, refaça a adesão com as duas pontas privadas, contrato regular e diário independente.

**Proteção linear** é uma opção por ponta para `"modo":"automatico"` com `"aprovacao":false`. Use `"protecao_linear":true` somente para proteção clássica com histórico linear e aplicação a administradores. A consulta exige proibição de exclusão e de força, ausência de regras adicionais e de exigência de revisão, checks, assinatura, implantação ou bloqueio de push. Falta de acesso bloqueia a operação. O GitHub ainda decide a escrita pela ponta exata. Na dúvida use PR.

**Referências de integridade** são opcionais. Na ponta que as utiliza, adicione o objeto abaixo dentro de `origem` ou `destino`.

```json
{
  "integridade": {
    "arquivo": "config/espelho.json",
    "campos": {
      "/versao": "versao",
      "/zipSha256": "zip",
      "/motorSha256": "sha256:mirror.py",
      "/workflowSha256": "sha256:mirror-reusable.yml"
    }
  }
}
```

Os caminhos dos campos usam barras, por exemplo `/componentes/motor` em um objeto aninhado. Use JSON UTF-8 de até 128.000 bytes, chaves simples, objetos e escalares, sem listas nem credenciais. Aceita até 32 campos existentes. Os valores selecionados devem ser strings correspondentes à distribuição anterior e a componentes instalados. O agente recusa links, executáveis, diretórios ocultos, workflows, arquivos reservados e divergências. As demais chaves, espaços, ordem e quebras de linha permanecem byte a byte. Cada ponta recebe um único commit ou PR com os componentes e as referências. Se apenas um módulo ausente mudou, a versão examinada avança sem trocar a referência instalada. No modo de recuperação direta do controle, os originais voltam no mesmo commit de reversão de cada ponta.

**Hooks opcionais** usam `--hooks /diretorio/confiavel`. Para cada fase de interesse, use por exemplo `"testar":["/usr/bin/python3","-I","-B","@hooks/validar.py"]`. Inclua apenas scripts confiáveis e autossuficientes. As fases `pre`, `migrar`, `testar`, `pos` e `recuperar` recebem o [contrato do supervisor](09-atualizacao.md#hooks-e-recuperação). O candidato de integridade fica em `origem/config/espelho.json` ou no caminho configurado, sob a ponta correspondente. O job fornece um `TMPDIR` comum às fases. Não execute componentes candidatos dentro do hook. Valide o build em job isolado da aplicação. Um hook não tem autoridade para ampliar o plano.

## Diagnóstico, custo e retomada

Na sessão interativa autorizada, `python -I -B atualizar.py par.json /pasta/estado --diagnostico-gh` usa a sessão local da CLI só para leitura. Não combina com escrita, monitoramento contínuo ou execução no Actions. Se o plano estiver vazio na pré-migração, o agente não cria PR.

A consulta agendada opcional carrega só a política e `consulta.py` do anfitrião após verificar os hashes. A primeira leitura da biblioteca usa `/releases/latest`. Confere o diário, o SHA efetivo da tag, identidade, anexo, tamanho, digest e pontas. Os recibos registram a política e o inventário, com resumo para detectar corrupção acidental. A confiança exige controle dos escritores da branch. Com tudo idêntico, não há transferência do supervisor nem do ZIP, gravação ou implantação. Há custo de runner e de chamadas à API no consumidor. Mudanças, restrições de versão, pendências ou auditoria exigem revisão completa ou bloqueio.

O estado é `estado.json` na branch exclusiva `mirror-estado-<id-origem>-<id-destino>`, com sufixo `-pre` na pré-migração. O GitHub serializa pelo par. Cada etapa durável exige confirmação da revisão. A branch não pode disparar entrega, ser usada por usuários para editar dados nem ser substituída. Para suspender, remova `MIRROR_ATUALIZAR` e aguarde o job ativo. Após investigar um bloqueio, faça diagnóstico, habilite a execução e selecione `retomar` para auditoria completa. Não force a ponta, não recrie o diário e não repita uma publicação com resultado incerto.

O supervisor permanece fixado pelo operador. Para atualizá-lo, pause o agendamento e use o instalador novo com a mesma política e hooks, acrescentando `--supervisor-anterior /release/anterior/verificada`. Aplique somente depois de conferir a simulação. Uma adaptação divergente bloqueia a substituição. Para mudanças de política ou hooks, gere em clone limpo de preparação e integre o diff revisado do controle e dos hashes. Para desligar, pause, remova apenas os arquivos do agente em commit revisado e revogue suas credenciais, preservando o histórico e o diário.

## Proteção clássica com leitura restrita

Desde a v0.0.10 o modo linear admite conferência prévia por um operador que já tem visibilidade da regra. Use somente quando o token dedicado lê a branch e as regras públicas ao agente, mas recebe `FORBIDDEN` ao consultar a proteção clássica. Mantenha `protecao_linear: true` na ponta, `modo: "automatico"` e `aprovacao: false`. O modo por PR continua sendo a opção para revisão obrigatória. Nenhum passo requer conceder administração ao runner.

1. Com a política final e a sessão local autorizada do operador, execute `python -I -B atualizar.py politica.json . --diagnostico-gh --atestar destino`. A chamada somente lê metadados e exige a regra linear completa.
2. Insira o objeto emitido em `destino.atestado_linear` e revise o diff. O registro inclui a revisão observada, horário, vínculo ao par, política e branch e checksum de integridade. Não inclui credenciais. O checksum detecta alterações acidentais. A confiança depende de quem revisa e aprova o controle versionado, sem assinatura independente. A validade máxima é 366 dias. Refaça a conferência quando mudar a política ou a proteção.
3. Para um agente v0.0.9 instalado, use `--supervisor-anterior` com a pasta extraída e verificada da v0.0.9 e `--politica-anterior` com a política original. Preserve a pasta de hooks e use a opção `--politica` para a nova. Confira a simulação antes de aplicar. A atualização compara cada arquivo com a composição oficial anterior.
4. Execute o diagnóstico no Actions. O agente exige proteção ativa, checks desligados, regras adicionais ausentes, identidade privada, permissão do ator e a mesma ponta nas consultas REST e GraphQL. Cada commit é condicionado ao SHA esperado. O GitHub continua aplicando as regras de escrita.

A credencial restrita não consegue detectar sozinha mudanças nos detalhes invisíveis da regra clássica. Mantenha a proteção para administradores e vincule a revisão do atestado à gestão dessas regras. Se não for possível garantir essa revisão, use o modo PR. Uma recusa de leitura, inclusive `API_DESTINO_LEITURA_GRAPHQL_FORBIDDEN`, não autoriza tentar escrita ou alterar regras.

## Adoção verificada de PR manual

Use somente para uma atualização externa **já integrada** à principal protegida do destino privado. A política instalada precisa ter `pre_migracao: true`, modo `pr`, aprovação, entrega `controle`, fonte pública oficial e diário válido sem operação pendente. Mantenha o agente suspenso durante o procedimento. Preserve política, seleção e hooks do recibo anterior. Não altere `instalada` para contornar uma divergência.

Use o ZIP oficial verificado da ferramenta de adoção fora do checkout e o `gh` do operador local. A sessão precisa ler as releases, a proteção visível, os PRs e os conteúdos do destino e ter permissão de escrita de conteúdo no destino. Não configure acesso à origem pública. O comando não roda no Actions. A posição `.` mantém a sintaxe do supervisor e não recebe um diário local.

1. Copie a política instalada sem alterá-la. Identifique o número do PR, o SHA completo da integração em `main` e a versão **instalada por esse PR**, que pode ser anterior à versão da ferramenta.
2. Simule sem `--aplicar`. O exemplo usa variáveis de shell preenchidas pelo operador. Confira as duas versões, a identidade do PR, o inventário, a seleção, os hashes auxiliares, as permissões, a ponta atual e a revisão do diário. Preserve o relatório em local privado.
3. Somente após revisar a prova, repita os mesmos argumentos com o valor exato de `aprovacao`. O GitHub condiciona o commit do diário à revisão anterior. O registro de adoção aponta para o estado precedente e não inventa execução de hooks ou implantação.
4. Repita a operação para conferir idempotência e rode o diagnóstico comum. Uma versão elegível posterior pode aparecer como nova candidata. A base anterior deve ser a versão adotada e não deve surgir PR vazio.

```sh
python -I -B atualizar.py politica.json . --diario-de destino --adotar-pr "$PR" --revisao "$MERGE_SHA" --versao "$VERSAO"
python -I -B atualizar.py politica.json . --diario-de destino --adotar-pr "$PR" --revisao "$MERGE_SHA" --versao "$VERSAO" --aplicar --aprovar-adocao "$HASH_REVISADO"
python -I -B atualizar.py politica.json . --diagnostico-gh --diario-de destino
```

**Componentes auxiliares.** Se o supervisor mudou desde o recibo, o modelo manual precisa ser reproduzível a partir da distribuição verificada. Use `--supervisor-base 0.0.13` se essa foi a versão intermediária imediatamente anterior ao PR. Se o PR também atualizou um `publish.yml` legado, indique a versão oficial de origem desse arquivo, por exemplo `--publicar-base 0.0.7`. Inclua as mesmas opções nas duas chamadas de adoção. Só se aceita a substituição integral por bytes oficiais. Nenhuma dessas opções amplia a seleção futura.

A operação rejeita conteúdo desconhecido, redução de versão, configuração alterada, recibo inconsistente, componentes ausentes e mudança de autoridade ou de revisão entre simulação e aprovação. A verificação se limita às permissões expostas pelo GitHub. O avanço é atômico no ramo do diário. A principal e o diário são referências distintas. Se a principal avançar durante a gravação ou a resposta for incerta, mantenha a automação suspensa, confira as duas pontas e o histórico, e simule novamente. Nunca force a referência ou apague o diário.
