# Prontidão do ciclo completo SEMA até homologação

Data da validação final: 27/08/2026

Baseline preservada: `govflow-v1.0-homolog` (`cc52d51`)

Demanda controlada: `#17000`
Status final preservado: **Pronta para Implantação**

## Resultado executivo

O ciclo real entre Registro e Homologação foi concluído no Redmine consolidado e
relido pelo GovFlow. A demanda não foi recriada, nenhuma transição foi repetida e ela
não avançou além de Pronta para Implantação. O Redmine continua sendo a fonte oficial.

**PRONTO PARA DEMONSTRAÇÃO: SIM**, usando a demanda controlada `#17000` e sem avançar
o fluxo durante a apresentação.

**PRONTO PARA VALIDAÇÃO INSTITUCIONAL: SIM**, como piloto controlado. Redação final,
assinatura e retenção dos documentos ainda dependem de decisão formal da SEMA.

## Matriz do ciclo real

| Etapa | Registro real | Documento | Journal | Resultado |
|---|---|---|---|---|
| Registro | Wizard e custom fields relidos | Ficha de Registro v1/v2 | `created_on` + anexações | PASS |
| Triagem | Formulário e decisão | Registro de Triagem v1 | 59004–59008 | PASS |
| Análise | Formulário e decisão | Relatório de Análise v1 | 59009–59011 | PASS |
| Priorização | Formulário e decisão | Parecer de Priorização v1 | 59012–59014 | PASS |
| Planejamento | Formulário e decisão | Plano de Atendimento v1 | 59015–59017 | PASS |
| Execução | Registro da entrega | Registro de Entrega Técnica v1 | 59018–59021 | PASS |
| Validação técnica | VT01–VT10 completos | Parecer de Validação v1 | 59022–59025 | PASS |
| Homologação | H01–H06 completos | Termo de Homologação v1 | 59026–59030 | PASS |

O Redmine não cria um journal separado para a criação da issue. Esse evento é
auditável por `created_on=2026-08-26T23:19:55Z`; não foi criado journal retroativo.

## Inventário documental relido pela API

Todos os itens abaixo pertencem à issue `#17000` e foram confirmados novamente por
`GET /issues/17000.json?include=attachments,journals`.

| Documento | Arquivo | Versão | Attachment | Bytes | Content-Type | GovFlow |
|---|---|---:|---:|---:|---|---|
| Ficha de Registro | `DEMANDA-17000_Ficha-Registro_v1.pdf` | 1 | 16279 | 4895 | application/pdf | SUBSTITUÍDA |
| Ficha de Registro | `DEMANDA-17000_Ficha-Registro_v2.pdf` | 2 | 16288 | 6674 | application/pdf | VIGENTE |
| Registro de Triagem | `DEMANDA-17000_Registro-Triagem_v1.pdf` | 1 | 16280 | 5379 | application/pdf | VIGENTE |
| Relatório de Análise | `DEMANDA-17000_Relatorio-Analise_v1.pdf` | 1 | 16281 | 5836 | application/pdf | VIGENTE |
| Parecer de Priorização | `DEMANDA-17000_Parecer-Priorizacao_v1.pdf` | 1 | 16282 | 5383 | application/pdf | VIGENTE |
| Plano de Atendimento | `DEMANDA-17000_Plano-Atendimento_v1.pdf` | 1 | 16283 | 5451 | application/pdf | VIGENTE |
| Registro de Entrega Técnica | `DEMANDA-17000_Entrega-Tecnica_v1.pdf` | 1 | 16285 | 5430 | application/pdf | VIGENTE |
| Parecer de Validação | `DEMANDA-17000_Parecer-Validacao-Tecnica_v1.pdf` | 1 | 16286 | 7238 | application/pdf | VIGENTE |
| Termo de Homologação | `DEMANDA-17000_Termo-Homologacao_v1.pdf` | 1 | 16287 | 12902 | application/pdf | VIGENTE |

A evidência externa `evidencia-homologacao-govflow.txt` é o attachment `16284`, possui
145 bytes e `application/octet-stream`. Ela aparece em **Evidências e anexos
externos**, separada dos Documentos do Processo. Nenhum arquivo foi apagado.

## Checklists, gates e catálogo

- VT01–VT10: 10/10 com valor `Conforme`, responsável Piloto Validador Técnico,
  data 26/08/2026 e observação “Sem ressalvas técnicas”.
- H01–H06: 6/6 com valor `Conforme`, responsável Piloto Homologador,
  data 26/08/2026 e observação “Sem ressalvas funcionais”.
- o YAML foi alinhado aos nomes reais do catálogo Redmine, incluindo os nomes
  abreviados dos campos VT e os nomes completos de H01–H06;
- G5 passou depois da presença da evidência de homologação e dos checks técnicos;
- `homologate` não é guardado por G6;
- G6 guarda somente `deploy` e permanece bloqueado enquanto a Evidência de
  Implantação estiver ausente;
- a transição real Homologação → Pronta para Implantação ocorreu uma única vez.

## Wizard, Redmine e GovFlow

Foram relidos: Área Solicitante, Sistema, Solicitante, Projeto, Tipo, Objetivo,
Benefício, Impacto, Prioridade e Urgência. O defeito que descartava “Impacto percebido”
no POST foi corrigido. Na demanda existente, o valor originalmente informado (`Alto`)
foi registrado em 27/08/2026 por correção transparente, preservando a descrição e
criando o journal real 59032; nenhuma transição foi executada.

Campos opcionais realmente vazios continuam apresentados como ausentes. Nenhum valor
efetivamente preenchido na lista auditada aparece como “Não informado”.

## Validação visual

Na página real `/demands/17000` foram conferidos:

- status Pronta para Implantação e trilha visual até Homologação concluída;
- VT 10/10 e H 6/6;
- oito documentos organizados por etapa;
- Ficha v2 VIGENTE e v1 SUBSTITUÍDA;
- ações Visualizar, Imprimir e Abrir no Redmine;
- evidência TXT em seção separada;
- histórico cronológico e 30 eventos após a correção transparente;
- ausência de ação de homologação/deploy incompatível com o estado atual.

## Qualidade e limitações

Validação final: Ruff sem erros; pytest com **229 aprovados, 1 ignorado e 1 aviso**;
cobertura global **85%**. O `git diff --check` é executado imediatamente antes do
commit e registrado no relatório final.

Limitações conhecidas:

- assinatura digital, antivírus e armazenamento externo não estão integrados;
- a confirmação de upload depende da releitura da API Redmine;
- EA real, identidade corporativa e DevSecOps permanecem fora deste fechamento;
- redação, autoridade signatária, retenção e validade jurídica dos PDFs dependem da SEMA;
- o aviso de depreciação Starlette/httpx permanece não bloqueante.

## Evidências para a reunião

1. issue `#17000` no status Pronta para Implantação;
2. trilha visual do PDS 2.0 e journals cronológicos;
3. Ficha v1 SUBSTITUÍDA e v2 VIGENTE;
4. os outros sete PDFs v1;
5. evidência TXT separada dos documentos;
6. VT01–VT10 e H01–H06 completos;
7. G5 atendido e G6 associado somente ao deploy;
8. abertura do mesmo attachment no GovFlow e no Redmine;
9. saída final de Ruff, pytest, cobertura e `git diff --check`;
10. limitações externas apresentadas sem simulação de integração real.
