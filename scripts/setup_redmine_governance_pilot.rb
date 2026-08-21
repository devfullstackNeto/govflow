# frozen_string_literal: true

# Run with: bundle exec rails runner scripts/setup_redmine_governance_pilot.rb -- config.yaml
require "securerandom"
require "yaml"

config_path = ARGV.fetch(0)
config = YAML.safe_load(File.read(config_path))
spec = config.fetch("spec")

project_spec = spec.fetch("project")
project = Project.find_or_initialize_by(identifier: project_spec.fetch("identifier"))
project.assign_attributes(
  name: project_spec.fetch("name"),
  description: project_spec.fetch("description"),
  is_public: project_spec.fetch("is_public"),
)
project.enabled_module_names = project_spec.fetch("modules")
project.save!

statuses = spec.fetch("statuses").to_h do |item|
  status = IssueStatus.find_or_initialize_by(name: item.fetch("name"))
  status.is_closed = item.fetch("is_closed")
  status.save!
  [status.name, status]
end

tracker_spec = spec.fetch("tracker")
tracker = Tracker.find_or_initialize_by(name: tracker_spec.fetch("name"))
tracker.description = tracker_spec.fetch("description")
tracker.default_status = statuses.fetch("Nova")
tracker.save!
project.trackers = [tracker]

roles = spec.fetch("roles").to_h do |name, permissions|
  role = Role.find_or_initialize_by(name: name)
  role.assignable = true
  role.permissions = permissions.map(&:to_sym)
  role.save!
  [name, role]
end
roles["Gerente"] = Role.find_by!(name: "Gerente")

WorkflowTransition.where(tracker_id: tracker.id, role_id: roles.values.map(&:id)).delete_all
spec.fetch("workflow").each do |role_name, transitions|
  role = roles.fetch(role_name)
  transitions.each do |old_name, new_name|
    WorkflowTransition.create!(
      tracker: tracker,
      role: role,
      old_status: statuses.fetch(old_name),
      new_status: statuses.fetch(new_name),
    )
  end
end

fields = spec.fetch("custom_fields").to_h do |field_spec|
  field = IssueCustomField.find_or_initialize_by(name: field_spec.fetch("name"))
  field.assign_attributes(
    field_format: field_spec.fetch("field_format"),
    possible_values: field_spec.fetch("possible_values", []),
    is_required: false,
    is_for_all: false,
    visible: true,
    editable: true,
  )
  field.project_ids = [project.id]
  field.tracker_ids = [tracker.id]
  field.save!
  [field.name, field]
end

version_spec = spec.fetch("agile").fetch("version")
version = Version.find_or_initialize_by(project: project, name: version_spec.fetch("name"))
version.status = version_spec.fetch("status")
version.save!

spec.fetch("pilot_users").each do |user_spec|
  login = user_spec.fetch("login")
  user = User.find_or_initialize_by(login: login)
  if user.new_record?
    user.firstname = "Piloto"
    user.lastname = user_spec.fetch("role")
    user.mail = "#{login}@example.invalid"
    user.password = "Aa1!#{SecureRandom.hex(20)}"
    user.password_confirmation = user.password
    user.status = User::STATUS_ACTIVE
    user.save!
  end
  Member.find_or_initialize_by(project: project, user: user).tap do |membership|
    membership.roles = [roles.fetch(user_spec.fetch("role"))]
    membership.save!
  end
end

admin = User.find_by!(login: "admin")
issue = Issue.find_or_initialize_by(
  project: project,
  subject: "[Piloto] Solicitação de painel de acompanhamento de demandas",
)
issue.assign_attributes(
  tracker: tracker,
  status: statuses.fetch("Nova"),
  priority: IssuePriority.default || IssuePriority.first,
  author: admin,
  fixed_version: version,
  description: "Demanda de evidência para validar o ciclo institucional do piloto.",
)
issue.custom_field_values = {
  fields.fetch("Área Solicitante").id.to_s => "SEMA",
  fields.fetch("Solicitante").id.to_s => "Equipe Piloto",
  fields.fetch("Sistema").id.to_s => "GovFlow",
  fields.fetch("Objetivo").id.to_s => "Demonstrar acompanhamento ponta a ponta.",
}
issue.save!

puts "PROJECT_ID=#{project.id}"
puts "TRACKER_ID=#{tracker.id}"
puts "ISSUE_ID=#{issue.id}"
puts "WORKFLOW_TRANSITIONS=#{WorkflowTransition.where(tracker_id: tracker.id).count}"
