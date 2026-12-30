import json
import os
import stat
import sys
from datetime import date
from pathlib import Path
from unittest.mock import Mock

import pytest

from prumo import __version__
from prumo import __main__


INSTRUCAO_ESPERADA = (
    "Instrução de abertura: na primeira resposta desta sessão, apresente este estado "
    "ao usuário em até duas frases, seguindo a skill `sessao` do Prumo (ela define a "
    "oferta de despacho e as exceções). Se o usuário abriu com um pedido, atenda o pedido primeiro. "
    "Se este aviso chegou no meio de uma conversa que já vinha em andamento, "
    "siga o trabalho sem reapresentar o estado."
)


@pytest.fixture
def sem_aviso_de_idade(monkeypatch):
    monkeypatch.setenv("PRUMO_SEM_AVISO_DE_IDADE", "1")


def linha_esperada():
    versao_python = ".".join(map(str, sys.version_info[:3]))
    return f"Prumo {__version__} ativo — Python {versao_python}."


def assert_envelope_portatil(resultado):
    assert resultado.returncode == 0
    assert resultado.stderr == ""
    assert resultado.stdout.count("\n") == 1
    assert "Traceback" not in resultado.stdout
    envelope = json.loads(resultado.stdout)
    assert envelope["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    contexto = envelope["hookSpecificOutput"]["additionalContext"]
    assert contexto.startswith(linha_esperada())
    return contexto


def test_sonda_informa_versoes_sem_tocar_em_workspace(executar_cli):
    resultado = executar_cli("sonda")

    assert resultado.returncode == 0
    assert resultado.stderr == ""
    assert resultado.stdout == linha_esperada() + "\n"


@pytest.mark.parametrize("pasta", ["raiz", "subpasta", "atalho"])
def test_sonda_hook_resume_workspace_com_paridade_e_sem_escrever(
    pasta, tmp_path, executar_cli, monkeypatch, sem_aviso_de_idade
):
    workspace = tmp_path / "ativo"
    assert executar_cli("setup", workspace).returncode == 0
    (workspace / "Pauta.md").write_bytes(b"\xff")
    subpasta = workspace / "subpasta"
    subpasta.mkdir()
    atalho = tmp_path / "atalho"
    atalho.symlink_to(workspace, target_is_directory=True)
    seed = executar_cli("seed")
    monkeypatch.chdir({"raiz": workspace, "subpasta": subpasta, "atalho": atalho}[pasta])
    configuracao = tmp_path / "configuracao-xdg" / "prumo"
    antes = fotografar(workspace, configuracao)

    resultado = executar_cli("sonda", "--hook")

    contexto = assert_envelope_portatil(resultado)
    assert contexto.splitlines() == [
        linha_esperada(),
        *seed.stdout.splitlines(),
        INSTRUCAO_ESPERADA,
    ]
    assert fotografar(workspace, configuracao) == antes


@pytest.mark.parametrize("pasta", [".", "Inbox"], ids=["raiz", "subpasta"])
def test_sonda_hook_fala_quando_ponteiro_tem_outra_caixa(
    pasta, tmp_path, executar_cli, monkeypatch, sem_aviso_de_idade
):
    workspace = tmp_path / "ativo"
    assert executar_cli("setup", workspace).returncode == 0
    variante = workspace.with_name("ATIVO")
    if not variante.exists() or not variante.samefile(workspace):
        pytest.skip("O sistema de arquivos distingue maiúsculas de minúsculas.")
    ponteiro = tmp_path / "configuracao-xdg" / "prumo" / "config.json"
    ponteiro.write_text(
        json.dumps({"workspace_ativo": str(variante)}), encoding="utf-8"
    )
    monkeypatch.chdir(workspace / pasta)

    resultado = executar_cli("sonda", "--hook")

    assert "Inbox: vazia." in assert_envelope_portatil(resultado)


def test_sonda_hook_mantem_paridade_das_linhas_de_regime(
    tmp_path, executar_cli, monkeypatch, sem_aviso_de_idade
):
    workspace = tmp_path / "regimes"
    assert executar_cli("setup", workspace).returncode == 0
    (workspace / "Pauta.md").write_text(
        "# Pauta\n- [ ] Abrir portas [à vista, vence 2099-08-12]\n",
        encoding="utf-8",
    )
    seed = executar_cli("seed")
    monkeypatch.chdir(workspace)

    resultado = executar_cli("sonda", "--hook")

    contexto = assert_envelope_portatil(resultado)
    assert contexto.splitlines() == [
        linha_esperada(),
        *seed.stdout.splitlines(),
        INSTRUCAO_ESPERADA,
    ]
    assert "À vista: 1 — Abrir portas" in contexto


@pytest.mark.parametrize("pasta", ["outro-projeto", "ativo2"])
def test_sonda_hook_fora_do_workspace_cala_sem_consultar_nem_escrever(
    pasta, tmp_path, executar_cli, monkeypatch
):
    from prumo import manutencao, sonda

    monkeypatch.delenv("PRUMO_SEM_AVISO_DE_IDADE", raising=False)
    monkeypatch.setattr(manutencao, "_hoje_utc", lambda: date(2026, 9, 14))
    monkeypatch.setattr(manutencao, "__data_versao__", "2026-09-07")
    assert manutencao.aviso_de_manutencao() is not None
    consultar_aviso = Mock(wraps=sonda.aviso_de_manutencao)
    montar_resumo = Mock(wraps=sonda.resumir)
    monkeypatch.setattr(sonda, "aviso_de_manutencao", consultar_aviso)
    monkeypatch.setattr(sonda, "resumir", montar_resumo)
    workspace = tmp_path / "ativo"
    assert executar_cli("setup", workspace).returncode == 0
    sessao = tmp_path / pasta
    sessao.mkdir()
    monkeypatch.chdir(sessao)
    configuracao = tmp_path / "configuracao-xdg" / "prumo"
    antes = fotografar(workspace, configuracao)

    resultado = executar_cli("sonda", "--hook")

    assert (resultado.returncode, resultado.stdout, resultado.stderr) == (0, "", "")
    consultar_aviso.assert_not_called()
    montar_resumo.assert_not_called()
    assert fotografar(workspace, configuracao) == antes


def test_sonda_hook_cala_quando_pasta_da_sessao_e_indeterminavel(
    tmp_path, executar_cli, monkeypatch, sem_aviso_de_idade
):
    workspace = tmp_path / "ativo"
    assert executar_cli("setup", workspace).returncode == 0

    def pasta_apagada():
        raise OSError("pasta da sessão apagada")

    with monkeypatch.context() as contexto:
        contexto.setattr(os, "getcwd", pasta_apagada)
        resultado = executar_cli("sonda", "--hook")

    assert (resultado.returncode, resultado.stdout, resultado.stderr) == (0, "", "")


def test_sonda_hook_orienta_quando_nao_ha_workspace_utilizavel(
    executar_cli, sem_aviso_de_idade
):
    resultado = executar_cli("sonda", "--hook")

    contexto = assert_envelope_portatil(resultado)
    assert contexto.splitlines() == [
        linha_esperada(),
        "Nenhum workspace ativo pôde ser resolvido. "
        "Execute setup ou workspace usar para corrigir.",
    ]


def test_sonda_hook_orienta_quando_workspace_ativo_deixa_de_ser_valido(
    tmp_path, executar_cli, sem_aviso_de_idade
):
    workspace = tmp_path / "invalido"
    assert executar_cli("setup", workspace).returncode == 0
    (workspace / ".prumo").rename(workspace / ".identidade-removida")

    resultado = executar_cli("sonda", "--hook")

    contexto = assert_envelope_portatil(resultado)
    assert contexto.splitlines() == [
        linha_esperada(),
        f"O workspace ativo {workspace} não pôde ser usado. "
        "O caminho ainda não é um workspace utilizável. "
        f"Execute setup --readotar {workspace}.",
    ]


def test_sonda_hook_orienta_quando_ponteiro_aponta_para_pasta_inexistente(
    tmp_path, executar_cli, sem_aviso_de_idade
):
    workspace = tmp_path / "ativo"
    assert executar_cli("setup", workspace).returncode == 0
    workspace.rename(tmp_path / "movido")

    resultado = executar_cli("sonda", "--hook")

    contexto = assert_envelope_portatil(resultado)
    assert contexto.splitlines() == [
        linha_esperada(),
        f"O workspace ativo {workspace} não pôde ser usado. "
        f"O caminho {workspace} não existe. Execute workspace usar <outro caminho>.",
    ]


def test_sonda_hook_esconde_falha_inesperada_do_pipeline(
    tmp_path, executar_cli, monkeypatch, sem_aviso_de_idade
):
    from prumo import sonda as modulo_sonda

    workspace = tmp_path / "falha"
    assert executar_cli("setup", workspace).returncode == 0
    monkeypatch.chdir(workspace)

    def falhar_ao_ler(_caminho):
        raise RuntimeError("segredo interno")

    monkeypatch.setattr(modulo_sonda, "resumir", falhar_ao_ler)

    resultado = executar_cli("sonda", "--hook")

    contexto = assert_envelope_portatil(resultado)
    assert contexto.splitlines() == [
        linha_esperada(),
        "O estado do workspace não pôde ser preparado nesta abertura. "
        "A sessão pode continuar.",
    ]
    assert "segredo interno" not in resultado.stdout


def test_sonda_hook_acrescenta_so_uma_linha_de_lembrete_aos_sete_dias(
    tmp_path, executar_cli, monkeypatch
):
    from prumo import manutencao

    monkeypatch.setattr(manutencao, "_hoje_utc", lambda: date(2026, 9, 14))
    monkeypatch.setattr(manutencao, "__data_versao__", "2026-09-07")
    workspace = tmp_path / "lembrete"
    assert executar_cli("setup", workspace).returncode == 0
    monkeypatch.chdir(workspace)
    monkeypatch.setenv("PRUMO_SEM_AVISO_DE_IDADE", "1")
    sem_aviso = executar_cli("sonda", "--hook")
    contexto_sem_aviso = assert_envelope_portatil(sem_aviso)

    monkeypatch.delenv("PRUMO_SEM_AVISO_DE_IDADE")
    com_aviso = executar_cli("sonda", "--hook")

    contexto_com_aviso = assert_envelope_portatil(com_aviso)
    assert contexto_com_aviso.splitlines() == [
        *contexto_sem_aviso.splitlines(),
        "Esta versão está em uso há 7 dias; vale conferir se saiu uma nova. "
        "No Claude: `claude plugin update prumo@prumo`. "
        "No Codex: `codex plugin marketplace upgrade prumo` e depois "
        "`codex plugin add prumo@prumo`. "
        "Depois de atualizar no Codex, abra `codex` no terminal e confie o hook "
        "de novo (`Hooks need review`); sem isso o Prumo não entra na abertura "
        "das sessões de lá.",
    ]


def test_sonda_hook_preserva_envelope_no_piso_de_python(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["prumo", "sonda", "--hook"])

    codigo = __main__.main((3, 9, 6))

    captura = capsys.readouterr()
    assert codigo == 0
    assert captura.err == ""
    assert captura.out.count("\n") == 1
    assert "Traceback" not in captura.out
    envelope = json.loads(captura.out)
    saida = envelope["hookSpecificOutput"]
    assert saida["hookEventName"] == "SessionStart"
    assert saida["additionalContext"] == __main__.mensagem_de_versao((3, 9, 6))


def fotografar(*raizes):
    foto = {}
    for raiz in raizes:
        caminhos = [raiz]
        for pasta, diretorios, arquivos in os.walk(raiz, followlinks=False):
            caminhos.extend(Path(pasta) / nome for nome in diretorios + arquivos)
        for caminho_bruto in caminhos:
            caminho = Path(caminho_bruto)
            estado = caminho.lstat()
            conteudo = caminho.read_bytes() if stat.S_ISREG(estado.st_mode) else None
            foto[str(caminho)] = (
                stat.S_IFMT(estado.st_mode),
                conteudo,
                estado.st_mtime_ns,
            )
    return foto
