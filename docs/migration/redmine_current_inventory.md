# Inventário do Redmine atual do projeto

## Ambiente alvo definitivo

| Item | Valor confirmado |
| --- | --- |
| Container | `redmine_app` |
| Redmine | 6.1.2.stable |
| Ruby | 3.4.9 |
| Rails | 7.2.3 |
| Banco | PostgreSQL 15.17 |
| Plugin carregado | `redmine_agile` 1.6.13 |
| Schema | 64 tabelas; 337 migrations |
| GovFlow | integrado por API ao ambiente atual |

Este é o banco-alvo. O dump SEMA não deve substituí-lo.

## Quantidades atuais

| Entidade | Quantidade |
| --- | ---: |
| Projetos | 3 |
| Subprojetos | 0 |
| Usuários humanos | 9 |
| Grupos reais | 0 |
| Memberships/papéis | 9/9 |
| Papéis | 10, incluindo Non member e Anonymous |
| Trackers | 5 |
| Status globais | 25 |
| Workflows | 58 transições únicas |
| Custom fields | 49, todos de issue |
| Prioridades | 3 |
| Categorias | 0 |
| Versões | 1 |
| Issues | 42: 31 abertas e 11 fechadas |
| Journals/details | 93/178 |
| Relações | 0 |
| Attachments | 0 |
| Watchers | 42 |
| Wikis | 2 |
| Agile data/sprints | 6/0 |

Não foram encontrados órfãos de issue→projeto ou journal→issue nas verificações
agregadas.

## Projetos

| ID atual | Projeto | Issues | Classificação preliminar |
| ---: | --- | ---: | --- |
| 1 | Projeto SEMA | 11 | demonstração/técnico; revisar antes de arquivar |
| 2 | PDS Corporativo | 0 | âncora estrutural PDS |
| 3 | SEMA – Governança de Demandas – Piloto | 31 | piloto RC1/demonstração |

Doze issues possuem prefixo controlado `[RC1-TEST]`. As outras 30 não devem ser
apagadas até que sua origem seja confirmada, embora estejam em projetos de piloto.

## Catálogos PDS 2.0

### Estados

O banco contém 25 status:

- 6 estados anteriores/baseline: Backlog, A Fazer, Em Desenvolvimento, Em Teste,
  Homologação e Concluído;
- 12 macroestados PDS: Nova, Em Triagem, Em Análise, Priorizada, Planejada,
  Em Execução, Em Validação Técnica, Em Homologação, Pronta para Implantação,
  Implantada, Em Recebimento e Encerrada;
- 7 auxiliares: Em Complementação, Em Correção, Bloqueada, Suspensa, Rejeitada,
  Cancelada e Duplicada.

### Trackers

- Tarefa;
- Demanda;
- Requisito;
- História de Usuário;
- Defeito.

O tracker `Demanda` possui exatamente as 42 transições institucionais declaradas.
O tracker `Tarefa` possui 16 transições baseline. Não há transições para os outros
trackers nesta fotografia.

### Papéis e mapeamento vigente

| Papel GovFlow | Papel Redmine atual |
| --- | --- |
| Demandante | Demandante |
| Gestor do Negócio | Gerente |
| Analista CSTI | Analista Técnico |
| Executor / Fábrica | Executor e Fábrica |
| Validador Técnico | Validador Técnico |
| Homologador | Homologador |
| Fiscal | Fiscal |
| Governança / CPQSI | Gerente |
| Administrador | administrador global, não papel de projeto |

`Triagem e Atendimento` é um papel Redmine operacional adicional. O uso de
`Gerente` simultaneamente para Gestor e Governança reduz a segregação de funções e
deve ser decidido antes da consolidação.

### Campos

Há 49 custom fields. O campo `Personalizado` é baseline. Os demais cobrem:

- origem e necessidade da demanda;
- criticidade, urgência, contrato e ordem de serviço;
- critérios de aceite;
- checklist técnico VT01–VT10;
- checklist de homologação H01–H06;
- responsáveis, datas e observações;
- risco, dados pessoais e integrações;
- evidências de implantação e recebimento;
- parecer fiscal e medição.

Vinte e seis campos correspondem diretamente ao núcleo declarativo PDS/piloto;
os demais detalham os checklists e o ciclo completo.

### Gates

G1–G8 são políticas declarativas do GovFlow, não registros nativos de uma tabela do
Redmine. Eles usam dados reais de issue/custom fields e bloqueiam comandos no
GovFlow. A configuração atual permanece em `configs/sema/pds_gates.yaml`.

## Separação obrigatória dos objetos

### A. Estruturais PDS 2.0

- 19 status PDS;
- trackers Demanda, Requisito, História de Usuário, Tarefa e Defeito;
- 42 transições do tracker Demanda;
- papéis e mapeamentos institucionais;
- campos de origem, governança, checklists e evidências;
- políticas G1–G8;
- plugin Agile e suas configurações válidas.

### B. Dados de demonstração

- projeto piloto ID 3;
- 31 issues do projeto piloto e seus journals/watchers;
- 12 issues identificadas explicitamente como `[RC1-TEST]`;
- versão “Sprint Demonstração SEMA” quando presente;
- dados Agile vinculados às issues de demonstração;
- projeto ID 1 e suas 11 issues, pendentes de confirmação final.

### C. Dados técnicos necessários

- projeto PDS Corporativo enquanto âncora de parametrização;
- administrador operacional local;
- configuração da API Redmine usada pelo GovFlow;
- plugin Agile 1.6.13;
- migrations e sequences PostgreSQL;
- arquivos YAML, scripts e snapshots sanitizados do repositório.

### D. Candidatos a descarte posterior

- issues `[RC1-TEST]` depois de exportadas/arquivadas;
- journals e watchers exclusivamente ligados a testes removidos;
- projetos e usuários exclusivamente demo;
- versões e dados Agile exclusivamente demo.

Nenhum item da categoria D deve ser removido antes do backup, da matriz de
dependências e de autorização explícita.

## Colisões com a origem SEMA

| Entidade | Máximo alvo | Máximo origem | Situação |
| --- | ---: | ---: | --- |
| Projetos | 3 | 194 | IDs 1–3 colidem |
| Usuários | 12 | 371 | IDs iniciais colidem |
| Issues | 43 | 15.955 | 36 IDs de issue da origem estão na faixa do alvo |
| Journals | 93 | 57.897 | faixa inicial colide |
| Trackers | 5 | 64 | IDs e conceitos colidem |
| Status | 25 | 83 | IDs e nomes colidem |
| Papéis | 10 | 54 | IDs e conceitos colidem |
| Custom fields | 49 | 112 | IDs e nomes colidem |

Preservar IDs históricos SEMA exige retirar os objetos demo dessas faixas ou usar
um mapa explícito. Como o alvo contém apenas piloto, a recomendação é preservar os
IDs históricos SEMA e remapear somente objetos demo, após comprovar que não há dado
real no piloto.

## Ressalvas

1. O ambiente está em homologação/piloto, não produção.
2. O Role Simulator não substitui identidade institucional.
3. O plugin Agile não expõe toda a compatibilidade por API padrão.
4. Os 42 registros atuais não devem ser tratados como dados SEMA reais sem revisão.
5. As credenciais e configurações do alvo nunca devem ser substituídas por `settings`,
   `tokens` ou `auth_sources` da origem.
