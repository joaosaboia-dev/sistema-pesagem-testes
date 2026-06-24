# Catálogo de Testes

## Visão Geral

Foi desenvolvida uma suíte de testes automatizados cobrindo os módulos principais do sistema. Os testes rodam sem necessidade de rede, banco remoto, balança ou impressora — todas as dependências externas são simuladas.

| Tipo | Arquivo | Testes | Resultado |
|---|---|---|---|
| Caixa Preta | `tests/test_black_box.py` | 18 | ✅ Todos passaram |
| Caixa Branca | `tests/test_white_box.py` | 28 | ✅ Todos passaram |
| **Total** | | **46** | **✅ 100% aprovados** |

---

## Como executar

```bash
pytest tests/ -v
```

---

## Caixa Preta — Comportamento visível ao usuário

Testa o que o usuário vê na tela para cada situação possível, sem olhar o código interno.

### Grupo A — Fluxo de Login

| Teste | Cenário | Resultado |
|---|---|---|
| `test_campos_vazios_mostram_mensagem_de_erro` | Usuário clica em "Entrar" sem preencher nada | ✅ Mensagem de erro exibida |
| `test_so_matricula_preenchida_mostra_erro` | Matrícula preenchida, senha em branco | ✅ Erro exibido, login não tentado |
| `test_credenciais_invalidas_mostram_mensagem_de_erro` | Senha incorreta | ✅ "Credenciais inválidas" exibido |
| `test_matricula_inexistente_mostra_erro_da_api` | Matrícula que não existe no cadastro | ✅ "Não encontrado" exibido |
| `test_credenciais_validas_aceitam_dialog_e_guardam_perfil` | Login com dados corretos | ✅ Dialog fecha, perfil salvo corretamente |
| `test_primeiro_acesso_nao_abre_sistema` | Funcionário novo sem senha cadastrada | ✅ Sistema não abre, deve usar "Cadastrar-me" |

### Grupo B — Status Visual do Peso

| Teste | Cenário | Resultado |
|---|---|---|
| `test_peso_zero_mostra_aguardando_pesagem` | Nenhuma peça na balança (peso = 0) | ✅ "AGUARDANDO PESAGEM" exibido |
| `test_peso_dentro_do_intervalo_mostra_dentro` | 3.0 Kg com range [1.0 – 5.0 Kg] | ✅ "PESO DENTRO DO INTERVALO" exibido |
| `test_peso_abaixo_do_minimo_mostra_fora` | 0.5 Kg com mínimo de 1.0 Kg | ✅ "PESO FORA DO INTERVALO" exibido |
| `test_peso_acima_do_maximo_mostra_fora` | 10.0 Kg com máximo de 5.0 Kg | ✅ "PESO FORA DO INTERVALO" exibido |
| `test_troca_de_produto_muda_intervalo_aceito` | Operador troca de produto com novos limites | ✅ Intervalo atualizado imediatamente |

### Grupo C — Cadastro de Clientes e Produtos

| Teste | Cenário | Resultado |
|---|---|---|
| `test_cliente_cadastrado_aparece_na_listagem` | Admin cadastra um novo cliente | ✅ Cliente aparece na lista |
| `test_produto_cadastrado_aparece_vinculado_ao_cliente` | Produto cadastrado com peso mín/máx | ✅ Produto aparece com pesos corretos |
| `test_excluir_cliente_remove_tambem_seus_produtos` | Admin exclui cliente que tinha produtos | ✅ Cliente e produtos removidos |
| `test_atualizar_nome_do_cliente_persiste` | Admin altera o nome de um cliente | ✅ Nome novo salvo, nome antigo não existe mais |

### Grupo D — Histórico de Pesagem

| Teste | Cenário | Resultado |
|---|---|---|
| `test_pesagem_aparece_no_historico` | Sistema registra uma pesagem | ✅ Pesagem aparece na consulta de histórico |
| `test_historico_contem_dados_corretos` | Pesagem de 3.200 Kg registrada | ✅ Peso, cliente e produto corretos no histórico |
| `test_reimprimir_atualiza_status_para_impresso` | Operador reimprime etiqueta pelo histórico | ✅ Status muda de "não impresso" para "impresso" |

---

## Caixa Branca — Lógica interna dos módulos

Testa as funções por dentro, escolhendo entradas que cobrem todos os caminhos possíveis do código.

### Grupo 1 — Decodificação de bytes da balança (`app.py`)

A balança envia o peso como bytes no protocolo Toledo. Esta função os converte para float.

| Teste | Entrada | Esperado | Resultado |
|---|---|---|---|
| `test_dado_valido_extrai_peso_correto` | `b'\x02 001.500\r'` (formato Toledo padrão) | `1.5` | ✅ |
| `test_dado_com_ruido_ainda_extrai_numero` | `b'\xff\xfe 002.750 \r\n'` (bytes de ruído) | `2.75` | ✅ |
| `test_dado_vazio_retorna_zero` | `b''` (balança sem resposta) | `0.0` sem exceção | ✅ |
| `test_apenas_letras_retorna_zero` | `b'ERROR\r'` (dado corrompido) | `0.0` | ✅ |
| `test_bytes_especiais_latin1_sao_ignorados` | `b'\x02\xb2\xb3 010.000\r'` | `10.0` | ✅ |

