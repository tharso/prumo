import errno
import json
import os
from pathlib import Path

import pytest

from prumo.orientacao import classificar


def _identidade(raiz, texto='{"layout": 1}', marca=".prumo"):
    pasta = raiz / marca
    pasta.mkdir(exist_ok=True)
    arquivo = pasta / "workspace.json"
    arquivo.write_text(texto, encoding="utf-8")
    return arquivo


def _arvore(raiz):
    return {
        str(item.relative_to(raiz)): (
            os.readlink(item) if item.is_symlink()
            else "/" if item.is_dir() else item.read_bytes()
        )
        for item in raiz.rglob("*")
    }


def _recusas(tmp_path, raiz, executar_cli, mensagem):
    ponteiro = Path(os.environ["XDG_CONFIG_HOME"]) / "prumo/config.json"
    for argumentos in (
        ("setup", raiz), ("setup", "--readotar", raiz),
        ("setup", "--readotar", "--forcar", raiz),
        ("doctor", raiz), ("doctor", "--reparar", raiz),
        ("workspace", "usar", raiz), ("captura", "nota", "--workspace", raiz),
        ("sonda", "--hook"),
    ):
        if argumentos[0] == "sonda":
            ponteiro.parent.mkdir(parents=True)
            ponteiro.write_text(json.dumps({"workspace_ativo": str(raiz)}), encoding="utf-8")
        antes = _arvore(tmp_path)
        resposta = executar_cli(*argumentos)
        assert resposta.returncode == (0 if argumentos[0] == "sonda" else 1), argumentos
        assert mensagem in resposta.stdout + resposta.stderr, argumentos
        assert _arvore(tmp_path) == antes, argumentos


@pytest.mark.parametrize("nome", ["PAUTA.md", "REGISTRO.md", "PRUMO-CORE.md", "state"])
def test_linha_1_sinal_do_prumo_5_prevalece_sobre_identidade(
    nome, tmp_path, executar_cli,
):
    raiz = tmp_path / "casa"
    raiz.mkdir()
    identidade = _identidade(raiz)
    if nome == "state":
        (identidade.parent / nome).mkdir()
        apelido = tmp_path / "apelido"
        apelido.symlink_to(raiz, target_is_directory=True)
        raiz = apelido
    else:
        (raiz / nome).write_bytes(b"preservar")
    assert classificar(raiz) == "prumo_5"
    _recusas(tmp_path, raiz, executar_cli, nome if nome != "state" else "Prumo 5")
    if nome == "REGISTRO.md":
        resposta = executar_cli("doctor", raiz)
        assert "tire" in resposta.stderr.lower() and "repita" in resposta.stderr.lower()


def test_linha_1_respeita_grafia_da_listagem(tmp_path, monkeypatch):
    raiz = tmp_path / "casa"
    raiz.mkdir()
    _identidade(raiz)
    listar = Path.iterdir
    for nome, estado in [("Pauta.md", "marcado_incompleto"), ("PAUTA.md", "prumo_5")]:
        monkeypatch.setattr(
            Path, "iterdir",
            lambda pasta: iter([pasta / nome]) if pasta == raiz else listar(pasta),
        )
        assert classificar(raiz) == estado


@pytest.mark.parametrize("atalho", [False, True])
def test_linha_2_marca_ocupada_prevalece_sobre_duas_marcas(
    atalho, tmp_path, executar_cli,
):
    raiz = tmp_path / "casa"
    raiz.mkdir()
    antiga = _identidade(raiz, marca=".neoprumo").parent
    if atalho:
        (raiz / ".prumo").symlink_to(antiga, target_is_directory=True)
    else:
        (raiz / ".prumo").write_bytes("obstáculo".encode())
    assert classificar(raiz) == "marca_ocupada"
    _recusas(tmp_path, raiz, executar_cli, ".prumo")


def test_linha_3_duas_marcas_validas_recusam(tmp_path, executar_cli):
    raiz = tmp_path / "casa"
    raiz.mkdir()
    _identidade(raiz)
    _identidade(raiz, marca=".neoprumo")
    assert classificar(raiz) == "duas_marcas"
    _recusas(tmp_path, raiz, executar_cli, ".neoprumo")


def test_linha_4_identidade_valida_permite_reparo(tmp_path, executar_cli):
    identidade = _identidade(tmp_path, '{"layout": 1, "criado_em": "preservar"}')
    antes = identidade.read_bytes()
    assert classificar(tmp_path) == "marcado_incompleto"
    assert executar_cli("doctor", "--reparar", tmp_path).returncode == 0
    assert classificar(tmp_path) == "saudavel"
    assert identidade.read_bytes() == antes


