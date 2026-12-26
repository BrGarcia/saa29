# Política de Segurança (SECURITY.md)

## Versões Suportadas

| Versão | Suporte |
|--------|---------|
| 1.x.x  | ✅ Suporte ativo |
| 0.x.x  | ⚠️ Apenas críticos |

---

## Reportar uma Vulnerabilidade

**Não abra uma Issue pública para vulnerabilidades de segurança.**

### Como reportar

1. Envie um e-mail para o responsável técnico do projeto descrevendo:
   - Tipo de vulnerabilidade (ex: injeção SQL, XSS, exposição de credencial)
   - Passos para reprodução
   - Impacto potencial
   - Sugestão de correção (opcional)

2. Você receberá uma resposta em até **72 horas** com o status da análise.

3. Após confirmação e correção, a vulnerabilidade será divulgada responsavelmente.

---

## Escopo de Segurança

### Em escopo (reportar)
- Autenticação e autorização inadequadas
- Injeção SQL ou NoSQL
- Exposição de dados sensíveis (senhas, tokens)
- Upload irrestrito de arquivos maliciosos
- CSRF, XSS, clickjacking
- Configurações inseguras expostas

### Fora de escopo (não reportar)
- Ataques de força bruta sem bypass de rate limiting
- Ataques dependentes de acesso físico ao servidor
- Vulnerabilidades em dependências sem CVE ativo

---

## Boas Práticas Adotadas no Projeto

| Prática | Implementação |
|---------|--------------|
| Senhas | bcrypt via `passlib`, com pré-hash SHA-256. Mínimo de 6 caracteres |
| Tokens (JWT) | Assinado com HS256 + 15 min de expiração. Trocar a senha invalida os anteriores na hora |
| Bloqueio de conta | 5 senhas erradas, 15 minutos, com a mesma resposta de senha errada |
| Refresh Token | Persistido em banco, trocado a cada uso e entregue em cookie HttpOnly / SameSite=Lax. O reuso, depois de 30 segundos, revoga todas as sessões |
| CSP | `script-src 'self'`, sem scripts inline. Regras e pendências em [`CSP.md`](../methodology/CSP.md) |
| Moldura (clickjacking) | `X-Frame-Options: DENY`. `SAMEORIGIN` só nas telas de manuais |
| XSS | Sanitização via `escapeHtml()` no JS e Jinja2 autoescaping |
| CSRF | Token em cookie e header, exigido em toda gravação, inclusive no login. A dispensa só existe na suíte de testes |
| SQL Injection | Parameterized queries (SQLAlchemy) + `escape_like` em filtros textuais |
| Validação | Pydantic v2 com tipagem estrita e validação de MIME/Tamanho de arquivos |
| RBAC (Backend) | Dependência de autenticação ou perfil em cada rota. Matriz em [`RBAC.md`](../architecture/RBAC.md) |
| Credenciais | Variáveis de ambiente via `.env` (nunca no código) |
| Cookies | `HttpOnly` sempre. `Secure` só com `FORCE_SECURE_COOKIES=true`, obrigatório quando houver HTTPS |
| Manutenção | Rotina automatizada no lifespan para limpeza de tokens expirados |

---

## Proteção das páginas

Diferente de SPAs tradicionais que protegem rotas apenas no client-side, o SAA29 implementa proteção de interface no backend:

1. **Validação de Sessão em Rotas HTML:** As rotas de `app/web/pages/` exigem autenticação, exceto `/login`, `/` e `/sw.js`.
2. **RBAC Síncrono:** A página `/configuracoes` valida o perfil de Administrador no momento da requisição do template. Se o usuário não possuir o privilégio, o servidor nega o HTML, impedindo a visualização da estrutura da página mesmo com scripts desativados.
3. **Cookies Seguros:** O `access_token` e o `refresh_token` são trafegados via cookies protegidos, minimizando o risco de roubo de tokens via XSS em comparação ao `localStorage`.

---

## Pendências conhecidas (24/12/2026)

- **Histórico do Git:** ainda contém credenciais antigas, já sem uso (LC-106). A limpeza fica para antes do lançamento final.
- **Hospedagem:** LC-05, LC-17, LC-18 e LC-19 corrigidos no código; falta conferir em um servidor ([roteiro](../backlog/oficinas/ROTEIRO_SERVIDOR.md)).
- **CSP:** só o LC-09, no celular.
- **Demais achados:** [`achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md).

Nunca escreva o valor de uma credencial em relatório, documento, commit ou conversa. Cite só o nome da variável.

---

## Dependências com Alertas de Segurança

Execute periodicamente para verificar vulnerabilidades nas dependências:

```bash
pip audit
# ou
safety check -r requirements.txt
```
