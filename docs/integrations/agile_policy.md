# Política institucional Redmine Agile

## Princípio

O PDS 2.0 governa o ciclo institucional da demanda. Agile apoia a execução. Sprint e backlog
não substituem priorização, gates, homologação, implantação ou recebimento.

```text
Demanda PDS → Planejamento → Execução (Sprint/História/Tarefas/Defeitos)
            → Validação → Homologação → Implantação → Recebimento → Encerramento
```

## Política declarativa

A fonte é `configs/sema/agile_eligibility.yaml`:

| Categoria | Natureza | Recomendação |
|---|---|---|
| A | Desenvolvimento de Software | Candidato recomendado |
| B | Sustentação/Evolução | Avaliação humana |
| C | Gestão/Administrativo | Não recomendado |
| D | Histórico/Arquivado | Não habilitar |
| E | Outros | Decisão específica |

Salvaguardas: nunca habilitar automaticamente, exigir classificação humana e preservar
módulos já habilitados.

## Projetos confirmados e candidatos

Confirmados como já habilitados no inventário da Sprint 2:

- `pds`;
- `projeto-sema`;
- `sema-governanca-demandas-piloto`.

Lista inicial de candidatos: os projetos classificados humanamente como categoria A. Os de
categoria B formam lista de avaliação, não de ativação. Como o catálogo Redmine não possui
um atributo institucional confiável para inferir A–E, nenhum dos outros 175 projetos foi
classificado automaticamente pelo nome. O relatório de candidatos deverá ser aprovado pelo
dono de cada projeto e pela governança antes de alteração administrativa.

## Project 360

Quando o módulo Agile aparece em `enabled_modules`, o Project 360 informa “Agile habilitado”
e mantém o board como fonte no Redmine. Sem o módulo, a seção não afirma compatibilidade. O
GovFlow não recria o board.
