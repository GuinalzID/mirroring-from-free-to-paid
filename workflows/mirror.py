# https://github.com/GuinalzID/mirroring-from-free-to-paid · FT-002 · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Espelha arquivos autorizados entre repositórios privados sem executar o conteúdo."""
import sys
from collections import Counter
import io
import stat
import unicodedata
import zipfile
from urllib.parse import urlsplit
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


AGENTE = "guinalzid-mirror/1"


def exigir(condicao):
    if not condicao:
        raise ValueError("Publicação não autorizada ou dados divergentes")


class SemRedirecionamento(HTTPRedirectHandler):
    """Credenciais não acompanham mudança de destino."""
    def redirect_request(self, *args):
        return None


def canal(repo, token):
    """Uma sessão lógica por repositório. Nunca transmitir credenciais pela URL."""
    exigir(token and re.fullmatch(r"[\w-]+/[\w-][\w.-]*", repo, re.ASCII))
    abrir = build_opener(SemRedirecionamento())

    def api(caminho, corpo=None, metodo=None):
        req = Request("https://api.github.com/repos/" + repo + caminho,
                      None if corpo is None else json.dumps(corpo, ensure_ascii=False, separators=(",", ":")).encode(),
                      {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                       "Content-Type": "application/json", "User-Agent": AGENTE},
                      method=metodo)
        with abrir.open(req, timeout=20) as resp:
            if resp.status == 204:
                return {}
            limite = 12_000_000 if caminho.startswith("/git/trees/") else 3_000_000
            bruto = resp.read(limite + 1)
            exigir(len(bruto) <= limite)
            return json.loads(bruto, object_pairs_hook=unicos)
    return api


def unicos(pares):
    exigir(len(dict(pares)) == len(pares))
    return dict(pares)


BASE = ".github/guinalzid/mirroring-from-free-to-paid"
CONFIG = BASE + "/destino.json"

# A política vem exclusivamente da revisão integrada, fora do ZIP.
LIMITES = {"padrao": (100, 1_000_000, 10_000_000), "volume": (500, 3_000_000, 64_000_000)}
FORMATOS = {"html", "css", "js", "webp", "png", "jpg", "woff2", "ico", "txt"}
EXTRAS = {"svg", "xml", "json", "mjs", "gif"}
AMPLA = "projeto-amplo"
LIMITES[AMPLA] = (3000, 16_000_000, 256_000_000)
MANIFESTO = 256_000
MANIFESTO_AMPLO = 4_000_000
SEGREDO = re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[\w]{30,}|github_pat_[\w]{30,}|AKIA[A-Z0-9]{16}")


def limites(perfil, politica):
    """Preservar o piloto, inclusive no perfil sem Pages."""
    exigir(perfil in ("pages", "artefatos", "projeto") and politica in LIMITES)
    exigir(politica == "padrao" or perfil in ("pages", "projeto"))
    exigir(politica != AMPLA or perfil == "projeto")
    return LIMITES[politica]


class Recusa(ValueError):
    """Somente códigos internos fixos podem aparecer no diagnóstico do runner."""


def checar(condicao, classe):
    if not condicao:
        raise Recusa(classe)


def permissoes(publica, perfil, politica, quantidade):
    """Ler apenas o contrato da revisão aprovada, nunca campos do build."""
    if publica is None:
        return {}
    checar(perfil == "pages" and politica == "volume" and isinstance(publica, dict)
           and set(publica) == {"versao", "arquivos"} and type(publica["versao"]) is int
           and publica["versao"] == 1 and isinstance(publica["arquivos"], dict)
           and 0 < len(publica["arquivos"]) <= quantidade, "POLITICA")
    return publica["arquivos"]


def validar_caminho(nome, perfil, politica, zip_build, regras, vistos):
    """Evitar alias de caixa, arquivo usado como diretório e travessia antes da leitura."""
    partes = nome.split("/")
    projeto = perfil == "projeto"
    volume = perfil == "pages" and politica == "volume"
    amplo = projeto and politica == AMPLA
    if amplo:
        checar(unicodedata.normalize("NFC", nome) == nome
               and unicodedata.normalize("NFKC", nome) == nome
               and len(nome.encode("utf-8")) <= 512, "NORMALIZACAO")
    historico = ":" in nome
    checar(0 < len(nome) <= 512 and len(partes) <= 64, "CAMINHO")
    if historico:
        checar(volume and zip_build is not None and sys.platform == "linux", "PLATAFORMA")
        checar(nome in regras and ":" not in partes[-1], "AUTORIZACAO")
    for i, parte in enumerate(partes):
        folha = i == len(partes) - 1
        chave = "/".join(partes[:i+1])
        identidade = (chave, folha)
        checar(vistos.setdefault(chave.casefold() if amplo else chave.lower(), identidade) == identidade, "COLISAO")
        checar(0 < len(parte) <= 255 and not re.match(r"^[a-zA-Z]:", parte), "CAMINHO")
        if projeto:
            # Extensões e descritores de build pertencem ao projeto. Nunca importar controle Git.
            if amplo:
                checar(len(parte.encode("utf-8")) <= 255
                       and not re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", parte)
                       and all(c.isascii() or unicodedata.category(c).startswith("L") for c in parte),
                       "CAMINHO")
            checar(re.fullmatch(r"[\w@+., -]+", parte, 0 if amplo else re.ASCII) and parte == parte.strip()
                   and not parte.endswith(".") and parte.lower() not in
                   {".git", ".github", ".gitmodules", ".gitattributes", ".gitconfig", ".ssh",
                    ".npmrc", ".pypirc", ".netrc", ".aws", ".docker", ".gnupg", ".kube"}
                   and not parte.lower().startswith(".env"), "CAMINHO")
        elif volume and nome == ".vite/manifest.json" and i == 0 and nome in regras:
            continue
        else:
            padrao = r"[\w-]+(?:\.[\w-]+)*" if folha or volume else r"[\w-]+"
            if historico and not folha:
                padrao = r"[\w-]+(?:[.:][\w-]+)*"
            checar(re.fullmatch(padrao, parte, re.ASCII), "CAMINHO")
    checar(not re.search(r"(?i)(^|/)(?:mirror-version\.txt|(?:credentials|secrets?)\.json|id_(rsa|ed25519))$|\.(?:env|pem|key|p12|pfx)$", nome), "RESERVADO")
    if projeto:
        return
    checar(not re.search(r"(?i)(^|/)(?:destino|mirror|package(?:-lock)?)\.json$|\.(?:map|sh|bat|cmd|ps1|py|ya?ml)$", nome), "RESERVADO")
    if perfil != "pages":
        return
    tipo = Path(nome).suffix[1:]
    formatos = FORMATOS | EXTRAS if volume else FORMATOS
    if volume and partes[-1] in ("LICENSE", "LICENCE"):
        tipo = "licenca"
    elif tipo not in formatos:
        checar(volume and tipo in {"ai", "cdr", "psd", "webmanifest"} and nome in regras, "FORMATO")
    if nome in regras:
        regra = regras[nome]
        checar(isinstance(regra, dict) and set(regra) == {"tipo", "bytes", "sha256"}
               and regra["tipo"] == tipo and type(regra["bytes"]) is int and 0 < regra["bytes"] <= 16_000_000
               and isinstance(regra["sha256"], str) and re.fullmatch("[0-9a-f]{64}", regra["sha256"]), "POLITICA")


