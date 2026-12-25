# MODEL_DB_SUMMARY
Atualizado em 24/12/2026. Detalhe em `docs/architecture/Database.md` (39 tabelas, SQLite).
- Auth: `usuarios`, `token_blacklist`, `token_refresh`.
- Aeronaves: `aeronaves`.
- Panes: `sistemas_ata`, `panes`, `anexos`, `pane_responsaveis`.
- Equipamentos: `modelos_equipamento`, `slots_inventario`, `itens_equipamento`, `instalacoes`, `auditoria_dados_mestres`.
- Vencimentos: `tipos_controle`, `equipamento_controles`, `controle_vencimentos`, `execucoes_vencimento_historico`, `prorrogacoes_vencimento`.
- Inspeções: `tipos_inspecao`, `tarefas_catalogo`, `tarefas_template`, `inspecoes`, `inspecao_evento_tipos`, `inspecao_tarefas`.
- Calendário: `event_types`, `calendar_events`.
- Pedidos: `pedidos`. Encarregado: `encarregado_ciencias`.
- Publicações avulsas: `publicacoes_avulsas`, `publicacao_avulsa_anexos`, `publicacao_avulsa_aeronaves`.
- Manuais (por militar): `manuais_favoritos`, `manuais_leituras`, `manuais_anotacoes`.
