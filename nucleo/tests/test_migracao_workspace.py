import errno
import json
import os
from pathlib import Path

import pytest

from test_classificacao_workspace import _arvore, _identidade


def _ponteiro(nome, alvo=None):
    arquivo = Path(os.environ["XDG_CONFIG_HOME"]) / nome / "config.json"
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(
        json.dumps({"workspace_ativo": str(alvo)}) if alvo is not None else "{",
        encoding="utf-8",
    )
    return arquivo


def _origem(tmp_path):
    raiz = tmp_path / "casa antiga"
    raiz.mkdir()
    identidade = _identidade(raiz, '{"layout": 1, "criado_em": "2026-08-04"}', ".neoprumo")
    (raiz / "Pauta.md").write_text("# Pauta\n- [ ] Conferir migração\n", encoding="utf-8")
    (raiz / "Inbox").mkdir()
    return raiz, identidade


def _migrar(executar_cli, *args):
    resposta = executar_cli("workspace", "migrar", *args, "--json")
    dados = json.loads(resposta.stdout)
    assert set(dados) == {"status", "problemas", "acoes", "mensagem", "workspace"}
    return resposta.returncode, dados


def test_migracao_por_ponteiro_preserva_bytes_e_permite_operar(
    tmp_path, executar_cli, monkeypatch,
):
    raiz, identidade = _origem(tmp_path)
    bytes_identidade = identidade.read_bytes()
    antigo = _ponteiro("neoprumo", raiz)
    trava = Path(os.environ["XDG_STATE_HOME"]) / "neoprumo/locks/antiga.lock"
    trava.parent.mkdir(parents=True)
    trava.write_bytes(b"preservar")
    antes = antigo.read_bytes()

    codigo, dados = _migrar(executar_cli)

    assert codigo == 0
    assert antigo.read_bytes() == antes and trava.read_bytes() == b"preservar"
    assert str(antigo) in dados["mensagem"] and str(trava.parent) in dados["mensagem"]
    assert not identidade.exists()
    assert (raiz / ".prumo/workspace.json").read_bytes() == bytes_identidade
    with monkeypatch.context() as contexto:
        contexto.chdir(raiz)
        assert "Inbox" in executar_cli("sonda", "--hook").stdout
    assert executar_cli("captura", "nota").returncode == 0
    assert executar_cli("pauta", "Conferir migração", "concluir").returncode == 0
    assert executar_cli("doctor", "--reparar").returncode == 0
    assert executar_cli("doctor").returncode == 0
    codigo, dados = _migrar(executar_cli, raiz)
    assert codigo == 0 and "já está no nome novo" in dados["mensagem"]


@pytest.mark.parametrize("estado", [
    "inexistente", "arquivo", "ilegivel", "prumo_5", "marca_ocupada", "duas_marcas",
    "layout_mais_novo", "identidade_invalida", "identidade_ausente", "marca_antiga_invalida",
    "vazio", "sem_marca_com_sinal", "sem_marca_sem_sinal", "ponteiro_antigo_invalido",
])
def test_migracao_recusa_sem_escrever(estado, tmp_path, executar_cli, monkeypatch):
    raiz = tmp_path / "alvo"
    args = (raiz,)
    if estado == "ponteiro_antigo_invalido":
        _ponteiro("neoprumo")
        args = ()
    elif estado == "arquivo":
        raiz.write_bytes(b"arquivo")
    elif estado != "inexistente":
        raiz.mkdir()
    nomes = {"prumo_5": "PAUTA.md", "marca_ocupada": ".prumo",
             "sem_marca_com_sinal": "Projetos.md", "sem_marca_sem_sinal": "outro"}
    if estado in nomes:
        (raiz / nomes[estado]).touch()
    if estado in {"duas_marcas", "layout_mais_novo", "identidade_invalida"}:
        _identidade(raiz, {"layout_mais_novo": '{"layout": 2}',
                           "identidade_invalida": "{}"}.get(estado, '{"layout": 1}'))
    if estado == "duas_marcas":
        _identidade(raiz, marca=".neoprumo")
    if estado in {"marca_antiga_invalida", "identidade_ausente"}:
        (raiz / (".neoprumo" if estado == "marca_antiga_invalida" else ".prumo")).mkdir()
    if estado == "ilegivel":
        listar = Path.iterdir

        def negar(pasta):
            if pasta == raiz:
                raise PermissionError
            return listar(pasta)

        monkeypatch.setattr(Path, "iterdir", negar)

    antes = _arvore(tmp_path)
    assert _migrar(executar_cli, *args)[0] == 1
    assert _arvore(tmp_path) == antes


