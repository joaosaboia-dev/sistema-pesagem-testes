"""Acesso ao banco remoto de usuários (SQL Server via pyodbc).

Centraliza os usuários/perfis para que várias estações de pesagem
compartilhem o mesmo cadastro. Nos testes esta classe é totalmente
mockada — nenhuma conexão real é aberta.

A string de conexão é montada a partir de variáveis de ambiente.
"""

import os

import pyodbc  # nos testes é substituído por um MagicMock (ver conftest.py)


def _connection_string():
    return (
        "DRIVER={ODBC Driver 17 for SQL Server};"
        f"SERVER={os.environ.get('DB_SERVER', 'localhost')};"
        f"DATABASE={os.environ.get('DB_NAME', 'pesagem')};"
        f"UID={os.environ.get('DB_USER', 'sa')};"
        f"PWD={os.environ.get('DB_PASSWORD', '')}"
    )


class RemoteDB:
    """Wrapper fino sobre pyodbc para o cadastro de usuários."""

    def __init__(self):
        self.conn = None

    def conectar(self):
        try:
            self.conn = pyodbc.connect(_connection_string(), timeout=5)
            return True
        except Exception as e:
            print(f"Erro ao conectar ao banco remoto: {e}")
            return False

    def buscar_usuario(self, matricula):
        cur = self.conn.cursor()
        cur.execute(
            "SELECT id, matricula, nome, setor, senha_hash, role, ativo, "
            "criado_em, situacao, filial FROM usuarios WHERE matricula = ?",
            matricula,
        )
        return cur.fetchone()

    def criar_usuario(self, matricula, nome, setor, senha_hash, role,
                      auto_aprovar=False, role_admin=False, filial=""):
        cur = self.conn.cursor()
        ativo = 1 if auto_aprovar else 0
        cur.execute(
            "INSERT INTO usuarios (matricula, nome, setor, senha_hash, role, "
            "ativo, role_admin, filial) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            matricula, nome, setor, senha_hash, role, ativo, int(role_admin), filial,
        )
        self.conn.commit()
        return True

    def inserir_historico_acesso(self, matricula, nome, setor):
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO historico_acesso (matricula, nome, setor) VALUES (?, ?, ?)",
            matricula, nome, setor,
        )
        self.conn.commit()

    def fechar(self):
        if self.conn is not None:
            self.conn.close()
            self.conn = None
