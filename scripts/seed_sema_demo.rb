# frozen_string_literal: true

# Uso no container Redmine:
# bundle exec rails runner /caminho/seed_sema_demo.rb -- /caminho/golden_path.yaml
require "securerandom"
require "yaml"

DEMO_MARKER = "[GOVFLOW_DEMO_SEMA]"
spec = YAML.safe_load(File.read(ARGV.fetch(0))).fetch("spec")

project_spec = spec.fetch("project")
project = Project.find_or_initialize_by(identifier: project_spec.fetch("identifier"))
project.assign_attributes(name: project_spec.fetch("name"), description: "#{DEMO_MARKER} #{project_spec.fetch('description')}", is_public: false)
project.enabled_module_names = project_spec.fetch("modules").select { |name| Redmine::AccessControl.available_project_modules.include?(name.to_sym) }
project.save!

status_names = ["Nova", "Em Triagem", "Em Análise", "Priorizada", "Planejada", "Em Execução", "Em Validação Técnica", "Em Correção", "Em Homologação", "Implantada", "Encerrada"]
statuses = status_names.to_h do |name|
  status = IssueStatus.find_or_initialize_by(name: name)
  status.is_closed = name == "Encerrada"
  status.save!
  [name, status]
end

demand_tracker = Tracker.find_or_initialize_by(name: "Demanda")
demand_tracker.default_status = statuses.fetch("Nova")
demand_tracker.save!
task_tracker = Tracker.find_or_initialize_by(name: "Tarefa")
task_tracker.default_status = statuses.fetch("Nova")
task_tracker.save!
project.trackers = (project.trackers + [demand_tracker, task_tracker]).uniq

checklist_fields = {
  "VT01 Requisitos implementados" => "Conforme",
  "VT02 Critérios técnicos atendidos" => "Conforme",
  "VT03 Testes executados" => "Conforme",
  "VT04 Evidências anexadas" => "Conforme",
  "VT05 Defeitos críticos" => "Não",
  "VT06 Documentação atualizada" => "Conforme",
  "VT07 Rastreabilidade preservada" => "Conforme",
  "VT08 Segurança avaliada" => "Conforme",
  "VT09 RNFs avaliados" => "Conforme",
  "VT10 Pendências registradas" => "Conforme",
  "H01 Funcionalidade conferida" => "Conforme",
  "H02 Critérios funcionais atendidos" => "Conforme",
  "H03 Comportamento esperado" => "Conforme",
  "H04 Evidências analisadas" => "Conforme",
  "H05 Pendências conhecidas" => "Registradas",
  "H06 Aceite da área" => "Conforme"
}
custom_fields = checklist_fields.keys.to_h do |name|
  field = IssueCustomField.find_or_initialize_by(name: name)
  field.assign_attributes(field_format: "list", possible_values: ["Pendente", "Conforme", "Não", "Registradas"], is_required: false, visible: true, editable: true)
  field.project_ids = (field.project_ids + [project.id]).uniq
  field.tracker_ids = (field.tracker_ids + [demand_tracker.id]).uniq
  field.save!
  [name, field]
end

permissions = %i[view_issues add_issues edit_issues add_issue_notes manage_issue_relations]
roles = spec.fetch("users").map { |item| item.fetch("role") }.uniq.to_h do |name|
  role = Role.find_or_initialize_by(name: name)
  role.assignable = true
  role.permissions = permissions
  role.save!
  [name, role]
end

users = spec.fetch("users").to_h do |item|
  user = User.find_or_initialize_by(login: item.fetch("login"))
  user.firstname = item.fetch("firstname")
  user.lastname = item.fetch("lastname")
  user.mail = "#{item.fetch('login')}@demo.invalid"
  if user.new_record?
    password = "Demo!#{SecureRandom.hex(18)}"
    user.password = password
    user.password_confirmation = password
    user.status = User::STATUS_ACTIVE
  end
  user.save!
  member = Member.find_or_initialize_by(project: project, user: user)
  member.roles = [roles.fetch(item.fetch("role"))]
  member.save!
  [item.fetch("login"), user]
end

[demand_tracker, task_tracker].each do |tracker|
  roles.each_value do |role|
    status_names.each_cons(2) do |old_name, new_name|
      WorkflowTransition.find_or_create_by!(tracker: tracker, role: role, old_status: statuses.fetch(old_name), new_status: statuses.fetch(new_name))
    end
    [["Em Validação Técnica", "Em Correção"], ["Em Correção", "Em Execução"]].each do |old_name, new_name|
      WorkflowTransition.find_or_create_by!(tracker: tracker, role: role, old_status: statuses.fetch(old_name), new_status: statuses.fetch(new_name))
    end
  end
