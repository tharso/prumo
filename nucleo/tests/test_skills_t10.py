import hashlib
from pathlib import Path


RAIZ = Path(__file__).parents[2]


def test_arquivos_intocaveis_permanecem_byte_a_byte_inalterados():
    esperados = {
        # Lacre de escopo, não proibição: abre só por revisão consciente, com o
        # hash recongelado no merge e a razão no log de decisões do projeto.
        # Abertura em 25/12: troca do nome do produto (#100).
        "skills/sessao/SKILL.md": "46507b41b570340154df8948a3b2ff0446cd3c050479f6c5732f8288b6ec8a4e",
        "skills/sessao/extensoes/pilha-grande.md": "f4e896c658a11c2db129ab1e4a696b21f671cabae0f8af82c3ea90d34abf984d",
        "skills/acervo/SKILL.md": "23771cf1f90aab656779fd061ba3586361282bbede6adccb64149525726fe31a",
        "skills/captura/SKILL.md": "dd26cdef1ccb0bf1ffe4318157f3150be5264d77172ecb46544ed8337ca13133",
        "hooks/hooks.json": "df98ee5536f3f931e5ecda9ed9a06ebd342351c605afd8c9d943c08fab222220",
    }
    for relativo, esperado in esperados.items():
        assert hashlib.sha256((RAIZ / relativo).read_bytes()).hexdigest() == esperado


def test_extensao_define_momento_condicao_apresentacao_e_contencao():
    texto = extensao().lower()
    for trecho in (
        "apresentar o estado da abertura conta como cobrança feita",
        "inbox vazia",
        "nível leve",
        "fora da abertura",
        "mensagem própria",
        "uma vez por sessão",
        "mesmo dia",
        "intenção explícita",
    ):
        assert trecho in texto


def test_extensao_nao_deixa_falhas_mudas_e_so_silencia_saida_limpa():
    texto = extensao().lower()
    for trecho in (
        "mensagem",
        "problemas",
        "acoes",
        "aviso de saúde",
        "qualquer saída",
        "sem_candidato",
    ):
        assert trecho in texto
    assert "`problemas` vazio" in texto or "problemas está vazio" in texto


def test_extensao_descreve_sem_prescrever_e_oferece_mao_de_obra():
    texto = extensao().lower()
    assert "sugestão descritiva" in texto
    assert "nunca prescritiva" in texto
    assert "oferecer" in texto and "trabalho" in texto
    assert "recomendar o veredito" in texto
    assert "prioridade" in texto


def test_extensao_usa_unitario_com_vazio_aceito_e_execucao_condicionada():
    texto = extensao().lower()
    for trecho in (
        "bin/prumo ressurgimento",
        "${claude_plugin_root}/bin/prumo ressurgimento",
        "bin/prumo acervo <item> pauta",
        "bin/prumo acervo <item> lixo",
        "confirmação explícita",
        "atacar agora",
        "status `incluido`",
        "deixa",
        "vislumbre e o gesto",
        "mudou ou sumiu",
    ):
        assert trecho in texto


def test_extensao_oferece_garimpo_no_limiar_sem_gerar_sozinha():
    texto = extensao().lower()
    assert "elegiveis_acervo >= 5" in texto or "elegiveis_acervo ≥ 5" in texto
    assert "bin/prumo superficie acervo" in texto
    assert "mesma mensagem" in texto
    assert "só com o sim" in texto


def extensao():
    return (
        RAIZ / "skills" / "sessao" / "extensoes" / "ressurgimento.md"
    ).read_text(encoding="utf-8")
