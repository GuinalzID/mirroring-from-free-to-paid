# 1 · Viabilidade e termos

Consulta em 27/12/2026 para a [issue de origem](https://github.com/GuinalzID/RCF-transversal/issues/2). Decisão favorável a um piloto restrito a vitrines institucionais e documentação própria destinada ao público. Recusar o espelhamento integral e o emprego de Pages para hospedar login, checkout, portal de assinaturas ou SaaS comercial. O plano pago é uma premissa opcional desta infraestrutura independente. GuinalzID não depende dele.

## O que o plano permite

O [Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages) aceita um repositório privado organizacional no Team ou Enterprise. O Free de organização exige fonte pública para Pages. Tratar o [site resultante como público](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) mesmo com repositório privado. Um erro na seleção de arquivos vira exposição pública. O acesso ao repositório de desenvolvimento continua na origem.

Os [termos gerais](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service), [termos adicionais de Pages e Actions](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features) e [uso aceitável](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies) restringem exploração do serviço, automação abusiva, hospedagem comercial e consumo excessivo. Não foi encontrada autorização específica nem proibição nominal da cópia de artefatos próprios entre organizações de um mantenedor. Esta conclusão é uma leitura técnica, sem parecer jurídico. A centralização depende de titularidade e licenças, aprovação de administradores, assentos corretos, respeito aos limites e ausência de revenda ou evasão de restrições. Havendo dúvida de enquadramento, obter confirmação escrita do GitHub antes da ativação. Não usar várias contas para somar cotas artificialmente.

## Orçamento e limites

| Medida | Free de organização | Team |
| --- | ---: | ---: |
| Computação mensal incluída | US$ 12 | US$ 18 |
| Equivalência se todo o valor for Linux padrão x64 de 2 núcleos | 2.000 min | 3.000 min |
| Armazenamento de artefatos incluído | 500 MB | 2 GB |
| Cache por repositório | 10 GB | 10 GB |

Fontes primárias de [franquia](https://docs.github.com/en/billing/reference/product-usage-included), [preço de runner](https://docs.github.com/en/billing/reference/actions-runner-pricing), [armazenamento e cobrança](https://docs.github.com/en/billing/concepts/product-billing/github-actions) e [limites de Actions](https://docs.github.com/en/actions/reference/limits). A equivalência usa US$ 0,006/min. Verificar a conta e seu saldo antes do piloto. O orçamento inclui outros trabalhos, plataformas e tentativas. Armazenamento acumula por tempo e compartilha franquia com Packages conforme o plano. O cache é separado. Configurar bloqueio de gastos adicionais e monitorar consumo.

[Limites do Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) incluem 1 GB por site, 1 GB recomendado no repositório, 10 min por implantação, limites flexíveis de 100 GB/mês e dez builds por hora com exceção de workflow personalizado para o limite de builds. O piloto restringe ainda mais o volume. Medir crescimento do histórico, inclusive binários repetidos. O limite de [60 dias do agendamento](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) refere-se a repositórios públicos inativos. Preferir push por latência e identificação da revisão.

## Critério financeiro

Comparar custo atual dos assentos em cada organização com assentos adicionais no hub, minutos, armazenamento, transferência, provisionamento, revisão e rotação. Só existe economia se a diferença mensal for positiva após amortizar a operação e se o plano de origem dispensar outros recursos pagos. A hipótese de 8.000 deploys não é uma capacidade contratada. Registrar duração faturada, fila, erros, bytes e frequência em dois projetos antes de extrapolar.
