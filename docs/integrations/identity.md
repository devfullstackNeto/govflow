# Identidade institucional

## Separação de responsabilidades

Identidade responde “quem é o usuário”; autorização responde “o que ele pode fazer”. O
`AuthorizationService` é a política de autorização atual. O Role Simulator é somente uma
ferramenta visual de demonstração e não é autenticação.

Fluxo projetado:

```text
AD/LDAP/SSO SEMA → identidade autenticada → usuário Redmine/grupos/memberships
                → papel institucional GovFlow → AuthorizationService → recurso/ação
```

## Estado atual

- Role Simulator: disponível apenas com `GOVFLOW_DEMO_MODE=true`.
- Cookie demo: `HttpOnly`, `SameSite=Lax`, duração de 8 horas e `Secure` sob HTTPS.
- Administração: validada no backend para o papel Administrador.
- Identidade corporativa: **NÃO CONFIGURADA / PENDÊNCIA EXTERNA**.

Sem um IdP fornecido pela SEMA, o GovFlow não pode afirmar autenticação institucional nem
mapear grupos reais. `GOVFLOW_DEMO_MODE=false` é obrigatório em produção. Até o adaptador de
identidade existir, a aplicação deve permanecer em ambiente controlado, não exposta como
serviço de produção autenticado.

## Contrato futuro do adapter

O adapter deverá entregar identificador imutável, nome de exibição, grupos, e-mail quando
autorizado e claims assinadas. O mapeamento declarativo converterá grupos/memberships em
papéis GovFlow. Ausência de claim deve negar por padrão; acesso direto por URL passa pela
mesma autorização das ações visuais.

## Checklist SEMA

1. Definir tecnologia oficial (OIDC/SAML/LDAP), endpoints e responsáveis.
2. Registrar GovFlow como cliente e definir URLs de callback.
3. Definir grupos institucionais e mapeamento para os nove papéis.
4. Correlacionar identidade com usuário/membership Redmine sem ampliar visibilidade.
5. Testar expiração, revogação, logout, indisponibilidade e trilha de auditoria.
6. Realizar teste de acesso direto por URL para cada perfil.
