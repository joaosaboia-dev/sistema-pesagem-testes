"""Testes de Caixa Preta — valida o comportamento visível ao usuário."""

import types
import pytest
from unittest.mock import patch
from PyQt5 import QtWidgets
from PyQt5.QtCore import Qt

from app import LoginDialog, MainApp


# ─── Instância mínima de MainApp para testes de peso sem hardware ─────────────
# Subclasse de QMainWindow com __init__ próprio para contornar a restrição
# do Python 3.14 que proíbe object.__new__() em classes que herdam de C++ (Qt).

class _MinApp(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()


# ═══════════════════════════════════════════════════════════════════════════════
# GRUPO A — Fluxo de Login
# ═══════════════════════════════════════════════════════════════════════════════

class TestLoginDialog:
    """Grupo A — Fluxo de login visto pelo usuário."""

    def test_campos_vazios_mostram_mensagem_de_erro(self, qtbot):
        """Clicar em 'Entrar' sem preencher nada exibe mensagem de erro."""
        dialog = LoginDialog()
        qtbot.addWidget(dialog)

        qtbot.mouseClick(dialog.login_button, Qt.LeftButton)

        assert not dialog.error_label.isHidden()
        texto = dialog.error_label.text().lower()
        assert 'senha' in texto or 'matrícula' in texto

    def test_so_matricula_preenchida_mostra_erro(self, qtbot):
        """Matrícula sem senha exibe erro — login não é tentado."""
        dialog = LoginDialog()
        qtbot.addWidget(dialog)

        qtbot.keyClicks(dialog.username_input, '001111')
        qtbot.mouseClick(dialog.login_button, Qt.LeftButton)

        assert not dialog.error_label.isHidden()

    def test_credenciais_invalidas_mostram_mensagem_de_erro(self, qtbot):
        """Senha incorreta exibe 'Credenciais inválidas' na tela."""
        dialog = LoginDialog()
        qtbot.addWidget(dialog)

        with patch('auth_service.check_credentials',
                   return_value={'ok': False, 'erro': 'Credenciais inválidas'}):
            qtbot.keyClicks(dialog.username_input, '001111')
            qtbot.keyClicks(dialog.password_input, 'senha_errada')
            qtbot.mouseClick(dialog.login_button, Qt.LeftButton)

        assert not dialog.error_label.isHidden()
        assert 'inválidas' in dialog.error_label.text()

    def test_matricula_inexistente_mostra_erro_da_api(self, qtbot):
        """Matrícula inexistente na API de RH exibe mensagem de não encontrado."""
        dialog = LoginDialog()
        qtbot.addWidget(dialog)

        with patch('auth_service.check_credentials',
                   return_value={'ok': False, 'erro': 'Funcionário não encontrado na API'}):
            qtbot.keyClicks(dialog.username_input, '999999')
            qtbot.keyClicks(dialog.password_input, 'qualquer_senha')
            qtbot.mouseClick(dialog.login_button, Qt.LeftButton)

        assert not dialog.error_label.isHidden()
        assert 'não encontrado' in dialog.error_label.text().lower()

    def test_credenciais_validas_aceitam_dialog_e_guardam_perfil(self, qtbot):
        """Login bem-sucedido fecha o dialog e persiste perfil e matrícula."""
        dialog = LoginDialog()
        qtbot.addWidget(dialog)

        resposta_ok = {
            'ok': True,
            'role': 'operador',
            'dados': {'matricula': '001111', 'nome': 'Victor Teste', 'setor': 'PRODUCAO'}
        }
        with patch('auth_service.check_credentials', return_value=resposta_ok):
            qtbot.keyClicks(dialog.username_input, '001111')
            qtbot.keyClicks(dialog.password_input, 'senha123')
            with qtbot.waitSignal(dialog.accepted, timeout=2000):
                qtbot.mouseClick(dialog.login_button, Qt.LeftButton)

        assert dialog.user_role == 'operador'
        assert dialog.user_data['matricula'] == '001111'

    def test_primeiro_acesso_nao_abre_sistema(self, qtbot, monkeypatch):
        """Funcionário sem senha cadastrada não entra — deve usar 'Cadastrar-me'."""
        dialog = LoginDialog()
        qtbot.addWidget(dialog)

        monkeypatch.setattr(QtWidgets.QMessageBox, 'information', lambda *a, **kw: None)

        with patch('auth_service.check_credentials',
                   return_value={'ok': False, 'erro': 'primeiro_acesso',
                                 'dados': {'matricula': '001111', 'nome': 'Victor',
                                           'setor': 'PRODUCAO'}}):
            qtbot.keyClicks(dialog.username_input, '001111')
            qtbot.keyClicks(dialog.password_input, 'senha123')
            qtbot.mouseClick(dialog.login_button, Qt.LeftButton)

        assert dialog.user_role is None


# ═══════════════════════════════════════════════════════════════════════════════
# GRUPO B — Status Visual do Peso
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def app_peso(qapp):
    """Instância mínima de MainApp para testar status de peso sem hardware."""
    inst = _MinApp()
    inst.update_weight = types.MethodType(MainApp.update_weight, inst)

    inst.min_weight = 1.0
    inst.max_weight = 5.0
    inst.dark_mode = False
    inst._zero_streak = 0
    inst._peso_anterior = 0.0
    inst._awaiting_enter = False
    inst._ultima_impressao = None
    inst.selected_product = None
    inst.selected_client = None
    inst.serialPort = None

    inst.label = QtWidgets.QLabel('Peso: 0.000 Kg')
    inst.statusLabel = QtWidgets.QLabel('Status: AGUARDANDO PESAGEM')
    inst.opLabel = QtWidgets.QLabel()
    inst.printStatusLabel = QtWidgets.QLabel()

    inst.send_command_to_arduino = lambda cmd: None
    inst._auto_print_if_needed = lambda w, fw: None

    return inst


class TestStatusVisualPeso:
    """Grupo B — Status exibido ao usuário conforme o peso lido."""

    def test_peso_zero_mostra_aguardando_pesagem(self, app_peso):
        """Balança zerada exibe 'AGUARDANDO PESAGEM'."""
        app_peso.read_weight_from_serial = lambda: 0.0
        app_peso.update_weight()
        assert 'AGUARDANDO' in app_peso.statusLabel.text()

    def test_peso_dentro_do_intervalo_mostra_dentro(self, app_peso):
        """3.0 Kg com range [1.0–5.0] exibe 'PESO DENTRO DO INTERVALO'."""
        app_peso.read_weight_from_serial = lambda: 3.0
        app_peso.update_weight()
        assert 'DENTRO DO INTERVALO' in app_peso.statusLabel.text()

    def test_peso_abaixo_do_minimo_mostra_fora(self, app_peso):
        """0.5 Kg com mínimo 1.0 exibe 'PESO FORA DO INTERVALO'."""
        app_peso.read_weight_from_serial = lambda: 0.5
        app_peso.update_weight()
        assert 'FORA DO INTERVALO' in app_peso.statusLabel.text()

    def test_peso_acima_do_maximo_mostra_fora(self, app_peso):
        """10.0 Kg com máximo 5.0 exibe 'PESO FORA DO INTERVALO'."""
        app_peso.read_weight_from_serial = lambda: 10.0
        app_peso.update_weight()
        assert 'FORA DO INTERVALO' in app_peso.statusLabel.text()

    def test_troca_de_produto_muda_intervalo_aceito(self, app_peso):
        """Trocar produto atualiza os limites — peso antes válido pode ficar fora."""
        app_peso.min_weight = 10.0
        app_peso.max_weight = 20.0
        app_peso.read_weight_from_serial = lambda: 3.0
        app_peso.update_weight()
        assert 'FORA DO INTERVALO' in app_peso.statusLabel.text()


# ═══════════════════════════════════════════════════════════════════════════════
# GRUPO C — Cadastro de Clientes e Produtos
# ═══════════════════════════════════════════════════════════════════════════════

class TestCadastroClientesProdutos:
    """Grupo C — Resultado visível após cadastrar clientes e produtos."""

    def test_cliente_cadastrado_aparece_na_listagem(self, db):
        """Cliente cadastrado aparece na lista de clientes disponíveis."""
        db.add_cliente("Empresa Alpha")
        nomes = [c[1] for c in db.get_all_clientes()]
        assert "Empresa Alpha" in nomes

    def test_produto_cadastrado_aparece_vinculado_ao_cliente(self, db):
        """Produto cadastrado aparece na lista do cliente com os pesos corretos."""
        db.add_cliente("Empresa Beta")
        cliente = db.get_cliente_by_name("Empresa Beta")
        db.add_produto(cliente[0], "Peça 001", peso_min=2.5, peso_max=4.5)

        produtos = db.get_produtos_by_cliente(cliente[0])
        produto = next(p for p in produtos if p[1] == "Peça 001")
        assert produto[2] == 2.5
        assert produto[3] == 4.5

    def test_excluir_cliente_remove_tambem_seus_produtos(self, db):
        """Excluir cliente remove também todos os produtos vinculados a ele."""
        db.add_cliente("Empresa Gamma")
        cliente = db.get_cliente_by_name("Empresa Gamma")
        db.add_produto(cliente[0], "Peça X", 1.0, 3.0)
        db.delete_cliente(cliente[0])

        assert db.get_cliente_by_name("Empresa Gamma") is None
        assert db.get_produtos_by_cliente(cliente[0]) == []

    def test_atualizar_nome_do_cliente_persiste(self, db):
        """Nome atualizado substitui o anterior — o nome antigo não existe mais."""
        db.add_cliente("Nome Antigo")
        cliente = db.get_cliente_by_name("Nome Antigo")
        db.update_cliente(cliente[0], "Nome Novo")

        assert db.get_cliente_by_name("Nome Novo") is not None
        assert db.get_cliente_by_name("Nome Antigo") is None


# ═══════════════════════════════════════════════════════════════════════════════
# GRUPO D — Histórico de Pesagem
# ═══════════════════════════════════════════════════════════════════════════════

class TestHistoricoPesagem:
    """Grupo D — Registro e consulta do histórico de pesagens."""

    def test_pesagem_aparece_no_historico(self, db):
        """Pesagem realizada aparece na consulta de histórico."""
        db.add_cliente("Cliente Hist A")
        cliente = db.get_cliente_by_name("Cliente Hist A")
        db.add_produto(cliente[0], "Produto Hist A", 1.0, 2.0)
        produto = db.get_produto_by_name("Produto Hist A")

        db.add_historico_pesagem(produto[0], "Cliente Hist A", "Produto Hist A", 1.750, 1.0, 2.0)

        assert len(db.get_historicos_pesagem()) >= 1

    def test_historico_contem_dados_corretos(self, db):
        """Histórico registra peso, cliente e produto com exatidão."""
        db.add_cliente("Cliente Hist B")
        cliente = db.get_cliente_by_name("Cliente Hist B")
        db.add_produto(cliente[0], "Produto Hist B", 3.0, 4.0)
        produto = db.get_produto_by_name("Produto Hist B")

        db.add_historico_pesagem(produto[0], "Cliente Hist B", "Produto Hist B", 3.200, 3.0, 4.0)

        # Colunas: id(0), produto_id(1), cliente_nome(2), produto_nome(3), peso(4)
        ultimo = db.get_historicos_pesagem()[0]
        cliente_nome = ultimo[2]
        produto_nome = ultimo[3]
        peso = ultimo[4]

        assert cliente_nome == "Cliente Hist B"
        assert produto_nome == "Produto Hist B"
        assert peso == pytest.approx(3.200)

    def test_reimprimir_atualiza_status_para_impresso(self, db):
        """Após reimprimir, o campo 'impresso' muda de 0 para 1."""
        db.add_cliente("Cliente Hist C")
        cliente = db.get_cliente_by_name("Cliente Hist C")
        db.add_produto(cliente[0], "Produto Hist C", 1.0, 2.0)
        produto = db.get_produto_by_name("Produto Hist C")

        registro_id = db.add_historico_pesagem(
            produto[0], "Cliente Hist C", "Produto Hist C", 1.500, 1.0, 2.0, impresso=0
        )
        db.atualizar_impresso(registro_id)

        # Colunas: id(0), produto_id(1), cliente_nome(2), produto_nome(3),
        #          peso(4), peso_min(5), peso_max(6), data_hora(7), impresso(8)
        historico = db.get_ultimo_historico()
        status_impresso = historico[8]
        assert status_impresso == 1