### Grupo 2 — Formatação de matrícula (`auth_service.py`)

Garante que matrículas sempre tenham 6 dígitos, preenchendo com zeros à esquerda.

| Teste | Entrada | Esperado | Resultado |
|---|---|---|---|
| `test_matricula_curta_recebe_zeros` | `'1234'` | `'001234'` | ✅ |
| `test_matricula_ja_com_seis_digitos_nao_muda` | `'001111'` | `'001111'` | ✅ |
| `test_cpf_nao_e_normalizado` | `'12345678901'` (11 dígitos) | `'12345678901'` inalterado | ✅ |
| `test_espacos_ao_redor_sao_removidos` | `'  123  '` | `'000123'` | ✅ |

### Grupo 3 — Hash de senha (`auth_service.py`)

As senhas são armazenadas como hash SHA-256 com a matrícula como "sal" — nunca em texto puro.

| Teste | O que verifica | Resultado |
|---|---|---|
| `test_hash_e_deterministico` | Mesma entrada sempre gera o mesmo hash (login funciona na próxima vez) | ✅ |
| `test_senhas_diferentes_geram_hashes_diferentes` | Senhas distintas geram hashes distintos (segurança) | ✅ |
| `test_hash_e_sha256_64_chars_hex` | O hash tem exatamente 64 caracteres hexadecimais (formato SHA-256) | ✅ |

### Grupo 4 — Conversão de medidas da etiqueta (`printer_manager.py`)

A impressora Zebra ZD220 trabalha em "dots" (pontos). Estas funções convertem para milímetros e vice-versa.

| Teste | O que verifica | Resultado |
|---|---|---|
| `test_uma_polegada_em_dots` | 203 dots = 25.4 mm (especificação 203 DPI) | ✅ |
| `test_mm_to_dots_zero_retorna_minimo_um` | 0 mm retorna 1 dot mínimo (evita erro no ZPL) | ✅ |
| `test_conversao_ida_e_volta_e_aproximada` | mm → dots → mm tem erro menor que 0.5 mm | ✅ |

### Grupo 5 — Geração do código OP sequencial (`db.py`)

A cada pesagem aprovada, o sistema gera um código único no formato `CÓDIGO + sequência` (ex: `VIHT0001`).

| Teste | Cenário | Resultado |
|---|---|---|
| `test_primeira_sequencia_e_0001` | Primeiro uso do produto | ✅ Retorna `VIHT0001` |
| `test_chamadas_consecutivas_incrementam` | Segunda pesagem do mesmo produto | ✅ Retorna `ABCD0002` |
| `test_produto_sem_op_retorna_none` | Produto sem OP configurada | ✅ Retorna `None`, bloqueando a impressão |
| `test_id_inexistente_retorna_none` | ID de produto que não existe | ✅ Retorna `None` sem lançar erro |

### Grupo 6 — Comportamentos exclusivos do banco (`db.py`)

| Teste | Cenário | Resultado |
|---|---|---|
| `test_update_produto_com_op_diferente_reseta_sequencia` | Troca de OP no produto | ✅ Contador zerado — nova OP começa em 0001 |
| `test_update_produto_com_mesma_op_mantem_sequencia` | Atualiza nome/pesos mantendo a OP | ✅ Contador preservado |

### Grupo 7 — Validação de variáveis no template ZPL (`printer_manager.py`)

As etiquetas usam placeholders como `{PRODUTO}` e `[OP_COMPLETO]` que são substituídos pelos dados reais na impressão.

| Teste | O que verifica | Resultado |
|---|---|---|
| `test_variavel_conhecida_e_classificada_como_valida` | `{PRODUTO}` é reconhecida como válida | ✅ |
| `test_variavel_desconhecida_e_classificada_corretamente` | `{CAMPO_INVENTADO}` vai para "desconhecidos" | ✅ |
| `test_formato_colchetes_tambem_e_reconhecido` | `[OP_COMPLETO]` equivale a `{OP_COMPLETO}` | ✅ |
| `test_template_sem_placeholders_retorna_sets_vazios` | Template sem variáveis retorna sets vazios | ✅ |

### Grupo 8 — Perfil automático por setor (`auth_service.py`)

No primeiro acesso, o sistema atribui o perfil automaticamente pelo setor do funcionário.

| Teste | Setor | Perfil esperado | Aprovação | Resultado |
|---|---|---|---|---|
| `test_setor_ti_vira_admin_com_aprovacao_automatica` | TECNOLOGIA DA INFORMACAO | admin | Automática | ✅ |
| `test_setor_engenharia_vira_engenharia_com_aprovacao_automatica` | ENGENHARIA DE PROCESSO | engenharia | Automática | ✅ |
| `test_outro_setor_vira_operador_aguardando_aprovacao` | LOGISTICA | operador | Aguarda admin | ✅ |

---

## Resultado Final

```
============================= 46 passed in 1.12s ==============================
```
