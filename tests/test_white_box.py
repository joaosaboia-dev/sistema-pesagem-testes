"""Testes de Caixa Branca — valida a lógica interna de cada módulo."""

import re
import pytest
from unittest.mock import MagicMock, patch

import auth_service
from printer_manager import dots_to_mm, mm_to_dots, PrinterManager


# ─── Grupo 1: process_data() ──────────────────────────────────────────────────
# Cópia local da lógica de MainApp.process_data (app.py:1813).
# Necessária para isolar o algoritmo sem inicializar o PyQt5 completo.

def _process_data(raw_data):
    try:
        decoded_data = raw_data.decode('latin1', errors='ignore')
        cleaned_data = re.sub(r'[^\d.]', '', decoded_data)
        return float(cleaned_data) if cleaned_data else 0.0
    except Exception:
        return 0.0


class TestProcessData:
    """Grupo 1 — Decodificação de bytes brutos da balança (protocolo Toledo)."""

    def test_dado_valido_extrai_peso_correto(self):
        """Protocolo Toledo: STX + peso + CR → float correto."""
        assert _process_data(b'\x02 001.500\r') == pytest.approx(1.5)

    def test_dado_com_ruido_ainda_extrai_numero(self):
        """Bytes de ruído antes do número são descartados pelo re.sub."""
        assert _process_data(b'\xff\xfe 002.750 \r\n') == pytest.approx(2.750)

    def test_dado_vazio_retorna_zero(self):
        """Resposta vazia da balança não lança exceção — retorna 0.0."""
        assert _process_data(b'') == 0.0

    def test_apenas_letras_retorna_zero(self):
        """Dado corrompido sem dígitos resulta em 0.0."""
        assert _process_data(b'ERROR\r') == 0.0

    def test_bytes_especiais_latin1_sao_ignorados(self):
        """Caracteres latin1 não-numéricos (ex: ²³) são descartados."""
        assert _process_data(b'\x02\xb2\xb3 010.000\r') == pytest.approx(10.0)


# ─── Grupo 2: _normalizar_matricula() ─────────────────────────────────────────

class TestNormalizarMatricula:
    """Grupo 2 — Formatação de matrícula para 6 dígitos com zeros à esquerda."""

    def test_matricula_curta_recebe_zeros(self):
        """'1234' → '001234' (preenchimento com zeros até 6 dígitos)."""
        assert auth_service._normalizar_matricula('1234') == '001234'

    def test_matricula_ja_com_seis_digitos_nao_muda(self):
        """'001111' já tem 6 dígitos — retorna sem alteração."""
        assert auth_service._normalizar_matricula('001111') == '001111'

    def test_cpf_nao_e_normalizado(self):
        """CPF (11 dígitos) não passa pela condição <= 6, retorna inalterado."""
        assert auth_service._normalizar_matricula('12345678901') == '12345678901'

    def test_espacos_ao_redor_sao_removidos(self):
        """Espaços em branco são removidos antes da normalização."""
        assert auth_service._normalizar_matricula('  123  ') == '000123'


# ─── Grupo 3: _hash_senha() ───────────────────────────────────────────────────

class TestHashSenha:
    """Grupo 3 — Hash SHA-256 de senhas com salt por matrícula."""

    def test_hash_e_deterministico(self):
        """A mesma entrada sempre produz o mesmo hash."""
        h1 = auth_service._hash_senha('001111', 'minha_senha')
        h2 = auth_service._hash_senha('001111', 'minha_senha')
        assert h1 == h2

    def test_senhas_diferentes_geram_hashes_diferentes(self):
        """Senhas distintas não podem produzir o mesmo hash."""
        assert (auth_service._hash_senha('001111', 'senha_certa') !=
                auth_service._hash_senha('001111', 'senha_errada'))

    def test_hash_e_sha256_64_chars_hex(self):
        """SHA-256 produz sempre 64 caracteres hexadecimais."""
        h = auth_service._hash_senha('001111', 'qualquer')
        assert len(h) == 64
        assert all(c in '0123456789abcdef' for c in h)