end

version_spec = spec.fetch("version")
version = Version.find_or_initialize_by(project: project, name: version_spec.fetch("name"))
version.status = version_spec.fetch("status")
version.save!
priority = ->(name) { IssuePriority.find_by(name: name) || IssuePriority.default || IssuePriority.first }
admin = User.active.where(admin: true).first || users.values.first

demands = spec.fetch("demands").to_h do |item|
  key = item.fetch("key")
  issue = Issue.find_or_initialize_by(project: project, tracker: demand_tracker, subject: "#{DEMO_MARKER} #{key} — #{item.fetch('subject')}")
  fresh = issue.new_record?
  issue.assign_attributes(author: admin, priority: priority.call(item.fetch("priority")), assigned_to: users.fetch(item.fetch("assignee")), fixed_version: version, description: item["description"] || "#{DEMO_MARKER} Dado fictício para demonstração institucional.")
  issue.status = fresh && key == "DEM-SGLA-001" ? statuses.fetch("Nova") : statuses.fetch(item.fetch("status"))
  issue.save!
  if fresh && key == "DEM-SGLA-001"
    history = [
      ["Em Triagem", "demo.bruno.lima", "Triagem concluída."], ["Em Análise", "demo.carla.mendes", "Análise técnica concluída."],
      ["Priorizada", "demo.daniel.rocha", "Prioridade alta aprovada."], ["Planejada", "demo.isabella.martins", "Incluída na Sprint Demonstração SEMA."],
      ["Em Execução", "demo.eduardo.alves", "Execução iniciada."], ["Em Validação Técnica", "demo.fernanda.costa", "Evidência de demonstração: testes e checklist anexados."],
      ["Em Correção", "demo.eduardo.alves", "Filtro por unidade não mantém seleção após atualização."], ["Em Execução", "demo.eduardo.alves", "Correção implementada."],
      ["Em Validação Técnica", "demo.fernanda.costa", "Nova validação aprovada."], ["Em Homologação", "demo.gabriela.santos", "Evidência de demonstração: aceite funcional."],
      ["Implantada", "demo.isabella.martins", "Implantação demonstrativa registrada."], ["Encerrada", "demo.isabella.martins", "Ciclo fictício encerrado."]
    ]
    history.each do |status_name, login, note|
      issue.init_journal(users.fetch(login), note)
      issue.status = statuses.fetch(status_name)
      issue.assigned_to = users.fetch(login)
      issue.save!
    end
  end
  [key, issue]
end

parent = demands.fetch("DEM-SGLA-001")
parent.custom_field_values = checklist_fields.to_h { |name, value| [custom_fields.fetch(name).id.to_s, value] }
parent.save!
spec.fetch("tasks").each do |item|
  issue = Issue.find_or_initialize_by(project: project, tracker: task_tracker, subject: "#{DEMO_MARKER} #{item.fetch('key')} — #{item.fetch('subject')}")
  issue.assign_attributes(parent: parent, author: admin, assigned_to: users.fetch(item.fetch("assignee")), priority: priority.call("Normal"), status: statuses.fetch(item.fetch("status")), fixed_version: version, done_ratio: 100, description: "#{DEMO_MARKER} Tarefa vinculada à demanda DEM-SGLA-001. Evidência de demonstração.")
  issue.save!
end

engineering = spec.fetch("engineering")
engineering_text = engineering.fetch("artifacts").map { |a| "#{a.fetch('id')} [#{a.fetch('kind')}]: #{a.fetch('text')}#{a['task'] ? " -> #{a['task']}" : ''}" }.join("\n")
parent.init_journal(admin, "#{DEMO_MARKER} POC — Provider EA de demonstração\nPacote: #{engineering.fetch('package')}\n#{engineering_text}") if parent.journals.none? { |j| j.notes.to_s.include?("Provider EA de demonstração") }
parent.save!

puts "PROJECT_ID=#{project.id}"
puts "MAIN_DEMAND_ID=#{parent.id}"
puts "DEMANDS=#{demands.size}"
puts "TASKS=#{spec.fetch('tasks').size}"
puts "IDEMPOTENT=true"
