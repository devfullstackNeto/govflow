# frozen_string_literal: true

# Exige: CONFIRM_SEMA_DEMO_RESET=sema-governanca-desenvolvimento
identifier = "sema-governanca-desenvolvimento"
abort "Confirmação ausente. Defina CONFIRM_SEMA_DEMO_RESET=#{identifier}." unless ENV["CONFIRM_SEMA_DEMO_RESET"] == identifier

project = Project.find_by(identifier: identifier)
abort "Projeto de demonstração não encontrado." unless project
abort "Projeto não possui o marcador GovFlow demo; reset recusado." unless project.description.to_s.include?("[GOVFLOW_DEMO_SEMA]")

project.destroy!
User.where("login LIKE ?", "demo.%").where("mail LIKE ?", "%@demo.invalid").find_each do |user|
  user.destroy! unless user.memberships.exists?
end
puts "RESET_SEMA_DEMO=OK"
puts "Somente o projeto marcado #{identifier} e usuários demo sem outros vínculos foram removidos."
