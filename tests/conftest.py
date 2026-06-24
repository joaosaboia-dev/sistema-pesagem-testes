"""Configurações globais do pytest — fixtures e mocks de ambiente."""

import sys
import pytest
from unittest.mock import MagicMock

# Substitui pyodbc (driver SQL Server) antes de qualquer import do projeto.
# O ambiente de testes não tem SQL Server instalado — o mock evita ImportError.
sys.modules.setdefault("pyodbc", MagicMock())


@pytest.fixture
def db(tmp_path, monkeypatch):
    """Banco SQLite isolado em diretório temporário para cada teste.

    O monkeypatch substitui data_path() para apontar ao tmp_path do pytest,
    garantindo isolamento total entre testes sem afetar nenhum banco real.
    """
    db_file = str(tmp_path / "test_pesagem.db")
    monkeypatch.setattr("db.data_path", lambda _: db_file)

    from db import DatabaseManager
    manager = DatabaseManager()
    yield manager
    manager.close()