def conferir_item(nome, dados, regras):
    checar(not SEGREDO.search(dados), "SEGREDO")
    if nome in regras:
        regra = regras[nome]
        checar(regra["sha256"] == hashlib.sha256(dados).hexdigest()
               and regra["bytes"] == len(dados), "AUTORIZACAO")


def ler_local(raiz, nome, teto):
    atual = raiz
    checar(not atual.is_symlink() and not atual.is_junction(), "LINK")
    for parte in nome.split("/"):
        atual /= parte
        checar(not atual.is_symlink() and not atual.is_junction(), "LINK")
    checar(atual.is_file() and atual.stat().st_nlink == 1 and atual.stat().st_size <= teto, "ARQUIVO")
    with atual.open("rb") as arquivo:
        dados = arquivo.read(teto + 1)
    exigir(len(dados) <= teto)
    return dados


def preparar_pages(site, publico, config, itens, revisao):
    """Copiar exclusivamente arquivos da árvore gerenciada, sem controle ou resíduos de checkout."""
    politica = config.get("politica", "padrao")
    quantidade, individual, restante = limites("pages", politica)
    regras = permissoes(config.get("politica_publica"), "pages", politica, quantidade)
    nomes = itens.keys() - {CONFIG, ".nojekyll"}
    exigir(itens.get(".nojekyll") == objeto(b"") and CONFIG in itens and "index.html" in nomes
           and regras.keys() <= nomes and len(nomes) <= quantidade and re.fullmatch("[0-9a-f]{40}", revisao))
    publico.mkdir()
    vistos = {}
    for nome in sorted(nomes):
        validar_caminho(nome, "pages", politica, True, regras, vistos)
        teto = regras[nome]["bytes"] if nome in regras else individual
        dados = ler_local(site, nome, min(teto, restante))
        restante -= len(dados)
        checar(objeto(dados) == itens[nome], "INTEGRIDADE")
        conferir_item(nome, dados, regras)
        alvo = publico / nome
        alvo.parent.mkdir(parents=True, exist_ok=True)
        with alvo.open("xb") as f:
            f.write(dados)
    (publico / "mirror-version.txt").write_bytes(revisao.encode())


def pacote(raiz, perfil="pages", politica="padrao", zip_build=None, *, politica_publica=None):
    """Mesmo manifesto e limites para disco e build. Nunca extrair nem executar o ZIP."""
    quantidade, individual, maximo = limites(perfil, politica)
    prefixo = {"pages": "site/", "artefatos": "dist/", "projeto": "projeto/"}[perfil]
    regras = permissoes(politica_publica, perfil, politica, quantidade)
    vistos = {}
    nomes = set()
    if zip_build is not None:
        itens = zip_build.infolist()
        exigir(0 < len(itens) <= quantidade + 1)
        for item in itens:
            checar(item.filename == item.orig_filename and item.filename not in nomes
                   and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                   and not item.is_dir() and not item.flag_bits & 1
                   and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "ESTRUTURA_ZIP")
            nomes.add(item.filename)

    def ler_item(nome, teto):
        if zip_build is not None:
            checar(nome in nomes and zip_build.getinfo(nome).file_size <= teto, "LIMITE_ZIP")
            with zip_build.open(nome) as arquivo:
                dados = arquivo.read(teto + 1)
        else:
            return ler_local(raiz, nome, teto)
        exigir(len(dados) <= teto)
        return dados

    arquivos = json.loads(ler_item("mirror.json", MANIFESTO_AMPLO if politica == AMPLA else MANIFESTO), object_pairs_hook=unicos)
    exigir(isinstance(arquivos, dict) and 0 < len(arquivos) <= quantidade)
    checar(len({n.lower() for n in arquivos}) == len(arquivos), "COLISAO")
    checar(regras.keys() <= arquivos.keys(), "AUTORIZACAO")
    exigir(perfil != "pages" or "index.html" in arquivos)
    if zip_build is not None:
        checar(nomes == {"mirror.json"} | {prefixo + n for n in arquivos}, "INVENTARIO_ZIP")
    saida = {".nojekyll": b""} if perfil == "pages" else {}
    total = 0
    for nome, digest in sorted(arquivos.items()):
        validar_caminho(nome, perfil, politica, zip_build, regras, vistos)
        teto = regras[nome]["bytes"] if nome in regras else individual
        dados = ler_item(prefixo + nome, min(teto, maximo - total))
        total += len(dados)
        checar(hashlib.sha256(dados).hexdigest() == digest, "INTEGRIDADE")
        conferir_item(nome, dados, regras)
        if perfil == "pages" and nome == "index.html":
            checar(dados.strip(), "INDICE_VAZIO")
        saida[nome] = dados
    return saida


def validar_build(meta, env, config, baixar):
    """Exigir a identidade do job e o digest do produtor e do provedor antes de abrir."""
    perfil, politica = config.get("perfil", "pages"), config.get("politica", "padrao")
    teto = limites(perfil, politica)[2] + (12_000_000 if politica == AMPLA else 1_000_000)
    run = meta["workflow_run"]
    digest = env["MIRROR_DIGEST"].removeprefix("sha256:")
    exigir(str(meta["id"]) == env["MIRROR_ARTIFACT"] and meta["expired"] is False
           and 0 < meta["size_in_bytes"] <= teto and str(run["id"]) == env["GITHUB_RUN_ID"]
           and run["repository_id"] == run["head_repository_id"] == config["origem_id"]
           and run["head_sha"] == env["GITHUB_SHA"] and run["head_branch"] == branches(config)[0]
           and re.fullmatch("[0-9a-f]{64}", digest) and meta["digest"] == "sha256:" + digest)
    dados = baixar(meta["size_in_bytes"])
    exigir(len(dados) == meta["size_in_bytes"] and hashlib.sha256(dados).hexdigest() == digest)
    if politica == AMPLA:
        # ZIP clássico sem comentário. Limitar o diretório antes de alocar os ZipInfo.
        fim = dados[-22:]
        checar(fim[:4] == b"PK\x05\x06" and fim[4:8] == bytes(4) and fim[20:] == bytes(2)
               and fim[8:10] == fim[10:12] and int.from_bytes(fim[10:12], "little") <= LIMITES[AMPLA][0] + 1
               and int.from_bytes(fim[12:16], "little") <= 2_000_000
               and int.from_bytes(fim[12:16], "little") + int.from_bytes(fim[16:20], "little") == len(dados)-22,
               "DIRETORIO_ZIP")
    with zipfile.ZipFile(io.BytesIO(dados)) as arquivo:
        return pacote(None, perfil, politica, arquivo, politica_publica=config.get("politica_publica"))


