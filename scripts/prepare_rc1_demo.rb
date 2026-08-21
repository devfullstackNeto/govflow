# frozen_string_literal: true

# Uso: bundle exec rails runner prepare_rc1_demo.rb -- [--apply]
apply = ARGV.include?("--apply")
project = Project.find_by!(identifier: "sema-governanca-demandas-piloto")
tracker = Tracker.find_by!(name: "Demanda")
admin = User.find_by!(login: "admin")
priority = IssuePriority.default || IssuePriority.first

dataset = {
  "[DEMO] RC1 — Demanda nova" => "Nova",
  "[DEMO] RC1 — Demanda em análise" => "Em Análise",
  "[DEMO] RC1 — Demanda em execução" => "Em Execução",
  "[DEMO] RC1 — Demanda bloqueada" => "Bloqueada",
  "[DEMO] RC1 — Demanda em homologação" => "Em Homologação",
  "[DEMO] RC1 — Demanda encerrada" => "Encerrada",
}

missing = dataset.reject { |subject, _status| Issue.exists?(project: project, subject: subject) }
puts "ENVIRONMENT=local-homologacao"
puts "PROJECT=#{project.identifier}"
puts "REDMINE=OK"
puts "CATALOG=#{Tracker.count}:#{IssueStatus.count}:#{IssueCustomField.count}"
puts "WORKFLOW=#{WorkflowTransition.where(tracker: tracker).count}"
puts "PLAN_CREATE=#{missing.size}"

unless apply
  missing.each { |subject, status| puts "PLAN=#{subject}|#{status}" }
  puts "APPLY=false"
  exit
end

missing.each do |subject, status_name|
  Issue.create!(
    project: project,
    tracker: tracker,
    status: IssueStatus.find_by!(name: status_name),
    priority: priority,
    author: admin,
    subject: subject,
    description: "Dado controlado e não sensível para apresentação da RC1.",
  )
end

puts "CREATED=#{missing.size}"
puts "DEMO_TOTAL=#{Issue.where(project: project).where('subject LIKE ?', '[DEMO]%').count}"
puts "NON_DEMO_DELETED=0"
puts "APPLY=true"
