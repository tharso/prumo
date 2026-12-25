import json
import time
from datetime import datetime, timezone

import pytest


AGORA = datetime(2026, 12, 8, 15, 20)


@pytest.fixture
def workspace(tmp_path, executar_cli):
    caminho = tmp_path / "casa"
    assert executar_cli("setup", caminho).returncode == 0
    return caminho


@pytest.mark.parametrize("separador", ["\u2028", "\u2029", "\x85", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e"])
@pytest.mark.parametrize("fim", ["\n", "\r\n"])
@pytest.mark.parametrize("decisao", ["concluir", "reabrir"])
def test_separador_unicode_no_corpo_nao_quebra_linha_fisica(workspace, separador, fim, decisao):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    marca = " " if decisao == "concluir" else "X"
    data = f"  — concluído em 2026-12-07{fim}" if decisao == "reabrir" else ""
    corpo = f"  antes{separador}continua na mesma linha física{fim}"
    rodape = f"  — inbox um.md, despachado em 2026-08-01{fim}"
    antes = f"# Pauta{fim}- [{marca}] Café{fim}{corpo}{rodape}{data}{fim}- [ ] Outra{fim}".encode()
    pauta.write_bytes(antes)

    codigo, resultado = operar_conclusao("cafe", decisao, caminho=workspace, instante=AGORA)

    if decisao == "concluir":
        esperado = antes.replace(b"- [ ] Caf", b"- [x] Caf").replace(
            rodape.encode(), (rodape + f"  — concluído em 2026-12-08{fim}").encode()
        )
    else:
        esperado = antes.replace(b"- [X] Caf", b"- [ ] Caf").replace(data.encode(), b"")
    assert codigo == 0
    assert resultado["origem_entrada"] == "inbox um.md"
    assert pauta.read_bytes() == esperado


@pytest.mark.parametrize("fim", ["\n", "\r\n"])
@pytest.mark.parametrize("data_no_fim", [True, False])
@pytest.mark.parametrize("decisao", ["concluir", "reabrir"])
def test_aberta_com_data_antiga_substitui_ao_concluir_e_nao_grava_ao_reabrir(
    workspace, fim, data_no_fim, decisao
):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    linha_antiga = f"  — concluído em 2026-12-01{fim}"
    corpo = f"  texto do dono{fim}  — inbox um.md, despachado em 2026-08-01{fim}"
    corpo = corpo + linha_antiga if data_no_fim else linha_antiga + corpo
    antes = f"- [ ] Café{fim}{corpo}{fim}- [ ] Outra{fim}".encode()
    pauta.write_bytes(antes)
    gravado_em = pauta.stat().st_mtime_ns

    codigo, resultado = operar_conclusao("cafe", decisao, caminho=workspace, instante=AGORA)

    assert codigo == 0
    if decisao == "reabrir":
        assert resultado["mensagem"] == "Essa entrada já está aberta."
        assert pauta.read_bytes() == antes
        assert pauta.stat().st_mtime_ns == gravado_em
    else:
        assert resultado["mensagem"] == "Concluída em 2026-12-08: Café."
        corpo_sem_data = corpo.replace(linha_antiga, "")
        assert pauta.read_bytes() == (
            f"- [x] Café{fim}{corpo_sem_data}  — concluído em 2026-12-08{fim}{fim}- [ ] Outra{fim}"
        ).encode()


@pytest.mark.parametrize("decisao", ["concluir", "reabrir"])
@pytest.mark.parametrize("marca", [" ", "x"])
def test_ambiguidade_sem_origem_pede_trecho_mais_especifico(workspace, decisao, marca):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    antes = f"- [{marca}] Café pequeno\n- [{marca}] Café grande\n".encode()
    pauta.write_bytes(antes)

    codigo, resultado = operar_conclusao("cafe", decisao, caminho=workspace, instante=AGORA)

    assert codigo == 1
    assert resultado["mensagem"] == (
        "Mais de uma entrada corresponde ao trecho; use um trecho mais específico para desempatar."
    )
    assert resultado["candidatas"] == [
        {"manchete": "Café pequeno", "origem": None},
        {"manchete": "Café grande", "origem": None},
    ]
    assert pauta.read_bytes() == antes


@pytest.mark.parametrize("decisao", ["concluir", "reabrir"])
def test_nada_corresponde_nao_grava(workspace, decisao):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    antes = b"- [ ] Outra aberta\n- [x] Outra concluida\n"
    pauta.write_bytes(antes)

    codigo, resultado = operar_conclusao("inexistente", decisao, caminho=workspace, instante=AGORA)

    assert codigo == 1
    assert resultado["mensagem"] == "Nenhuma entrada da pauta corresponde ao trecho."
    assert resultado["candidatas"] == []
    assert pauta.read_bytes() == antes


@pytest.mark.parametrize("decisao", ["concluir", "reabrir"])
@pytest.mark.parametrize("preparo", ["ausente", "utf8_invalido"])
def test_falha_de_leitura_da_pauta_e_relatada(workspace, decisao, preparo):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    if preparo == "ausente":
        pauta.unlink()
        mensagem = "Pauta.md não existe."
    else:
        pauta.write_bytes(b"\xff")
        mensagem = "Pauta.md não contém texto UTF-8."

    codigo, resultado = operar_conclusao("cafe", decisao, caminho=workspace, instante=AGORA)

    assert codigo == 1
    assert resultado["mensagem"] == mensagem
    assert resultado["problemas"] == [mensagem]
    assert not pauta.exists() if preparo == "ausente" else pauta.read_bytes() == b"\xff"


@pytest.mark.parametrize("decisao", ["concluir", "lixo"])
def test_cli_recusa_caminho_que_nao_e_workspace(tmp_path, executar_cli, decisao):
    caminho = tmp_path / "pasta-do-dono"
    caminho.mkdir()
    documento = caminho / "anotacao.md"
    documento.write_bytes(b"conteudo do dono\n")

    saida = executar_cli("pauta", "cafe", decisao, "--workspace", caminho, "--json")

    assert saida.returncode == 1
    assert saida.stderr == ""
    assert json.loads(saida.stdout) == {
        "status": "recusado", "problemas": ["O caminho não é um workspace do Prumo."],
        "acoes": [], "mensagem": "O caminho não é um workspace do Prumo.",
        "workspace": str(caminho.resolve()), "item": None, "id": None,
        "destino": "lixo" if decisao == "lixo" else None,
        "manchete": None, "origem_entrada": None, "candidatas": [],
    }
    assert list(caminho.iterdir()) == [documento]
    assert documento.read_bytes() == b"conteudo do dono\n"


@pytest.mark.parametrize("em", [None, "2026-12-09"])
def test_instante_utc_usa_data_civil_local(workspace, monkeypatch, em):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    antes = b"- [ ] Cafe\n"
    pauta.write_bytes(antes)
    instante = datetime(2026, 12, 9, 1, 30, tzinfo=timezone.utc)
    try:
        with monkeypatch.context() as ambiente:
            ambiente.setenv("TZ", "Etc/GMT+3")
            time.tzset()
            codigo, resultado = operar_conclusao("cafe", "concluir", caminho=workspace, instante=instante, em=em)
    finally:
        time.tzset()

    if em is None:
        assert codigo == 0
        assert resultado["mensagem"] == "Concluída em 2026-12-08: Cafe."
        assert pauta.read_bytes() == "- [x] Cafe\n  — concluído em 2026-12-08\n".encode()
    else:
        assert codigo == 1
        assert resultado["mensagem"] == "A data de conclusão não pode estar no futuro."
        assert pauta.read_bytes() == antes


@pytest.mark.parametrize("decisao", ["concluir", "reabrir", "lixo", "regime"])
@pytest.mark.parametrize(
    "conteudo",
    [
        "- [{marca}] Café\r- [{marca}] Chá\r",
        "- [{marca}] Café\r\n- [{marca}] Chá\r",
        "- [{marca}] Café\r- [{marca}] Chá\n",
    ],
)
def test_fim_de_linha_cr_solto_recusa_todos_os_gestos_sem_gravar(
    workspace, executar_cli, monkeypatch, decisao, conteudo
):
    import prumo.pauta_conclusao as modulo

    class Relogio(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 8, 15, 20)

    monkeypatch.setattr(modulo, "datetime", Relogio)
    pauta = workspace / "Pauta.md"
    antes = conteudo.format(marca="x" if decisao == "reabrir" else " ").encode()
    pauta.write_bytes(antes)
    gravado_em = pauta.stat().st_mtime_ns
    caminhos = sorted(str(item.relative_to(workspace)) for item in workspace.rglob("*"))
    argumentos = ("regime", "cha", "a-vista") if decisao == "regime" else ("pauta", "cha", decisao)

    saida = executar_cli(*argumentos, "--workspace", workspace, "--json")

    assert saida.returncode == 1
    assert saida.stderr == ""
    resultado = json.loads(saida.stdout)
    assert resultado["status"] == "recusado"
    assert resultado["mensagem"] == (
        "A Pauta usa um fim de linha que o Neo não reconhece; nada foi gravado."
    )
    assert pauta.read_bytes() == antes
    assert pauta.stat().st_mtime_ns == gravado_em
    assert sorted(str(item.relative_to(workspace)) for item in workspace.rglob("*")) == caminhos