def test_linha_5_layout_mais_novo_pede_atualizacao(tmp_path, executar_cli):
    raiz = tmp_path / "casa"
    raiz.mkdir()
    _identidade(raiz, '{"layout": 2}')
    assert classificar(raiz) == "layout_mais_novo"
    _recusas(tmp_path, raiz, executar_cli, "atualize o Prumo")


@pytest.mark.parametrize("texto", ['{"layout": true}', '{"layout": 1.0}', "{}", "{", None])
def test_linha_6_identidade_invalida_recusa(tmp_path, executar_cli, texto):
    raiz = tmp_path / "casa"
    raiz.mkdir()
    identidade = _identidade(raiz, texto or "{}")
    if texto is None:
        outro = tmp_path / "identidade.json"
        identidade.rename(outro)
        outro.write_text('{"layout": 1}', encoding="utf-8")
        identidade.symlink_to(outro)
    assert classificar(raiz) == "identidade_invalida"
    _recusas(tmp_path, raiz, executar_cli, "workspace.json")


def test_linha_7_so_readocao_publica_identidade_antes_do_conteudo(
    tmp_path, executar_cli, monkeypatch,
):
    from prumo import workspace

    (tmp_path / ".prumo").mkdir()
    assert classificar(tmp_path) == "identidade_ausente"
    antes = _arvore(tmp_path)
    for argumentos in (("setup",), ("doctor", "--reparar")):
        assert executar_cli(*argumentos, tmp_path).returncode == 1
        assert _arvore(tmp_path) == antes
    assert executar_cli("captura", "nota", "--workspace", tmp_path).returncode == 1
    assert _arvore(tmp_path) == antes
    criar = workspace.criar_item_ausente

    def conferir(raiz, nome, tipo):
        assert json.loads((raiz / ".prumo/workspace.json").read_bytes()) == {"layout": 1}
        return criar(raiz, nome, tipo)

    monkeypatch.setattr(workspace, "criar_item_ausente", conferir)
    assert executar_cli("setup", "--readotar", tmp_path).returncode == 0


@pytest.mark.parametrize("concorrencia", [False, True])
def test_linha_7_publicacao_falha_ou_preserva_arquivo_concorrente(
    concorrencia, tmp_path, executar_cli, monkeypatch,
):
    marca = tmp_path / ".prumo"
    marca.mkdir()
    identidade = marca / "workspace.json"

    def falhar(_temporario, destino, *, dst_dir_fd):
        assert destino == identidade.name
        assert os.fstat(dst_dir_fd).st_ino == marca.stat().st_ino
        if concorrencia:
            identidade.write_bytes(b"arquivo concorrente")
            raise FileExistsError
        raise PermissionError("publicação bloqueada")

    monkeypatch.setattr(os, "link", falhar)
    assert executar_cli("setup", "--readotar", tmp_path).returncode == 1
    esperado = {".prumo": "/"}
    if concorrencia:
        esperado[".prumo/workspace.json"] = b"arquivo concorrente"
    assert _arvore(tmp_path) == esperado


def test_linha_8_fase_anterior_orienta_migracao(tmp_path, executar_cli):
    _identidade(tmp_path, marca=".neoprumo")
    assert classificar(tmp_path) == "fase_neoprumo"
    _recusas(tmp_path, tmp_path, executar_cli, f"Execute workspace migrar {tmp_path}.")


def test_linha_9_marca_antiga_invalida_recusa(tmp_path, executar_cli):
    raiz = tmp_path / "casa"
    raiz.mkdir()
    (raiz / ".neoprumo").mkdir()
    assert classificar(raiz) == "marca_antiga_invalida"
    _recusas(tmp_path, raiz, executar_cli, ".neoprumo")


@pytest.mark.parametrize("nome,estado", [
    (None, "vazio"), ("Inbox", "sem_marca_sem_sinal"), ("Pauta.md", "sem_marca_com_sinal"),
])
def test_linha_10_sem_marca_preserva_sinais(tmp_path, nome, estado):
    if nome:
        (tmp_path / nome).touch()
    assert classificar(tmp_path) == estado