# ─── Grupo 4: dots_to_mm / mm_to_dots ─────────────────────────────────────────

class TestConversoesDots:
    """Grupo 4 — Conversão entre dots (Zebra ZD220, 203 DPI) e milímetros."""

    def test_uma_polegada_em_dots(self):
        """203 dots a 203 DPI = 1 polegada = 25.4 mm (referência da spec)."""
        assert dots_to_mm(203) == 25.4

    def test_mm_to_dots_zero_retorna_minimo_um(self):
        """0 mm é inválido no ZPL; a função garante mínimo de 1 dot."""
        assert mm_to_dots(0) == 1

    def test_conversao_ida_e_volta_e_aproximada(self):
        """mm → dots → mm deve ter erro menor que 0.5 mm (tolerância de etiqueta)."""
        original_mm = 50.0
        resultado = dots_to_mm(mm_to_dots(original_mm))
        assert abs(resultado - original_mm) < 0.5


# ─── Grupo 5: incrementar_sequencia() ─────────────────────────────────────────

class TestIncrementarSequencia:
    """Grupo 5 — Geração de código OP sequencial (ex: VIHT0001, VIHT0002)."""

    def test_primeira_sequencia_e_0001(self, db):
        """Sequência inicial parte de 1 com zero-fill de 4 dígitos."""
        db.add_cliente("Teste Seq")
        cliente = db.get_cliente_by_name("Teste Seq")
        db.add_produto(cliente[0], "Produto Seq A", 1.0, 2.0, op="VIHT")
        produto = db.get_produto_by_name("Produto Seq A")

        assert db.incrementar_sequencia(produto[0]) == "VIHT0001"

    def test_chamadas_consecutivas_incrementam(self, db):
        """Chamadas seguidas incrementam o contador persistido no banco."""
        db.add_cliente("Teste Seq2")
        cliente = db.get_cliente_by_name("Teste Seq2")
        db.add_produto(cliente[0], "Produto Seq B", 1.0, 2.0, op="ABCD")
        produto = db.get_produto_by_name("Produto Seq B")

        db.incrementar_sequencia(produto[0])
        assert db.incrementar_sequencia(produto[0]) == "ABCD0002"

    def test_produto_sem_op_retorna_none(self, db):
        """Produto sem OP configurada bloqueia a geração de etiqueta."""
        db.add_cliente("Teste Sem OP")
        cliente = db.get_cliente_by_name("Teste Sem OP")
        db.add_produto(cliente[0], "Produto Sem OP", 1.0, 2.0, op="")
        produto = db.get_produto_by_name("Produto Sem OP")

        assert db.incrementar_sequencia(produto[0]) is None

    def test_id_inexistente_retorna_none(self, db):
        """ID inexistente não lança exceção — retorna None."""
        assert db.incrementar_sequencia(99999) is None


# ─── Grupo 6: CRUD DatabaseManager ────────────────────────────────────────────

class TestCRUDDatabase:
    """Grupo 6 — Comportamentos de banco exclusivos da caixa branca (sem duplicatas)."""

    def test_update_produto_com_op_diferente_reseta_sequencia(self, db):
        """Troca de OP zera o contador para a nova sequência começar em 0001."""
        db.add_cliente("Cliente Update")
        cliente = db.get_cliente_by_name("Cliente Update")
        db.add_produto(cliente[0], "Produto Update", 1.0, 2.0, op="OP_ANTIGA")
        produto = db.get_produto_by_name("Produto Update")
        db.incrementar_sequencia(produto[0])

        db.update_produto(produto[0], "Produto Update", 1.0, 2.0, novo_op="OP_NOVA")

        produto_atualizado = db.get_produto_by_id(produto[0])
        ultima_sequencia = produto_atualizado[9]
        assert ultima_sequencia == 0

    def test_update_produto_com_mesma_op_mantem_sequencia(self, db):
        """Atualizar outros campos mantendo a mesma OP preserva o contador."""
        db.add_cliente("Cliente Mantém")
        cliente = db.get_cliente_by_name("Cliente Mantém")
        db.add_produto(cliente[0], "Produto Mantém", 1.0, 2.0, op="OP_MESMA")
        produto = db.get_produto_by_name("Produto Mantém")
        db.incrementar_sequencia(produto[0])

        db.update_produto(produto[0], "Produto Mantém v2", 1.5, 2.5, novo_op="OP_MESMA")

        produto_atualizado = db.get_produto_by_id(produto[0])
        ultima_sequencia = produto_atualizado[9]
        assert ultima_sequencia == 1