def entrada_build(origem, env, config):
    """A URL assinada é efêmera e recebe uma requisição sem token nem redirecionamento."""
    ident = env.get("MIRROR_ARTIFACT", "")
    if not ident:
        exigir(not env.get("MIRROR_DIGEST") and env.get("MIRROR_REQUIRE_BUILD") != "true")
        entrada = Path(BASE) / "entrada"
        checar(not entrada.is_symlink() and not entrada.is_junction(), "LINK")
        return pacote(entrada, config.get("perfil", "pages"), config.get("politica", "padrao"),
                      politica_publica=config.get("politica_publica"))
    exigir(re.fullmatch("[1-9][0-9]*", ident))
    path = "/actions/artifacts/" + ident

    def baixar(tamanho):
        try:
            origem(path + "/zip")
        except HTTPError as erro:
            exigir(erro.code == 302)
            url = erro.headers["Location"]
            erro.close()
            exigir(urlsplit(url).scheme == "https")
            with build_opener(SemRedirecionamento()).open(url, timeout=180 if config.get("politica") == AMPLA else 60) as resposta:
                return resposta.read(tamanho + 1)
        raise ValueError("Redirecionamento esperado")

    return validar_build(ler(origem, path), env, config, baixar)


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


def via_git(url, token, branch, pai, arquivos, sha, vigente, *, config=None):
    """Aplica só as diferenças ao índice temporário. Sem checkout, histórico da origem ou push forçado."""
    exigir(config is not None or not token)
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
                                  check=True, timeout=180 if config and config.get("politica") == AMPLA else 45).stdout.decode().strip()

        git("init", "-q", "--bare")
        ref = "refs/heads/" + branch
        git("fetch", "--filter=blob:none", "--no-tags", "--depth=1", url, ref)
        exigir(git("rev-parse", "FETCH_HEAD") == pai)
        antes = {}
        for item in git("ls-tree", "-rz", pai).split("\0"):
            if item:
                info, nome = item.split("\t", 1)
                modo, tipo, oid = info.split()
                exigir(modo == "100644" and tipo == "blob")
                antes[nome] = oid
        depois = {nome: objeto(dados) for nome, dados in arquivos.items()}
        conhecidos = set(antes.values())
        novos = {oid: arquivos[n] for n, oid in depois.items() if oid not in conhecidos}
        if novos:
            pasta = Path(tmp) / "lote"
            pasta.mkdir()
            for i, dados in enumerate(novos.values()):
                (pasta / str(i)).write_bytes(dados)
            lista = "".join(f"lote/{i}\n" for i in range(len(novos)))
            blobs = git("hash-object", "-w", "--no-filters", "--stdin-paths", data=lista.encode()).splitlines()
            checar(blobs == list(novos), "BLOB_DIVERGENTE")
        git("read-tree", pai)
        indice = bytearray()
        for nome in antes.keys() - depois.keys():
            indice.extend(f"0 {'0'*40}\t{nome}\0".encode())
        for nome, oid in depois.items():
            if antes.get(nome) != oid:
                indice.extend(f"100644 {oid}\t{nome}\0".encode())
        if indice:
            git("update-index", "-z", "--index-info", data=indice)
        tree = git("write-tree", "--missing-ok")
        vigente()
        if tree == git("rev-parse", pai + "^{tree}"):
            exigir(git("ls-remote", url, ref).split()[0] == pai)
            return pai
        texto = mensagem(config, sha, tree, pai) if config else "docs: " + sha
        commit = git("commit-tree", tree, "-p", pai, "-m", texto)
        exigir(git("ls-remote", url, ref).split()[0] == pai)
        try:
            git("push", url, commit + ":" + ref)
        except subprocess.SubprocessError:
            # O servidor pode ter recebido o push antes da desconexão.
            if git("ls-remote", url, ref).split()[0] != commit:
                raise
        return commit


def branches(config):
    padrao = "mirror-project" if config.get("perfil") == "projeto" else "gh-pages"
    valores = config.get("branch_origem", "main"), config.get("branch_destino", padrao)
    checar(isinstance(valores[1], str) and valores[1].casefold() not in {"main", "master", "dev"}, "BRANCH_RESERVADA")
    if config.get("perfil") == "projeto":
        checar(valores[1] != "gh-pages", "BRANCH_DE_FONTES")
    exigir(valores[0] in ("main", "master"))
    for valor in valores:
        exigir(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,99}", valor))
    return valores


def verificar_push(env, config, evento=None):
    """Sem proteção nativa, o administrador deve restringir todos os escritores."""
    exigir(env["GITHUB_EVENT_NAME"] == "push" and env["GITHUB_REF"] == "refs/heads/" + branches(config)[0])
    exigir(env["GITHUB_REPOSITORY"] == config["origem"])
    exigir(env["MIRROR_BRANCH_ORIGEM"] == branches(config)[0])
    if evento is None:
        evento = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_bytes(), object_pairs_hook=unicos)
    repo = evento["repository"]
    exigir(repo["default_branch"] == branches(config)[0] and repo["private"] is True
           and repo["full_name"] == config["origem"] and repo["id"] == config["origem_id"]
           and evento["ref"] == env["GITHUB_REF"] and evento["deleted"] is False
           and evento["forced"] is False and evento["after"] == env["GITHUB_SHA"]
           and re.fullmatch("[0-9a-f]{40}", env["GITHUB_SHA"]) and env["GITHUB_SHA"] != "0"*40)
    if env.get("GITHUB_REF_PROTECTED") == "true":
        return
    operadores = env.get("MIRROR_OPERATORS", "")
    exigir(env.get("GITHUB_REF_PROTECTED") == "false" and
           re.fullmatch(r"[1-9][0-9]*(?:,[1-9][0-9]*)*", operadores) and
           env["GITHUB_ACTOR_ID"] in operadores.split(",") and
           env["GITHUB_TRIGGERING_ACTOR"] == env["GITHUB_ACTOR"])


def identidades(config):
    """Calcular o par sem consultar a outra organização."""
    for chave in ("origem_id", "destino_id"):
        exigir(type(config[chave]) is int and config[chave] > 0)
    exigir(config["origem_id"] != config["destino_id"])
    exigir(re.fullmatch(r"[\w-]+/[\w-][\w.-]*", config["origem"], re.ASCII))
    destino = config.get("destino")
    implicito = destino is None or (isinstance(destino, str) and not destino.strip())
    if implicito:
        destino = "Publicados/" + config["origem"].replace("/", "_")
    exigir(isinstance(destino, str) and re.fullmatch(r"[\w-]+/[\w-][\w.-]*", destino, re.ASCII))
    exigir(destino.casefold() != config["origem"].casefold())
    return destino, implicito


def resolver_destino(origem, config):
    """Apenas um mantenedor confirmado habilita a convenção. Nunca provisionar."""
    destino, implicito = identidades(config)
    if implicito:
        papel = ler(origem, "/collaborators/jeanCarloEM/permission")
        exigir(papel["user"]["login"].casefold() == "jeancarloem" and
               papel["role_name"] in ("maintain", "admin"))
    return dict(config, destino=destino)


def objeto(dados):
    """ID do blob no formato Git usado pela API. O manifesto de conteúdo usa SHA-256."""
    return hashlib.sha1(f"blob {len(dados)}\0".encode() + dados, usedforsecurity=False).hexdigest()


