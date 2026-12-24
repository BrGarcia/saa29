# LC-116 · Mensagens de Inspeções sem acento

> **Etapa:** 11 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-11-limpeza`

## Problema
Os avisos do módulo apareciam sem acento, como "Inspecoes concluidas ou canceladas nao podem ser editadas.". Vem do RV-02 da [revisão dos achados](../../revisao_dos_achados_2026-12-23.md).

## Solução
Acentuação correta nas mensagens, na documentação da API e na aba da planilha exportada. Endereços e nomes de arquivo não mudaram.

## Verificação
No Chrome, em cópia do banco: "Tipo de inspeção '2A' já cadastrado.". Um teste confere as mensagens de erro de todos os módulos.
