import ctypes
import errno
import json
import os
import sys
from pathlib import Path

from .ativo import _caminho_da_configuracao, ler_ponteiro, workspace_operavel
from .classificacao_workspace import MARCA, MARCA_ANTIGA, OPERAVEIS, observar
from .estrutura_workspace import publicar_exclusivo
from .orientacao import orientar
from .saida_workspace import emitir


def renomear_sem_substituir(origem, destino):
    # O rename comum pode sobrescrever um diretório vazio no macOS e no Linux.
    biblioteca = ctypes.CDLL(None, use_errno=True)
    argumentos = os.fsencode(origem), os.fsencode(destino)
    if sys.platform == "darwin" and hasattr(biblioteca, "renamex_np"):
        retorno = biblioteca.renamex_np(*argumentos, 4)  # RENAME_EXCL
    elif sys.platform.startswith("linux") and hasattr(biblioteca, "renameat2"):
        retorno = biblioteca.renameat2(-100, argumentos[0], -100, argumentos[1], 1)
    else:
        raise OSError(errno.ENOSYS, "O sistema não oferece renomeação exclusiva.")
    if retorno != 0:
        codigo = ctypes.get_errno()
        raise OSError(codigo, os.strerror(codigo), str(destino))


def _ponteiro_antigo():
    return _caminho_da_configuracao(MARCA_ANTIGA.lstrip("."))


def _vestigios():
    raiz = Path(os.environ["XDG_STATE_HOME"]) if os.environ.get("XDG_STATE_HOME") else (
        Path.home() / ".local/state"
    )
    travas = raiz / MARCA_ANTIGA.lstrip(".") / "locks"
    return f"O ponteiro antigo em {_ponteiro_antigo()} e as travas em {travas} ficam onde estão."


def _responder(status, mensagem, workspace, usar_json, acoes=(), problemas=()):
    emitir(
        {
            "status": status,
            "problemas": list(problemas),
            "acoes": list(acoes),
            "mensagem": mensagem,
            "workspace": str(workspace) if workspace is not None else None,
        },
        usar_json,
        erro=bool(problemas),
    )
    return int(bool(problemas))


def _ativar(caminho, migrou, usar_json):
    ponteiro = _caminho_da_configuracao()
    acao = f"Execute workspace usar {caminho}."
    publicado = False
    try:
        try:
            ponteiro.lstat()
        except FileNotFoundError:
            ponteiro.parent.mkdir(parents=True, exist_ok=True)
            conteudo = json.dumps({"workspace_ativo": str(caminho)}, ensure_ascii=False) + "\n"
            try:
                publicar_exclusivo(ponteiro, conteudo)
            except FileExistsError:
                pass
            else:
                publicado = True
        if workspace_operavel(ler_ponteiro(ponteiro)) == caminho:
            if migrou or publicado:
                mensagem = f"Workspace no nome novo e ativo em {caminho}."
                status = "migrado" if migrou else "ativado"
            else:
                mensagem = f"O workspace já está no nome novo e ativo em {caminho}."
                status = "ja_existe"
            return _responder(status, f"{mensagem} {_vestigios()}", caminho, usar_json)
        problema = "O ponteiro novo está inválido ou aponta para outro workspace."
    except OSError as erro:
        problema = f"Não foi possível gravar o ponteiro novo ({erro})."
        acao = f"Execute workspace migrar {caminho}."
    return _responder(
        "com_problemas",
        f"O workspace está no nome novo. {problema} {acao} {_vestigios()}",
        caminho, usar_json, acoes=[acao], problemas=[problema],
    )


def migrar(caminho=None, usar_json=False):
    if caminho is None:
        caminho = ler_ponteiro(_ponteiro_antigo())
        if caminho is None:
            problema = f"Não foi possível ler um workspace ativo em {_ponteiro_antigo()}."
            acao = "Execute workspace migrar <caminho>."
            return _responder(
                "recusado", f"{problema} {acao}", None, usar_json,
                acoes=[acao], problemas=[problema],
            )

    observacao = observar(caminho, criacao=True)
    efetivo = observacao.caminho
    migrou = observacao.estado == "fase_neoprumo"
    if migrou:
        try:
            renomear_sem_substituir(efetivo / MARCA_ANTIGA, efetivo / MARCA)
        except OSError as erro:
            problema = f"Não foi possível renomear {MARCA_ANTIGA} para {MARCA} ({erro})."
            return _responder("recusado", problema, efetivo, usar_json, problemas=[problema])
        observacao = observar(efetivo, criacao=True)
    if observacao.estado not in OPERAVEIS or observacao.caminho != efetivo:
        guia = orientar(efetivo, "caminho_explicito", observacao)
        problema = guia["problema"] or "O caminho do workspace mudou durante a migração."
        return _responder(
            "com_problemas" if migrou else "recusado",
            guia["mensagem"] if guia["problema"] else problema,
            efetivo, usar_json, acoes=guia["acoes"], problemas=[problema],
        )
    return _ativar(efetivo, migrou, usar_json)


def orientar_abertura_sem_workspace():
    antigo = ler_ponteiro(_ponteiro_antigo())
    if antigo is not None:
        observacao = observar(antigo)
        if observacao.estado == "fase_neoprumo":
            caminho = observacao.caminho
            return (
                f"Há um workspace da fase NeoPrumo em {caminho}. "
                f"Execute workspace migrar {caminho}."
            )
    if observar(Path.cwd(), criacao=True).estado == "prumo_5":
        return (
            "Este é o Prumo novo. Ele não lê nem altera a pasta do Prumo 5.\n"
            "Para começar no novo: Execute setup <outra pasta>.\n"
            'Para ficar no Prumo 5, volte para a linha v5. O passo a passo está na seção '
            '"Vindo do Prumo 5" do README: https://github.com/tharso/prumo#vindo-do-prumo-5'
        )
    return None