@pytest.mark.parametrize("ponto", ["raiz", "marca", "acima"])
def test_falha_de_observacao_impede_escrita(ponto, tmp_path, executar_cli, monkeypatch):
    raiz = tmp_path / "casa"
    raiz.mkdir()
    listar, lstat = Path.iterdir, Path.lstat

    def negar_listagem(pasta):
        if ponto == "acima" and pasta == tmp_path:
            raise OSError(errno.EIO, "falha de leitura")
        if ponto == "raiz" and pasta == raiz:
            raise PermissionError
        return listar(pasta)

    def negar_marca(pasta, *args, **kwargs):
        if pasta == raiz / ".prumo":
            raise PermissionError
        return lstat(pasta, *args, **kwargs)

    if ponto == "acima":
        antes = _arvore(tmp_path)
        with monkeypatch.context() as contexto:
            contexto.setattr(Path, "iterdir", negar_listagem)
            for bandeiras in [(), ("--readotar",), ("--readotar", "--forcar")]:
                alvo = raiz / "ainda-ausente" if not bandeiras else raiz
                resposta = executar_cli("setup", *bandeiras, alvo)
                assert resposta.returncode == 1
                assert "ler" in resposta.stderr
        assert _arvore(tmp_path) == antes
    else:
        monkeypatch.setattr(Path, "iterdir" if ponto == "raiz" else "lstat",
                            negar_listagem if ponto == "raiz" else negar_marca)
        assert classificar(raiz) == "ilegivel"
        _recusas(tmp_path, raiz, executar_cli, "ler")


def test_criacao_recusa_descendente_do_prumo_5_por_apelido(tmp_path, executar_cli):
    legado = tmp_path / "legado"
    vazio = legado / "filho"
    vazio.mkdir(parents=True)
    (legado / "PRUMO-CORE.md").touch()
    apelido = tmp_path / "apelido"
    apelido.symlink_to(vazio, target_is_directory=True)
    antes = _arvore(tmp_path)
    for alvo in (vazio, apelido, apelido / "novo"):
        assert executar_cli("setup", alvo).returncode == 1
        assert _arvore(tmp_path) == antes


@pytest.mark.parametrize("ocupado", [False, True])
def test_setup_reclassifica_pasta_que_aparece_no_mkdir(
    ocupado, tmp_path, executar_cli, monkeypatch,
):
    raiz = tmp_path / "workspace"
    mkdir = Path.mkdir

    def aparecer(pasta, *args, **kwargs):
        if pasta != raiz:
            return mkdir(pasta, *args, **kwargs)
        mkdir(pasta)
        if ocupado:
            (pasta / "REGISTRO.md").write_bytes(b"preservar")
        raise FileExistsError

    monkeypatch.setattr(Path, "mkdir", aparecer)
    assert executar_cli("setup", raiz).returncode == int(ocupado)
    if ocupado:
        assert _arvore(tmp_path) == {
            "workspace": "/", "workspace/REGISTRO.md": b"preservar",
        }


