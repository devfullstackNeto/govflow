# frozen_string_literal: true

# Usage: bundle exec rails runner /tmp/apply_redmine_pds20_pilot.rb -- /tmp/pds20.yaml
require "yaml"

spec = YAML.safe_load(File.read(ARGV.fetch(0))).fetch("spec")
project = Project.find_by!(identifier: spec.fetch("project_identifier"))
statuses = spec.fetch("statuses").to_h do |item|
  status = IssueStatus.find_or_initialize_by(name: item.fetch("name"))
  status.is_closed = item.fetch("is_closed")
  status.save!
  [status.name, status]
end

trackers = spec.fetch("trackers").map do |name|
  tracker = Tracker.find_or_initialize_by(name: name)
  tracker.default_status ||= statuses.fetch("Nova")
  tracker.save!
  tracker
end
project.trackers = (project.trackers + trackers).uniq
project.save!

primary_tracker = Tracker.find_by!(name: spec.fetch("primary_tracker"))
spec.fetch("fields").each do |item|
  field = IssueCustomField.find_or_initialize_by(name: item.fetch("name"))
  field.assign_attributes(
    field_format: item.fetch("field_format"),
    possible_values: item.fetch("possible_values", []),
    is_for_all: false,
    visible: true,
    editable: true,
  )
  field.project_ids = (field.project_ids + [project.id]).uniq
  field.tracker_ids = (field.tracker_ids + [primary_tracker.id]).uniq
  field.save!
end

role_names = (spec.fetch("role_mapping").values + spec.fetch("workflow").keys).uniq
roles = role_names.map { |name| Role.find_by!(name: name) }
spec.fetch("role_permissions", {}).each do |name, permissions|
  role = Role.find_by!(name: name)
  role.permissions = (role.permissions + permissions.map(&:to_sym)).uniq
  role.save!
end
WorkflowTransition.where(tracker: primary_tracker, role_id: roles.map(&:id)).delete_all
spec.fetch("workflow").each do |role_name, transitions|
  role = Role.find_by!(name: role_name)
  transitions.each do |old_name, new_name|
    WorkflowTransition.create!(
      tracker: primary_tracker,
      role: role,
      old_status: statuses.fetch(old_name),
      new_status: statuses.fetch(new_name),
    )
  end
end

puts "PROJECT_ID=#{project.id}"
puts "TRACKER_ID=#{primary_tracker.id}"
puts "STATUSES=#{statuses.size}"
puts "TRACKERS=#{trackers.size}"
puts "WORKFLOW_TRANSITIONS=#{WorkflowTransition.where(tracker: primary_tracker).count}"
puts "IDEMPOTENT=true"
