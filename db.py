"""Camada de persistência local em SQLite.

Guarda clientes, produtos e o histórico de pesagens. É a versão local
(offline) do sistema — o cadastro de usuários/perfis fica num banco remoto
separado (ver db_remote.py).
"""

import os
import sqlite3
from datetime import datetime


def data_path(relative_path):
    """Resolve o caminho do arquivo de dados ao lado do executável.

    Nos testes esta função é substituída (monkeypatch) por um arquivo
    temporário, garantindo que cada teste rode num banco isolado.
    """
    base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, relative_path)


class DatabaseManager:
    """CRUD de clientes, produtos e histórico de pesagens em SQLite."""

    def __init__(self):
        self.conn = sqlite3.connect(data_path("pesagem.db"))
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._criar_tabelas()

    # ─── Setup ────────────────────────────────────────────────────────────────

    def _criar_tabelas(self):
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS clientes (
                id   INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL UNIQUE
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS produtos (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                nome             TEXT NOT NULL,
                peso_min         REAL NOT NULL,
                peso_max         REAL NOT NULL,
                cliente_id       INTEGER NOT NULL,
                op               TEXT DEFAULT '',
                codigo_barras    TEXT DEFAULT '',
                unidade          TEXT DEFAULT 'Kg',
                ativo            INTEGER DEFAULT 1,
                ultima_sequencia INTEGER DEFAULT 0,
                FOREIGN KEY (cliente_id) REFERENCES clientes(id) ON DELETE CASCADE
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS historico_pesagem (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                produto_id   INTEGER,
                cliente_nome TEXT,
                produto_nome TEXT,
                peso         REAL,
                peso_min     REAL,
                peso_max     REAL,
                data_hora    TEXT,
                impresso     INTEGER DEFAULT 0
            )
            """
        )
        self.conn.commit()

    # ─── Clientes ───────────────────────────────────────────────────────────────

    def add_cliente(self, nome):
        cur = self.conn.cursor()
        cur.execute("INSERT INTO clientes (nome) VALUES (?)", (nome,))
        self.conn.commit()
        return cur.lastrowid

    def get_all_clientes(self):
        return self.conn.execute(
            "SELECT id, nome FROM clientes ORDER BY nome"
        ).fetchall()

    def get_cliente_by_name(self, nome):
        return self.conn.execute(
            "SELECT id, nome FROM clientes WHERE nome = ?", (nome,)
        ).fetchone()

    def update_cliente(self, cliente_id, novo_nome):
        self.conn.execute(
            "UPDATE clientes SET nome = ? WHERE id = ?", (novo_nome, cliente_id)
        )
        self.conn.commit()

    def delete_cliente(self, cliente_id):
        # ON DELETE CASCADE remove também os produtos vinculados.
        self.conn.execute("DELETE FROM clientes WHERE id = ?", (cliente_id,))
        self.conn.commit()

    # ─── Produtos ───────────────────────────────────────────────────────────────

    def add_produto(self, cliente_id, nome, peso_min, peso_max, op="", codigo_barras=""):
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO produtos (nome, peso_min, peso_max, cliente_id, op, codigo_barras)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (nome, peso_min, peso_max, cliente_id, op, codigo_barras),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_produtos_by_cliente(self, cliente_id):
        return self.conn.execute(
            "SELECT * FROM produtos WHERE cliente_id = ? ORDER BY nome", (cliente_id,)
        ).fetchall()

    def get_produto_by_name(self, nome):
        return self.conn.execute(
            "SELECT * FROM produtos WHERE nome = ?", (nome,)
        ).fetchone()

    def get_produto_by_id(self, produto_id):
        return self.conn.execute(
            "SELECT * FROM produtos WHERE id = ?", (produto_id,)
        ).fetchone()

    def update_produto(self, produto_id, nome, peso_min, peso_max, novo_op=""):
        atual = self.get_produto_by_id(produto_id)
        if atual is None:
            return
        op_atual = atual[5]
        # Trocar a OP zera o contador para a nova sequência começar do 0001.
        if novo_op != op_atual:
            self.conn.execute(
                """
                UPDATE produtos
                   SET nome = ?, peso_min = ?, peso_max = ?, op = ?, ultima_sequencia = 0
                 WHERE id = ?
                """,
                (nome, peso_min, peso_max, novo_op, produto_id),
            )
        else:
            self.conn.execute(
                """
                UPDATE produtos
                   SET nome = ?, peso_min = ?, peso_max = ?
                 WHERE id = ?
                """,
                (nome, peso_min, peso_max, produto_id),
            )
        self.conn.commit()

    def incrementar_sequencia(self, produto_id):
        """Gera o próximo código OP sequencial (ex: VIHT0001).

        Retorna None se o produto não existir ou não tiver OP configurada,
        bloqueando a impressão da etiqueta nesses casos.
        """
        produto = self.get_produto_by_id(produto_id)
        if produto is None:
            return None
        op = produto[5]
        if not op:
            return None
        proxima = produto[9] + 1
        self.conn.execute(
            "UPDATE produtos SET ultima_sequencia = ? WHERE id = ?",
            (proxima, produto_id),
        )
        self.conn.commit()
        return f"{op}{proxima:04d}"

    # ─── Histórico de pesagem ───────────────────────────────────────────────────

    def add_historico_pesagem(self, produto_id, cliente_nome, produto_nome,
                              peso, peso_min, peso_max, impresso=0):
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO historico_pesagem
                (produto_id, cliente_nome, produto_nome, peso, peso_min, peso_max, data_hora, impresso)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (produto_id, cliente_nome, produto_nome, peso, peso_min, peso_max,
             datetime.now().strftime("%Y-%m-%d %H:%M:%S"), impresso),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_historicos_pesagem(self):
        return self.conn.execute(
            "SELECT * FROM historico_pesagem ORDER BY id DESC"
        ).fetchall()

    def get_ultimo_historico(self):
        return self.conn.execute(
            "SELECT * FROM historico_pesagem ORDER BY id DESC LIMIT 1"
        ).fetchone()

    def atualizar_impresso(self, registro_id):
        self.conn.execute(
            "UPDATE historico_pesagem SET impresso = 1 WHERE id = ?", (registro_id,)
        )
        self.conn.commit()

    # ─── Encerramento ───────────────────────────────────────────────────────────

    def close(self):
        self.conn.close()
