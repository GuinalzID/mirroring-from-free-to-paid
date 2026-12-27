# https://github.com/GuinalzID/mirroring-from-free-to-paid · FT-002 · RCF.md · licença pendente
"""Promove exclusivamente uma árvore estática revisada. Sem checkout ou execução do site."""
import base64
import hashlib
import json
import os
import re
import time
import subprocess
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from http.client import IncompleteRead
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
            return {} if resp.status == 204 else json.loads(resp.read(3_000_000))
    return api


def unicos(pares):
    exigir(len(dict(pares)) == len(pares))
    return dict(pares)


def pacote(raiz, perfil="pages"):
    """O manifesto explícito também rege remoções. Rejeitar links em qualquer nível."""
    exigir(not (raiz / "mirror.json").is_symlink())
    arquivos = json.loads((raiz / "mirror.json").read_bytes(), object_pairs_hook=unicos)
    exigir(isinstance(arquivos, dict) and 0 < len(arquivos) <= 100)
    exigir(len({n.lower() for n in arquivos}) == len(arquivos))
    exigir(perfil in ("pages","artefatos") and (perfil != "pages" or "index.html" in arquivos))
    saida = {".nojekyll": b""} if perfil == "pages" else {}
    total = 0
    for nome, digest in sorted(arquivos.items()):
        exigir(re.fullmatch(r"(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*", nome))
        if perfil == "pages":
            exigir(re.fullmatch(r"(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*\.(?:html|css|js|webp|png|jpg|woff2|ico|txt)", nome))
        atual = raiz
        for parte in (("site/" if perfil == "pages" else "dist/") + nome).split("/"):
            atual /= parte
            exigir(not atual.is_symlink())
        exigir(atual.is_file() and atual.stat().st_size <= 1_000_000)
        dados = atual.read_bytes()
        total += len(dados)
        exigir(total <= 10_000_000 and hashlib.sha256(dados).hexdigest() == digest)
        saida[nome] = dados
    return saida


def transitoria(erro):
    if isinstance(erro, HTTPError):
        return erro.code in (408, 500, 502, 503, 504)
    if isinstance(erro, URLError):
        erro = erro.reason
    return isinstance(erro, (TimeoutError, ConnectionError, IncompleteRead))


def ler(api, path):
    """Somente leituras transitórias são repetidas diretamente."""
    for atraso in (1, 2, None):
        try:
            return api(path)
        except (OSError, IncompleteRead) as erro:
            if atraso is None or not transitoria(erro):
                raise
            time.sleep(atraso)


def via_git(url, token, branch, pai, arquivos, sha, vigente):
    """Recompõe o índice a partir dos mesmos bytes. Sem checkout, histórico da origem ou push forçado."""
    with TemporaryDirectory() as tmp:
        env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "TEMP", "TMP") if k in os.environ}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
                   GIT_AUTHOR_NAME="Mirror", GIT_AUTHOR_EMAIL="mirror@users.noreply.github.com",
                   GIT_COMMITTER_NAME="Mirror", GIT_COMMITTER_EMAIL="mirror@users.noreply.github.com")
        if token:
            cred = base64.b64encode(("x-access-token:" + token).encode()).decode()
            env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.https://github.com/.extraHeader",
                       GIT_CONFIG_VALUE_0="Authorization: Basic " + cred)

        def git(*args, data=None):
            return subprocess.run(["git", "-c", "http.followRedirects=false", *args],
                                  cwd=tmp, env=env, input=data, capture_output=True,
                                  check=True, timeout=45).stdout.decode().strip()

        git("init", "-q", "--bare")
        ref = "refs/heads/" + branch
        git("fetch", "--no-tags", "--depth=1", url, ref)
        exigir(git("rev-parse", "FETCH_HEAD") == pai)
        for nome, dados in arquivos.items():
            blob = git("hash-object", "-w", "--stdin", data=dados)
            git("update-index", "--add", "--cacheinfo", "100644", blob, nome)
        tree = git("write-tree")
        vigente()
        if tree == git("rev-parse", pai + "^{tree}"):
            exigir(git("ls-remote", url, ref).split()[0] == pai)
            return pai
        commit = git("commit-tree", tree, "-p", pai, "-m", "docs: " + sha)
        try:
            git("push", url, commit + ":" + ref)
        except subprocess.SubprocessError:
            # O servidor pode ter recebido o push antes da desconexão.
            if git("ls-remote", url, ref).split()[0] != commit:
                raise
        return commit


