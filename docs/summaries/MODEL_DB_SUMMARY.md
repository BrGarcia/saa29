# MODEL_DB_SUMMARY
Atualizado em 23/12/2026. Detalhe em `docs/architecture/Database.md` (41 tabelas, SQLite).
- Auth: `usuarios`, `token_blacklist`, `token_refresh`.
- Aeronaves: `aeronaves`.
- Panes: `sistemas_ata`, `panes`, `anexos`, `pane_responsaveis`.
- Equipamentos: `modelos_equipamento`, `slots_inventario`, `itens_equipamento`, `instalacoes`, `auditoria_dados_mestres`.
- Vencimentos: `tipos_controle`, `equipamento_controles`, `controle_vencimentos`, `execucoes_vencimento_historico`, `prorrogacoes_vencimento`.
- Inspeções: `tipos_inspecao`, `tarefas_catalogo`, `tarefas_template`, `inspecoes`, `inspecao_evento_tipos`, `inspecao_tarefas`.
- Calendário: `event_types`, `calendar_events`.
- Pedidos: `pedidos`. Encarregado: `encarregado_ciencias`.
- Publicações: `manuais_edicoes`, `manuais`, `manuais_documentos`, `manuais_fim_map`, `publicacoes_acessos`, `publicacoes_avulsas`, `publicacao_avulsa_anexos`, `publicacao_avulsa_aeronaves`, `publicacoes_favoritos`, `publicacoes_upload_jobs`.
- Manuais (por militar): `manuais_favoritos`, `manuais_leituras`, `manuais_anotacoes`.
