"""Serviço de autenticação.

Valida o funcionário numa API de RH, confere a senha contra um banco
remoto de usuários e, no primeiro acesso, atribui o perfil automaticamente
conforme o setor.
"""

import os
import re
import time
import hashlib

import requests

from db_remote import RemoteDB

# A URL da API pode ser definida por variável de ambiente (com um default local).
API_BASE = os.environ.get("RH_API_BASE", "http://localhost:5000/api/funcionario")

SETOR_TI = "TECNOLOGIA DA INFORMACAO"

_ultima_tentativa = 0.0


def _hash_senha(matricula, senha):
    """SHA-256 com a matrícula como 'sal' — nunca guardamos senha em texto puro."""
    return hashlib.sha256(f"{matricula}:{senha}".encode("utf-8")).hexdigest()


def _hash_legacy(senha):
    """Hash antigo (sem sal), mantido só para validar senhas pré-migração."""
    return hashlib.sha256(senha.encode("utf-8")).hexdigest()


def _normalizar_matricula(valor):
    """Garante 6 dígitos com zeros à esquerda. CPF (11 díg.) passa intacto."""
    valor = valor.strip()
    if len(valor) <= 6 and valor.isdigit():
        return valor.zfill(6)
    return valor


def _rate_limit():
    """Espaça tentativas de login para mitigar força bruta."""
    global _ultima_tentativa
    decorrido = time.time() - _ultima_tentativa
    if decorrido < 2.0:
        time.sleep(2.0 - decorrido)
    _ultima_tentativa = time.time()


def validar_funcionario_api(valor):
    """Consulta a API de RH e devolve matrícula, nome e setor — ou None."""
    valor = valor.strip()
    if len(valor) == 11 and valor.isdigit():
        matricula = valor
    else:
        matricula = _normalizar_matricula(valor)
    try:
        resp = requests.get(f"{API_BASE}/{matricula}", timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            return {
                "matricula": data.get("matricula", "").strip(),
                "nome": data.get("nome", "").strip(),
                "setor": data.get("setor", "").strip(),
            }
        return None
    except requests.RequestException as e:
        print(f"Erro ao consultar API: {e}")
        return None


def check_credentials(matricula_input, senha):
    """Fluxo completo de login. Retorna dict com 'ok' e dados ou erro."""
    dados_api = validar_funcionario_api(matricula_input)
    if not dados_api:
        return {"ok": False, "erro": "Funcionário não encontrado na API"}

    remote = RemoteDB()
    if not remote.conectar():
        return {"ok": False, "erro": "Erro ao conectar ao banco remoto"}

    try:
        usuario = remote.buscar_usuario(dados_api["matricula"])
        if not usuario:
            return {"ok": False, "erro": "primeiro_acesso", "dados": dados_api}

        _, _, _, _, senha_hash, role, ativo, _, situacao, filial = usuario

        if not ativo:
            if situacao == "revogado":
                return {"ok": False, "erro": "Seu acesso foi revogado pelo administrador"}
            if situacao == "demitido":
                return {"ok": False, "erro": "Usuário demitido. Acesso não permitido."}
            return {"ok": False, "erro": "Acesso pendente de aprovação do administrador"}

        matricula = dados_api["matricula"]
        if senha_hash != _hash_senha(matricula, senha) and senha_hash != _hash_legacy(senha):
            _rate_limit()
            return {"ok": False, "erro": "Credenciais inválidas"}

        remote.inserir_historico_acesso(matricula, dados_api["nome"], dados_api["setor"])
        return {"ok": True, "role": role, "dados": dados_api, "filial": filial}
    finally:
        remote.fechar()


def cadastrar_senha(dados_api, senha, filial=""):
    """Cria o usuário no primeiro acesso, definindo o perfil pelo setor."""
    remote = RemoteDB()
    if not remote.conectar():
        return False
    try:
        matricula = dados_api["matricula"]
        hash_senha = _hash_senha(matricula, senha)
        setor = dados_api.get("setor", "").upper()

        # Perfil automático conforme o setor do funcionário.
        if SETOR_TI in setor:
            perfil = "admin"
            auto_aprovar = True
            role_admin = True
        elif "ENGENHARIA" in setor:
            perfil = "engenharia"
            auto_aprovar = True
            role_admin = False
        else:
            perfil = "operador"
            auto_aprovar = False
            role_admin = False

        return remote.criar_usuario(
            matricula, dados_api["nome"], dados_api["setor"],
            hash_senha, perfil, auto_aprovar=auto_aprovar, role_admin=role_admin,
            filial=filial,
        )
    finally:
        remote.fechar()
