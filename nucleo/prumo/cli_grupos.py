from . import cli_assunto, cli_diario, cli_workspace


GRUPOS = {"assunto": cli_assunto, "diario": cli_diario, "workspace": cli_workspace}
NOMES = GRUPOS.keys()


def adicionar_parsers(comandos):
    for modulo in GRUPOS.values():
        modulo.adicionar_parser(comandos)


def executar(opcoes):
    return GRUPOS[opcoes.comando].executar(opcoes)
