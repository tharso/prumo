from pathlib import Path

import pytest


RAIZ = Path(__file__).parents[2]


def ler(nome):
    return (RAIZ / f"skills/{nome}/SKILL.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("nome", "frases"),
    [
        ("pauta", (
            "Muda regime ou prazo e conduz a remoção recuperável de uma entrada existente da Pauta.",
            "O regime omitido preserva o atual.",
            "Nunca escolha sozinho nem edite `Pauta.md` na mão.",
            "escolher o verbo não é confirmação",
        )),
        ("fim", (
            "Havendo fatos, somar os colhidos ao que a conversa prova.",
            "silêncio do disco não significa silêncio do dia",
            "Mostrar a proposta COMPLETA, exatamente como será gravada",
        )),
    ],
)
def test_frases_chave_anteriores_continuam_presentes(nome, frases):
    texto = ler(nome)
    for frase in frases:
        assert frase in texto


def test_descricao_da_pauta_inclui_concluir_e_reabrir():
    descricao = next(linha for linha in ler("pauta").splitlines() if linha.startswith("description:"))
    assert "concluir" in descricao
    assert "reabrir" in descricao


def test_gestos_novos_da_pauta_indicam_o_prefixo_do_plugin():
    paragrafo = next(parte for parte in ler("pauta").split("\n\n") if parte.startswith("Para concluir,"))
    assert 'bin/prumo pauta "<trecho>" concluir' in paragrafo
    assert 'bin/prumo pauta "<trecho>" reabrir' in paragrafo
    assert "No plugin, use o mesmo prefixo." in paragrafo


def test_datas_em_palavras_tambem_valem_para_em_e_sem_origem_pede_trecho():
    texto = ler("pauta")
    assert "A regra de datas em palavras vale também para `--em`." in texto
    assert "Se faltar origem, peça um trecho mais específico." in texto


def test_skills_explicam_conclusao_passada_sem_diario_retroativo():
    for nome in ("pauta", "fim"):
        texto = ler(nome)
        assert "não leva essa conclusão a diário nenhum" in texto
        assert "diário retroativo" in texto
    assert "`acontecimentos` distingue entrada, conclusão ou ambas no dia" in ler("fim")


def test_menu_menciona_concluir_e_reabrir_na_linha_da_pauta():
    linha = next(linha for linha in ler("menu").splitlines() if linha.startswith("- `pauta`"))
    assert "muda a situação ou o prazo de uma pendência que já está na Pauta" in linha
    assert "concluir e reabrir tarefas" in linha
