"""Geração de etiquetas para impressora térmica Zebra (linguagem ZPL).

A Zebra ZD220 trabalha em "dots" (pontos) a 203 DPI. Estas funções convertem
entre dots e milímetros e validam os placeholders usados no template da
etiqueta (ex: {PRODUTO}, [OP_COMPLETO]).
"""

import re

DPI = 203  # Zebra ZD220 — 203 pontos por polegada

# Placeholders que o sistema sabe preencher na etiqueta.
VARIAVEIS_SISTEMA = {
    "PRODUTO":       "Nome do produto selecionado",
    "CLIENTE":       "Nome do cliente",
    "OP_COMPLETO":   "OP + sequencial (ex: 12345OP0001)",
    "CODIGO_BARRAS": "Código de barras do produto",
    "PESO":          "Peso atual da pesagem (Kg)",
    "MIN":           "Peso mínimo configurado",
    "MAX":           "Peso máximo configurado",
    "DATA_HORA":     "Data e hora da pesagem",
}
VARIAVEIS_VALIDAS = set(VARIAVEIS_SISTEMA.keys())

# Detecta qualquer placeholder no formato {NOME} ou [NOME].
_RE_PLACEHOLDER = re.compile(r"\{([A-Za-z_0-9]+)\}|\[([A-Za-z_0-9]+)\]")


def dots_to_mm(dots):
    """Converte pontos da impressora para milímetros."""
    return round(dots * 25.4 / DPI, 1)


def mm_to_dots(mm):
    """Converte milímetros para pontos. Garante o mínimo de 1 (ZPL não aceita 0)."""
    return max(1, round(mm * DPI / 25.4))


class PrinterManager:
    """Monta o ZPL da etiqueta e valida o template configurado."""

    ZPL_TEMPLATE_PADRAO = (
        "^XA\n"
        "^PW{LABEL_WIDTH}\n"
        "^LL{LABEL_HEIGHT}\n"
        "^FO20,20^A0N,30,30^FD{PRODUTO}^FS\n"
        "^FO20,70^A0N,25,25^FD{OP_COMPLETO}^FS\n"
        "^XZ"
    )

    def __init__(self, largura_mm=50, altura_mm=30):
        self.largura_mm = largura_mm
        self.altura_mm = altura_mm

    @staticmethod
    def get_template_variables(zpl):
        """Extrai todos os placeholders {NOME}/[NOME] de um ZPL.

        Retorna um set de (texto_original, nome_sem_brackets).
        """
        encontrados = set()
        for m in _RE_PLACEHOLDER.finditer(zpl):
            nome = (m.group(1) or m.group(2)).upper()
            encontrados.add((m.group(0), nome))
        return encontrados

    @staticmethod
    def validate_template_variables(zpl):
        """Separa os placeholders em (válidos, desconhecidos).

        Válido = existe em VARIAVEIS_SISTEMA. Desconhecido = digitado errado
        ou inexistente, e por isso não seria preenchido na impressão.
        """
        placeholders = PrinterManager.get_template_variables(zpl)
        validos = {(orig, nome) for orig, nome in placeholders if nome in VARIAVEIS_VALIDAS}
        desconhecidos = {(orig, nome) for orig, nome in placeholders if nome not in VARIAVEIS_VALIDAS}
        return validos, desconhecidos

    def generate_zpl(self, data):
        """Substitui os placeholders pelos dados reais e devolve o ZPL final."""
        zpl = (
            self.ZPL_TEMPLATE_PADRAO
            .replace("{LABEL_WIDTH}", str(mm_to_dots(self.largura_mm)))
            .replace("{LABEL_HEIGHT}", str(mm_to_dots(self.altura_mm)))
            .replace("{PRODUTO}", str(data.get("produto", ""))[:40])
            .replace("{OP_COMPLETO}", str(data.get("op_completo", ""))[:40])
        )
        return zpl
