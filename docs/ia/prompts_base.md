# prompt_templates

prompt_project_context:
> Use docs/ia first for low-token context. If any conflict exists, prefer docs/README.md, docs/architecture/, docs/core/, docs/guides/, docs/backlog/ and docs/guides/SECURITY.md.

prompt_file_summary:
> Summarize the file in max 5 lines using keys: role, inputs, outputs, deps, risks.

prompt_module_scan:
> For this module, return only: paths, entities, endpoints, rules, tests, risks.

prompt_api_change:
> Compare the endpoint behavior against docs/architecture/referencia-api.md and return only mismatches, missing tests and required doc updates.

prompt_arch_review:
> Check whether code still follows router->service->orm layering. Return only violations, with paths.

prompt_security_review:
> Check auth, csrf, uploads, token flow and env handling. Return only concrete risks and affected files.

prompt_docs_sync:
> Update docs/ia summaries after official docs are updated. Keep delta-only, machine-friendly, no prose.

prompt_db_safety:
> Before any database change, assume the current database is in active use, preserve all existing pane records, create a backup of the original database first, and never reset or reseed the active database.

prompt_manuais_atualizacao:
> When working on the manuals update (`app/modules/manuais`), keep one operation at a time (OS lock), never touch the live acervo before size/type/MD5 checks, keep the replaced manual restorable, and respect the CSP. No manual PDF or text goes into Git.

prompt_frontend_csp:
> CRITICAL: This project uses a strict Content-Security-Policy (script-src 'self'). NEVER use inline scripts (`<script>...</script>`) or inline event handlers (e.g., `onclick="..."`) in HTML templates. ALWAYS use `addEventListener` in external `.js` files. To pass data from Jinja to JS, use `<meta name="...">` or `data-*` attributes on HTML elements, then read them in JS.
