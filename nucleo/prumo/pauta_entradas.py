import re
import stat

from .regimes import (
    PREFIXO_ABERTO,
    PREFIXOS_CONCLUIDOS,
    analisar_linha,
    data_valida,
    normalizar,
    origem_da_linha,
)


def ler_conclusao(entrada):
    linhas = [
        linha.rstrip("\r\n") for linha in entrada["corpo"]
        if linha.lstrip().startswith("— concluído em")
    ]
    if not linhas:
        return None, None
    if len(linhas) > 1:
        return None, f"{entrada['manchete']}: há mais de uma linha de conclusão."
    casamento = re.fullmatch(r"\s+— concluído em (\d{4}-\d{2}-\d{2})", linhas[0])
    if casamento is None or not data_valida(casamento.group(1)):
        return None, f"{entrada['manchete']}: a data de conclusão é inválida."
    return casamento.group(1), None


def ler_pauta(workspace, mensagens_seed=False):
    pauta = workspace / "Pauta.md"
    try:
        estado = pauta.lstat()
        if mensagens_seed and stat.S_ISLNK(estado.st_mode):
            return None, None, "Pauta.md: é um atalho simbólico e não será seguido."
        if mensagens_seed and not stat.S_ISREG(estado.st_mode):
            return None, None, "Pauta.md: deveria ser um arquivo."
        if not stat.S_ISREG(estado.st_mode):
            raise OSError("Pauta.md não é um arquivo regular")
        dados = pauta.read_bytes()
        if re.search(rb"\r(?!\n)", dados):
            return None, None, (
                "A Pauta usa um fim de linha que o Neo não reconhece; nada foi gravado."
            )
        texto = dados.decode("utf-8")
    except FileNotFoundError:
        mensagem = "Pauta.md: não existe." if mensagens_seed else "Pauta.md não existe."
        return None, None, mensagem
    except UnicodeDecodeError:
        mensagem = (
            "Pauta.md: o conteúdo não é texto UTF-8."
            if mensagens_seed else "Pauta.md não contém texto UTF-8."
        )
        return None, None, mensagem
    except OSError as erro:
        inicio = "Pauta.md: não pôde" if mensagens_seed else "Pauta.md não pôde"
        return None, None, f"{inicio} ser lida ({erro})."
    return pauta, (dados, texto), None


def linhas_fisicas(texto):
    separador = b"\n" if isinstance(texto, bytes) else "\n"
    partes = texto.split(separador)
    linhas = [linha + separador for linha in partes[:-1]]
    if partes[-1]:
        linhas.append(partes[-1])
    return linhas


def entradas(texto, concluida=False):
    linhas = linhas_fisicas(texto)
    deslocamentos = []
    posicao = 0
    for linha in linhas:
        deslocamentos.append(posicao)
        posicao += len(linha.encode("utf-8"))
    encontradas = []
    prefixos = PREFIXOS_CONCLUIDOS if concluida else (PREFIXO_ABERTO,)
    for indice, linha_com_fim in enumerate(linhas):
        linha = linha_com_fim.rstrip("\r\n")
        if not linha.startswith(prefixos):
            continue
        leitura = analisar_linha(linha, concluida=concluida)
        corpo = []
        fim_indice = indice + 1
        for seguinte in linhas[indice + 1:]:
            texto_seguinte = seguinte.rstrip("\r\n")
            if not texto_seguinte or not texto_seguinte.startswith((" ", "\t")):
                break
            corpo.append(seguinte)
            fim_indice += 1
        origens = [origem_da_linha(item.rstrip("\r\n")) for item in corpo]
        origem = next((item for item in reversed(origens) if item), None)
        inicio = deslocamentos[indice]
        fim = deslocamentos[fim_indice] if fim_indice < len(linhas) else posicao
        encontradas.append({
            **leitura,
            "indice": indice,
            "origem": origem,
            "corpo": corpo,
            "inicio_bytes": inicio,
            "fim_bytes": fim,
        })
    return linhas, encontradas


def localizar(texto, trecho, origem):
    alvo = normalizar(trecho)
    linhas, abertas = entradas(texto)
    candidatas = [item for item in abertas if alvo in normalizar(item["manchete"])]
    if origem is not None:
        candidatas = [item for item in candidatas if item["origem"] == origem]
    if not candidatas:
        _, concluidas = entradas(texto, concluida=True)
        concluidas = [
            item for item in concluidas
            if alvo in normalizar(item["manchete"])
        ]
        if origem is not None:
            concluidas = [item for item in concluidas if item["origem"] == origem]
        return linhas, None, concluidas[0] if concluidas else None, []
    if len(candidatas) > 1:
        exibidas = [
            {"manchete": item["manchete"], "origem": item["origem"]}
            for item in candidatas
        ]
        return linhas, None, None, exibidas
    return linhas, candidatas[0], None, []