def mensagem(config, sha, arvore, pai):
    """Rastreabilidade da árvore gerenciada. A autorização depende dos escritores privados."""
    return (f"mirror-v1 {config['origem_id']} {config['destino_id']} {branches(config)[1]} "
            f"{config.get('perfil', 'pages')} {arvore} {pai} {sha}")


def inventario(api, arvore):
    exigir(re.fullmatch("[a-f0-9]{40}", arvore))
    dados = ler(api, f"/git/trees/{arvore}?recursive=1")
    checar(dados["sha"] == arvore and dados["truncated"] is False, "INVENTARIO_INCOMPLETO")
    itens = {}
    for item in dados["tree"]:
        if item["type"] == "tree" and item["mode"] == "040000":
            continue
        nome = item["path"]
        checar(item["type"] == "blob" and item["mode"] == "100644" and nome not in itens
               and re.fullmatch("[a-f0-9]{40}", item["sha"]), "ITEM_NAO_GERENCIADO")
        itens[nome] = item["sha"]
    return itens


def ler_revisao(api, config, revisao, arquivos=None):
    """Falhar antes de gravar um único blob em uma branch ocupada ou incerta."""
    exigir(re.fullmatch("[a-f0-9]{40}", revisao))
    commit = ler(api, "/git/commits/" + revisao)
    return conferir_revisao(api, config, revisao, commit, arquivos)


def conferir_revisao(api, config, revisao, commit, arquivos):
    """Validar o commit já lido, sua árvore e as remoções antes de reutilizá-lo."""
    exigir(commit["sha"] == revisao)
    arvore = commit["tree"]["sha"]
    itens = inventario(api, arvore)
    pais = commit["parents"]
    if not pais and arquivos is not None:
        checar(itens in ({}, {".nojekyll": objeto(b"")}), "BRANCH_OCUPADA")
        return arvore, itens
    texto = commit["message"].rstrip("\n")
    sha = texto.split(" ")[-1]
    checar(len(pais) == 1 and re.fullmatch("[a-f0-9]{40}", sha) and CONFIG in itens
           and texto == mensagem(config, sha, arvore, pais[0]["sha"]), "REVISAO_NAO_GERENCIADA")
    if arquivos is not None:
        ausentes = itens.keys() - arquivos.keys()
        checar(CONFIG not in ausentes and ausentes <= set(config.get("remocoes", [])),
               "REMOCAO_NAO_AUTORIZADA")
    return arvore, itens


def validar_revisao(api, config, revisao, arquivos=None):
    return ler_revisao(api, config, revisao, arquivos)[0]


def planejar(antes, depois, arquivos):
    """Uma cópia por objeto novo. A árvore pode referenciar blobs de outros caminhos."""
    conhecidos = set(antes.values())
    novos = {oid: arquivos[n] for n, oid in depois.items() if oid not in conhecidos}
    usos = Counter(depois.values())
    textos = {}
    disponivel = 600_000
    for oid, dados in novos.items():
        if len(dados) > disponivel or usos[oid] != 1 or b"\0" in dados:
            continue
        try:
            texto = dados.decode("utf-8")
        except UnicodeDecodeError:
            continue
        tamanho = len(json.dumps(texto, ensure_ascii=False).encode())
        if tamanho <= disponivel:
            textos[oid] = texto
            disponivel -= tamanho
    binarios = {oid: dados for oid, dados in novos.items() if oid not in textos}
    return textos, binarios


def usar_lote(config, binarios):
    # Acima da janela de envio em linha, limitar chamadas e corpos base64.
    return (config.get("politica") in ("volume", AMPLA)
            and (len(binarios) > 8 or sum(map(len, binarios.values())) > 1_000_000))


def criar_arvore(api, base, antes, depois, textos, binarios):
    for oid, dados in binarios.items():
        blob = api("/git/blobs", {"content": base64.b64encode(dados).decode(), "encoding": "base64"})
        checar(blob["sha"] == oid, "BLOB_DIVERGENTE")
    # Evitar sobreposição pai/filho na mesma requisição em troca de arquivo por pasta.
    def pastas(nomes):
        return {nome[:i] for nome in nomes for i, c in enumerate(nome) if c == "/"}
    troca = bool(antes.keys() & pastas(depois) or depois.keys() & pastas(antes))
    itens = []
    corpo = {"tree": itens}
    if not troca:
        corpo["base_tree"] = base
        for nome in sorted(antes.keys() - depois.keys()):
            itens.append(dict(path=nome, mode="100644", type="blob", sha=None))
    for nome, oid in depois.items():
        if troca or antes.get(nome) != oid:
            valor = {"content": textos[oid]} if oid in textos else {"sha": oid}
            itens.append(dict(path=nome, mode="100644", type="blob", **valor))
    tree = api("/git/trees", corpo)["sha"]
    checar(tree != base and inventario(api, tree) == depois, "ARVORE_DIVERGENTE")
    return tree


def publicar(origem, destino, config, sha, arquivos, alternativo=None):
    """Os dois transportes compartilham as mesmas pré-condições."""
    exigir(re.fullmatch("[0-9a-f]{40}", sha))
    entrada, saida = branches(config)
    ref = "/git/ref/heads/" + saida

    def conferir():
        for api, lado in [(origem, "origem"), (destino, "destino")]:
            repo = ler(api, "")
            if lado == "destino":
                exigir(repo["default_branch"] != saida)
                if repo.get("has_pages"):
                    checar(ler(destino, "/pages")["build_type"] == "workflow", "PAGES_AUTOMATICO")
            else:
                exigir(repo["default_branch"] == entrada)
            exigir(repo["full_name"] == config[lado] and repo["private"] is True
                   and repo["id"] == config[lado + "_id"] and not repo["fork"] and not repo["archived"])
        exigir(config["origem_id"] != config["destino_id"])
        exigir(config.get("perfil", "pages") in ("pages", "artefatos", "projeto"))
        if config.get("perfil", "pages") == "pages":
            exigir(config["destino"].split("/")[1] == config["origem"].replace("/", "_"))

    def vigente():
        conferir()
        exigir(ler(origem, "/git/ref/heads/" + entrada)["object"]["sha"] == sha)

    vigente()
    pai = ler(destino, ref)["object"]["sha"]
    anterior, antes = ler_revisao(destino, config, pai, arquivos)

    def antes_de_avancar():
        vigente()
        checar(ler(destino, ref)["object"]["sha"] == pai, "PONTA_ALTERADA")

    depois = {nome: objeto(dados) for nome, dados in arquivos.items()}
    if antes == depois:
        antes_de_avancar()
        return pai
    textos, binarios = planejar(antes, depois, arquivos)
    if usar_lote(config, binarios):
        exigir(alternativo and config.get("perfil", "pages") in ("pages", "projeto"))
        return alternativo(saida, pai, arquivos, sha, antes_de_avancar)
    commit = None
    try:
        tree = criar_arvore(destino, anterior, antes, depois, textos, binarios)
        texto = mensagem(config, sha, tree, pai)
        novo = destino("/git/commits", {"tree": tree, "parents": [pai], "message": texto})
        commit = novo["sha"]
        checar(re.fullmatch("[0-9a-f]{40}", commit) and novo["tree"]["sha"] == tree
               and [p["sha"] for p in novo["parents"]] == [pai] and novo["message"].rstrip("\n") == texto,
               "COMMIT_DIVERGENTE")
        antes_de_avancar()
        resposta = destino("/git/refs/heads/" + saida, {"sha": commit, "force": False}, "PATCH")
        exigir(resposta["object"]["sha"] == commit)
        return commit
    except (OSError, IncompleteRead) as erro:
        if not transitoria(erro) or not alternativo:
            raise
        vigente()
        ponta = ler(destino, ref)["object"]["sha"]
        if commit and ponta == commit:
            return commit
        exigir(ponta == pai)
        return alternativo(saida, pai, arquivos, sha, antes_de_avancar)


