# frozen_string_literal: true

# Validação read-only das personas do projeto piloto.
project = Project.find_by!(identifier: "sema-governanca-demandas-piloto")
tracker = Tracker.find_by!(name: "Demanda")
statuses = IssueStatus.all.index_by(&:name)

personas = {
  "Demandante" => ["piloto_demandante", "Demandante"],
  "Gestor do Negócio" => ["piloto_gestor", "Gerente"],
  "Analista CSTI" => ["piloto_analista", "Analista Técnico"],
  "Executor / Fábrica" => ["piloto_executor", "Executor e Fábrica"],
  "Validador Técnico" => ["piloto_validador", "Validador Técnico"],
  "Homologador" => ["piloto_homologador", "Homologador"],
  "Fiscal" => ["piloto_fiscal", "Fiscal"],
}

personas.each do |persona, (login, role_name)|
  user = User.find_by!(login: login)
  membership = Member.find_by!(project: project, user: user)
  raise "Membership ausente para #{login}" unless membership.roles.map(&:name).include?(role_name)

  puts "PERSONA=#{persona}|LOGIN=#{login}|ROLE=#{role_name}|MEMBERSHIP=PASS"
end

checks = [
  ["piloto_demandante", "Nova", "Em Triagem", false],
  ["piloto_demandante", "Em Validação Técnica", "Em Homologação", false],
  ["piloto_analista", "Em Triagem", "Em Análise", true],
  ["piloto_analista", "Em Homologação", "Pronta para Implantação", false],
  ["piloto_executor", "Planejada", "Em Execução", true],
  ["piloto_executor", "Em Homologação", "Pronta para Implantação", false],
  ["piloto_validador", "Em Validação Técnica", "Em Homologação", true],
  ["piloto_homologador", "Em Homologação", "Pronta para Implantação", true],
  ["piloto_homologador", "Planejada", "Em Execução", false],
  ["piloto_fiscal", "Implantada", "Em Recebimento", true],
  ["piloto_fiscal", "Em Recebimento", "Encerrada", true],
  ["piloto_fiscal", "Planejada", "Em Execução", false],
]

checks.each do |login, current_name, target_name, expected|
  user = User.find_by!(login: login)
  membership = Member.find_by!(project: project, user: user)
  allowed = WorkflowTransition.exists?(
    tracker: tracker,
    role_id: membership.role_ids,
    old_status: statuses.fetch(current_name),
    new_status: statuses.fetch(target_name),
  )
  raise "RBAC divergente: #{login} #{current_name} -> #{target_name}" unless allowed == expected

  puts "RBAC=#{login}|#{current_name}->#{target_name}|#{allowed ? 'ALLOW' : 'DENY'}|PASS"
end

admin = User.find_by!(login: "admin")
raise "Administrador global ausente" unless admin.admin?

puts "PERSONA=Administrador|LOGIN=admin|ROLE=administrador-global|MEMBERSHIP=PASS"
puts "PERSONA=Governança / CPQSI|LOGIN=admin|ROLE=administrador-global|MAPPING=LIMITATION"
puts "RC1_PERSONA_VALIDATION=PASS"
