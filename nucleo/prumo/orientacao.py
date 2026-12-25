from pathlib import Path

from .classificacao_workspace import OPERAVEIS, classificar, observar


CONTEXTOS = {"caminho_explicito", "ponteiro_ativo"}


def _acao(estado, caminho, contexto):
    if estado == "fase_neoprumo":
        return f"Execute workspace migrar {caminho}."
    if estado == "inexistente":
        return (
            f"Execute setup {caminho} para criar um workspace."
            if contexto == "caminho_explicito"
            else "Execute workspace usar <outro caminho>."
        )
    if estado in {"arquivo", "ilegivel", "marca_ocupada"}:
        return (
            None
            if contexto == "caminho_explicito"
            else "Execute workspace usar <outro caminho>."
        )
    if estado == "vazio":
        return f"Execute setup {caminho}."
    if estado in {"sem_marca_com_sinal", "identidade_ausente"}:
        return f"Execute setup --readotar {caminho}."
    if estado == "sem_marca_sem_sinal":
        return f"Execute setup --readotar --forcar {caminho}."
    if estado == "marcado_incompleto":
        return f"Execute doctor --reparar {caminho}."
    return None


def _textos(estado, caminho):
    if estado == "inexistente":
        return "O caminho não existe.", f"O caminho {caminho} não existe."
    if estado == "arquivo":
        return (
            "O caminho aponta para um arquivo.",
            "O caminho aponta para um arquivo, não para uma pasta.",
        )
    if estado == "ilegivel":
        return (
            "Não foi possível ler o caminho.",
            f"Não foi possível ler {caminho}; verifique as permissões.",
        )
    if estado == "marcado_incompleto":
        return "O workspace tem problemas.", "O workspace precisa de reparo."
    if estado == "saudavel":
        return "", "Tudo certo com o workspace."
    return (
        "O caminho não é um workspace do Prumo.",
        "O caminho ainda não é um workspace utilizável.",
    )


def _texto_da_recusa(observacao):
    estado = observacao.estado
    if estado == "prumo_5":
        if observacao.reservados:
            nome, = observacao.reservados
            return (
                f"Há um arquivo chamado {nome} na raiz desta pasta, e esse nome é do Prumo 5. "
                "Tire o arquivo da raiz e repita o comando."
            )
        return (
            f"A pasta {observacao.caminho} é do Prumo 5. O Prumo novo não lê nem altera "
            "essa pasta. Para começar no novo, crie o workspace em outra pasta."
        )
    if estado == "marca_ocupada":
        if observacao.atalho:
            return "A .prumo desta pasta é um atalho para outro lugar. O Prumo só aceita a pasta real."
        return "O nome .prumo está ocupado por um arquivo; o Prumo precisa que ele seja uma pasta."
    return {
        "duas_marcas": (
            "A pasta tem as duas marcas, .prumo e .neoprumo. O Prumo não escolhe por você: "
            "confira qual das duas é a certa, tire a outra da pasta e repita o comando."
        ),
        "layout_mais_novo": "A pasta é de uma versão mais nova. Para usá-la, atualize o Prumo.",
        "identidade_invalida": (
            "O arquivo .prumo/workspace.json existe, mas não é válido. Se esta pasta é mesmo "
            "um workspace do Prumo, tire esse arquivo de lá e rode "
            f"setup --readotar {observacao.caminho}."
        ),
        "identidade_ausente": "Falta o arquivo .prumo/workspace.json.",
        "fase_neoprumo": "Esta pasta é da fase NeoPrumo.",
        "marca_antiga_invalida": "A marca antiga .neoprumo ou seu workspace.json é inválido.",
    }.get(estado)


def orientar(caminho, contexto, observacao=None):
    if contexto not in CONTEXTOS:
        raise ValueError("Contexto de orientação desconhecido.")
    observacao = observar(caminho) if observacao is None else observacao
    estado = observacao.estado
    mensagem = _texto_da_recusa(observacao)
    problema, mensagem = (mensagem, mensagem) if mensagem else _textos(estado, caminho)
    alvo_da_acao = observacao.caminho if estado == "fase_neoprumo" else caminho
    acao = _acao(estado, alvo_da_acao, contexto)
    return {
        "problema": problema,
        "acoes": [acao] if acao else [],
        "mensagem": mensagem + (f" {acao}" if acao else ""),
    }


def orientar_sem_ativo():
    acao = (
        "Execute setup para criar um workspace ou workspace usar para apontar "
        "um existente."
    )
    return {
        "problema": "Não há um workspace ativo resolvível.",
        "acoes": [acao],
        "mensagem": (
            "Nenhum workspace ativo pôde ser resolvido. "
            "Execute setup ou workspace usar para corrigir."
        ),
    }


def orientar_recuperacao(
    caminho,
    forcar=False,
    setup_puro_se_inexistente=False,
    falha_do_ponteiro=False,
):
    caminho = Path(caminho).expanduser()
    if falha_do_ponteiro:
        return f"Execute workspace usar {caminho}."
    if setup_puro_se_inexistente:
        try:
            caminho.lstat()
        except FileNotFoundError:
            return f"Resolva o obstáculo e repita setup {caminho}."
        except OSError:
            pass
    if classificar(caminho) in OPERAVEIS:
        return f"Execute doctor --reparar {caminho}."
    bandeira = " --forcar" if forcar else ""
    return f"Repita setup --readotar{bandeira} {caminho}."
