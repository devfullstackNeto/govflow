# Registro de validação — GovFlow 1.0.0

Data: 27/11/2026, America/Cuiaba. Ambiente isolado Windows/Python 3.13.1.

| Verificação | Resultado e escopo |
| --- | --- |
| Suíte automatizada | 479 aprovados, zero falhas e quatro ignorados; cobertura combinada 85%; dois avisos. |
| Escrita institucional | Quatro integrações opt-in desativadas. Sem execução contra Redmine, LDAP, EA ou SMTP institucionais. |
| Regressão focal após identificação visual | 12 aprovados, zero falhas; um aviso de depreciação. |
| Ruff | Aprovado, sem cache. |
| Dependências instaladas | `pip check` sem conflitos declarados. |
| Auditoria de dependências | Sem avisos conhecidos nos pacotes consultados; pacote local GovFlow ignorado pelo serviço. Consulta datada; não cobre SO, Redmine ou EA. |
| Build | Wheel Python 1.0.0 e ZIP de instalação com políticas externas e manifesto gerados. |
| Instalação da wheel | Instalação em diretório isolado, reutilizando dependências auditadas. Importação confirmada da wheel instalada, versão 1.0.0 e 24 verificações de configuração aprovadas. Não equivale a provisão integral de novo SO. |
| ZIP de instalação | CRC e hashes do manifesto conferidos, incluindo a wheel e as políticas YAML. |
| Auditoria de publicação | Arquivos atuais e objetos de commits a enviar examinados. Arquivo real de ambiente excluído. Ocorrências literais identificadas como exemplos/fixtures; scripts SQL são ferramentas de manutenção, não dumps. Sem segredo real identificado no conjunto a publicar. |
| Deploy automático | Configuração Git Vercel desativada em `vercel.json`; CI contém somente verificações de qualidade. Sem execução de implantação institucional. |

Os cenários funcionais e de segurança usam identidades sintéticas e transportes
controlados. Os resultados de 09/11 e 17/11 preservam data e escopo nos registros
técnicos anteriores; o resultado de entrega acima valida o conjunto atual.
Os logs brutos permanecem no acervo técnico protegido e não integram os artefatos.

A instalação institucional requer configuração de infraestrutura, identidade,
PDS/Redmine, Agent EA e comunicação, seguida de validação no destino e decisão de
liberação. A release formaliza disponibilização de software, não aceite
administrativo nem operação produtiva já iniciada.
