from .ativo import adotar_se_primeiro, resolver
from .estrutura_workspace import (
    ESTRUTURA,
    FalhaDeCriacao,
    criar_item_ausente,
    criar_marca,
    inspecionar_estrutura,
    problemas_da_estrutura,
    recolher_arquivos_soltos,
    publicar_identidade,
)
from .classificacao_workspace import OPERAVEIS, observar
from .orientacao import orientar, orientar_recuperacao
from .saida_workspace import emitir as _emitir


def _resultado(status, problemas, acoes, mensagem):
    return {
        "status": status,
        "problemas": problemas,
        "acoes": acoes,
        "mensagem": mensagem,
    }


def _problema_de_criacao(nome, erro):
    detalhe = f" ({erro})" if str(erro) else ""
    return f"Não foi possível criar {nome}{detalhe}."


def _conteudo_com_problemas(workspace, causas, incompletos):
    atuais = [
        problema
        for problema in problemas_da_estrutura(workspace)
        if ".prumo/workspace.json" not in problema
    ]
    problemas = []
    for problema in atuais:
        causa = next(
            (
                causas[nome]
                for nome in causas
                if problema.startswith(
                    (f"Falta {nome} ", f"Não foi possível conferir {nome}")
                )
            ),
            None,
        )
        problemas.append(causa or problema)
    problemas.extend(incompletos)
    return problemas


def _rota_estrutural(workspace, setup_puro=False):
    return orientar_recuperacao(
        workspace,
        setup_puro_se_inexistente=setup_puro,
    )


def _criar_conteudo(workspace):
    acoes = []
    causas = {}
    incompletos = []
    for nome, tipo in ESTRUTURA.items():
        if nome.startswith(".prumo/"):
            continue
        try:
            acao = criar_item_ausente(workspace, nome, tipo)
        except FalhaDeCriacao as erro:
            acoes.append(erro.acao)
            incompletos.append(str(erro))
            continue
        except OSError as erro:
            causas[nome] = _problema_de_criacao(nome, erro)
            continue
        if acao:
            acoes.append(acao)
    return acoes, _conteudo_com_problemas(workspace, causas, incompletos)


def _criar_identidade(workspace, acoes, permitidos):
    observacao = observar(workspace, criacao=True)
    if observacao.estado not in permitidos:
        return [orientar(workspace, "caminho_explicito", observacao)["mensagem"]]
    if observacao.caminho != workspace:
        return ["O caminho do workspace mudou. Repita o comando."]
    try:
        acao = criar_marca(workspace)
        if acao:
            acoes.append(acao)
        observacao = observar(workspace, criacao=True)
        if observacao.estado != "identidade_ausente":
            return [orientar(workspace, "caminho_explicito", observacao)["problema"]
                    or "A identidade já existe."]
        acoes.append(publicar_identidade(workspace))
    except OSError as erro:
        return [_problema_de_criacao(".prumo/workspace.json", erro)]
    observacao = observar(workspace, criacao=True)
    if observacao.estado not in OPERAVEIS:
        return [orientar(workspace, "caminho_explicito", observacao)["problema"]]
    return []


def _recusar(workspace, observacao, usar_json, diretorio_ocupado=False):
    guia = orientar(workspace, "caminho_explicito", observacao)
    mensagem = guia["mensagem"]
    problema = guia["problema"]
    if diretorio_ocupado and observacao.estado.startswith("sem_marca_"):
        mensagem = "O diretório não está vazio; nada foi alterado."
        problema = "O diretório não está vazio."
    _emitir(_resultado("recusado", [problema], guia["acoes"], mensagem), usar_json, erro=True)
    return 1


def _ativar_workspace(workspace, acoes, participio):
    observacao = observar(workspace, criacao=True)
    if observacao.estado != "saudavel" or observacao.caminho != workspace:
        return ["O workspace mudou durante a criação. Confira a pasta antes de ativar."]
    try:
        ativou = adotar_se_primeiro(workspace)
    except OSError:
        configurado = resolver()
        if (
            configurado is not None
            and configurado.expanduser().resolve() == workspace.resolve()
        ):
            acoes.append("Definido como workspace ativo.")
            return []
        return [
            f"O workspace foi {participio}, mas o ponteiro de workspace ativo "
            "não pôde ser gravado."
        ]
    if ativou:
        acoes.append("Definido como workspace ativo.")
    return []


