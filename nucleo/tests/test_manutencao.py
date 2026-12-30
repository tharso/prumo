import json
from datetime import date
from typing import get_type_hints

import pytest

from conftest import RAIZ_PROJETO
from prumo.manutencao import aviso_de_manutencao


def test_interface_declara_retorno_str_ou_none():
    assert get_type_hints(aviso_de_manutencao)["return"] == str | None


@pytest.mark.parametrize(
    ("hoje", "esperado"),
    [
        (date(2026, 8, 30), None),
        (date(2026, 8, 31), "7 dias"),
        (date(2026, 9, 1), "8 dias"),
    ],
)
def test_lembrete_comeca_no_setimo_dia(hoje, esperado):
    aviso = aviso_de_manutencao(
        hoje=hoje, data_versao="2026-08-24", ambiente={}
    )

    if esperado is None:
        assert aviso is None
    else:
        assert esperado in aviso


def test_data_ilegivel_cala_sem_sinal_de_falha():
    assert aviso_de_manutencao(
        hoje=date(2026, 9, 1), data_versao="ontem", ambiente={}
    ) is None


def test_data_futura_cala_sem_sinal_de_falha():
    assert aviso_de_manutencao(
        hoje=date(2026, 8, 23), data_versao="2026-08-24", ambiente={}
    ) is None


def test_limiar_invalido_cala_sem_sinal_de_falha():
    assert aviso_de_manutencao(
        hoje=date(2026, 9, 1), ambiente={}, limiar="sete"
    ) is None


def test_variavel_nao_vazia_silencia_e_vazia_mantem_ativo(monkeypatch):
    from prumo import manutencao

    nome = "PRUMO_SEM_AVISO_DE_IDADE"
    # Data fixa no módulo, argumento omitido: o caminho default segue
    # exercitado sem depender da idade real do pacote.
    monkeypatch.setattr(manutencao, "__data_versao__", "2026-08-24")

    assert aviso_de_manutencao(
        hoje=date(2026, 9, 1), ambiente={nome: "1"}
    ) is None
    assert aviso_de_manutencao(
        hoje=date(2026, 9, 1), ambiente={nome: ""}
    ) is not None


def test_lembrete_de_oito_dias_tem_texto_exato_em_uma_linha():
    aviso = aviso_de_manutencao(
        hoje=date(2026, 9, 1), data_versao="2026-08-24", ambiente={}
    )

    assert "\n" not in aviso
    assert aviso == (
        "Esta versão está em uso há 8 dias; vale conferir se saiu uma nova. "
        "No Claude: `claude plugin update prumo@prumo`. "
        "No Codex: `codex plugin marketplace upgrade prumo` e depois "
        "`codex plugin add prumo@prumo`. "
        "Depois de atualizar no Codex, abra `codex` no terminal e confie o hook "
        "de novo (`Hooks need review`); sem isso o Prumo não entra na abertura "
        "das sessões de lá."
    )


def test_texto_declara_so_manutencao_e_repete_os_comandos_do_onboarding():
    # Data fixa como nos irmãos: o texto é o contrato, não a idade do pacote.
    aviso = aviso_de_manutencao(
        hoje=date(2026, 9, 1), data_versao="2026-08-24", ambiente={}
    )
    readme = (RAIZ_PROJETO / "README.md").read_text(encoding="utf-8")
    comandos = (
        "claude plugin update prumo@prumo",
        "codex plugin marketplace upgrade prumo",
        "codex plugin add prumo@prumo",
    )

    assert "8 dias" in aviso
    assert "vale conferir se saiu uma nova" in aviso
    assert "há uma versão nova" not in aviso.lower()
    for comando in comandos:
        assert comando in aviso
        assert comando in readme
    for marco in ("Hooks need review", "confie o hook de novo"):
        assert marco in aviso
        assert marco in readme


def test_readme_explica_confianca_inicial_e_apos_atualizacao_do_codex():
    readme = (RAIZ_PROJETO / "README.md").read_text(encoding="utf-8")
    paragrafos = readme.split("\n\n")

    assert (
        "No Codex, hooks de plugin exigem confiança concedida na primeira sessão "
        "interativa de terminal (`Hooks need review`); em execução não interativa, "
        "hook não confiado é pulado em silêncio. Confiar o hook não leva o estado "
        "do workspace para outras pastas."
    ) not in readme
    assert (
        "No Codex, hooks de plugin só rodam depois de receber confiança. O pedido "
        "aparece ao abrir `codex` no terminal (`Hooks need review`): na primeira "
        "vez e de novo depois de atualizar o plugin. Sem a confiança, o Prumo "
        "não entra na abertura das sessões e nada na conversa avisa — nem no app "
        "do Codex, nem em execução não interativa, onde o hook aparece como "
        "pulado ou `Failed`. Quem usa o app do Codex também concede a confiança "
        "pelo terminal. Confiar o hook não leva o estado do workspace para outras "
        "pastas."
    ) in paragrafos
    assert (
        "```sh\n"
        "codex plugin marketplace upgrade prumo\n"
        "codex plugin add prumo@prumo\n"
        "```\n\n"
        "Depois de atualizar no Codex, abra `codex` no terminal e confie o hook "
        "de novo quando aparecer `Hooks need review`. Até lá, o Prumo fica fora "
        "da abertura das sessões do Codex.\n\n"
    ) in readme


@pytest.mark.parametrize(
    "etapa",
    ["_esta_silenciado", "_hoje_utc", "_ler_data", "_montar_mensagem"],
)
def test_falha_em_cada_etapa_preserva_envelope_byte_a_byte(
    etapa, monkeypatch, capsys
):
    from prumo import manutencao, sonda

    monkeypatch.setattr(manutencao, "__data_versao__", "2000-01-01")
    monkeypatch.setenv("PRUMO_SEM_AVISO_DE_IDADE", "1")
    sonda.sondar(usar_hook=True)
    anterior = capsys.readouterr().out

    def falhar(*_argumentos, **_opcoes):
        raise RuntimeError("falha injetada")

    monkeypatch.setenv("PRUMO_SEM_AVISO_DE_IDADE", "")
    monkeypatch.setattr(manutencao, etapa, falhar)
    sonda.sondar(usar_hook=True)
    depois = capsys.readouterr().out

    envelope = json.loads(depois)
    assert envelope["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert depois == anterior
