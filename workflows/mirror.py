# https://github.com/GuinalzID/mirroring-from-free-to-paid · FT-002 · RCF.md · licença pendente
"""Promove exclusivamente uma árvore estática revisada. Sem checkout ou execução do site."""
import base64
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.request import Request, HTTPRedirectHandler, build_opener


def exigir(condicao):
    if not condicao:
        raise ValueError("Publicação não autorizada ou dados divergentes")


class SemRedirecionamento(HTTPRedirectHandler):
    """Credenciais não acompanham mudança de destino."""
    def redirect_request(self, *args):
        return None


def canal(repo, token):
    """Uma sessão lógica por repositório. Nunca transmitir credenciais pela URL."""
    exigir(token and re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII))
    abrir = build_opener(SemRedirecionamento())

    def api(caminho, corpo=None, metodo=None):
        req = Request("https://api.github.com/repos/" + repo + caminho,
                      None if corpo is None else json.dumps(corpo).encode(),
                      {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                       "Content-Type": "application/json", "User-Agent": "guinalzid-mirror/1"},
                      method=metodo)
        with abrir.open(req, timeout=20) as resp:
            return json.loads(resp.read(3_000_000))
    return api


def unicos(pares):
    exigir(len(dict(pares)) == len(pares))
    return dict(pares)


def pacote(raiz):
    """O manifesto explícito também rege remoções. Rejeitar links em qualquer nível."""
    arquivos = json.loads((raiz / "mirror.json").read_bytes(), object_pairs_hook=unicos)
    exigir(isinstance(arquivos, dict) and "index.html" in arquivos and len(arquivos) <= 100)
    exigir(len({n.lower() for n in arquivos}) == len(arquivos))
    saida = {".nojekyll": b""}
    total = 0
    for nome, digest in sorted(arquivos.items()):
        exigir(re.fullmatch(r"(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*\.(?:html|css|js|webp|png|jpg|woff2|ico|txt)", nome))
        atual = raiz
        for parte in ("site/" + nome).split("/"):
            atual /= parte
            exigir(not atual.is_symlink())
        exigir(atual.is_file() and atual.stat().st_size <= 1_000_000)
        dados = atual.read_bytes()
        total += len(dados)
        exigir(total <= 10_000_000 and hashlib.sha256(dados).hexdigest() == digest)
        saida[nome] = dados
    return saida


def publicar(origem, destino, config, sha, arquivos):
    """O pai lido funciona como condição para avanço rápido da branch exclusiva."""
    exigir(re.fullmatch("[0-9a-f]{40}", sha))
    for api, lado in [(origem, "origem"), (destino, "destino")]:
        repo = api("")
        exigir(repo["full_name"] == config[lado] and repo["private"] is True
               and repo["id"] == config[lado + "_id"] and not repo["fork"] and not repo["archived"])
    exigir(config["origem_id"] != config["destino_id"])
    exigir(config["origem"].split("/")[0].lower() != config["destino"].split("/")[0].lower())
    exigir(config["destino"].split("/")[1] == config["origem"].replace("/", "_"))

    def vigente():
        exigir(origem("/git/ref/heads/main")["object"]["sha"] == sha)
    vigente()
    pai = destino("/git/ref/heads/gh-pages")["object"]["sha"]
    anterior = destino("/git/commits/" + pai)["tree"]["sha"]
    itens = []
    for nome, dados in arquivos.items():
        blob = destino("/git/blobs", {"content": base64.b64encode(dados).decode(), "encoding": "base64"})
        itens.append({"path": nome, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    tree = destino("/git/trees", {"tree": itens})["sha"]
    if tree == anterior:
        vigente()
        exigir(destino("/git/ref/heads/gh-pages")["object"]["sha"] == pai)
        return pai
    commit = destino("/git/commits", {"tree": tree, "parents": [pai], "message": "docs: " + sha})["sha"]
    vigente()
    ref = destino("/git/refs/heads/gh-pages", {"sha": commit, "force": False}, "PATCH")
    exigir(ref["object"]["sha"] == commit)
    return commit


if __name__ == "__main__":
    env = os.environ
    exigir(env["GITHUB_EVENT_NAME"] == "push" and env["GITHUB_REF"] == "refs/heads/main")
    dados = json.loads(Path(".github/guinalzid/destino.json").read_bytes(), object_pairs_hook=unicos)
    exigir(env["GITHUB_REPOSITORY"] == dados["origem"])
    print(publicar(canal(dados["origem"], env["ORIGIN_TOKEN"]), canal(dados["destino"], env["MIRROR_TOKEN"]),
                   dados, env["GITHUB_SHA"], pacote(Path.cwd())))