# ─── Grupo 7: validate_template_variables() ───────────────────────────────────

class TestValidateTemplateVariables:
    """Grupo 7 — Validação de placeholders no template ZPL da etiqueta."""

    def test_variavel_conhecida_e_classificada_como_valida(self):
        """{PRODUTO} é variável conhecida do sistema — vai para 'validos'."""
        validos, desconhecidos = PrinterManager.validate_template_variables(
            "^FO0,0^FD{PRODUTO}^FS"
        )
        assert "PRODUTO" in {nome for _, nome in validos}
        assert "PRODUTO" not in {nome for _, nome in desconhecidos}

    def test_variavel_desconhecida_e_classificada_corretamente(self):
        """{CAMPO_INVENTADO} não existe no sistema — vai para 'desconhecidos'."""
        _, desconhecidos = PrinterManager.validate_template_variables(
            "^FD{CAMPO_INVENTADO}^FS"
        )
        assert "CAMPO_INVENTADO" in {nome for _, nome in desconhecidos}

    def test_formato_colchetes_tambem_e_reconhecido(self):
        """[OP_COMPLETO] com colchetes é reconhecido igual a {OP_COMPLETO}."""
        validos, _ = PrinterManager.validate_template_variables(
            "^FD[OP_COMPLETO]^FS"
        )
        assert "OP_COMPLETO" in {nome for _, nome in validos}

    def test_template_sem_placeholders_retorna_sets_vazios(self):
        """Template com texto fixo e sem variáveis retorna dois sets vazios."""
        validos, desconhecidos = PrinterManager.validate_template_variables(
            "^XA^FO0,0^FDTexto fixo sem variaveis^FS^XZ"
        )
        assert validos == set()
        assert desconhecidos == set()


# ─── Grupo 8: cadastrar_senha() — perfil por setor ────────────────────────────

class TestPerfilPorSetor:
    """Grupo 8 — Atribuição automática de perfil com base no setor do funcionário."""

    def _chamar_cadastrar_senha(self, setor):
        dados_api = {'matricula': '001111', 'nome': 'Funcionário Teste', 'setor': setor}
        mock_remote = MagicMock()
        mock_remote.conectar.return_value = True
        mock_remote.criar_usuario.return_value = True
        with patch('auth_service.RemoteDB', return_value=mock_remote):
            auth_service.cadastrar_senha(dados_api, 'senha123')
        return mock_remote.criar_usuario.call_args

    def test_setor_ti_vira_admin_com_aprovacao_automatica(self):
        """Setor 'TECNOLOGIA DA INFORMACAO' → admin aprovado automaticamente."""
        call = self._chamar_cadastrar_senha('TECNOLOGIA DA INFORMACAO')
        assert call[0][4] == 'admin'
        assert call[1].get('auto_aprovar') is True

    def test_setor_engenharia_vira_engenharia_com_aprovacao_automatica(self):
        """Setor contendo 'ENGENHARIA' → engenharia aprovado automaticamente."""
        call = self._chamar_cadastrar_senha('ENGENHARIA DE PROCESSO')
        assert call[0][4] == 'engenharia'
        assert call[1].get('auto_aprovar') is True

    def test_outro_setor_vira_operador_aguardando_aprovacao(self):
        """Qualquer outro setor → operador pendente de aprovação manual."""
        call = self._chamar_cadastrar_senha('LOGISTICA')
        assert call[0][4] == 'operador'
        assert call[1].get('auto_aprovar') is False
