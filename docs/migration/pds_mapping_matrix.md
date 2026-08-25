# Matriz AS-IS SEMA × Redmine atual × PDS 2.0

## Critérios

As decisões abaixo são propostas para planejamento. Nenhuma transformação foi
executada. O nome é apenas um indício; workflow, tracker, papel, projeto e uso
histórico devem confirmar cada equivalência.

Classificações usadas: PRESERVAR, MAPEAR, EVOLUIR, MIGRAR, CRIAR, MESCLAR,
DEPRECIAR, MANTER COMO LEGADO e REVISAR MANUALMENTE.

## Matriz executiva

| Objeto | SEMA AS-IS | Alvo/PDS | Decisão | Justificativa e risco |
| --- | --- | --- | --- | --- |
| Projetos | 175, hierarquia até 4 níveis | 3 projetos sem subprojeto | MIGRAR | preservar hierarquia/identificadores; colisão de IDs com piloto |
| Usuários | 303 humanos; 290 externos | 9 locais | MAPEAR | identidade e autoria precisam sobreviver; não copiar segredos |
| Grupos | 15 | nenhum grupo real | MIGRAR | preservar memberships; revisar grupos obsoletos |
| Memberships | 7.790/13.679 papéis | 9/9 | MIGRAR | depende do mapa de papéis e projetos |
| Issues | 15.131 | 42 piloto | MIGRAR | preservar IDs, autoria, timestamps, relações e journals |
| Journals | 56.133 | 93 piloto | MIGRAR | evidência histórica; 7 journals privados |
| Attachments | 14.273 metadados | nenhum | MIGRAR COM BLOQUEIO | arquivos físicos ainda não fornecidos |
| Trackers | 32 | 5 PDS | MESCLAR | manter legado e aplicar PDS às novas demandas |
| Status | 51 | 19 PDS + 6 baseline | MESCLAR | histórico fechado não deve ser reescrito |
| Papéis | 35 | 8 de projeto + 2 internos | MAPEAR | exige análise de permissões e segregação |
| Workflows | 6.395 transições únicas | 42 PDS + 16 baseline | MANTER COMO LEGADO | aplicar PDS apenas a novas demandas; não importar matriz global cegamente |
| Custom fields | 68 | 49 | MESCLAR | vários candidatos equivalentes e campos sensíveis |
| Prioridades | 5 | 3 | EVOLUIR | preservar semântica; decidir Normal/Média e Urgente/Imediata |
| Categorias | 9 | nenhuma | MIGRAR | dependentes de projeto; sem equivalente global |
| Versões | 706 | 1 demo | MIGRAR | preservar status, datas e projeto |
| Agile | não detectável | plugin 1.6.13 | EVOLUIR | board futuro deve usar status consolidados |
| Repositórios | 84 metadados | nenhum | REVISAR MANUALMENTE | dependências externas não estão no dump |
| Auth source | 1 fonte/290 usuários | nenhuma | CRIAR APÓS DECISÃO | não copiar senha/configuração secreta |

## Status AS-IS → PDS

| Status/família SEMA | PDS candidato | Decisão | Condição |
| --- | --- | --- | --- |
| Em aberto, Novo, Cadastrada | Nova | MAPEAR | somente trabalho ativo e após confirmar tracker/origem |
| Backlog | Priorizada / Backlog | REVISAR | pode significar registro inicial em alguns projetos |
| Aguardando Análise, Análise de Viabilidade, Em Viabilidade, EM ANÁLISE | Em Análise | MAPEAR | validar workflow e responsável atual |
| Aguardando Aprovação | Priorizada ou Planejada | REVISAR | decisão de negócio não inferível pelo nome |
| Aprovado, Aprovado para Execução | Planejada | MAPEAR | confirmar autorização e gate G3 |
| PRIORIZADO-01…05 | Priorizada | MAPEAR | preservar nível de ordenação em campo/prioridade |
| Em execução, Em Desenvolvimento, EM DESENVOLVIMENTO | Em Execução | MAPEAR | confirmar que não representa fila/planejamento |
| TESTE | Em Validação Técnica | MAPEAR | confirmar tipo de teste e papel |
| Instalação para Homologação | Em Homologação | REVISAR | pode representar deploy técnico prévio |
| Em Homologação | Em Homologação | MAPEAR | equivalência forte, validar transições |
| Homologado | Pronta para Implantação ou Encerrada | REVISAR | origem marca o status como fechado |
| Homologado com Ressalvas | Pronta para Implantação com ressalva | EVOLUIR | ressalva deve virar evidência/campo, não sumir |
| Instalação para Produção | Pronta para Implantação | MAPEAR | confirmar autorização operacional |
| Em acompanhamento | Produção / Monitoramento | REVISAR | status sem issues na fotografia |
| Fiscalização Técnica | Recebimento | REVISAR | validar papel fiscal e evidências |
| Resolvido, Finalizado, Fechado, Solicitação Atendida | Encerrada | MANTER COMO LEGADO | issues encerradas preservam status original |
| Cancelado | Cancelada | MANTER COMO LEGADO/MAPEAR | preservar fechado; mapear apenas ativos novos |
| Reprovado, Solicitação Não Atendida, DESCARTADO | Rejeitada | REVISAR | semânticas de rejeição/descarte diferem |
| Paralisado/Paralisada | Suspensa ou Bloqueada | REVISAR | exige causa e responsável |
| Aguardando Resposta Setor | Em Complementação | MAPEAR | confirmar que o setor é o demandante |
| Correção Homologação/Artefatos | Em Correção | MAPEAR | preservar contexto da correção |
| Orçamento, empenho, faturamento, pagamento | legado contratual | MANTER COMO LEGADO | não reduzir etapas financeiras ao PDS técnico |

