# Sistema de Pesagem — Suíte de Testes Automatizados

Projeto que simula um **sistema de pesagem industrial** em Python/PyQt5 — com
balança, impressora térmica e banco de dados — usado para demonstrar uma suíte
de **testes automatizados** (caixa-preta e caixa-branca) bem estruturada.

O objetivo do repositório é mostrar **como eu testo software**: isolamento de
dependências externas, cobertura de casos de borda e testes de interface gráfica.

---

## O que este projeto demonstra

- **Testes que rodam sem hardware nem rede.** Balança, impressora, API de RH e banco
  SQL Server são todos simulados (mocks/fakes). A suíte completa roda em menos de 1
  segundo, em qualquer máquina, sem nenhuma dependência externa.
- **Separação clara entre caixa-preta e caixa-branca**, com nomes de teste em
  português que descrevem o cenário e o resultado esperado.
- **Isolamento real entre testes:** cada teste de banco usa um SQLite temporário
  próprio, criado e destruído automaticamente — um teste nunca interfere no outro.
- **Cobertura de casos de borda**, não só do "caminho feliz": dados vazios, bytes de
  ruído, entradas corrompidas, IDs inexistentes, etc.
- **Teste de interface gráfica (PyQt5)** com `pytest-qt`, simulando cliques e digitação
  reais do usuário.

| Tipo | Arquivo | Testes |
|---|---|---|
| Caixa-preta | [`tests/test_black_box.py`](tests/test_black_box.py) | 18 |
| Caixa-branca | [`tests/test_white_box.py`](tests/test_white_box.py) | 28 |
| **Total** | | **46 ✅** |

---

## Como rodar

```bash
# 1. Crie e ative um ambiente virtual (opcional, recomendado)
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate # Linux/Mac

# 2. Instale as dependências
pip install -r requirements.txt

# 3. Rode os testes
pytest
```

Saída esperada:

```
============================= 46 passed in 0.84s ==============================
```

---

## Modo demonstração (ver a interface funcionando)

Para **ver a tela rodando** sem balança, login ou banco de dados, use o modo
demonstração. Ele abre a janela de pesagem com uma **balança simulada**: o peso
muda sozinho e a tela reage em tempo real (azul = aguardando, verde = dentro do
intervalo, vermelho = fora).

```bash
python demo.py
```

> O `demo.py` reaproveita a **lógica real** do sistema (`MainApp.update_weight`) —
> só troca a leitura da balança física por uma sequência simulada.

---

## Como a suíte foi pensada

### Caixa-preta — o que o usuário vê

Testa o comportamento visível, sem olhar o código por dentro. Exemplos:

- Login com campos vazios mostra erro **sem** chamar a API.
- Peso de 3,0 Kg num intervalo [1,0 – 5,0] exibe **"PESO DENTRO DO INTERVALO"**;
  fora disso, **"PESO FORA DO INTERVALO"**.
- Excluir um cliente remove também todos os produtos vinculados a ele.
- Reimprimir uma etiqueta muda o status do histórico de "não impresso" para "impresso".

### Caixa-branca — a lógica por dentro

Escolhe entradas que cobrem todos os caminhos de cada função. Exemplos:

- **Decodificação do protocolo Toledo:** converte os bytes da balança em peso,
  inclusive descartando ruído (`b'\xff\xfe 002.750 \r\n'` → `2.75`).
- **Hash de senha:** verifica que é SHA-256 (64 chars hex), determinístico e com
  sal por matrícula — senha nunca em texto puro.
- **Conversão de medidas da etiqueta:** dots ↔ mm para a Zebra ZD220 (203 DPI),
  garantindo o mínimo de 1 dot.
- **Geração de código OP sequencial:** `VIHT0001`, `VIHT0002`… e o reset do contador
  ao trocar a OP do produto.

O catálogo completo dos 46 testes, com cenário e resultado de cada um, está em
[`docs/TESTES.md`](docs/TESTES.md).

---

## Estrutura

```
.
├── app.py              # UI PyQt5: login + tela de pesagem (lógica testada)
├── auth_service.py     # Autenticação: hash de senha, perfil por setor
├── db.py               # Persistência local em SQLite (clientes, produtos, histórico)
├── db_remote.py        # Banco remoto de usuários (mockado nos testes)
├── printer_manager.py  # Geração de etiqueta ZPL para impressora Zebra
├── tests/
│   ├── conftest.py         # Fixtures e mocks globais
│   ├── test_black_box.py   # 18 testes de comportamento
│   └── test_white_box.py   # 28 testes de lógica interna
└── docs/TESTES.md      # Catálogo detalhado dos testes
```

---

## Stack

Python · PyQt5 · pytest · pytest-qt · SQLite · unittest.mock
