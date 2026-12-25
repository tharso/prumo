import json
from datetime import datetime

import pytest


AGORA = datetime(2026, 12, 8, 15, 20)


@pytest.fixture(autouse=True)
def hoje_fixo(monkeypatch):
    import prumo.pauta_conclusao as modulo

    class Relogio(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 8, 15, 20).astimezone()

    monkeypatch.setattr(modulo, "datetime", Relogio)


@pytest.fixture
def workspace(tmp_path, executar_cli):
    caminho = tmp_path / "casa"
    assert executar_cli("setup", caminho).returncode == 0
    return caminho


@pytest.mark.parametrize("fim", ["\n", "\r\n"])
def test_concluir_hoje_preserva_todo_o_resto_byte_a_byte(workspace, fim):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    antes = fim.join([
        "# Pauta", "prosa do dono", "- [ ] Café [em espera, vence 2026-12-09]",
        "  detalhe  ", "  — inbox um.md, despachado em 2026-08-01",
        "", "  órfã", "- [ ] Outra", "",
    ]).encode()
    pauta.write_bytes(antes)

    codigo, resultado = operar_conclusao("cafe", "concluir", caminho=workspace, instante=AGORA)

    esperado = antes.replace(b"- [ ] Caf", b"- [x] Caf").replace(
        f"2026-08-01{fim}".encode(),
        f"2026-08-01{fim}  — concluído em 2026-12-08{fim}".encode(),
    )
    assert codigo == 0
    assert resultado["status"] == "concluido"
    assert pauta.read_bytes() == esperado


@pytest.mark.parametrize(
    ("em", "codigo_esperado", "mensagem"),
    [
        ("2026-08-01", 0, "Concluída em 2026-08-01: Café."),
        ("2026-12-09", 1, "A data de conclusão não pode estar no futuro."),
        ("2026-02-31", 1, "A data de conclusão deve existir e usar AAAA-MM-DD."),
        ("20261208", 1, "A data de conclusão deve existir e usar AAAA-MM-DD."),
        ("", 1, "A data de conclusão deve existir e usar AAAA-MM-DD."),
    ],
)
def test_concluir_com_data_declarada_so_grava_se_valida_e_nao_futura(
    workspace, em, codigo_esperado, mensagem
):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    antes = b"- [ ] Caf\xc3\xa9\n"
    pauta.write_bytes(antes)
    diario = workspace / "Diario" / "2026-08-01.md"
    diario.write_text("diário do dono\n")

    codigo, resultado = operar_conclusao(
        "cafe", "concluir", em=em, caminho=workspace, instante=AGORA
    )

    assert codigo == codigo_esperado
    assert resultado["mensagem"] == mensagem
    assert pauta.read_bytes() == (
        f"- [x] Café\n  — concluído em {em}\n".encode() if codigo == 0 else antes
    )
    assert diario.read_text() == "diário do dono\n"
    assert sorted(item.name for item in diario.parent.iterdir()) == ["2026-08-01.md"]


@pytest.mark.parametrize("marca", ["x", "X"])
@pytest.mark.parametrize("data", ["", "  — concluído em 2026-12-07\r\n"])
def test_reabrir_remove_so_a_linha_da_data_e_preserva_o_resto(workspace, marca, data):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    bloco = (
        f"- [{marca}] Café [à vista, vence 2026-12-09]\r\n"
        "  texto do dono  \r\n  — inbox um.md, despachado em 2026-08-01\r\n"
    )
    antes = f"# Pauta\r\n{bloco}{data}\r\n  órfã\r\n- [ ] Outra\r\n".encode()
    pauta.write_bytes(antes)

    codigo, resultado = operar_conclusao("cafe", "reabrir", caminho=workspace, instante=AGORA)

    assert codigo == 0
    assert resultado["mensagem"] == "Reaberta: Café."
    assert pauta.read_bytes() == antes.replace(
        f"- [{marca}] Café".encode(), "- [ ] Café".encode()
    ).replace(data.encode(), b"")


