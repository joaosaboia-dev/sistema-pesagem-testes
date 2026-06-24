"""Interface gráfica do Sistema de Pesagem (PyQt5).

Contém a tela de login e a janela principal que mostra o peso lido da
balança em tempo real, classificando-o como dentro/fora do intervalo
configurado para o produto selecionado.
"""

import re
import logging
from datetime import datetime

from PyQt5 import QtWidgets, QtCore

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LoginDialog(QtWidgets.QDialog):
    """Tela de login: valida matrícula/senha via auth_service."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sistema de Pesagem - Login")
        self.setFixedSize(440, 420)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(40, 25, 40, 25)
        layout.setSpacing(10)

        title = QtWidgets.QLabel("Sistema de Pesagem")
        title.setAlignment(QtCore.Qt.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2C3E50;")
        layout.addWidget(title)

        layout.addWidget(QtWidgets.QLabel("Matrícula / CPF"))
        self.username_input = QtWidgets.QLineEdit()
        self.username_input.setPlaceholderText("Digite sua matrícula (6 díg.) ou CPF")
        self.username_input.returnPressed.connect(self.check_credentials)
        layout.addWidget(self.username_input)

        layout.addWidget(QtWidgets.QLabel("Senha"))
        self.password_input = QtWidgets.QLineEdit()
        self.password_input.setPlaceholderText("Digite sua senha")
        self.password_input.setEchoMode(QtWidgets.QLineEdit.Password)
        self.password_input.returnPressed.connect(self.check_credentials)
        layout.addWidget(self.password_input)

        self.error_label = QtWidgets.QLabel("")
        self.error_label.setAlignment(QtCore.Qt.AlignCenter)
        self.error_label.setStyleSheet("color: #E74C3C; font-weight: 600;")
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        self.login_button = QtWidgets.QPushButton("Entrar")
        self.login_button.setDefault(True)
        self.login_button.clicked.connect(self.check_credentials)
        layout.addWidget(self.login_button)

        self.cadastrar_btn = QtWidgets.QPushButton("CADASTRAR-ME")
        self.cadastrar_btn.clicked.connect(self._abrir_cadastro)
        layout.addWidget(self.cadastrar_btn)

        layout.addStretch(1)

        self.user_role = None
        self.user_data = None

    def _abrir_cadastro(self):
        # Abre o fluxo de cadastro de primeiro acesso (omitido nesta versão).
        QtWidgets.QMessageBox.information(
            self, "Cadastro", "Fluxo de cadastro de primeiro acesso."
        )

    def check_credentials(self):
        from auth_service import check_credentials as auth_check

        username = self.username_input.text().strip()
        password = self.password_input.text()

        self.error_label.setVisible(False)

        # Validação de campos vazios acontece localmente, sem chamar a API.
        if not username or not password:
            self.error_label.setText("Digite matrícula/CPF e senha")
            self.error_label.setVisible(True)
            return

        resultado = auth_check(username, password)

        if not resultado["ok"]:
            if resultado.get("erro") == "primeiro_acesso":
                QtWidgets.QMessageBox.information(
                    self, "Primeiro Acesso",
                    'Você ainda não possui cadastro.\nClique em "Cadastrar-me".',
                )
                return
            self.error_label.setText(resultado["erro"])
            self.error_label.setVisible(True)
            self.username_input.setFocus()
            self.username_input.selectAll()
            return

        self.user_role = resultado["role"]
        self.user_data = resultado.get("dados", {})
        if self.user_data:
            self.user_data["filial"] = resultado.get("filial", "")
        self.accept()


class MainApp(QtWidgets.QMainWindow):
    """Janela principal — exibe e classifica o peso lido da balança."""

    def __init__(self):
        super().__init__()
        self.min_weight = 0.0
        self.max_weight = 0.0
        self.dark_mode = False
        self._zero_streak = 0
        self._peso_anterior = 0.0
        self._awaiting_enter = False
        self._ultima_impressao = None
        self.selected_product = None
        self.selected_client = None
        self.serialPort = None

        self.label = QtWidgets.QLabel("Peso: 0.000 Kg")
        self.statusLabel = QtWidgets.QLabel("Status: AGUARDANDO PESAGEM")
        self.opLabel = QtWidgets.QLabel()
        self.printStatusLabel = QtWidgets.QLabel()

    # ─── Leitura da balança ─────────────────────────────────────────────────────

    def read_weight_from_serial(self):
        """Lê os bytes brutos da porta serial e os converte para float."""
        try:
            if self.serialPort is not None and self.serialPort.is_open:
                raw_data = self.serialPort.read(60)
                if raw_data:
                    # Isola o último quadro STX...CR do protocolo Toledo.
                    last_cr = raw_data.rfind(b"\r")
                    if last_cr >= 0:
                        last_stx = raw_data.rfind(b"\x02", 0, last_cr)
                        if last_stx >= 0:
                            raw_data = raw_data[last_stx:last_cr + 1]
                    return self.process_data(raw_data)
                return None
        except Exception as e:
            logger.debug(f"Erro ao ler peso: {e}")
        return None

    def process_data(self, raw_data):
        """Extrai o número do quadro de bytes da balança (protocolo Toledo)."""
        try:
            decoded_data = raw_data.decode("latin1", errors="ignore")
            cleaned_data = re.sub(r"[^\d.]", "", decoded_data)
            return float(cleaned_data) if cleaned_data else 0.0
        except Exception as e:
            print(f"Erro no processamento dos dados: {e}")
            return 0.0

    def send_command_to_arduino(self, comando):
        """Aciona a sinalização externa (luz/buzzer) via Arduino. Stub aqui."""
        pass

    # ─── Atualização da tela ────────────────────────────────────────────────────

    def update_weight(self):
        """Lê o peso e atualiza o status visual conforme o intervalo aceito."""
        raw = self.read_weight_from_serial()

        if raw is None or raw <= 0:
            self._zero_streak += 1
        else:
            self._zero_streak = 0

        if self._zero_streak >= 1:
            display_weight = 0.0
        elif raw is not None:
            display_weight = raw
        else:
            display_weight = 0.0

        self.label.setText(f"Peso: {display_weight:.3f} Kg")

        if display_weight <= 0:
            if self._awaiting_enter:
                self._awaiting_enter = False
                self._peso_anterior = 0.0
                self._ultima_impressao = None
            self.statusLabel.setText("Status: AGUARDANDO PESAGEM")
            self.send_command_to_arduino("DESLIGAR")
        elif display_weight < self.min_weight or display_weight > self.max_weight:
            self.statusLabel.setText("Status: PESO FORA DO INTERVALO!")
            self.send_command_to_arduino("LIGAR")
        else:
            self.statusLabel.setText("Status: PESO DENTRO DO INTERVALO")
            self.send_command_to_arduino("DESLIGAR")
            if self._peso_anterior <= 0:
                self._auto_print_if_needed(display_weight, f"{display_weight:.3f}")

        self._peso_anterior = display_weight

    def _auto_print_if_needed(self, weight, formatted_weight):
        """Dispara a impressão automática quando configurada. Stub aqui."""
        pass
