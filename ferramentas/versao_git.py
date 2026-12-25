"""Leitura de referências e arquivos do Git para a catraca de versão."""
import subprocess


class FalhaOperacional(Exception):
    pass


def _git(*argumentos, aceitar_falha=False):
    try:
        resultado = subprocess.run(
            ["git", *argumentos], capture_output=True, text=True
        )
    except (FileNotFoundError, OSError) as erro:
        raise FalhaOperacional(
            "Git não está disponível para a conferência."
        ) from erro
    if resultado.returncode and not aceitar_falha:
        detalhe = resultado.stderr.strip() or resultado.stdout.strip()
        raise FalhaOperacional(
            f"Git não conseguiu executar {' '.join(argumentos)}: {detalhe}"
        )
    return resultado


def _resolver(referencia):
    resultado = _git(
        "rev-parse", "--verify", f"{referencia}^{{commit}}", aceitar_falha=True
    )
    if resultado.returncode:
        raise FalhaOperacional(f"A referência {referencia} não está disponível.")
    return resultado.stdout.strip()


def _mostrar(commit, caminho, ausente_permitido=False):
    if ausente_permitido:
        listagem = _git("ls-tree", "-r", "--name-only", commit, "--", caminho)
        if caminho not in listagem.stdout.splitlines():
            return None
    return _git("show", f"{commit}:{caminho}").stdout