def branches(config):
    valores = config.get("branch_origem", "main"), config.get("branch_destino", "gh-pages")
    for valor in valores:
        exigir(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,99}", valor))
    return valores


def verificar_push(env, config):
    """Sem proteção nativa, o administrador deve restringir todos os escritores."""
    exigir(env["GITHUB_EVENT_NAME"] == "push" and env["GITHUB_REF"] == "refs/heads/" + branches(config)[0])
    exigir(env["GITHUB_REPOSITORY"] == config["origem"])
    if env.get("GITHUB_REF_PROTECTED") == "true":
        return
    operadores = env.get("MIRROR_OPERATORS", "")
    exigir(env.get("GITHUB_REF_PROTECTED") == "false" and
           re.fullmatch(r"[1-9][0-9]*(?:,[1-9][0-9]*)*", operadores) and
           env["GITHUB_ACTOR_ID"] in operadores.split(",") and
           env["GITHUB_TRIGGERING_ACTOR"] == env["GITHUB_ACTOR"])


def resolver_destino(origem, config):
    """Apenas um mantenedor confirmado habilita a convenção. Nunca provisionar."""
    for chave in ("origem_id", "destino_id"):
        exigir(type(config[chave]) is int and config[chave] > 0)
    exigir(config["origem_id"] != config["destino_id"])
    destino = config.get("destino")
    if destino is None or (isinstance(destino, str) and not destino.strip()):
        papel = ler(origem, "/collaborators/jeanCarloEM/permission")
        exigir(papel["user"]["login"].casefold() == "jeancarloem" and
               papel["role_name"] in ("maintain", "admin"))
        destino = "Publicados/" + config["origem"].replace("/", "_")
    exigir(isinstance(destino, str) and re.fullmatch(r"[\w-]+/[\w-][\w.-]*", destino, re.ASCII))
    return dict(config, destino=destino)


