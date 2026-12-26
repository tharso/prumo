import json
import os
import sys
from pathlib import Path

from . import __version__
from .__main__ import envelope_do_hook
from .ativo import resolver, workspace_operavel
from .migracao_workspace import orientar_abertura_sem_workspace
from .orientacao import orientar, orientar_sem_ativo
from .manutencao import aviso_de_manutencao
from .resultado_seed import linhas_humanas
from .seed import resumir


INSTRUCAO_DE_ABERTURA = (
    "Instrução de abertura: na primeira resposta desta sessão, apresente este estado "
    "ao usuário em até duas frases, seguindo a skill `sessao` do Prumo (ela define a "
    "oferta de despacho e as exceções). Se o usuário abriu com um pedido, atenda o pedido primeiro. "
    "Se este aviso chegou no meio de uma conversa que já vinha em andamento, "
    "siga o trabalho sem reapresentar o estado."
)


def linha_de_estado():
    versao_python = ".".join(map(str, sys.version_info[:3]))
    return f"Prumo {__version__} ativo — Python {versao_python}."


def sondar(usar_hook=False):
    linha = linha_de_estado()
    if usar_hook:
        try:
            workspace = resolver()
            efetivo = workspace_operavel(workspace)
            orientacao = orientar_abertura_sem_workspace() if efetivo is None else None
            if orientacao is not None:
                linha += "\n" + orientacao
            elif workspace is None:
                linha += "\n" + orientar_sem_ativo()["mensagem"]
            elif efetivo is None:
                guia = orientar(workspace, "ponteiro_ativo")
                linha += (
                    f"\nO workspace ativo {workspace} não pôde ser usado. "
                    + guia["mensagem"]
                )
            else:
                try:
                    pasta_da_sessao = Path.cwd()
                    em_casa = any(
                        os.path.samefile(pasta, efetivo)
                        for pasta in (pasta_da_sessao, *pasta_da_sessao.parents)
                    )
                except OSError:
                    return 0
                if not em_casa:
                    return 0
                resumo = resumir(efetivo)
                linha = "\n".join([linha, *linhas_humanas(resumo), INSTRUCAO_DE_ABERTURA])
        except Exception:
            linha += (
                "\nO estado do workspace não pôde ser preparado nesta abertura. "
                "A sessão pode continuar."
            )
        aviso = aviso_de_manutencao()
        if aviso is not None:
            linha += "\n" + aviso
        print(json.dumps(envelope_do_hook(linha), ensure_ascii=False))
    else:
        print(linha)
    return 0
