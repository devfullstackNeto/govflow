# Arquitetura do GovFlow

## Objetivo

GovFlow é uma plataforma extensível para automatizar a implantação do Processo de
Desenvolvimento de Software (PDS). Esta versão contém somente fundações estruturais;
não há adaptadores funcionais para plataformas externas.

## Organização

O pacote distribuível é `app/`.

- `app/domain`: núcleo de negócio, livre de frameworks e infraestrutura;
- `app/domain/entities`: futuras entidades e agregados DDD;
- `app/domain/ports`: interfaces que delimitam dependências externas;
- `app/application`: casos de uso e DTOs que conectam domínio e adaptadores;
- `app/services`: futuros casos de uso da aplicação;
- `app/commands`: adaptadores de entrada, hoje a CLI Typer;
- `app/infrastructure`: detalhes técnicos como configuração e parser YAML;
- `app/providers`: adaptadores de saída separados por plataforma;
- `app/installers`, `generators`, `exporters`, `importers`, `validators`: famílias de
  adaptadores que implementam suas respectivas portas;
- `app/bootstrap`: composição de dependências;
- `app/templates`, `workflow`, `roles`, `trackers`, `projects`, `fields`,
  `checklists`, `dashboards` e `prompts`: módulos reservados para capacidades do PDS.

`resources/`, `scripts/` e `examples/` são artefatos de repositório, mantidos fora do
pacote para não introduzir dependências no domínio.

## Clean Architecture e Ports & Adapters

As dependências apontam para dentro: comandos e providers dependem de serviços e
portas; serviços dependem de domínio e portas; o domínio não depende de infraestrutura.
Uma integração concreta implementará uma porta em `domain/ports` e será conectada em
`bootstrap`. Ela nunca será importada diretamente por uma entidade ou caso de uso.

## Plataformas previstas

Os namespaces de provider já estão reservados para Redmine, Enterprise Architect,
GitHub, GitLab, Jira, Azure DevOps, OpenProject, SonarQube e Docker. A existência de
um namespace não representa uma integração implementada.

## Recursos declarativos

Recursos futuros serão definidos em YAML sob `configs/` e interpretados por parsers de
Infrastructure. O formato e o fluxo estão documentados em `declarative_architecture.md`.

## Princípios

- **S**: contratos e responsabilidades são pequenos e específicos;
- **O**: novas plataformas entram como adaptadores, sem alterar o domínio;
- **L**: implementações devem respeitar o contrato da porta que realizam;
- **I**: cada porta descreve uma capacidade distinta;
- **D**: o domínio conhece abstrações (`Protocol`), nunca SDKs ou clientes concretos.

Entidades manterão identidade e invariantes; casos de uso coordenarão fluxos; providers
traduzirão protocolos externos. Esse limite permite teste unitário do domínio sem rede,
banco de dados, CLI ou SDKs de terceiros.