def publicar(origem, destino, config, sha, arquivos, alternativo=None):
    """Os dois transportes compartilham as mesmas pré-condições."""
    exigir(re.fullmatch("[0-9a-f]{40}", sha))
    entrada, saida = branches(config)
    ref = "/git/ref/heads/" + saida

    def conferir():
        for api, lado in [(origem, "origem"), (destino, "destino")]:
            repo = ler(api, "")
            if lado == "destino":
                exigir(repo.get("default_branch") != saida)
            exigir(repo["full_name"] == config[lado] and repo["private"] is True
                   and repo["id"] == config[lado + "_id"] and not repo["fork"] and not repo["archived"])
        exigir(config["origem_id"] != config["destino_id"])
        exigir(config.get("perfil", "pages") in ("pages", "artefatos"))
        if config.get("perfil", "pages") == "pages":
            exigir(config["destino"].split("/")[1] == config["origem"].replace("/", "_"))

    def vigente():
        exigir(ler(origem, "/git/ref/heads/" + entrada)["object"]["sha"] == sha)

    conferir()
    vigente()
    pai = ler(destino, ref)["object"]["sha"]
    commit = None
    try:
        anterior = ler(destino, "/git/commits/" + pai)["tree"]["sha"]
        itens = []
        for nome, dados in arquivos.items():
            blob = destino("/git/blobs", {"content": base64.b64encode(dados).decode(), "encoding": "base64"})
            itens.append({"path": nome, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        tree = destino("/git/trees", {"tree": itens})["sha"]
        if tree == anterior:
            vigente()
            exigir(ler(destino, ref)["object"]["sha"] == pai)
            return pai
        commit = destino("/git/commits", {"tree": tree, "parents": [pai], "message": "docs: " + sha})["sha"]
        vigente()
        resposta = destino("/git/refs/heads/" + saida, {"sha": commit, "force": False}, "PATCH")
        exigir(resposta["object"]["sha"] == commit)
        return commit
    except (OSError, IncompleteRead) as erro:
        if not transitoria(erro) or not alternativo:
            raise
        conferir()
        vigente()
        ponta = ler(destino, ref)["object"]["sha"]
        if commit and ponta == commit:
            return commit
        exigir(ponta == pai)
        return alternativo(saida, pai, arquivos, sha, vigente)


def habilitada(config):
    pages = config.get("perfil", "pages") == "pages"
    publicar_site = config.get("publicar", pages)
    exigir(type(publicar_site) is bool and (pages or not publicar_site))
    return publicar_site


def disparar(destino, config, revisao):
    """Reconciliar pelo identificador de execução. Nunca repetir um POST ambíguo."""
    if not habilitada(config):
        return "somente-replica"
    repo = ler(destino, "")
    branch = branches(config)[1]
    exigir(repo["id"] == config["destino_id"] and repo["full_name"] == config["destino"]
           and repo["private"] is True and branch != repo["default_branch"])
    exigir(ler(destino, "/pages")["build_type"] == "workflow")
    path = "/actions/workflows/publish.yml"

    def localizado():
        runs = ler(destino, path + "/runs?event=workflow_dispatch&per_page=100")["workflow_runs"]
        return any(r["display_title"] == "publish-" + revisao and
                   (r["status"] != "completed" or r.get("conclusion") == "success") for r in runs)

    exigir(ler(destino, "/git/ref/heads/" + branch)["object"]["sha"] == revisao)
    if localizado():
        return "ja-solicitado"
    try:
        destino(path + "/dispatches", {"ref": repo["default_branch"],
                                      "inputs": {"revisao": revisao, "branch": branch}}, "POST")
    except (OSError, IncompleteRead) as erro:
        if not transitoria(erro) or not localizado():
            raise
        return "ja-solicitado"
    return "disparado"


if __name__ == "__main__":
    env = os.environ
    dados = json.loads(Path(".github/guinalzid/destino.json").read_bytes(), object_pairs_hook=unicos)
    verificar_push(env, dados)

    def recuperar(*args):
        return via_git("https://github.com/" + dados["destino"] + ".git", env["MIRROR_TOKEN"], *args)

    try:
        origem = canal(dados["origem"], env["ORIGIN_TOKEN"])
        dados = resolver_destino(origem, dados)
        destino = canal(dados["destino"], env["MIRROR_TOKEN"])
        habilitada(dados)
        if dados.get("perfil", "pages") == "pages":
            # Impedir publicação implícita por branch, mesmo com publicar=false.
            exigir(ler(destino, "/pages")["build_type"] == "workflow")
        commit = publicar(origem, destino, dados, env["GITHUB_SHA"],
                          pacote(Path.cwd(), dados.get("perfil", "pages")), recuperar)
        exigir(ler(destino, "/git/ref/heads/" + branches(dados)[1])["object"]["sha"] == commit)
        exigir(ler(origem, "/git/ref/heads/" + branches(dados)[0])["object"]["sha"] == env["GITHUB_SHA"])
        print("Réplica confirmada", commit, flush=True)
        print(disparar(destino, dados, commit))
    except (ValueError, KeyError, OSError, IncompleteRead, subprocess.SubprocessError):
        raise SystemExit("Operação incompleta. Conferir ponta, permissões e estado do Pages antes de retomar.") from None
