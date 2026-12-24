# glossary

dominio:
- pane: falha_ou_discrepancia_registrada
- anexo: arquivo_da_pane_ou_da_avulsa
- responsavel: militar_vinculado_a_pane
- aeronave: celula_da_frota (matricula)
- estocada: aeronave_parada_guardada
- pn: part_number, modelo de equipamento (modelos_equipamento)
- sn: serial_number, item fisico (itens_equipamento)
- slot, posicao: local_fisico_na_aeronave (slots_inventario)
- instalacao: historico_de_um_item_numa_posicao_de_uma_aeronave
- siloms: sistema_oficial_da_FAB; a planilha dele serve a carga inicial e a conferencia
- tipo_controle: controle_periodico (CRI, TBV, RBA...)
- regra, equipamento_controle: periodicidade_em_meses_do_controle_para_um_PN
- controle_vencimento: controle_de_um_item
- prorrogacao: dias_somados_ao_prazo, com documento
- tipo_inspecao: Y, 2Y, A, C...
- tarefa_catalogo: tarefa_global | tarefa_template: tarefa_de_um_tipo | inspecao_tarefa: copia_dentro_da_inspecao
- os: ordem_de_inspecao (PDF)
- dpe: data_prevista_de_entrega
- trigrama: codigo_de_3_letras_do_militar
- ciencia: confirmacao_de_leitura_de_uma_alteracao_pelo_encarregado
- pedido: pedido_de_material_transcrito_do_sistema_da_FAB
- ata: codigo_do_sistema_da_aeronave
- linha_de_voo: uso_do_celular (/m)

manuais:
- acervo: manuais_em_uso (var/manuais/acervo)
- program, program_operational: os_dois_DVDs_do_fabricante
- fim: fault_isolation_manual | falha: mensagem_como_ADC_001
- avulsa: BO, BS, NPO, BT_ou_outra_publicacao_fora_dos_manuais
- revisao_guardada, edicao_antiga: manual_substituido (var/manuais/substituidos), so_consulta
- revisao_anterior: documento_completado_com_a_revisao_passada (arquivo .anterior ao lado do PDF)
- indice: catalog.db, SQLite_FTS5_fora_do_banco_do_sistema

tecnico:
- rbac: permissao_por_perfil
- csp: politica_do_navegador_que_proibe_script_inline
- csrf: token_exigido_em_toda_gravacao
- token_blacklist: access_tokens_revogados | token_refresh: refresh_tokens_emitidos
- preview_token: prende_a_confirmacao_da_planilha_a_previa
- auditoria_dados_mestres: antes_e_depois_de_PN_posicao_e_item
- soft_delete: exclusao_reversivel
- r2: armazenamento_da_Cloudflare
- LC_xx: achado_da_leitura_completa_2026-12 | RV_xx: ponto_da_revisao_dos_achados | RN_xx: regra (rules.ctx) | ADR_xxx: decisao_de_arquitetura
