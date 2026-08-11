# frozen_string_literal: true

# Run with: bundle exec rails runner run_sprint_2_8_validation.rb -- <five issue IDs>
project = Project.find_by!(identifier: "sema-governanca-demandas-piloto")
tracker = Tracker.find_by!(name: "Demanda")
ids = ARGV.map(&:to_i)
raise "São esperadas cinco issues" unless ids.size == 5

issues = ids.map { |id| Issue.find(id) }
raise "Todas as issues devem pertencer ao projeto piloto" unless issues.all? { |issue| issue.project == project && issue.tracker == tracker }

statuses = IssueStatus.all.index_by(&:name)

def transition!(issue, user, old_status, new_status, note)
  issue.reload
  raise "Status inesperado em ##{issue.id}" unless issue.status_id == old_status.id
  allowed = issue.new_statuses_allowed_to(user).map(&:id)
  raise "Transição bloqueada: #{old_status.name} → #{new_status.name} para #{user.login}" unless allowed.include?(new_status.id)

  issue.init_journal(user, note)
  issue.status = new_status
  issue.save!
end

def complete_checklist!(issue, prefix, reviewer, note)
  issue.custom_field_values.each do |value|
    name = value.custom_field.name
    value.value = "Conforme" if name.match?(/^#{prefix}\d{2} /)
    value.value = reviewer.login if name == "#{prefix} Responsável"
    value.value = Date.current if name == "#{prefix} Data"
    value.value = note if name == "#{prefix} Observações"
  end
  issue.save!
end

triage = User.find_by!(login: "piloto_triagem")
analyst = User.find_by!(login: "piloto_analista")
manager = User.find_by!(login: "piloto_gestor")
executor = User.find_by!(login: "piloto_executor")
validator = User.find_by!(login: "piloto_validador")
homologator = User.find_by!(login: "piloto_homologador")

full = [
  [triage, "Nova", "Em Triagem"], [analyst, "Em Triagem", "Em Análise"],
  [manager, "Em Análise", "Priorizada"], [manager, "Priorizada", "Planejada"],
  [executor, "Planejada", "Em Execução"], [executor, "Em Execução", "Em Validação Técnica"],
  [validator, "Em Validação Técnica", "Em Homologação"], [homologator, "Em Homologação", "Implantada"],
  [manager, "Implantada", "Encerrada"],
]

[issues[0], issues[1]].each_with_index do |issue, index|
  steps = full.dup
  if index == 1
    steps.insert(6, [validator, "Em Validação Técnica", "Em Correção"])
    steps.insert(7, [executor, "Em Correção", "Em Execução"])
    steps.insert(8, [executor, "Em Execução", "Em Validação Técnica"])
  end
  steps.each do |user, old_name, new_name|
    complete_checklist!(issue, "VT", validator, "Revisão técnica concluída.") if old_name == "Em Validação Técnica" && new_name == "Em Homologação"
    complete_checklist!(issue, "H", homologator, "Homologação concluída.") if old_name == "Em Homologação" && new_name == "Implantada"
    transition!(issue, user, statuses.fetch(old_name), statuses.fetch(new_name), "S2.8: #{old_name} → #{new_name}")
  end
end

transition!(issues[2], triage, statuses.fetch("Nova"), statuses.fetch("Em Triagem"), "S2.8: triagem iniciada")
transition!(issues[2], triage, statuses.fetch("Em Triagem"), statuses.fetch("Rejeitada"), "S2.8: rejeitada. Justificativa: fora do escopo do piloto.")

[[triage, "Nova", "Em Triagem"], [analyst, "Em Triagem", "Em Análise"], [manager, "Em Análise", "Priorizada"], [manager, "Priorizada", "Planejada"], [manager, "Planejada", "Cancelada"]].each do |user, old_name, new_name|
  transition!(issues[3], user, statuses.fetch(old_name), statuses.fetch(new_name), "S2.8: #{old_name} → #{new_name}. Cancelamento: prioridade institucional revista.")
end

forbidden = issues[4]
blocked = forbidden.new_statuses_allowed_to(User.find_by!(login: "piloto_demandante")).map(&:id).exclude?(statuses.fetch("Encerrada").id)
raise "Segregação de funções falhou" unless blocked

puts "DEMO01=#{issues[0].reload.status.name}:journals=#{issues[0].journals.count}"
puts "DEMO02=#{issues[1].reload.status.name}:journals=#{issues[1].journals.count}"
puts "DEMO03=#{issues[2].reload.status.name}:journals=#{issues[2].journals.count}"
puts "DEMO04=#{issues[3].reload.status.name}:journals=#{issues[3].journals.count}"
puts "DEMO05=RBAC_BLOCKED"