def habilitada(config):
    perfil = config.get("perfil", "pages")
    exigir(perfil in ("pages", "artefatos", "projeto"))
    pages = perfil == "pages"
    publicar_site = config.get("publicar", pages)
    exigir(type(publicar_site) is bool and (perfil != "artefatos" or not publicar_site))
    return publicar_site


FLUXOS = {"pages": "guinalzid-mirroring-from-free-to-paid-publish.yml",
          "projeto": "guinalzid-mirroring-from-free-to-paid-publish-project.yml"}


def disparar(destino, config, revisao, conferir, *, retomar=False):
    """Usar a execução correspondente, inclusive após perda da resposta ao POST."""
    if not habilitada(config):
        return "somente-replica"
    repo = ler(destino, "")
    branch = branches(config)[1]
    exigir(repo["id"] == config["destino_id"] and repo["full_name"] == config["destino"]
           and repo["private"] is True and branch != repo["default_branch"])
    if config.get("perfil") != "projeto":
        exigir(ler(destino, "/pages")["build_type"] == "workflow")
    path = "/actions/workflows/" + FLUXOS[config.get("perfil", "pages")]

    anterior = None

    def localizar():
        nonlocal anterior
        runs = ler(destino, path + "/runs?event=workflow_dispatch&per_page=100")["workflow_runs"]
        for run in runs:
            if run["display_title"] == "publish-" + revisao and run["head_branch"] == repo["default_branch"]:
                if run["id"] == anterior:
                    return None
                if run["status"] == "completed" and run["conclusion"] != "success":
                    checar(retomar and anterior is None and run["conclusion"] in
                           ("failure", "cancelled", "timed_out"), "PUBLICACAO_FALHOU")
                    anterior = run["id"]
                    return None
                return run["id"]
        return None

    encontrado = localizar()
    conferir()
    if encontrado:
        return encontrado
    try:
        resposta = destino(path + "/dispatches", {"ref": repo["default_branch"],
                           "inputs": {"revisao": revisao, "branch": branch}}, "POST")
        if resposta.get("workflow_run_id"):
            return resposta["workflow_run_id"]
    except (OSError, IncompleteRead, ValueError) as erro:
        if not isinstance(erro, ValueError) and not transitoria(erro):
            raise
    # Provedor legado (204) ou resposta perdida. Não reenviar o despacho.
    for atraso in (1, 2, 4, 8, 15):
        time.sleep(atraso)
        encontrado = localizar()
        if encontrado:
            return encontrado
    raise TimeoutError("Despacho inconclusivo")


def verificar_http(url, revisao, indice, adicionais=None, prazo=None, *, por_oid=False, por_sha256=False):
    """O destino inclui o identificador da réplica no artefato do Pages."""
    if por_sha256:
        # A URL canônica é do controle confiável, nunca do run ou da réplica.
        exigir(re.fullmatch(r"https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9._~-]+)*/?", url)
               and not {"..", "."}.intersection(url.split("/")) and not por_oid)
    partes = urlsplit(url)
    exigir(partes.scheme == "https" and partes.hostname and not partes.username
           and not partes.password and not partes.query and not partes.fragment)
    abrir = build_opener(SemRedirecionamento())
    provas = {"mirror-version.txt": revisao.encode(), "index.html": indice}
    for nome, conteudo in (adicionais or {}).items():
        provas.setdefault(nome, conteudo)
    for nome, conteudo in provas.items():
        if prazo is not None and time.monotonic() >= prazo:
            return False
        req = Request(url.rstrip("/") + "/" + nome + "?rev=" + revisao, headers={
            "User-Agent": AGENTE, "Cache-Control": "no-cache", "Accept": "*/*", "Accept-Encoding": "identity"})
        with abrir.open(req, timeout=10) as resposta:
            if (por_oid or por_sha256) and nome != "mirror-version.txt":
                dados = resposta.read(16_000_001)
                igual = len(dados) <= 16_000_000 and (
                    objeto(dados) == conteudo if por_oid else
                    bool(dados) and hashlib.sha256(dados).hexdigest() == conteudo)
            else:
                igual = resposta.read(len(conteudo) + 1) == conteudo
            if resposta.status != 200 or not igual:
                classe = {"mirror-version.txt":"REVISAO", "index.html":"INDICE"}.get(nome, "ROTA")
                print("HTTPS_DIVERGENTE_PAGES_" + classe, file=sys.stderr)
                return False
    return True


def acompanhar(destino, run_id, revisao, indice, conferir, limite=600, *, projeto=False, adicionais=None):
    """Falha, cancelamento, timeout e conteúdo antigo não liberam o consumidor."""
    exigir(type(run_id) is int and run_id > 0)
    workflow = FLUXOS["projeto" if projeto else "pages"]
    prazo = time.monotonic() + limite
    run = url = None
    while time.monotonic() < prazo:
        if run is None or run["status"] != "completed":
            run = ler(destino, f"/actions/runs/{run_id}")
            exigir(run["id"] == run_id and run["display_title"] == "publish-" + revisao
                   and run["event"] == "workflow_dispatch" and run["path"].split("@")[0] == ".github/workflows/" + workflow)
        if run["status"] == "completed":
            exigir(run["conclusion"] == "success")
            confirmado = projeto
            if not projeto:
                url = url or ler(destino, "/pages")["html_url"]
                try:
                    confirmado = verificar_http(url, revisao, indice, adicionais, prazo)
                except (OSError, IncompleteRead) as erro:
                    if not (isinstance(erro, HTTPError) and erro.code == 404 or transitoria(erro)):
                        raise
            if confirmado and time.monotonic() < prazo:
                conferir()
                if time.monotonic() < prazo:
                    return
        time.sleep(max(0, min(10, prazo - time.monotonic())))
    raise TimeoutError("Execução ou conteúdo ainda não confirmado")