def test_falha_ao_resolver_apelido_recusa_todas_as_entradas(tmp_path, executar_cli, monkeypatch):
    raiz = tmp_path / "casa"
    raiz.mkdir()
    resolver = Path.resolve

    def falhar(caminho, *args, **kwargs):
        if caminho == raiz:
            raise PermissionError("apelido ilegível")
        return resolver(caminho, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", falhar)
    assert classificar(raiz) == "ilegivel"
    _recusas(tmp_path, raiz, executar_cli, "ler")


@pytest.mark.parametrize(("sinal", "estado"), [
    (None, "inexistente"),
    ("state", "prumo_5"),
    ("REGISTRO.md", "prumo_5"),
    ("marca_ilegivel", "ilegivel"),
])
def test_criacao_confere_sinais_quando_pasta_acima_nao_deixa_listar(
    sinal, estado, tmp_path, monkeypatch, executar_cli,
):
    from prumo.classificacao_workspace import observar

    pai = tmp_path / "pai"
    pai.mkdir()
    marca = pai / ".prumo"
    if sinal in {"state", "marca_ilegivel"}:
        marca.mkdir()
    if sinal == "state":
        (marca / "state").mkdir()
    if sinal == "REGISTRO.md":
        (pai / sinal).touch()
    alvo = pai / "novo"
    antes = _arvore(tmp_path)
    iterdir, listdir = Path.iterdir, os.listdir

    def negar_pai(pasta):
        if pasta == pai:
            raise PermissionError(errno.EACCES, "listagem da pasta acima negada")
        return iterdir(pasta)

    def listar_marca(pasta):
        if sinal == "marca_ilegivel" and isinstance(pasta, int):
            if os.fstat(pasta).st_ino == marca.stat().st_ino:
                raise PermissionError(errno.EACCES, "listagem da marca negada")
        return listdir(pasta)

    with monkeypatch.context() as contexto:
        contexto.setattr(Path, "iterdir", negar_pai)
        contexto.setattr(os, "listdir", listar_marca)
        assert observar(alvo, criacao=True).estado == estado
        assert executar_cli("setup", alvo).returncode == int(sinal is not None)
    if sinal is None:
        assert classificar(alvo) == "saudavel"
    else:
        assert _arvore(tmp_path) == antes


@pytest.mark.parametrize("codigo", ["EPERM", "ENOTSUP", "EOPNOTSUPP", "ENOSYS"])
def test_setup_publica_identidade_quando_volume_nao_aceita_link(
    codigo, tmp_path, monkeypatch, executar_cli,
):
    def negar_link(*args, **kwargs):
        raise OSError(getattr(errno, codigo), "volume sem hard link")

    monkeypatch.setattr(os, "link", negar_link)
    alvo = tmp_path / "casa"
    assert executar_cli("setup", alvo).returncode == 0
    assert classificar(alvo) == "saudavel"
    assert json.loads((alvo / ".prumo/workspace.json").read_bytes()) == {"layout": 1}
    assert not list(alvo.glob(".prumo-*"))


@pytest.mark.parametrize("concorrente", [False, True])
def test_publicacao_alternativa_remove_falha_parcial_e_preserva_concorrente(
    concorrente, tmp_path, monkeypatch, executar_cli,
):
    from contextlib import contextmanager

    marca = tmp_path / ".prumo"
    marca.mkdir()
    identidade = marca / "workspace.json"
    fdopen = os.fdopen

    def negar_link(*args, **kwargs):
        if concorrente:
            identidade.write_bytes(b"arquivo concorrente")
        raise OSError(errno.ENOSYS, "volume sem hard link")

    @contextmanager
    def falhar_na_gravacao(fd, modo="r", **opcoes):
        with fdopen(fd, modo, **opcoes) as arquivo:
            if modo == "w":
                arquivo.write('{"layout":')
                raise OSError(errno.EIO, "gravação interrompida")
            yield arquivo

    monkeypatch.setattr(os, "link", negar_link)
    monkeypatch.setattr(os, "fdopen", falhar_na_gravacao)
    resposta = executar_cli("setup", "--readotar", tmp_path)

    assert resposta.returncode == 1
    assert ("gravação interrompida" in resposta.stderr) is not concorrente
    esperado = {".prumo": "/"}
    if concorrente:
        esperado[".prumo/workspace.json"] = b"arquivo concorrente"
    assert _arvore(tmp_path) == esperado


@pytest.mark.parametrize(("estado", "reservados", "atalho", "texto"), [
    ("prumo_5", ("REGISTRO.md",), False,
     "Há um arquivo chamado REGISTRO.md na raiz desta pasta, e esse nome é do Prumo 5. "
     "Tire o arquivo da raiz e repita o comando."),
    ("duas_marcas", (), False,
     "A pasta tem as duas marcas, .prumo e .neoprumo. O Prumo não escolhe por você: "
     "confira qual das duas é a certa, tire a outra da pasta e repita o comando."),
    ("identidade_invalida", (), False,
     "O arquivo .prumo/workspace.json existe, mas não é válido. Se esta pasta é mesmo "
     "um workspace do Prumo, tire esse arquivo de lá e rode setup --readotar {caminho}."),
    ("marca_ocupada", (), True,
     "A .prumo desta pasta é um atalho para outro lugar. O Prumo só aceita a pasta real."),
    ("marca_ocupada", (), False,
     "O nome .prumo está ocupado por um arquivo; o Prumo precisa que ele seja uma pasta."),
])
def test_recusa_diz_o_que_aconteceu_e_o_que_fazer(estado, reservados, atalho, texto, tmp_path):
    from prumo.classificacao_workspace import Observacao
    from prumo.orientacao import orientar

    efetivo = tmp_path / "efetivo"
    observacao = Observacao(estado, efetivo, reservados, atalho)
    guia = orientar(tmp_path / "apelido", "caminho_explicito", observacao)
    assert guia["mensagem"] == texto.format(caminho=efetivo)


@pytest.mark.parametrize("contexto", ["caminho_explicito", "ponteiro_ativo"])
def test_fase_anterior_oferece_acao_com_caminho_efetivo(tmp_path, contexto):
    from prumo.orientacao import orientar

    raiz = tmp_path / "casa antiga"
    raiz.mkdir()
    _identidade(raiz, marca=".neoprumo")
    apelido = tmp_path / "apelido"
    apelido.symlink_to(raiz, target_is_directory=True)
    acao = f"Execute workspace migrar {raiz}."

    assert orientar(apelido, contexto) == {
        "problema": "Esta pasta é da fase NeoPrumo.",
        "acoes": [acao],
        "mensagem": f"Esta pasta é da fase NeoPrumo. {acao}",
    }
