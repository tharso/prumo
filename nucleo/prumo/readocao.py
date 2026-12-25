from .classificacao_workspace import observar
from .orientacao import orientar_recuperacao
from .workspace import (
    _ativar_workspace,
    _criar_conteudo,
    _criar_identidade,
    _emitir,
    _resultado,
    _recusar,
    configurar,
)


def _recusar_sem_sinal(workspace, usar_json):
    acao = orientar_recuperacao(workspace, forcar=True)
    mensagem = (
        "Não há sinal suficiente de um workspace anterior. Com --forcar, seriam "
        "criados Inbox, Pauta.md, Acervo, Assuntos, Diario e .prumo."
    )
    resultado = _resultado(
        "recusado",
        ["Não há sinal suficiente de vida anterior do workspace."],
        [acao],
        mensagem,
    )
    _emitir(resultado, usar_json, erro=True)
    return 1


def _parcial(workspace, problemas, acoes, forcar, usar_json, ponteiro=False):
    rota = (
        orientar_recuperacao(workspace, falha_do_ponteiro=True)
        if ponteiro
        else orientar_recuperacao(workspace, forcar=forcar)
    )
    resultado = _resultado(
        "com_problemas",
        problemas,
        acoes,
        f"A readoção ficou incompleta. {rota}",
    )
    _emitir(resultado, usar_json, erro=True)
    return 1


def readotar(caminho, forcar=False, usar_json=False):
    observacao = observar(caminho, criacao=True)
    workspace, estado = observacao.caminho, observacao.estado
    if estado == "saudavel":
        resultado = _resultado(
            "ja_existe", [], [], f"O workspace já existe em {workspace}; nada foi alterado."
        )
        _emitir(resultado, usar_json)
        return 0
    if estado == "vazio":
        return configurar(workspace, usar_json=usar_json)
    permitidos = {"vazio", "sem_marca_com_sinal", "identidade_ausente"}
    if estado == "sem_marca_sem_sinal" and not forcar:
        return _recusar_sem_sinal(workspace, usar_json)
    if forcar:
        permitidos.add("sem_marca_sem_sinal")
    if estado not in permitidos:
        return _recusar(workspace, observacao, usar_json)

    acoes = []
    problemas = _criar_identidade(workspace, acoes, permitidos)
    if problemas:
        return _parcial(workspace, problemas, acoes, forcar, usar_json)
    acoes_conteudo, problemas = _criar_conteudo(workspace)
    acoes.extend(acoes_conteudo)
    if problemas:
        return _parcial(workspace, problemas, acoes, forcar, usar_json)
    problemas = _ativar_workspace(workspace, acoes, "readotado")
    if problemas:
        return _parcial(
            workspace, problemas, acoes, forcar, usar_json, ponteiro=True
        )
    resultado = _resultado(
        "readotado",
        [],
        acoes,
        f"Workspace readotado em {workspace}.",
    )
    _emitir(resultado, usar_json)
    return 0