def configuracao(bruto):
    """O único arquivo de controle que viaja com a réplica é declarativo."""
    checar(len(bruto) <= MANIFESTO and not SEGREDO.search(bruto), "CONFIGURACAO")
    dados = json.loads(bruto.decode("utf-8"), object_pairs_hook=unicos)
    permitidos = {"origem", "origem_id", "destino", "destino_id", "branch_origem",
                  "branch_destino", "politica", "politica_publica", "perfil", "publicar", "remocoes", "espera_segundos", "aguardar"}
    checar(isinstance(dados, dict) and dados.keys() <= permitidos, "CONFIGURACAO")
    if "aguardar" in dados:
        checar(type(dados["aguardar"]) is bool and habilitada(dados)
               and (dados["aguardar"] or "espera_segundos" not in dados), "ESPERA")
    if "espera_segundos" in dados:
        espera = dados["espera_segundos"]
        checar(dados.get("perfil") == "projeto" and type(espera) is int and 60 <= espera <= 3600, "ESPERA")
    remocoes = dados.get("remocoes", [])
    checar(isinstance(remocoes, list) and len(remocoes) <= (LIMITES[AMPLA][0] if dados.get("politica") == AMPLA else 500) and
           all(isinstance(n, str) and 0 < len(n) <= 512 and not n.startswith(("/", ".github/"))
               and not any(c in n for c in "*?[]\\") and not {"", ".", ".."}.intersection(n.split("/"))
               for n in remocoes) and len(set(remocoes)) == len(remocoes), "REMOCOES_INVALIDAS")
    destino, _ = identidades(dados)
    if dados.get("perfil", "pages") == "pages":
        exigir(destino.split("/")[1] == dados["origem"].replace("/", "_"))
    branches(dados)
    habilitada(dados)
    limites(dados.get("perfil", "pages"), dados.get("politica", "padrao"))
    return dados, destino


def identificar(env, evento, config, destino):
    """O papel depende da identidade do repositório. O evento só limita a operação."""
    atual = evento["repository"]
    checar(atual["private"] is True and type(atual["id"]) is int
           and env["GITHUB_REPOSITORY"] == atual["full_name"]
           and env["GITHUB_REPOSITORY_ID"] == str(atual["id"]), "IDENTIDADE")
    for lado, nome in (("origem", config["origem"]), ("destino", destino)):
        if (atual["full_name"], atual["id"]) == (nome, config[lado + "_id"]):
            return lado
    raise Recusa("FORA_DO_PAR")


def receber(env, evento, api, config, nome, revisao):
    """Somente leitura com github.token. Nunca executar código da réplica."""
    perfil = config.get("perfil", "pages")
    exigir(habilitada(config) and perfil in FLUXOS)
    branch = branches(config)[1]
    principal = evento["repository"]["default_branch"]
    exigir(evento["inputs"]["branch"] == branch and branch != principal
           and env["GITHUB_REF"] == "refs/heads/" + principal
           and env["GITHUB_WORKFLOW_REF"] == nome + "/.github/workflows/" + FLUXOS[perfil] + "@" + env["GITHUB_REF"])
    repo = ler(api, "")
    exigir(repo["full_name"] == nome and repo["id"] == config["destino_id"]
           and repo["default_branch"] == principal and repo["private"] is True
           and not repo["archived"] and not repo["fork"])
    if perfil == "pages":
        pages = ler(api, "/pages")
        exigir(pages["build_type"] == "workflow")
    arvore, itens = ler_revisao(api, config, revisao)
    if env.get("MIRROR_PREPARAR_PAGES") == "true":
        exigir(perfil == "pages")
        preparar_pages(Path("site"), Path("publico"), config, itens, revisao)
    exigir(ler(api, "/git/ref/heads/" + principal)["object"]["sha"] == env["GITHUB_SHA"])
    exigir(ler(api, "/git/ref/heads/" + branch)["object"]["sha"] == revisao)
    if perfil == "pages" and not config.get("aguardar", True):
        if env.get("MIRROR_POS_DEPLOY") == "true":
            prazo = time.monotonic() + 300
            extras = {n: itens[n] for n in permissoes(config.get("politica_publica"), perfil,
                      config.get("politica", "padrao"), 500)}
            while time.monotonic() < prazo:
                try:
                    if verificar_http(pages["html_url"], revisao, itens["index.html"], extras, prazo, por_oid=True):
                        exigir(time.monotonic() < prazo)
                        exigir(ler(api, "/git/ref/heads/" + principal)["object"]["sha"] == env["GITHUB_SHA"])
                        exigir(ler(api, "/git/ref/heads/" + branch)["object"]["sha"] == revisao)
                        print("Pages verificado por HTTPS no destino", revisao)
                        return
                except (OSError, IncompleteRead) as erro:
                    if not (isinstance(erro, HTTPError) and erro.code == 404 or transitoria(erro)):
                        raise
                time.sleep(min(10, max(0, prazo - time.monotonic())))
            raise TimeoutError("Pages não confirmado")
        if env.get("GITHUB_OUTPUT"):
            with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                print("confirmar=true", file=out)
    print("Destino privado confirmado", revisao)


def integral(origem, destino, config, pai, aprovado):
    """Avanço de uma referência já compartilhada e autorizada. Nunca criar um fork."""
    exigir(config["perfil"] == "projeto" and not habilitada(config))
    exigir(config.keys() <= {"origem", "destino", "origem_id", "destino_id", "perfil",
                             "branch_origem", "branch_destino", "publicar", "remocoes"})
    exigir(not identidades(config)[1] and "branch_destino" in config)
    exigir(all(re.fullmatch("[0-9a-f]{40}", x) for x in (pai, aprovado)))
    entrada, saida = branches(config)
    ref = "/git/ref/heads/" + saida

    def conferir():
        raiz = ler(origem, "")
        fork = ler(destino, "")
        for repo, lado in [(raiz, "origem"), (fork, "destino")]:
            checar(repo["private"] is True and not repo["archived"] and not repo["disabled"]
                   and repo["full_name"] == config[lado] and repo["id"] == config[lado + "_id"],
                   "IDENTIDADE")
        checar(not raiz["fork"] and fork["fork"] and not fork["has_pages"]
               and raiz["default_branch"] == entrada and fork["default_branch"] != saida
               and all(fork[k]["id"] == raiz["id"] and fork[k]["private"] is True
                       for k in ("parent", "source")), "REDE_NAO_AUTORIZADA")
        checar(ler(origem, "/git/ref/heads/" + entrada)["object"]["sha"] == aprovado, "SUPERADA")
        return ler(destino, ref)["object"]["sha"]

    atual = conferir()
    if atual == aprovado:
        return atual
    checar(atual == pai, "PONTA_ALTERADA")

    def listar(sha):
        # O SHA aprovado precisa estar visível no próprio destino. Sem importação.
        commit = ler(destino, "/git/commits/" + sha)
        exigir(commit["sha"] == sha)
        return inventario(destino, commit["tree"]["sha"])

    antes, depois = listar(pai), listar(aprovado)
    checar(not any(n.casefold().startswith(".github/workflows/") for n in antes.keys() | depois.keys()),
           "WORKFLOW_NA_REDE")
    checar(antes.keys() - depois.keys() <= set(config.get("remocoes", [])), "REMOCAO_NAO_AUTORIZADA")
    checar(conferir() == pai, "PONTA_ALTERADA")
    try:
        # O servidor impõe ancestralidade inclusive na corrida após a última leitura.
        resposta = destino("/git/refs/heads/" + saida, {"sha": aprovado, "force": False}, "PATCH")
        exigir(resposta["object"]["sha"] == aprovado)
    except (OSError, IncompleteRead) as erro:
        if not transitoria(erro):
            raise
    checar(conferir() == aprovado, "AVANCO_NAO_CONFIRMADO")
    return aprovado


