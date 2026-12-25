import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path

from .estrutura_workspace import problemas_da_estrutura


MARCA = ".prumo"
MARCA_ANTIGA = ".neoprumo"
OPERAVEIS = {"saudavel", "marcado_incompleto"}
SINAIS_FORTES = {"Pauta.md", "Projetos.md", "Assuntos"}
SINAIS_FRACOS = {"Inbox", "Acervo", "Diario"}
RESERVADOS_RAIZ = {"PAUTA.md", "REGISTRO.md", "PRUMO-CORE.md"}
RESERVADOS_MARCA = {"state", "skills", "logs", "system", "backups"}


@dataclass(frozen=True)
class Observacao:
    estado: str
    caminho: Path
    reservados: tuple[str, ...] = ()
    atalho: bool = False


def _modo(caminho):
    try:
        return caminho.lstat().st_mode
    except FileNotFoundError:
        return None


def _identidade(marca):
    pasta = os.open(marca, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            modo = os.stat("workspace.json", dir_fd=pasta, follow_symlinks=False).st_mode
        except FileNotFoundError:
            return "ausente"
        if not stat.S_ISREG(modo):
            return "invalida"
        arquivo = os.open(
            "workspace.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=pasta
        )
        with os.fdopen(arquivo, encoding="utf-8") as leitura:
            if not stat.S_ISREG(os.fstat(leitura.fileno()).st_mode):
                return "invalida"
            try:
                dados = json.load(leitura)
            except (ValueError, RecursionError):
                return "invalida"
    finally:
        os.close(pasta)
    layout = dados.get("layout") if isinstance(dados, dict) else None
    if type(layout) is int:
        if layout == 1:
            return "valida"
        if layout > 1:
            return "layout_mais_novo"
    return "invalida"


def _sinais_prumo_5(caminho, entradas, marca_real):
    reservados = entradas & RESERVADOS_RAIZ
    internos = set()
    if marca_real:
        pasta = os.open(caminho / MARCA, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            internos = set(os.listdir(pasta)) & RESERVADOS_MARCA
        finally:
            os.close(pasta)
    return reservados, internos


def _observar_pasta(caminho):
    entradas = {entrada.name for entrada in caminho.iterdir()}
    modo = _modo(caminho / MARCA)
    if modo is None and MARCA in entradas:
        return Observacao("ilegivel", caminho)
    marca_real = modo is not None and stat.S_ISDIR(modo)
    reservados, internos = _sinais_prumo_5(caminho, entradas, marca_real)
    if internos or reservados:
        avulsos = (
            tuple(sorted(reservados))
            if len(reservados) == 1 and not internos and marca_real
            and _identidade(caminho / MARCA) == "valida"
            else ()
        )
        return Observacao("prumo_5", caminho, avulsos)
    if modo is not None and not marca_real:
        return Observacao("marca_ocupada", caminho, atalho=stat.S_ISLNK(modo))
    antigo = _modo(caminho / MARCA_ANTIGA)
    if antigo is None and MARCA_ANTIGA in entradas:
        return Observacao("ilegivel", caminho)
    if marca_real:
        if antigo is not None:
            return Observacao("duas_marcas", caminho)
        identidade = _identidade(caminho / MARCA)
        if identidade == "valida":
            estado = "marcado_incompleto" if problemas_da_estrutura(caminho) else "saudavel"
        else:
            estado = {"invalida": "identidade_invalida", "ausente": "identidade_ausente"}.get(
                identidade, identidade
            )
        return Observacao(estado, caminho)
    if antigo is not None:
        valida = stat.S_ISDIR(antigo) and _identidade(caminho / MARCA_ANTIGA) == "valida"
        return Observacao("fase_neoprumo" if valida else "marca_antiga_invalida", caminho)
    if not entradas:
        return Observacao("vazio", caminho)
    sinais = {nome for nome in SINAIS_FORTES | SINAIS_FRACOS if _modo(caminho / nome) is not None}
    suficiente = bool(sinais & SINAIS_FORTES) or len(sinais) >= 2
    return Observacao("sem_marca_com_sinal" if suficiente else "sem_marca_sem_sinal", caminho)


def _entradas_pasta_acima(pasta):
    try:
        return {entrada.name for entrada in pasta.iterdir()}
    except PermissionError:
        return {nome for nome in RESERVADOS_RAIZ if _modo(pasta / nome) is not None}


def observar(caminho, criacao=False):
    caminho = Path(caminho)
    try:
        caminho = caminho.expanduser().resolve()
        modo = _modo(caminho)
        if modo is not None and not stat.S_ISDIR(modo):
            estado = "ilegivel" if stat.S_ISLNK(modo) else "arquivo"
            return Observacao(estado, caminho)
        atual = _observar_pasta(caminho) if modo is not None else Observacao("inexistente", caminho)
        if criacao or modo is None:
            for pai in caminho.parents:
                modo_pai = _modo(pai)
                if modo_pai is None:
                    continue
                entradas = _entradas_pasta_acima(pai)
                if not criacao:
                    break
                marca = _modo(pai / MARCA)
                if marca is None and MARCA in entradas:
                    return Observacao("ilegivel", pai)
                reservados, internos = _sinais_prumo_5(
                    pai, entradas, marca is not None and stat.S_ISDIR(marca)
                )
                if reservados or internos:
                    return Observacao("prumo_5", pai)
        return atual
    except (OSError, RuntimeError, ValueError):
        return Observacao("ilegivel", caminho)


def classificar(caminho):
    return observar(caminho).estado