def configurar(caminho, usar_json=False):
    observacao = observar(caminho, criacao=True)
    workspace, estado = observacao.caminho, observacao.estado
    if estado in OPERAVEIS:
        resultado = _resultado(
            "ja_existe", [], [], f"O workspace já existe em {workspace}; nada foi alterado."
        )
        _emitir(resultado, usar_json)
        return 0
    if estado not in {"inexistente", "vazio"}:
        return _recusar(workspace, observacao, usar_json, diretorio_ocupado=True)
    if estado == "inexistente":
        try:
            workspace.mkdir(parents=True)
        except FileExistsError:
            observacao = observar(caminho, criacao=True)
            if observacao.estado != "vazio":
                return _recusar(workspace, observacao, usar_json, diretorio_ocupado=True)
            workspace = observacao.caminho
        except OSError as erro:
            rota = _rota_estrutural(workspace, setup_puro=True)
            resultado = _resultado(
                "com_problemas",
                [_problema_de_criacao(str(workspace), erro)],
                [],
                f"O workspace não pôde ser criado. {rota}",
            )
            _emitir(resultado, usar_json, erro=True)
            return 1
    acoes_parciais = []
    problemas = _criar_identidade(workspace, acoes_parciais, {"vazio"})
    if not problemas:
        acoes_conteudo, problemas = _criar_conteudo(workspace)
        acoes_parciais.extend(acoes_conteudo)
    if problemas:
        rota = _rota_estrutural(workspace)
        resultado = _resultado(
            "com_problemas", problemas, acoes_parciais, f"A criação ficou incompleta. {rota}"
        )
        _emitir(resultado, usar_json, erro=True)
        return 1
    acoes = ["Estrutura canônica criada."]
    problemas = _ativar_workspace(workspace, acoes, "criado")
    if problemas:
        resultado = _resultado(
            "com_problemas",
            problemas,
            acoes,
            "O workspace foi criado. "
            + orientar_recuperacao(workspace, falha_do_ponteiro=True),
        )
        _emitir(resultado, usar_json, erro=True)
        return 1
    mensagem = f"Workspace criado em {workspace}."
    if "Definido como workspace ativo." in acoes:
        mensagem += " Definido como workspace ativo."
    _emitir(_resultado("criado", [], acoes, mensagem), usar_json)
    return 0


def diagnosticar(caminho, reparar=False, usar_json=False):
    observacao = observar(caminho)
    workspace = observacao.caminho
    if observacao.estado not in OPERAVEIS:
        guia = orientar(workspace, "caminho_explicito", observacao)
        resultado = {
            "status": "nao_e_workspace",
            "problemas": [guia["problema"]],
            "acoes": guia["acoes"],
            "mensagem": f"Isto não é um workspace do Prumo. {guia['mensagem']}",
            "workspace": str(workspace),
        }
        _emitir(resultado, usar_json, erro=True)
        return 1

    problemas = inspecionar_estrutura(workspace)["problemas"]
    if problemas:
        if reparar:
            acoes = []
            for nome, tipo in ESTRUTURA.items():
                if nome.startswith(".prumo/"):
                    continue
                acao = criar_item_ausente(workspace, nome, tipo)
                if acao:
                    acoes.append(acao)
            recolhimentos, falhas = recolher_arquivos_soltos(workspace)
            acoes.extend(recolhimentos)
            restantes = inspecionar_estrutura(workspace)["problemas"]
            restantes = [falhas.pop(problema, problema) for problema in restantes]
            restantes.extend(falhas.values())
            if not restantes:
                _emitir(
                    {
                        "status": "reparado",
                        "problemas": problemas,
                        "acoes": acoes,
                        "mensagem": "Workspace reparado. O conteúdo existente foi preservado.",
                        "workspace": str(workspace),
                    },
                    usar_json,
                )
                return 0
            problemas = restantes
        resultado = {
            "status": "com_problemas",
            "problemas": problemas,
            "acoes": acoes if reparar else [],
            "mensagem": "O workspace tem problemas:",
            "workspace": str(workspace),
        }
        _emitir(resultado, usar_json, erro=True)
        return 1

    _emitir(
        {
            "status": "saudavel",
            "problemas": [],
            "acoes": [],
            "mensagem": "Tudo certo com o workspace.",
            "workspace": str(workspace),
        },
        usar_json,
    )
    return 0