@pytest.mark.parametrize(
    ("decisao", "marca", "corpo", "mensagem"),
    [
        ("concluir", "x", "  — concluído em 2026-12-01\n", "Essa entrada já está concluída em 2026-12-01."),
        ("concluir", "X", "", "Essa entrada já está concluída, sem data."),
        ("reabrir", " ", "", "Essa entrada já está aberta."),
    ],
)
def test_repetir_estado_nao_grava_nem_troca_a_data(workspace, decisao, marca, corpo, mensagem):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    antes = f"- [{marca}] Café\n{corpo}".encode()
    pauta.write_bytes(antes)
    estado = pauta.stat()

    codigo, resultado = operar_conclusao("cafe", decisao, caminho=workspace, instante=AGORA)

    assert codigo == 0
    assert resultado["mensagem"] == mensagem
    assert pauta.read_bytes() == antes
    assert pauta.stat().st_mtime_ns == estado.st_mtime_ns


@pytest.mark.parametrize(
    ("decisao", "marca"), [("concluir", " "), ("concluir", "x"), ("reabrir", "X")]
)
@pytest.mark.parametrize(
    ("corpo", "problema"),
    [
        ("  — concluído em 2026-02-31\n", "data de conclusão é inválida"),
        ("  — concluído em ontem\n", "data de conclusão é inválida"),
        ("  — concluído em 2026-12-01\n  — concluído em 2026-12-02\n", "mais de uma linha de conclusão"),
    ],
)
def test_conclusao_malformada_recusa_sem_apagar_conteudo(workspace, decisao, marca, corpo, problema):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    antes = f"- [{marca}] Café\n{corpo}".encode()
    pauta.write_bytes(antes)

    codigo, resultado = operar_conclusao("cafe", decisao, caminho=workspace, instante=AGORA)

    assert codigo == 1
    assert problema in resultado["mensagem"]
    assert pauta.read_bytes() == antes


@pytest.mark.parametrize("decisao", ["concluir", "reabrir"])
@pytest.mark.parametrize("marca", [" ", "x"])
def test_ambiguidade_nunca_escolhe_sozinha_e_origem_desempata(workspace, decisao, marca):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    antes = (
        f"- [{marca}] Repetida\n  — inbox um.md, despachado em 2026-08-01\n"
        f"- [{marca}] Repetida\n  — acervo dois.md, incluído em 2026-08-02\n"
    ).encode()
    pauta.write_bytes(antes)

    codigo, resultado = operar_conclusao("repetida", decisao, caminho=workspace, instante=AGORA)

    assert codigo == 1
    assert resultado["candidatas"] == [
        {"manchete": "Repetida", "origem": "inbox um.md"},
        {"manchete": "Repetida", "origem": "acervo dois.md"},
    ]
    assert pauta.read_bytes() == antes
    codigo, resultado = operar_conclusao(
        "repetida", decisao, origem="acervo dois.md", caminho=workspace, instante=AGORA
    )
    assert codigo == 0
    assert resultado["origem_entrada"] == "acervo dois.md"
    assert pauta.read_bytes().split(b"- [")[1] == antes.split(b"- [")[1]


@pytest.mark.parametrize(("decisao", "marca"), [("concluir", " "), ("reabrir", "x")])
def test_corrida_recusa_sem_sobrescrever_o_que_mudou(workspace, decisao, marca):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    antes = f"- [{marca}] Café\n".encode()
    depois = antes + b"texto novo\n"
    pauta.write_bytes(antes)

    codigo, resultado = operar_conclusao(
        "cafe", decisao, caminho=workspace, instante=AGORA,
        antes_de_reconferir=lambda: pauta.write_bytes(depois),
    )

    assert codigo == 1
    assert resultado["mensagem"] == "A pauta mudou desde a leitura; tente de novo."
    assert pauta.read_bytes() == depois


def test_cli_conclui_hoje_repete_e_reabre_com_saida_completa(workspace, executar_cli):
    pauta = workspace / "Pauta.md"
    pauta.write_text("- [ ] Café\n")

    saida = executar_cli("pauta", "cafe", "concluir", "--workspace", workspace)
    assert saida.returncode == 0
    assert saida.stderr == ""
    assert saida.stdout == "Concluída em 2026-12-08: Café.\n"
    saida = executar_cli("pauta", "cafe", "concluir", "--em", "2026-12-07", "--workspace", workspace, "--json")
    assert json.loads(saida.stdout)["mensagem"] == "Essa entrada já está concluída em 2026-12-08."
    saida = executar_cli("pauta", "cafe", "reabrir", "--workspace", workspace)
    assert saida.returncode == 0
    assert saida.stderr == ""
    assert saida.stdout == "Reaberta: Café.\n"
    assert pauta.read_text() == "- [ ] Café\n"