def conferir_pontas(origem, destino, dados, sha, commit):
    """Confirmar nomes, IDs, privacidade e pontas antes de aceitar efeitos ou recibos."""
    entrada, saida = branches(dados)
    for api, lado, branch, ponta in ((destino, "destino", saida, commit), (origem, "origem", entrada, sha)):
        repo = ler(api, "")
        exigir(repo["id"] == dados[lado + "_id"] and repo["full_name"] == dados[lado]
               and repo["private"] is True and not repo["archived"] and not repo["fork"]
               and (repo["default_branch"] == branch) == (lado == "origem"))
        exigir(ler(api, "/git/ref/heads/" + branch)["object"]["sha"] == ponta)
        if lado == "destino":
            principal = repo["default_branch"]
    return principal


def prova_projeto(destino, controle, execucao, tentativa):
    """Ler a atestação do workflow protegido na tentativa exata, mesmo após expirar o ZIP."""
    pagina = ler(destino, f"/actions/runs/{execucao}/attempts/{tentativa}/jobs?per_page=100")
    jobs = pagina["jobs"]
    checar(len(jobs) == pagina["total_count"] <= 100, "JOBS_INCOMPLETOS")
    # Nomes exclusivos reservados ao controle. Nenhuma saída do projeto define a prova.
    pacote, = [j for j in jobs if j["name"] == "mirror-package"]
    deploy, = [j for j in jobs if j["name"].startswith("mirror-deploy-")]
    for job, passo in ((pacote, "mirror-upload"), (deploy, "mirror-deploy")):
        exigir(job["run_id"] == execucao and job.get("run_attempt", tentativa) == tentativa
               and job["head_sha"] == controle and job["status"] == "completed"
               and job["conclusion"] == "success")
        etapa, = [s for s in job["steps"] if s["name"] == passo]
        checar(etapa["status"] == "completed" and etapa["conclusion"] == "success", "ETAPA_INCOMPLETA")
    prova = re.fullmatch(f"mirror-deploy-{tentativa}-([1-9][0-9]{{0,19}})-([0-9a-f]{{64}})", deploy["name"])
    checar(prova, "PROVA_DIVERGENTE")
    return int(prova[1]), prova[2]


def url_projeto(origem, sha):
    """Usar o endereço aprovado na origem, independente do evento e do projeto compilado."""
    caminho = BASE + "/publicacao.json"
    item = ler(origem, "/contents/" + caminho + "?ref=" + sha)
    exigir(item["type"] == "file" and item["path"] == caminho and item["encoding"] == "base64"
           and len(item["content"]) <= 4096)
    bruto = base64.b64decode(item["content"].replace("\n", ""), validate=True)
    exigir(item["sha"] == objeto(bruto))
    config = json.loads(bruto, object_pairs_hook=unicos)
    exigir(isinstance(config, dict) and set(config) == {"url"} and isinstance(config["url"], str))
    return config["url"]


def consultar_projeto(origem, destino, dados, bruto, sha, *, entrada=None, recibo=None):
    """Comparar antes do ZIP ou conferir uma entrega exata, sem despacho nem espera."""
    exigir(dados["perfil"] == "projeto" and habilitada(dados) and dados.get("aguardar") is False
           and dados.get("politica_publica") is None
           and re.fullmatch("[0-9a-f]{40}", sha) and sha != "0"*40)
    # A consulta usa o controle integrado da origem. A entrada não escolhe o par.
    item = ler(origem, "/contents/" + CONFIG + "?ref=" + sha)
    exigir(item["type"] == "file" and item["path"] == CONFIG and item["sha"] == objeto(bruto))
    if recibo is None:
        exigir(entrada is not None)
        replica = ler(destino, "/git/ref/heads/" + branches(dados)[1])["object"]["sha"]
    else:
        replica = recibo.replica
        exigir(re.fullmatch("[0-9a-f]{40}", replica) and re.fullmatch("[0-9a-f]{40}", recibo.arvore)
               and type(recibo.execucao) is int and recibo.execucao > 0
               and type(recibo.tentativa) is int and recibo.tentativa > 0)
    principal = conferir_pontas(origem, destino, dados, sha, replica)
    arquivos = None
    if entrada is not None:
        checar(".." not in entrada.parts and all(not p.is_symlink() and not p.is_junction()
               for p in (entrada, *entrada.parents)), "LINK")
        arquivos = pacote(entrada, "projeto", dados.get("politica", "padrao"),
                          politica_publica=dados.get("politica_publica"))
        arquivos[CONFIG] = bruto
    exigir(re.fullmatch("[0-9a-f]{40}", replica))
    commit = ler(destino, "/git/commits/" + replica)
    arvore, antes = conferir_revisao(destino, dados, replica, commit, arquivos)
    if arquivos is not None:
        igual = antes == {nome: objeto(valor) for nome, valor in arquivos.items()}
        if recibo is None:
            conferir_pontas(origem, destino, dados, sha, replica)
            if not igual:
                return dict(estado="enviar", origem=sha)
            return dict(estado="igual", origem=sha, replica=replica, arvore=arvore)
        checar(igual, "CONTEUDO_DIVERGENTE")
    else:
        # Na repetição sem novo commit, um SHA diferente requer prova integral em disco.
        checar(commit["message"].rstrip("\n").endswith(" " + sha), "ORIGEM_DIVERGENTE")
    exigir(antes[CONFIG] == objeto(bruto) and arvore == recibo.arvore)

    def execucao():
        """Vincular o run à revisão de controle atual, inclusive depois do HTTPS."""
        run = ler(destino, f"/actions/runs/{recibo.execucao}")
        exigir(run["id"] == recibo.execucao and run["event"] == "workflow_dispatch"
               and run["display_title"] == "publish-" + replica and run["head_branch"] == principal
               and run["path"] == ".github/workflows/" + FLUXOS["projeto"]
               and run["repository"]["id"] == run["head_repository"]["id"] == dados["destino_id"]
               and type(run["run_attempt"]) is int and run["run_attempt"] == recibo.tentativa
               and re.fullmatch("[0-9a-f]{40}", run["head_sha"]))
        checar(ler(destino, "/git/ref/heads/" + principal)["object"]["sha"] == run["head_sha"],
               "CONTROLE_SUPERADO")
        checar(run["status"] == "completed", "PUBLICACAO_PENDENTE")
        checar(run["conclusion"] == "success", "PUBLICACAO_FALHOU")
        return run["head_sha"], run["run_attempt"]

    controle, tentativa = execucao()
    artefato, indice = prova_projeto(destino, controle, recibo.execucao, tentativa)
    url = url_projeto(origem, sha)
    checar(verificar_http(url, replica, indice, por_sha256=True), "HTTPS_DIVERGENTE")
    exigir(execucao() == (controle, tentativa))
    exigir(conferir_pontas(origem, destino, dados, sha, replica) == principal)
    return dict(estado="confirmado", origem=sha, replica=replica, arvore=arvore,
                execucao=recibo.execucao, tentativa=tentativa, controle=controle,
                origem_id=dados["origem_id"], destino_id=dados["destino_id"],
                artefato=artefato, indice_sha256=indice, url=url)