def test_destino_vazio_que_aparece_na_hora_do_rename_e_preservado(
    tmp_path, executar_cli, monkeypatch,
):
    from prumo import migracao_workspace

    raiz, identidade = _origem(tmp_path)
    mover = migracao_workspace.renomear_sem_substituir
    destino = raiz / ".prumo"
    inode = None

    def aparecer(origem, novo):
        nonlocal inode
        destino.mkdir()
        inode = destino.stat().st_ino
        mover(origem, novo)

    monkeypatch.setattr(migracao_workspace, "renomear_sem_substituir", aparecer)
    antes = _arvore(tmp_path)
    assert _migrar(executar_cli, raiz)[0] == 1
    assert identidade.is_file() and destino.stat().st_ino == inode
    assert _arvore(tmp_path) == antes | {str(destino.relative_to(tmp_path)): "/"}


def test_repeticao_conclui_ativacao_apos_falha_no_ponteiro(tmp_path, executar_cli, monkeypatch):
    raiz, identidade = _origem(tmp_path)

    def falhar(*args, **kwargs):
        raise OSError(errno.EIO, "gravação interrompida")

    with monkeypatch.context() as contexto:
        contexto.setattr(os, "link", falhar)
        codigo, dados = _migrar(executar_cli, raiz)
    assert codigo == 1
    assert dados["acoes"] == [f"Execute workspace migrar {raiz}."]
    assert dados["acoes"][0] in dados["mensagem"]
    assert not identidade.exists() and (raiz / ".prumo/workspace.json").is_file()
    assert _migrar(executar_cli, raiz)[0] == 0


@pytest.mark.parametrize("valido", [True, False])
def test_ponteiro_novo_preexistente_nao_e_sobrescrito(valido, tmp_path, executar_cli):
    raiz, _ = _origem(tmp_path)
    outro = tmp_path / "outro"
    assert executar_cli("setup", outro).returncode == 0
    ponteiro = _ponteiro("prumo", outro if valido else None)
    antes = ponteiro.read_bytes()

    codigo, dados = _migrar(executar_cli, raiz)

    assert codigo == 1
    assert dados["acoes"] == [f"Execute workspace usar {raiz}."]
    assert dados["acoes"][0] in dados["mensagem"]
    assert ponteiro.read_bytes() == antes
    assert (raiz / ".prumo/workspace.json").is_file()


@pytest.mark.parametrize("ramo", ["novo", "antigo", "prumo_5", "padrao", "antigo_migrado"])
def test_sonda_prioriza_ponteiros_antes_da_pasta_da_sessao(
    ramo, tmp_path, executar_cli, monkeypatch,
):
    raiz, _ = _origem(tmp_path)
    legado = tmp_path / "legado"
    sessao = legado / "filho"
    sessao.mkdir(parents=True)
    (legado / "PRUMO-CORE.md").touch()
    (tmp_path / "neutra").mkdir()
    if ramo in {"novo", "antigo", "antigo_migrado"}:
        _ponteiro("neoprumo", raiz)
    else:
        _ponteiro("neoprumo")
    if ramo == "novo":
        assert executar_cli("setup", tmp_path / "novo").returncode == 0
    if ramo == "antigo_migrado":
        (raiz / ".neoprumo").rename(raiz / ".prumo")
    monkeypatch.chdir(tmp_path / "neutra" if ramo in {"padrao", "antigo_migrado"} else sessao)
    antes = _arvore(tmp_path)
    if ramo == "novo":
        resposta = executar_cli("sonda", "--hook")
        assert (resposta.returncode, resposta.stdout, resposta.stderr) == (0, "", "")
        monkeypatch.chdir(tmp_path / "novo")
    resposta = executar_cli("sonda", "--hook")
    texto = json.loads(resposta.stdout)["hookSpecificOutput"]["additionalContext"]
    assert {
        "novo": "Inbox",
        "antigo": f"Há um workspace da fase NeoPrumo em {raiz}. Execute workspace migrar {raiz}.",
        "prumo_5": (
            "Este é o Prumo novo. Ele não lê nem altera a pasta do Prumo 5.\n"
            "Para começar no novo: Execute setup <outra pasta>.\n"
            'Para ficar no Prumo 5, volte para a linha v5. O passo a passo está na seção '
            '"Vindo do Prumo 5" do README: https://github.com/tharso/prumo#vindo-do-prumo-5'
        ),
        "padrao": "Nenhum workspace ativo", "antigo_migrado": "Nenhum workspace ativo",
    }[ramo] in texto
    assert _arvore(tmp_path) == antes


def test_ponteiro_antigo_vazio_nao_adota_a_pasta_da_sessao(
    tmp_path, executar_cli, monkeypatch,
):
    raiz, _ = _origem(tmp_path)
    ponteiro = _ponteiro("neoprumo")
    ponteiro.write_text('{"workspace_ativo": ""}', encoding="utf-8")
    monkeypatch.chdir(raiz)
    antes = _arvore(tmp_path)

    assert "workspace migrar" not in executar_cli("sonda", "--hook").stdout
    codigo, dados = _migrar(executar_cli)
    assert codigo == 1
    assert dados["acoes"] == ["Execute workspace migrar <caminho>."]
    assert dados["acoes"][0] in dados["mensagem"]
    assert _arvore(tmp_path) == antes