@pytest.mark.parametrize(("decisao", "marca"), [("concluir", " "), ("reabrir", "x")])
def test_cli_ambiguo_mostra_candidatas_em_texto(workspace, executar_cli, decisao, marca):
    pauta = workspace / "Pauta.md"
    antes = (
        f"- [{marca}] Café\n  — inbox um.md, despachado em 2026-08-01\n"
        f"- [{marca}] Café\n  — acervo dois.md, incluído em 2026-08-01\n"
    ).encode()
    pauta.write_bytes(antes)

    saida = executar_cli("pauta", "cafe", decisao, "--workspace", workspace)

    assert saida.returncode == 1
    assert saida.stdout == ""
    assert saida.stderr == (
        "Mais de uma entrada corresponde ao trecho; use --origem para desempatar.\n"
        "- Café — inbox um.md\n- Café — acervo dois.md\n"
    )
    assert pauta.read_bytes() == antes


@pytest.mark.parametrize("marca", [" ", "x"])
def test_candidatas_indistinguiveis_pedem_diferenciar_texto(workspace, marca):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    antes = f"- [{marca}] Café\n- [{marca}] Café\n".encode()
    pauta.write_bytes(antes)

    codigo, resultado = operar_conclusao(
        "cafe", "concluir" if marca == " " else "reabrir", caminho=workspace, instante=AGORA
    )

    assert codigo == 1
    assert resultado["mensagem"] == "As candidatas são indistinguíveis; diferencie o texto à mão."
    assert len(resultado["candidatas"]) == 2
    assert pauta.read_bytes() == antes


@pytest.mark.parametrize(
    ("antes", "esperado"),
    [
        ("- [ ] Café\n", "- [x] Café\n  — concluído em 2026-12-08\n"),
        ("- [ ] Café", "- [x] Café\n  — concluído em 2026-12-08\n"),
        ("# Pauta\r\n- [ ] Café", "# Pauta\r\n- [x] Café\r\n  — concluído em 2026-12-08\r\n"),
        ("- [ ] Café\n  texto sem quebra", "- [x] Café\n  texto sem quebra\n  — concluído em 2026-12-08\n"),
    ],
)
def test_concluir_sem_corpo_e_sem_quebra_final(workspace, antes, esperado):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    pauta.write_bytes(antes.encode())
    assert operar_conclusao("cafe", "concluir", caminho=workspace, instante=AGORA)[0] == 0
    assert pauta.read_bytes() == esperado.encode()


def test_arquivo_misto_usa_a_quebra_da_propria_entrada(workspace):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    pauta.write_bytes(b"# Pauta\r\n- [ ] Cafe\n")

    assert operar_conclusao("cafe", "concluir", caminho=workspace, instante=AGORA)[0] == 0
    assert pauta.read_bytes() == "# Pauta\r\n- [x] Cafe\n  — concluído em 2026-12-08\n".encode()


@pytest.mark.parametrize("decisao", ["concluir", "reabrir"])
def test_falha_de_gravacao_preserva_pauta_e_relata_erro(workspace, decisao):
    from prumo.pauta_conclusao import operar_conclusao

    pauta = workspace / "Pauta.md"
    antes = f"- [{' ' if decisao == 'concluir' else 'X'}] Café\n".encode()
    pauta.write_bytes(antes)

    def falhar(*_):
        raise PermissionError("sem permissão")

    codigo, resultado = operar_conclusao(
        "cafe", decisao, caminho=workspace, instante=AGORA, gravador=falhar
    )

    assert codigo == 1
    assert resultado["mensagem"] == "Pauta.md não pôde ser gravada (sem permissão)."
    assert pauta.read_bytes() == antes


@pytest.mark.parametrize("decisao", ["lixo", "reabrir"])
def test_em_so_vale_para_concluir(workspace, executar_cli, decisao):
    pauta = workspace / "Pauta.md"
    antes = b"- [ ] Cafe\n"
    pauta.write_bytes(antes)

    saida = executar_cli(
        "pauta", "cafe", decisao, "--em", "2026-12-01", "--workspace", workspace, "--json"
    )

    assert saida.returncode == 1
    assert json.loads(saida.stdout)["mensagem"] == "--em só pode ser usado para concluir."
    assert pauta.read_bytes() == antes
