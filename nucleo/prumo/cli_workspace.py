import argparse

from .ativo import definir, mostrar
from .migracao_workspace import migrar


def adicionar_parser(comandos):
    workspace = comandos.add_parser("workspace", help="mostra ou define o workspace ativo")
    workspace.add_argument("--json", action="store_true", dest="usar_json")
    acoes = workspace.add_subparsers(dest="acao_workspace")
    usar = acoes.add_parser("usar", help="define o workspace ativo")
    usar.add_argument("caminho")
    migracao = acoes.add_parser("migrar", help="migra um workspace para o nome novo")
    migracao.add_argument("caminho", nargs="?")
    for parser in (usar, migracao):
        parser.add_argument("--json", action="store_true", dest="usar_json", default=argparse.SUPPRESS)


def executar(opcoes):
    if opcoes.acao_workspace == "usar":
        return definir(opcoes.caminho, usar_json=opcoes.usar_json)
    if opcoes.acao_workspace == "migrar":
        return migrar(opcoes.caminho, usar_json=opcoes.usar_json)
    return mostrar(usar_json=opcoes.usar_json)
