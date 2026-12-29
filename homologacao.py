# GuinalzID · https://github.com/GuinalzID/mirroring-from-free-to-paid · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""FT-002 · medir o caminho de um build no Actions sem acesso de escrita a um hub."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from consulta import OFICIAL
from workflows import mirror
from test_promocao import amostra_volume


def preparar(pasta):
    """Produzir somente arquivos sintéticos em uma pasta nova, sem código de consumidor."""
    pasta.mkdir()
    manifesto = {}
    for nome, conteudo in amostra_volume().items():
        destino = pasta / "site" / nome
        destino.parent.mkdir(exist_ok=True, parents=True)
        destino.write_bytes(conteudo)
        manifesto[nome] = hashlib.sha256(conteudo).hexdigest()
    (pasta / "mirror.json").write_text(json.dumps(manifesto, sort_keys=True), encoding="utf-8")


def conferir_lote(arquivos, sha):
    """Verificar pai, blob por blob, remoções, idempotência e reversão por novo avanço."""
    esperado = amostra_volume()
    esperado[".nojekyll"] = b""
    mirror.exigir(arquivos == esperado)
    with TemporaryDirectory() as tmp:
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=tmp, timeout=45).decode().strip()

        git("init", "-q", "-b", "gh-pages")
        git("-c", "user.name=CI", "-c", "user.email=ci@example.org", "commit", "-qm", "base", "--allow-empty")
        base = git("rev-parse", "HEAD")
        git("switch", "-qc", "controle")

        def enviar(pai, dados):
            def verificar_ponta():
                mirror.exigir(git("rev-parse", "gh-pages") == pai)

            return mirror.via_git(Path(tmp).as_uri(), None, "gh-pages", pai, dados, sha, verificar_ponta)

        inicial = {".nojekyll": b"", "index.html": b"<h1>A</h1>", "antigo.txt": b"A"}
        a = enviar(base, inicial)
        b = enviar(a, arquivos)
        mirror.exigir(git("rev-parse", b + "^") == a)
        # Confrontar os IDs de objetos do Git com os bytes esperados, sem checkout do pacote.
        itens = {}
        for linha in git("ls-tree", "-r", b).splitlines():
            modo, tipo, oid, nome = linha.split()
            mirror.exigir((modo, tipo) == ("100644", "blob"))
            itens[nome] = oid
        mirror.exigir(itens.keys() == esperado.keys())
        for nome, conteudo in esperado.items():
            cabecalho = f"blob {len(conteudo)}\0".encode()
            mirror.exigir(hashlib.sha1(cabecalho + conteudo, usedforsecurity=False).hexdigest() == itens[nome])
        mirror.exigir(enviar(b, arquivos) == b)
        try:
            enviar(a, inicial)
        except ValueError:
            mirror.exigir(git("rev-parse", "gh-pages") == b)
        else:
            raise AssertionError("O transporte aceitou um pai superado")
        retorno = enviar(b, inicial)
        anterior, promovida, restaurada = (git("rev-parse", rev + "^{tree}") for rev in (a, b, retorno))
        mirror.exigir(anterior == restaurada != promovida and git("rev-parse", retorno + "^") == b)
        print(json.dumps(dict(origem=sha, arquivos=len(arquivos)-1, bytes=sum(map(len, arquivos.values())),
                              inicial=a, replica=b, retorno=retorno, arvore_a=anterior, arvore_b=promovida,
                              arvore_restaurada=restaurada, reexecucao="sem novo commit", pai_antigo="recusado")))


def validar_execucao():
    """Vincular o ZIP da execução ao push real e remover a credencial antes do Git local."""
    env = os.environ
    config = dict(origem=env["GITHUB_REPOSITORY"], origem_id=int(env["GITHUB_REPOSITORY_ID"]), politica="volume")
    mirror.exigir(env["GITHUB_EVENT_NAME"] == "push" and env["GITHUB_REF"] == "refs/heads/main")
    mirror.exigir(config["origem"] == OFICIAL["repo"] and config["origem_id"] == OFICIAL["id"])
    origem = mirror.canal(config["origem"], env.pop("ORIGIN_TOKEN"))
    repo = mirror.ler(origem, "")
    mirror.exigir(repo["id"] == config["origem_id"] and repo["full_name"] == config["origem"]
                  and repo["private"] is False and repo["visibility"] == "public"
                  and not repo["fork"] and not repo["archived"] and repo["default_branch"] == "main")
    mirror.exigir(mirror.ler(origem, "/git/ref/heads/main")["object"]["sha"] == env["GITHUB_SHA"])
    pacote = mirror.entrada_build(origem, env, config)
    print("Artefato", env["MIRROR_ARTIFACT"], "SHA-256", env["MIRROR_DIGEST"])
    conferir_lote(pacote, env["GITHUB_SHA"])


if __name__ == "__main__":
    if sys.argv[1:] == ["gerar"]:
        preparar(Path(os.environ["RUNNER_TEMP"]) / "volume")
    elif sys.argv[1:] == ["validar"]:
        validar_execucao()
    else:
        raise SystemExit("Usar gerar ou validar")
