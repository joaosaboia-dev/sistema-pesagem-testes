"""Modo demonstração do Sistema de Pesagem.

Abre a janela de pesagem com uma BALANÇA SIMULADA: o peso muda sozinho,
sem precisar de balança física, login, API ou banco de dados.

Serve para VER a interface funcionando e a lógica de classificação do peso
(aguardando / dentro / fora do intervalo) reagindo em tempo real.

Como rodar:
    python demo.py
"""

import sys

from PyQt5 import QtWidgets, QtCore

from app import MainApp


# Intervalo de peso aceito para o "produto" da demonstração (em Kg).
PESO_MINIMO = 1.0
PESO_MAXIMO = 5.0

# Sequência de pesos que a balança vai "ler", repetindo em loop.
# Cada valor aparece por um instante e mostra um dos três estados:
#   0.0            -> AGUARDANDO PESAGEM   (azul)
#   entre 1 e 5    -> DENTRO DO INTERVALO  (verde)
#   abaixo/acima   -> FORA DO INTERVALO    (vermelho)
SEQUENCIA_DE_PESOS = [
    0.0, 0.0,
    2.5, 3.0, 3.2,      # peça boa
    0.0, 0.0,
    0.5, 0.8,           # peça leve demais
    0.0, 0.0,
    6.5, 7.0,           # peça pesada demais
    0.0,
]


class BalancaSimulada:
    """Faz o papel da balança real: a cada leitura devolve o próximo peso."""

    def __init__(self, pesos):
        self.pesos = pesos
        self.indice = 0

    def proximo_peso(self):
        peso = self.pesos[self.indice]
        # Avança para o próximo; ao chegar no fim, volta para o começo.
        self.indice = (self.indice + 1) % len(self.pesos)
        return peso


def cor_do_status(texto_status):
    """Escolhe a cor de fundo de acordo com o status atual da tela."""
    if "DENTRO" in texto_status:
        return "#27AE60"   # verde
    if "FORA" in texto_status:
        return "#E74C3C"   # vermelho
    return "#2980B9"       # azul (aguardando)


def main():
    app = QtWidgets.QApplication(sys.argv)

    # 1) Cria a janela principal real do sistema.
    janela = MainApp()
    janela.setWindowTitle("Sistema de Pesagem — MODO DEMONSTRAÇÃO")
    janela.resize(480, 340)

    # 2) Define o intervalo aceito (como se um produto tivesse sido escolhido).
    janela.min_weight = PESO_MINIMO
    janela.max_weight = PESO_MAXIMO

    # 3) Liga a balança simulada no lugar da leitura da porta serial real.
    balanca = BalancaSimulada(SEQUENCIA_DE_PESOS)
    janela.read_weight_from_serial = balanca.proximo_peso

    # 4) Monta a tela: título + peso + status, um embaixo do outro.
    titulo = QtWidgets.QLabel(
        f"Produto DEMO  •  intervalo aceito: {PESO_MINIMO:.1f} – {PESO_MAXIMO:.1f} Kg"
    )
    titulo.setAlignment(QtCore.Qt.AlignCenter)
    titulo.setStyleSheet("font-size: 14px; color: #555; padding: 8px;")

    janela.label.setAlignment(QtCore.Qt.AlignCenter)
    janela.label.setStyleSheet("font-size: 44px; font-weight: bold; padding: 20px;")
    janela.statusLabel.setAlignment(QtCore.Qt.AlignCenter)

    central = QtWidgets.QWidget()
    layout = QtWidgets.QVBoxLayout(central)
    layout.addWidget(titulo)
    layout.addWidget(janela.label)
    layout.addWidget(janela.statusLabel)
    janela.setCentralWidget(central)

    # 5) A cada 800 ms: lê o próximo peso e atualiza a tela.
    def tick():
        janela.update_weight()                  # roda a lógica REAL do sistema
        status = janela.statusLabel.text()
        cor = cor_do_status(status)
        janela.statusLabel.setStyleSheet(
            f"font-size: 20px; font-weight: bold; color: white; "
            f"background-color: {cor}; border-radius: 8px; padding: 10px;"
        )

    timer = QtCore.QTimer()
    timer.timeout.connect(tick)
    timer.start(800)   # dispara a cada 0,8 segundo

    janela.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
