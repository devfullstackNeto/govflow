# Entrega e implantação — GovFlow 1.0.0

## Escopo e referência

A entrega técnica disponibiliza o código, a documentação e a distribuição de
instalação da versão 1.0.0. O Redmine conserva issues, journals e anexos oficiais;
o GovFlow mantém estado auxiliar de notificações, fila, reservas e rascunhos.
Esta versão não realiza deploy automaticamente, não configura o LDAP e não migra
o banco institucional durante a instalação.

## Preparação do host

Utilizar Linux gerenciado compatível com Python 3.13 ou superior; separar
homologação e produção e preservar o Redmine legado. As reservas de engenharia
anteriores são 2 vCPU/4 GiB e 40 GiB, com recomendação preliminar de 4 vCPU/8 GiB e
60 GiB para sistema/logs, mais volume local medido para o estado auxiliar. Não são
mínimos homologados de fabricante ou capacidade garantida. Web e worker compartilham
o mesmo host e disco local. Múltiplos hosts para SQLite não são suportados.

## Instalar a distribuição

1. Verificar SHA-256 do ZIP e o manifesto interno. Extrair em diretório restrito.
2. Criar virtualenv com Python compatível e instalar a wheel da mesma release.
   Na ausência da wheel, instalar a raiz com `python -m pip install .` conforme
   política de dependências da instituição. As bibliotecas precisam estar
   disponíveis no índice/repositório autorizado ou em wheelhouse previamente
   preparado. A distribuição não é anunciada como instalador offline completo.
3. Conservar `configs/` na raiz extraída. Definir essa raiz como diretório de
   trabalho dos serviços. A wheel não incorpora automaticamente as políticas.
4. Definir caminhos persistentes absolutos e ACL para a conta de serviço. Injetar
   segredos pelo cofre, sem copiar `.env` para Git, imagens ou diretórios públicos.
5. Em homologação/produção, definir origem HTTPS, demo/apresentação desativados,
   proxy confiável com CIDRs restritos, prova e segredo de sessão distintos e URL
   Redmine HTTPS. Conferir o provider `trusted_headers` e o stripping de headers.
6. Executar `govflow validate`, `govflow doctor` e `govflow version` no destino.
   Iniciar o portal por `govflow web` atrás do proxy. O comando usa loopback.
7. Supervisionar separadamente `govflow monitor --poll-seconds 30`, com a mesma
   configuração e diretório de trabalho. Aprovar a política antes de ativar.

O Dockerfile serve como base de empacotamento e inclui políticas. A imagem final,
o bind de rede e os volumes devem ser construídos e validados no pipeline escolhido;
esta entrega não afirma teste de imagem Docker no ambiente institucional.

## Integrações e PDS

Homologar usuários ativos, memberships, papéis, autoria e privacidade no Redmine.
Reconciliar estados, transições e gates com o PDS oficial v2.0 e os plugins
aprovados. O LDAP integra-se pelo IdP/proxy externo; não há bind LDAP nativo.
O EA exige Windows, licença, Agent, modelo e contexto COM autorizados. Os contratos
HTTP implementados não substituem a prova com o Agent real. O relay SMTP requer
certificado, remetente, domínio e caixa controlada antes da ativação do envio.

## Estado local e migrations

Os inicializadores do monitor e das reservas conservam schemas SQLite locais e
evolução aditiva. Não há migration institucional Redmine automaticamente executada
pelo portal. Scripts administrativos SQL no acervo são ferramentas separadas:
nunca executá-los contra produção sem plano, backup e autorização específicos.

## Validação e liberação

Conferir sondas live, ready e worker, jornada PDS, casos de acesso permitido e
negado, revogação, comunicação e consultas completas. Medir capacidade no volume
real e ensaiar restauração isolada. Registrar versão, configuração e resultados
antes de abrir tráfego. A suite local aprovada não é aceite institucional.

## Backup, rollback e sustentação

Preservar o estado antes de cada mudança. Parar escritores para ponto comum e
usar `govflow backup-local DESTINO_NOVO --writers-stopped`. Restaurar com
`govflow restore-local BACKUP DESTINO_NOVO`, mantendo worker/SMTP parados até
reconciliar comandos e mensagens posteriores ao ponto. Banco/anexos Redmine e
repositório EA possuem backup próprio. No rollback, reimplantar a referência e
configuração compatíveis; não reverter dados Redmine automaticamente. Aprovar RPO,
RTO, retenção e escalonamento de incidentes. Ver o runbook de backup e do monitor.

## Build e integridade

`python scripts/build_release.py` produz wheel e ZIP com políticas e manifesto.
O build exige Hatchling e dependências de build instalados. Segredos, ambientes
virtuais, dumps e arquivos operacionais não compõem os artefatos. A auditoria de
dependências tem data e escopo e deve integrar a manutenção contínua.