def consulta_cli(argv):
    """Ler apenas o controle local confiável e usar tokens de leitura separados."""
    import argparse
    cli = argparse.ArgumentParser(allow_abbrev=False)
    modo = cli.add_mutually_exclusive_group(required=True)
    modo.add_argument("--comparar-projeto", action="store_true")
    modo.add_argument("--confirmar-projeto", action="store_true")
    cli.add_argument("--origem", required=True)
    cli.add_argument("--entrada", type=Path)
    cli.add_argument("--replica")
    cli.add_argument("--arvore")
    cli.add_argument("--execucao", type=int)
    cli.add_argument("--tentativa", type=int)
    opts = cli.parse_args(argv)
    campos = (opts.replica, opts.arvore, opts.execucao, opts.tentativa)
    exigir(all(v is not None for v in campos) if opts.confirmar_projeto else
           opts.entrada is not None and all(v is None for v in campos))
    bruto = ler_local(Path("."), CONFIG, MANIFESTO)
    dados, _ = configuracao(bruto)
    origem = canal(dados["origem"], os.environ["ORIGIN_TOKEN"])
    dados = resolver_destino(origem, dados)
    destino = canal(dados["destino"], os.environ["MIRROR_READ_TOKEN"])
    resultado = consultar_projeto(origem, destino, dados, bruto, opts.origem, entrada=opts.entrada,
                                  recibo=opts if opts.confirmar_projeto else None)
    print(json.dumps(resultado, sort_keys=True, separators=(",", ":")))


def operador(argv):
    """Só terminal do operador. gh usa a sessão existente sem entregar token ao processo."""
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument("--fork-privado", required=True, type=Path)
    cli.add_argument("--de", required=True)
    cli.add_argument("--aprovar-historico-ate", required=True)
    opts = cli.parse_args(argv)
    exigir(not os.environ.get("GITHUB_ACTIONS"))
    config, _ = configuracao(opts.fork_privado.read_bytes())

    def acesso(lado, variavel):
        repo = config[lado]
        if os.environ.get(variavel):
            return canal(repo, os.environ[variavel])

        def api(caminho, corpo=None, metodo=None):
            args = ["gh", "api", "--hostname", "github.com", "repos/" + repo + caminho]
            if corpo is not None:
                exigir(lado == "destino" and metodo == "PATCH")
                args.extend(["--method", "PATCH", "--input", "-"])
            dados = subprocess.run(args, input=json.dumps(corpo).encode() if corpo else None,
                                   capture_output=True, check=True, timeout=45).stdout
            return json.loads(dados)
        return api

    print("Referência confirmada", integral(acesso("origem", "ORIGIN_TOKEN"),
          acesso("destino", "MIRROR_TOKEN"), config, opts.de, opts.aprovar_historico_ate))


def executar(env):
    """Ler a política da integração ou da réplica imutável, nunca de inputs livres."""
    evento = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_bytes(), object_pairs_hook=unicos)
    despacho = env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
    if despacho:
        revisao = evento["inputs"]["revisao"]
        exigir(re.fullmatch("[0-9a-f]{40}", revisao))
        api = canal(env["GITHUB_REPOSITORY"], env["GITHUB_TOKEN"])
        item = ler(api, "/contents/" + CONFIG + "?ref=" + revisao)
        exigir(item["type"] == "file" and item["path"] == CONFIG and item["encoding"] == "base64")
        bruto = base64.b64decode(item["content"].replace("\n", ""), validate=True)
    else:
        exigir(env["GITHUB_EVENT_NAME"] == "push")
        caminho = Path(CONFIG)
        for parte in (caminho, *caminho.parents):
            exigir(not parte.is_symlink() and not parte.is_junction())
        exigir(caminho.is_file() and caminho.stat().st_size <= MANIFESTO)
        bruto = caminho.read_bytes()
    dados, nome = configuracao(bruto)
    papel = identificar(env, evento, dados, nome)
    if papel == "destino":
        if not despacho:
            print("Destino privado sem envio de retorno.")
            return
        return receber(env, evento, api, dados, nome, revisao)
    exigir(not despacho)
    verificar_push(env, dados, evento)
    origem = canal(dados["origem"], env["ORIGIN_TOKEN"])
    dados = resolver_destino(origem, dados)
    destino = canal(dados["destino"], env["MIRROR_TOKEN"])
    if dados.get("perfil", "pages") == "pages":
        exigir(ler(destino, "/pages")["build_type"] == "workflow")
    arquivos = entrada_build(origem, env, dados)
    exigir(CONFIG not in arquivos)
    arquivos[CONFIG] = bruto
    sha = env["GITHUB_SHA"]

    def recuperar(*args):
        return via_git("https://github.com/" + dados["destino"] + ".git", env["MIRROR_TOKEN"], *args, config=dados)

    commit = publicar(origem, destino, dados, sha, arquivos, recuperar)
    exigir(re.fullmatch("[0-9a-f]{40}", commit))

    def confirmar():
        """Revalidar o par durante o despacho e a espera compatível."""
        conferir_pontas(origem, destino, dados, sha, commit)

    confirmar()
    arvore = ler(destino, "/git/commits/" + commit)["tree"]["sha"]
    exigir(re.fullmatch("[0-9a-f]{40}", arvore))
    print("Origem", sha, "árvore", arvore, "réplica confirmada", commit, flush=True)
    run = disparar(destino, dados, commit, confirmar, retomar=int(env.get("GITHUB_RUN_ATTEMPT", "1")) > 1)
    projeto = dados.get("perfil") == "projeto"
    enviado = run != "somente-replica"
    concluido = enviado and dados.get("aguardar", True)
    if enviado and not concluido:
        exigir(type(run) is int and run > 0)
        print("Despacho registrado. Consulte a conclusão no destino", run, flush=True)
    verificado = concluido and not projeto
    if concluido:
        print("Execução no destino", run, flush=True)
        adicionais = {n: arquivos[n] for n in permissoes(dados.get("politica_publica"),
                      dados.get("perfil", "pages"), dados.get("politica", "padrao"), 500)}
        acompanhar(destino, run, commit, arquivos.get("index.html"), confirmar,
                   limite=dados.get("espera_segundos", 600), projeto=projeto, adicionais=adicionais)
        print("Hook do destino concluído" if projeto else "Pages verificado por HTTPS")
    with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as saida_job:
        print(f"origem={sha}\narvore={arvore}\nreplica={commit}\nexecucao={run if enviado else ''}"
              f"\nverificado={str(verificado).lower()}\nhook_concluido={str(projeto and concluido).lower()}", file=saida_job)


if __name__ == "__main__":
    try:
        if sys.argv[1:2] in (["--comparar-projeto"], ["--confirmar-projeto"]):
            consulta_cli(sys.argv[1:])
        elif len(sys.argv) > 1:
            operador(sys.argv[1:])
        else:
            executar(os.environ)
    except Recusa as erro:
        raise SystemExit(f"Pacote recusado ({erro}).") from None
    except (ValueError, KeyError, TypeError, OSError, IncompleteRead, zipfile.BadZipFile, subprocess.SubprocessError) as erro:
        raise SystemExit(f"Operação incompleta ({type(erro).__name__}). Conferir ponta, permissões, execução e Pages.") from None
