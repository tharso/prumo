import hashlib
from datetime import datetime
from pathlib import Path

from .destinos_textuais import gravar_atomico
from .pauta_entradas import entradas, ler_conclusao, ler_pauta, linhas_fisicas
from .regimes import data_valida, normalizar
from .resultado_pauta import envelope, recusar


def _candidatas(texto, trecho, origem, concluida):
    _, todas = entradas(texto, concluida=concluida)
    return [
        item for item in todas
        if normalizar(trecho) in normalizar(item["manchete"])
        and (origem is None or item["origem"] == origem)
    ]


def operar_conclusao(
    trecho, decisao, origem=None, caminho=None, instante=None, em=None,
    antes_de_reconferir=None, gravador=gravar_atomico,
):
    workspace = Path(caminho)
    hoje = (instante or datetime.now()).astimezone().date().isoformat()
    dia = hoje if em is None else em
    if not data_valida(dia):
        return 1, recusar("A data de conclusão deve existir e usar AAAA-MM-DD.", workspace)
    if dia > hoje:
        return 1, recusar("A data de conclusão não pode estar no futuro.", workspace)
    pauta, leitura, erro = ler_pauta(workspace)
    if erro:
        return 1, recusar(erro, workspace)
    dados, texto = leitura
    candidatas = _candidatas(texto, trecho, origem, concluida=decisao == "reabrir")
    repetida = not candidatas
    if repetida:
        candidatas = _candidatas(texto, trecho, origem, concluida=decisao != "reabrir")
    if len(candidatas) > 1:
        pares = {(item["manchete"], item["origem"]) for item in candidatas}
        if len(pares) == 1:
            mensagem = "As candidatas são indistinguíveis; diferencie o texto à mão."
        elif any(item["origem"] is None for item in candidatas):
            mensagem = "Mais de uma entrada corresponde ao trecho; use um trecho mais específico para desempatar."
        else:
            mensagem = "Mais de uma entrada corresponde ao trecho; use --origem para desempatar."
        return 1, recusar(
            mensagem,
            workspace, candidatas=[
                {"manchete": item["manchete"], "origem": item["origem"]}
                for item in candidatas
            ],
        )
    entrada = candidatas[0] if candidatas else None
    if entrada is None:
        return 1, recusar("Nenhuma entrada da pauta corresponde ao trecho.", workspace)
    data, erro = ler_conclusao(entrada)
    if erro:
        return 1, recusar(erro, workspace)
    if repetida:
        if decisao == "reabrir":
            mensagem, status = "Essa entrada já está aberta.", "ja_aberta"
        else:
            quando = f" em {data}" if data else ", sem data"
            mensagem, status = f"Essa entrada já está concluída{quando}.", "ja_concluida"
        return 0, envelope(
            status, mensagem, workspace, manchete=entrada["manchete"],
            origem_entrada=entrada["origem"],
        )
    inicio, fim = entrada["inicio_bytes"], entrada["fim_bytes"]
    bloco = dados[inicio:fim]
    referencia_quebra = bloco if b"\n" in bloco else dados
    quebra = b"\r\n" if referencia_quebra.split(b"\n", 1)[0].endswith(b"\r") else b"\n"
    linhas = linhas_fisicas(bloco)
    corpo = b"".join(
        linha for linha in linhas[1:]
        if not linha.decode("utf-8").lstrip().startswith("— concluído em ")
    )
    if decisao == "reabrir":
        novo = b"- [ ] " + linhas[0][len(b"- [x] "):] + corpo
        status, mensagem = "reaberto", f"Reaberta: {entrada['manchete']}."
    else:
        novo = b"- [x] " + linhas[0][len(b"- [ ] "):] + corpo
        if not novo.endswith(b"\n"):
            novo += quebra
        novo += f"  — concluído em {dia}".encode() + quebra
        status, mensagem = "concluido", f"Concluída em {dia}: {entrada['manchete']}."
    if antes_de_reconferir:
        antes_de_reconferir()
    try:
        if hashlib.sha256(pauta.read_bytes()).digest() != hashlib.sha256(dados).digest():
            return 1, recusar("A pauta mudou desde a leitura; tente de novo.", workspace)
        gravador(pauta, dados[:inicio] + novo + dados[fim:])
    except OSError as erro:
        return 1, recusar(f"Pauta.md não pôde ser gravada ({erro}).", workspace)
    return 0, envelope(
        status, mensagem, workspace,
        manchete=entrada["manchete"], origem_entrada=entrada["origem"],
    )
