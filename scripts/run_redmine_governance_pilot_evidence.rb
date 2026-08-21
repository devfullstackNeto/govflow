# frozen_string_literal: true

project = Project.find_by!(identifier: "sema-governanca-demandas-piloto")
issue = Issue.find_or_initialize_by(
  project: project,
  subject: "[Piloto] Evidência detalhada do workflow institucional",
)
statuses = IssueStatus.where(
  name: [
    "Nova", "Em Triagem", "Em Análise", "Priorizada", "Planejada", "Em Execução",
    "Em Validação Técnica", "Em Homologação", "Implantada", "Encerrada", "Em Correção",
  ],
).index_by(&:name)

if issue.new_record?
  issue.assign_attributes(
    tracker: Tracker.find_by!(name: "Demanda"),
    status: statuses.fetch("Nova"),
    priority: IssuePriority.default || IssuePriority.first,
    author: User.find_by!(login: "admin"),
    description: "Evidência detalhada das transições institucionais do piloto.",
  )
  issue.save!
  issue.reload
end

forbidden_user = User.find_by!(login: "piloto_executor")
forbidden_status = statuses.fetch("Em Execução")
if issue.new_statuses_allowed_to(forbidden_user).map(&:id).include?(forbidden_status.id)
  raise "Transição proibida Nova → Em Execução foi liberada indevidamente"
end

steps = [
  ["piloto_triagem", "Nova", "Em Triagem"],
  ["piloto_analista", "Em Triagem", "Em Análise"],
  ["piloto_gestor", "Em Análise", "Priorizada"],
  ["piloto_gestor", "Priorizada", "Planejada"],
  ["piloto_executor", "Planejada", "Em Execução"],
  ["piloto_executor", "Em Execução", "Em Validação Técnica"],
  ["piloto_validador", "Em Validação Técnica", "Em Correção"],
  ["piloto_executor", "Em Correção", "Em Execução"],
  ["piloto_executor", "Em Execução", "Em Validação Técnica"],
  ["piloto_validador", "Em Validação Técnica", "Em Homologação"],
  ["piloto_homologador", "Em Homologação", "Implantada"],
  ["piloto_gestor", "Implantada", "Encerrada"],
]

steps.each do |login, old_name, new_name|
  issue.reload
  user = User.find_by!(login: login)
  old_status = statuses.fetch(old_name)
  new_status = statuses.fetch(new_name)
  raise "Status atual inesperado: #{issue.status.name}" unless issue.status_id == old_status.id
  unless issue.new_statuses_allowed_to(user).map(&:id).include?(new_status.id)
    raise "Transição não autorizada: #{old_name} → #{new_name} para #{login}"
  end

  issue.init_journal(user, "Evidência piloto: #{old_name} → #{new_name}.")
  issue.status = new_status
  issue.save!
  issue.reload
end

puts "ISSUE_ID=#{issue.id}"
puts "FINAL_STATUS=#{issue.status.name}"
puts "JOURNALS=#{issue.journals.count}"
puts "FORBIDDEN_TRANSITION=BLOCKED"
