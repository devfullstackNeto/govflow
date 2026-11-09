# Identidade institucional

O IdP autentica o usuário. O GovFlow correlaciona a identidade com o Redmine e decide o acesso pelo RBAC, pelo projeto, pela demanda e pela ação. O simulador local permite testar os perfis e mantém seu cookie separado.

```text
Navegador → TLS → proxy autenticador → IdP / LDAP da SEMA
                        │
                        └─ login autenticado + prova privada do proxy
                           → peer permitido → GovFlow → usuário ativo Redmine
                             → memberships e papéis → RBAC → consulta ou comando
```

## Contrato do proxy e sessão

- Em `homologation` e `production`, a configuração exige origem pública HTTPS, Redmine HTTPS, provider `trusted_headers`, CIDRs restritos e segredos distintos para proxy e sessão. Demo e apresentação são recusados na inicialização.
- O proxy remove os cabeçalhos de identidade e prova enviados pelo cliente e injeta `GOVFLOW_IDENTITY_HEADER_LOGIN` e `X-GovFlow-Proxy-Proof` somente após autenticação. O backend verifica o endereço efetivo da conexão, um único valor por cabeçalho e a prova em tempo constante. `X-Forwarded-For`, `X-Forwarded-Host` e `Forwarded` não determinam a origem confiável.
- Em um único host, usar listener loopback isolado. Em hosts distintos, restringir a rede e usar TLS autenticado entre proxy e aplicação. O servidor ASGI deve preservar o peer efetivo com `--no-proxy-headers`. O segredo compartilhado complementa essa fronteira de rede.
- O proxy mantém o Host público. O GovFlow valida Host e origem de operações de escrita contra a origem pública configurada, inclusive após terminação TLS. A sessão usa HMAC, contém login e vencimento, e o cookie institucional é `Secure`, `HttpOnly` e `SameSite=Lax`. TTL padrão de oito horas, limitado a 24 horas na configuração institucional.
- A prova e o login do proxy são exigidos a cada requisição protegida. Um cookie adulterado, expirado ou de outro login recusa a requisição e é limpo. Uma nova requisição pode estabelecer outra sessão se o proxy ainda autenticar o usuário. O logout e a revogação individual são controlados pelo IdP/proxy. A remoção do vínculo ou a inativação no Redmine é aplicada na próxima consulta. A rotação da chave de sessão invalida cookies anteriores.
- Um usuário precisa corresponder a um único registro Redmine ativo e possuir membership com papel mapeado. O mapeamento vem de [identity_role_mapping.yaml](../../configs/sema/identity_role_mapping.yaml). Grupos do diretório precisam refletir os vínculos oficiais aprovados no Redmine. O GovFlow reconsulta os memberships por requisição e não concede um papel padrão.
- A credencial técnica resolve catálogos e usuários. As leituras e escritas de issues usam a identidade representada e confirmam o usuário efetivo em `/users/current.json`. Divergência, falha ou ausência de identificação impede a operação. O Redmine padrão exige conta administradora para a representação. Proteger a chave no cofre, restringir egress e separar homologação de produção. [API REST Redmine](https://www.redmine.org/projects/redmine/wiki/Rest_api/#User-Impersonation) · [Usuário atual](https://www.redmine.org/projects/redmine/wiki/Rest_Users)

## Checklist para SEMA

1. Escolher o proxy/IdP institucional e seu vínculo com LDAP/AD. Registrar callbacks e origens no IdP e definir sessão, revogação e timeout. A SEMA precisa validar esse componente no piloto.
2. Reservar a origem pública e TLS. Bloquear acesso direto à aplicação, aceitar apenas peers exatos ou redes dedicadas, proteger o segundo salto e preservar Host. Configurar stripping e reinjeção de login e prova pelo proxy. Bloquear esses cabeçalhos nos logs do proxy.
3. Definir limitação por origem e identidade no proxy/IdP, timeouts de diretório e teto de tamanho do corpo multipart compatível com a política de evidências. Ensaiar tentativas repetidas e carga com catálogo representativo.
4. Injetar as chaves de sessão, prova e Redmine por cofre. Validar segregação por ambiente, rotação, revogação e procedimento em caso de comprometimento. Executar `govflow validate` antes de habilitar tráfego.
5. Mapear grupos, nomes de login e os nove papéis. Confirmar o retorno de status ativo e memberships pela API, ausência de vínculo, conflito de identidade e perda de acesso após revogação.
6. Verificar que a conta de integração confirma a representação nas leituras e escritas. Se a política SEMA vedar a chave administradora, validar um gateway restrito ou credenciais delegadas por usuário antes do rollout.
7. Usar duas contas em projetos distintos e dados descartáveis para validar listagem, URL direta, PDF, anexos, journals privados e notificações. Validar timeout e bloqueio do acesso direto ao backend. Conferir correlação, retenção e revisão de logs sem registrar headers sensíveis.

A aplicação foi testada com peers, claims e Redmine sintéticos. O LDAP/IdP e o proxy da SEMA ainda dependem de configuração e homologação. [Implantação](../operations/deployment.md) · [Evidências e matriz RBAC](../homologation/etapa-03.md)