## Trackers AS-IS → PDS

| Família SEMA | Destino candidato | Decisão |
| --- | --- | --- |
| Demanda Funcional, Demanda Não Funcional | Demanda | MAPEAR; guardar natureza em `Tipo da Demanda` |
| BUG | Defeito | MAPEAR |
| Tarefa operacional, Tarefa Sustentação, Tarefa Homologação | Tarefa | MAPEAR por contexto; preservar tracker legado no histórico |
| Elaboração de Artefato | Requisito/Tarefa | REVISAR MANUALMENTE |
| Verificação de Funcionalidade | Tarefa/Defeito | REVISAR MANUALMENTE |
| Fase | versão/sprint ou Tarefa | DEPRECIAR gradualmente após revisão |
| Demandas/trackers por OS | Demanda + campos Contrato/OS | EVOLUIR; não perder natureza contratual |
| Implantar Script de Banco | Tarefa | MAPEAR com classificação técnica e risco |
| OS - Arquitetura | Demanda/Requisito | PREPARAR para rastreabilidade EA, sem integração real |
| demais trackers especializados | tracker legado | MANTER COMO LEGADO até decisão do dono do processo |

## Papéis AS-IS → papéis institucionais

| Papel/família SEMA | Papel GovFlow candidato | Decisão |
| --- | --- | --- |
| Analista CSTI | Analista CSTI | MAPEAR após comparar permissões |
| Analista CPQSI | Governança / CPQSI | MAPEAR |
| Desenvolvedor, Analista de Sistema Contratada, Preposto da FS | Executor / Fábrica | MAPEAR com segregação fornecedor/servidor |
| Fiscal de Contrato | Fiscal | MAPEAR |
| Analista Homologação, Usuário Chave | Homologador | REVISAR por projeto |
| Gestor Funcional, Gerentes de Projeto/Sistemas, Coordenadores | Gestor do Negócio ou Administrador | REVISAR; não conceder administração por título |
| Analista de Requisitos, Analista Responsável | Analista CSTI | REVISAR |
| Visualizador, Digitador, Usuário Principal | Demandante ou papel somente leitura | EVOLUIR |
| papéis setoriais (FUNADIF, SIMCAR, SISFLORA etc.) | grupo + papel institucional | MESCLAR sem perder recorte setorial |
| Non member/Anonymous | equivalentes internos | PRESERVAR política do Redmine alvo |

## Custom fields

| Campo SEMA | Destino PDS | Decisão |
| --- | --- | --- |
| Setor | Área Solicitante | MAPEAR após validar domínio |
| Demandante/Solicitante | Solicitante | MESCLAR sem duplicar valores |
| Tipo de Demanda | Tipo da Demanda | MAPEAR |
| Data Prevista | `due_date` ou Data Desejada | REVISAR MANUALMENTE |
| Criticidade dos Serviços | Criticidade/Risco/Urgência | REVISAR; conceitos distintos |
| Objeto da Demanda | Descrição/Objetivo | MAPEAR com preservação textual |
| Riscos da não implantação | Risco | MAPEAR preservando texto original |
| Ordem de Serviço/Contrato | campos PDS homônimos | MAPEAR |
| Prioridade (custom) | prioridade nativa | DEPRECIAR após reconciliação |
| Login/Senha Teste | nenhum | DEPRECIAR/QUARENTENA; valores não migram |
| Telefone | nenhum padrão | REVISAR sob LGPD |
| SVN/GIT/links de ambiente | Integrações/Engenharia | REVISAR; validar URLs e acesso |
| demais campos operacionais | campo legado | PRESERVAR até decisão do processo |

## Prioridades

| SEMA | Alvo | Proposta |
| --- | --- | --- |
| Baixa | Baixa | MAPEAR |
| Normal | Média | REVISAR nomenclatura institucional |
| Alta | Alta | MAPEAR |
| Urgente | inexistente | EVOLUIR catálogo ou usar urgência declarada |
| Imediata | inexistente | REVISAR; pode exigir regra/gate próprio |

## Política por categoria histórica

| Categoria | Quantidade | Decisão |
| --- | ---: | --- |
| Histórico encerrado | 13.197 | preservar status, IDs, journals, autoria e timestamps |
| Trabalho ativo legado | 1.934 | migrar como legado; mapear somente por regra aprovada |
| Novas demandas PDS | após cutover | usar integralmente PDS 2.0 |

## Decisões humanas pendentes

1. Aprovar o mapa dos 51 status e o tratamento dos 1.934 itens ativos.
2. Definir se `Homologado` legado representa encerramento ou pronta implantação.
3. Definir Normal × Média e a manutenção de Urgente/Imediata.
4. Aprovar mapa dos 35 papéis e segregação servidor/fornecedor.
5. Definir identidade LDAP/AD e política para usuários bloqueados.
6. Autorizar quarentena e remoção dos valores de `Login/Senha Teste`.
7. Classificar os 84 repositórios e fornecer seus arquivos/servidores.
8. Fornecer o diretório físico de attachments.
9. Confirmar que os 42 itens atuais do alvo são exclusivamente piloto/demo.
10. Definir data de corte entre legado ativo e novas demandas PDS.
