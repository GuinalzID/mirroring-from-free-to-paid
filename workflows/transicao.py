# GuinalzID · FT-016 · RCF.md · transição optativa de GitHub Pages
# SPDX-License-Identifier: MPL-2.0
"""Cópia de uma implantação pública já aprovada. Não altera a origem ou o domínio."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import unicodedata
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import zipfile

RAMO = "mirror-bootstrap"
SUCESSORA = "mirror-bootstrap-next"
FLUXO = "guinalzid-mirroring-from-free-to-paid-transicao.yml"
BASE = ".github/guinalzid/mirroring-from-free-to-paid"
ZIP = "pages.zip"
PLANO = "aprovacao.json"
LIMITE = 90_000_000
SHA = r"[0-9a-f]{40}"
NOME = r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*"


def exigir(ok, codigo):
    if not ok:
        raise ValueError(codigo)


def hash256(dados):
    return hashlib.sha256(dados).hexdigest()


def serializar(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def gh(repo, path, *, binario=False):
    exigir(re.fullmatch(NOME, repo) and path.startswith("/"), "REPOSITORIO")
    cmd = ["gh", "api", "--hostname", "github.com", "repos/" + repo + path.rstrip("/")]
    if binario:
        cmd += ["-H", "Accept: application/vnd.github.raw+json"]
    try:
        dados = subprocess.run(cmd, check=True, capture_output=True, timeout=240).stdout
    except subprocess.CalledProcessError as erro:
        status = re.search(rb"HTTP (\d{3})", erro.stderr)
        codigo = status[1].decode() if status else "ERRO"
        raise ValueError("API_"+codigo) from None
    return dados if binario else json.loads(dados)


class Direto(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def obter(url, tamanho):
    partes = urlsplit(url)
    exigir(partes.scheme == "https" and partes.hostname and partes.username is None
           and partes.password is None and not partes.query and not partes.fragment, "HTTPS_URL")
    req = Request(url, headers={"User-Agent": "Pages-Continuity/1", "Cache-Control": "no-cache",
                                "Accept": "*/*", "Accept-Encoding": "identity"})
    with build_opener(Direto()).open(req, timeout=20) as resposta:
        exigir(resposta.status == 200, "HTTPS")
        return resposta.read(tamanho + 1)


def tar_validado(dados):
    """Validar o TAR original sem extração, conversão ou execução."""
    exigir(0 < len(dados) <= LIMITE and dados[-22:-18] == b"PK\x05\x06"
           and int.from_bytes(dados[-10:-6], "little") <= 4096, "ZIP")
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        exigir(z.namelist() == ["artifact.tar"], "ZIP_INVENTARIO")
        item = z.infolist()[0]
        exigir(0 < item.file_size <= 268_000_000 and not item.flag_bits & 1
               and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
               and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "ZIP_TIPO")
        conteudo = z.read(item)
    arquivos, vistos, entradas = {}, {}, set()
    with tarfile.open(fileobj=io.BytesIO(conteudo), mode="r:") as tar:
        for i, membro in enumerate(tar):
            nome = membro.name.removeprefix("./")
            exigir(nome not in entradas and not membro.name.startswith("/")
                   and not membro.mode & 0o7000 and (not membro.isdir() or membro.size == 0)
                   and set(membro.pax_headers) <= {"path","mtime","atime","ctime","uid","gid","uname","gname"},
                   "TAR_METADADOS")
            entradas.add(nome)
            exigir(i < 12000 and not membro.linkname and not membro.sparse
                   and (membro.isdir() or membro.type in (tarfile.REGTYPE, tarfile.AREGTYPE)), "TAR_TIPO")
            if membro.isdir() and nome in ("", "."):
                continue
            partes = nome.split("/")
            exigir(len(nome.encode()) <= 512 and len(partes) <= 64
                   and unicodedata.normalize("NFKC", nome) == nome, "CAMINHO")
            for j, parte in enumerate(partes):
                exigir(parte and parte == parte.strip() and not parte.endswith(".")
                       and re.fullmatch(r"[\w@+., :%-]+", parte) and "%" not in parte
                       and not re.match(r"^[A-Za-z]:", parte)
                       and parte.casefold() not in (".git", ".github", ".ssh", ".aws", ".ia.rules",
                                                    "mirror.json", "destino.json", "mirror-auxiliar")
                       and not parte.casefold().startswith(".env"), "CAMINHO")
                chave = "/".join(partes[:j+1])
                tipo = (chave, membro.isdir() or j < len(partes)-1)
                exigir(vistos.setdefault(chave.casefold(), tipo) == tipo, "COLISAO")
            if membro.isdir():
                continue
            exigir(nome not in arquivos and len(arquivos) < 3000 and membro.size <= 32_000_000
                   and not re.search(r"(?i)\.(key|pfx|pem|p12)$", nome), "ITEM")
            valor = tar.extractfile(membro).read()
            exigir(len(valor) == membro.size and not re.search(
                rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|github_pat_\w{30,}|gh[pousr]_\w{30,}", valor), "CONTEUDO")
            arquivos[nome] = valor
        exigir(len(conteudo) % 512 == 0 and len(conteudo)-tar.offset >= 1024
               and not any(memoryview(conteudo)[tar.offset:]), "TAR_FINAL")
    exigir(arquivos.get("index.html") and sum(map(len, arquivos.values())) <= 256_000_000, "INDICE")
    return arquivos, conteudo


def inventario(arquivos):
    return {n: [len(b), hash256(b)] for n, b in arquivos.items()}


def prova(url, itens, nomes, etapa="PROVA"):
    for n in nomes:
        tamanho, digest = itens[n or "index.html"]
        b = obter(url + quote(n, safe="/:@"), tamanho)
        classe = "RAIZ" if not n else "INDICE" if n == "index.html" else "ROTA"
        exigir(len(b) == tamanho and hash256(b) == digest, f"HTTPS_DIVERGENTE_{etapa}_{classe}")


def repo(r, privado):
    info = gh(r, "/")
    exigir(info["full_name"] == r and info["private"] is privado and not info["fork"]
           and not info["archived"] and info["default_branch"] == "main" and info["has_pages"], "IDENTIDADE")
    p = gh(r, "/pages")
    exigir(p["build_type"] == "workflow" and p["public"] is True, "PAGES")
    return info["id"], p


def implantacoes(r):
    return gh(r, "/deployments?environment=github-pages&per_page=100")


def estado(r, d):
    return gh(r, "/deployments/" + str(d["id"]) + "/statuses?per_page=1")[0]


def origem(r, aid, *, baixar=False):
    rid, pages = repo(r, False)
    host = pages["cname"]
    exigir(host and re.fullmatch(r"[A-Za-z0-9.-]+", host) and "." in host, "DOMINIO")
    d = implantacoes(r)[0]
    status = estado(r, d)
    a = gh(r, f"/actions/artifacts/{aid}")
    exigir(not baixar or a["expired"] is False, "ARTEFATO_EXPIRADO")
    run = a["workflow_run"]
    rid_run = run["id"]
    execucao = gh(r, f"/actions/runs/{rid_run}")
    exigir(d["environment"] == "github-pages" and status["state"] == "success"
           and re.fullmatch(re.escape(f"https://github.com/{r}/actions/runs/{rid_run}") + r"(?:/job/\d+)?",
                            status["log_url"]), "IMPLANTACAO")
    exigir(execucao["id"] == rid_run and execucao["conclusion"] == "success"
           and execucao["head_branch"] == run["head_branch"] == "main"
           and execucao["head_sha"] == run["head_sha"] == d["sha"] and re.fullmatch(SHA, d["sha"])
           and execucao["repository"]["id"] == run["head_repository_id"] == run["repository_id"] == rid
           and execucao["event"] in ("workflow_dispatch", "push", "schedule")
           and a["id"] == aid and a["name"] == "github-pages" and 0 < a["size_in_bytes"] <= LIMITE
           and re.fullmatch("sha256:[a-f0-9]{64}", a["digest"]), "ARTEFATO")
    return dict(origem=r, origem_id=rid, url="https://"+host+"/", sha=d["sha"],
                implantacao=d["id"], execucao=rid_run, artefato=aid, bytes=a["size_in_bytes"],
                digest=a["digest"][7:])


def semente(r, sha):
    c = gh(r, "/git/commits/" + sha)
    exigir(c["sha"] == sha and c["parents"] == [], "HISTORICO_OCUPADO")
    tree = gh(r, "/git/trees/" + c["tree"]["sha"])
    exigir(not tree["truncated"] and all(x["path"] == ".nojekyll" and x["size"] == 0
           and x["type"] == "blob" and x["mode"] == "100644" for x in tree["tree"]), "RAMO_OCUPADO")


def conferir_previa(r, rid, url, d, st, revisao, *, atual=None):
    """Vincular o sucesso do Pages ao despacho da reserva na principal deste destino."""
    log = re.fullmatch(re.escape(f"https://github.com/{r}/actions/runs/")+r"(\d+)/job/\d+", st["log_url"])
    exigir(log and d["ref"] == "main" and d["environment"] == "github-pages"
           and st["state"] == "success" and st["environment_url"].rstrip("/")+"/" == url,
           "IMPLANTACAO_PREVIA")
    run = gh(r, "/actions/runs/"+log[1])
    exigir(str(run["id"]) == log[1] and run["event"] == "workflow_dispatch"
           and run["path"] == ".github/workflows/"+FLUXO and run["head_branch"] == "main"
           and run["head_sha"] == d["sha"] and run["display_title"] == "transicao-"+revisao
           and run["repository"]["id"] == run["head_repository"]["id"] == rid
           and (str(atual) == log[1] if atual else
                run["status"] == "completed" and run["conclusion"] == "success"), "EXECUCAO_PREVIA")


def conferir_anterior(r, rid, url, novo, anterior):
    """Apenas uma sucessora. A antiga raiz precisa continuar íntegra e publicada."""
    antigo, _, _ = carregar(r, anterior["revisao"], anterior["aprovacao"])
    exigir(antigo["versao"] == 1 and antigo["destino_id"] == rid and antigo["previa"] == url
           and all(antigo[k] == novo[k] for k in ("origem", "origem_id", "url"))
           and all(antigo[k] != novo[k] for k in ("implantacao", "artefato", "digest", "sha"))
           and antigo["arquivos"]["index.html"] != novo["arquivos"]["index.html"], "SUCESSAO_INVALIDA")
    prova(url, antigo["arquivos"], ["", "index.html"], "ANTERIOR")


def ramo(p):
    return SUCESSORA if p["versao"] == 2 else RAMO


def validar_anterior(a):
    exigir(isinstance(a, dict) and set(a) == {"revisao", "aprovacao", "implantacao", "controle"}
           and all(isinstance(a[k], str) for k in ("revisao", "aprovacao", "controle"))
           and re.fullmatch(SHA, a["revisao"]) and re.fullmatch("[0-9a-f]{64}", a["aprovacao"])
           and type(a["implantacao"]) is int and a["implantacao"] > 0
           and re.fullmatch(SHA, a["controle"]), "VINCULO_ANTERIOR")


def destino(r, *, reserva=None, atual=None, novo=None):
    anterior = novo.get("anterior") if novo else None
    rid, pages = repo(r, True)
    url = f"https://{r.split('/')[0].lower()}.github.io/{r.split('/')[1]}/"
    exigir(not pages["cname"] and pages["html_url"].rstrip("/")+"/" == url, "DOMINIO_OCUPADO")
    refs = {x["name"]:x["commit"]["sha"] for x in gh(r, "/branches?per_page=100")}
    permitidos = {"main", "gh-pages", "mirror-project", RAMO}
    if anterior is not None:
        validar_anterior(anterior)
        permitidos.add(SUCESSORA)
        exigir(refs.get(RAMO) == anterior["revisao"] and refs.get("main") == anterior["controle"],
               "ANTERIOR_DIVERGENTE")
    exigir("main" in refs and refs.keys() <= permitidos
           and refs.get(SUCESSORA if anterior else RAMO) == reserva, "RAMO_OCUPADO")
    for n in ("gh-pages", "mirror-project"):
        if n in refs:
            semente(r, refs[n])
    principal = gh(r, "/git/trees/" + refs["main"] + "?recursive=1")
    exigir(not principal["truncated"] and all(
        item["type"] == "tree" or (item["type"] == "blob" and item["mode"] in ("100644", "100755")
        and (item["path"].startswith(".github/") or item["path"] in ("README.md", "LICENSE", ".gitignore")))
        for item in principal["tree"]), "PRINCIPAL_OCUPADA")
    ds = implantacoes(r)
    exigir(len(ds) < 100, "HISTORICO_INCOMPLETO")
    encontrada = False
    for d in ds:
        st = estado(r, d)
        if anterior and d["id"] == anterior["implantacao"]:
            exigir(not encontrada, "IMPLANTACAO_PREVIA")
            conferir_previa(r, rid, url, d, st, anterior["revisao"])
            encontrada = True
            continue
        if d["ref"] == "gh-pages" and d["sha"] == refs.get("gh-pages"):
            # Somente a implantação dinâmica da semente sem conteúdo.
            match = re.fullmatch(re.escape(f"https://github.com/{r}/actions/runs/")+r"(\d+)/job/\d+", st["log_url"])
            exigir(match and st["state"] in ("success", "inactive") and (not anterior or st["state"] == "inactive") and
                   gh(r, "/actions/runs/"+match[1])["path"] == "dynamic/pages/pages-build-deployment", "OCUPADO")
            continue
        if atual and d["sha"] == refs["main"] and st["state"] in ("queued", "pending", "in_progress"):
            if st["log_url"].startswith(f"https://github.com/{r}/actions/runs/{atual}/"):
                continue
        exigir(st["state"] in ("error", "failure") and reserva, "OCUPADO")
        anteriores = gh(r, "/deployments/"+str(d["id"])+"/statuses?per_page=100")
        exigir(0 < len(anteriores) < 100 and all(x["state"] not in ("success","inactive")
                                               for x in anteriores), "OCUPADO")
        execucao = re.fullmatch(re.escape(f"https://github.com/{r}/actions/runs/")+r"(\d+)/job/\d+", st["log_url"])
        exigir(execucao and gh(r, "/actions/runs/"+execucao[1])["path"] == ".github/workflows/"+FLUXO, "OCUPADO")
        if anterior:
            exigir(d["ref"] == "main" and d["sha"] == refs["main"]
                   and gh(r, "/actions/runs/"+execucao[1])["display_title"] == "transicao-"+reserva,
                   "OCUPADO")
    if anterior:
        exigir(encontrada, "IMPLANTACAO_PREVIA")
        conferir_anterior(r, rid, url, novo, anterior)
        return dict(destino=r, destino_id=rid, previa=url)
    try:
        obter(url, 1)
    except HTTPError as e:
        e.close()
        exigir(e.code == 404, "URL_OCUPADA")
    else:
        raise ValueError("URL_OCUPADA")
    return dict(destino=r, destino_id=rid, previa=url)


def validar(plano, dados, aprovado):
    exigir(re.fullmatch("[0-9a-f]{64}", aprovado) and hash256(plano) == aprovado, "APROVACAO")
    p = json.loads(plano)
    exigir(all(type(p[k]) is int and p[k] > 0 for k in
               ("origem_id", "destino_id", "implantacao", "execucao", "artefato", "bytes")), "VINCULO")
    if p["versao"] == 2:
        validar_anterior(p.get("anterior"))
    exigir(serializar(p) == plano and type(p["versao"]) is int
           and p["versao"] == (2 if "anterior" in p else 1) and p["origem_id"] != p["destino_id"]
           and re.fullmatch(NOME, p["origem"]) and re.fullmatch(NOME, p["destino"])
           and p["destino"].split("/")[1] == p["origem"].replace("/", "_")
           and re.fullmatch(SHA, p["sha"]) and re.fullmatch(r"https://[A-Za-z0-9.-]+/", p["url"])
           and len(dados) == p["bytes"] and hash256(dados) == p["digest"], "DIVERGENCIA")
    arquivos, original = tar_validado(dados)
    exigir(inventario(arquivos) == p["arquivos"], "INVENTARIO")
    if "CNAME" in arquivos:
        exigir(arquivos["CNAME"].strip().decode("ascii") == p["url"][8:-1], "CNAME")
    return p, arquivos, original


def capturar(r, alvo, aid, pasta, *, cache=None, anterior=None):
    exigir(re.fullmatch(NOME, alvo) and alvo.split("/")[-1] == r.replace("/", "_"), "PAR")
    info = origem(r, aid, baixar=cache is None)
    if anterior is not None:
        revisao, aprovacao, implantacao = anterior
        info["anterior"] = dict(revisao=revisao, aprovacao=aprovacao, implantacao=int(implantacao),
                                controle=gh(alvo, "/git/ref/heads/main")["object"]["sha"])
        validar_anterior(info["anterior"])
    else:
        info.update(destino(alvo))
    dados = cache if cache is not None else gh(r, f"/actions/artifacts/{aid}/zip", binario=True)
    exigir(len(dados) == info["bytes"] and hash256(dados) == info["digest"], "DIGEST")
    info.update(versao=2 if anterior else 1, arquivos=inventario(tar_validado(dados)[0]))
    if anterior is not None:
        info.update(destino(alvo, novo=info))
    plano = serializar(info)
    exigir(len(plano) <= 4_000_000, "PLANO")
    aprovado = hash256(plano)
    validar(plano, dados, aprovado)
    prova(info["url"], info["arquivos"], ["", "index.html"], "CAPTURA")
    pasta.mkdir(mode=0o700)
    for nome, conteudo in ((ZIP, dados), (PLANO, plano)):
        with (pasta/nome).open("xb") as f:
            f.write(conteudo)
    print("Implantação", info["implantacao"], "SHA", info["sha"], "itens", len(info["arquivos"]))
    print("Conferir inventário e aprovar SHA-256", aprovado)


def git_isolado(pasta):
    env = {k:v for k,v in os.environ.items() if k in {
        "SYSTEMROOT", "SystemRoot", "PATH", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
        "TEMP", "TMP", "WINDIR", "GH_CONFIG_DIR", "GH_TOKEN", "GITHUB_TOKEN", "XDG_CONFIG_HOME"}}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_AUTHOR_NAME="Pages", GIT_AUTHOR_EMAIL="pages@users.noreply.github.com",
               GIT_COMMITTER_NAME="Pages", GIT_COMMITTER_EMAIL="pages@users.noreply.github.com")

    def git(*args, entrada=None, bruto=False):
        cmd = ["git", "-c", "http.followRedirects=false", "-c", "credential.helper=",
               "-c", "credential.helper=!gh auth git-credential", *args]
        b = subprocess.run(cmd, input=entrada, cwd=pasta, env=env, check=True,
                           capture_output=True, timeout=300).stdout
        return b if bruto else b.decode().strip()

    git("init", "--bare", "-q")
    return git


def ler_git(url, rev, branch=RAMO):
    exigir(branch in (RAMO, SUCESSORA), "RAMO")
    with tempfile.TemporaryDirectory() as pasta:
        git = git_isolado(pasta)
        git("fetch", "--no-tags", "--depth=1", url, "refs/heads/"+branch)
        exigir(git("rev-parse", "FETCH_HEAD") == rev, "RESERVA_DIVERGENTE")
        return tuple(git("cat-file", "blob", rev+":"+nome, bruto=True) for nome in (PLANO, ZIP))


def enviar_git(url, plano, dados, aprovado, conferir):
    """Uma raiz sem ancestral não pode avançar uma referência existente."""
    exigir(hash256(plano) == aprovado and 0 < len(dados) <= LIMITE, "ARQUIVOS")
    branch = ramo(json.loads(plano))
    ref = "refs/heads/"+branch
    with tempfile.TemporaryDirectory() as pasta:
        git = git_isolado(pasta)
        linhas = []
        for nome, conteudo in ((PLANO, plano), (ZIP, dados)):
            blob = git("hash-object", "-w", "--stdin", entrada=conteudo)
            h = hashlib.sha1(f"blob {len(conteudo)}\0".encode(), usedforsecurity=False)
            h.update(conteudo)
            exigir(blob == h.hexdigest(), "BLOB")
            linhas.append(f"100644 {blob}\t{nome}\n")
        git("update-index", "--index-info", entrada="".join(linhas).encode())
        tree = git("write-tree")
        prefixo = "Pages bootstrap next " if branch == SUCESSORA else "Pages bootstrap "
        rev = git("commit-tree", tree, "-m", prefixo+aprovado)
        exigir(git("rev-list", "--parents", "-1", rev) == rev and
               git("rev-parse", rev+"^{tree}") == tree, "COMMIT")
        conferir()
        exigir(not git("ls-remote", "--refs", url, ref), "RESERVA_OCUPADA")
        print("Revisão esperada", rev, flush=True)
        try:
            resposta = git("push", "--porcelain", url, rev+":"+ref)
            exigir(any(l.startswith("*\t") for l in resposta.splitlines()), "RESERVA_OCUPADA")
        except (OSError, subprocess.SubprocessError):
            print("Resposta de envio inconclusiva. Reconciliando somente por leitura.", flush=True)
        try:
            ponta = git("ls-remote", "--refs", url, ref)
        except (OSError, subprocess.SubprocessError):
            raise ValueError("RESERVA_INCONCLUSIVA") from None
        exigir(ponta, "RESERVA_AUSENTE")
        exigir(ponta == rev+"\t"+ref, "RESERVA_DIVERGENTE")
        return rev, tree


def conferir_pontas(p):
    if p["versao"] == 2:
        r, a = p["destino"], p["anterior"]
        exigir(gh(r, "/git/ref/heads/"+RAMO)["object"]["sha"] == a["revisao"]
               and gh(r, "/git/ref/heads/main")["object"]["sha"] == a["controle"], "PONTA")


def confirmar_reserva(r, rev, tree, aprovado, branch=RAMO):
    def ponta():
        exigir(gh(r, "/git/ref/heads/"+branch)["object"]["sha"] == rev, "RESERVA_DIVERGENTE")
    ponta()
    exigir(gh(r, "/git/commits/"+rev)["tree"]["sha"] == tree, "ARVORE_REMOTA")
    p, _, _ = carregar(r, rev, aprovado)
    exigir(ramo(p) == branch, "RESERVA_DIVERGENTE")
    conferir_pontas(p)
    ponta()


def reservar(pasta, aprovado):
    plano, dados = (pasta/PLANO).read_bytes(), (pasta/ZIP).read_bytes()
    p, _, _ = validar(plano, dados, aprovado)
    r = p["destino"]

    def conferir():
        for meta in (origem(p["origem"], p["artefato"]), destino(r, novo=p)):
            exigir(meta.items() <= p.items(), "ESTADO_ALTERADO")
        prova(p["url"], p["arquivos"], ["", "index.html"], "RESERVA")

    conferir()
    # A instalação precisa existir na principal antes de criar a reserva.
    for path in (BASE+"/transicao.py", ".github/workflows/"+FLUXO):
        exigir(gh(r, "/contents/"+path+"?ref=main")["type"] == "file", "CONTROLE_AUSENTE")
    rev, tree = enviar_git("https://github.com/"+r+".git", plano, dados, aprovado, conferir)
    confirmar_reserva(r, rev, tree, aprovado, ramo(p))
    print("Reserva criada e verificada", rev)
    print("Conferir o workflow na main protegida e acionar manualmente", FLUXO)


def carregar(r, rev, aprovado):
    exigir(re.fullmatch(SHA, rev) and re.fullmatch("[0-9a-f]{64}", aprovado), "REVISAO")
    c = gh(r, "/git/commits/"+rev)
    mensagem = c["message"].strip()
    branch = SUCESSORA if mensagem == "Pages bootstrap next "+aprovado else RAMO
    exigir(c["sha"] == rev and not c["parents"] and
           (branch == SUCESSORA or mensagem == "Pages bootstrap "+aprovado), "RESERVA")
    tree = gh(r, "/git/trees/"+c["tree"]["sha"])
    exigir(not tree["truncated"] and len(tree["tree"]) == 2 and
           {x["path"] for x in tree["tree"]} == {ZIP, PLANO} and all(
               x["type"] == "blob" and x["mode"] == "100644" and
               0 < x["size"] <= (LIMITE if x["path"] == ZIP else 4_000_000) for x in tree["tree"]), "ARVORE")
    plano, dados = ler_git("https://github.com/"+r+".git", rev, branch)
    p, fs, original = validar(plano, dados, aprovado)
    exigir(p["destino"] == r and ramo(p) == branch, "PAR")
    return p, fs, original


def controle():
    env = os.environ
    r = env["GITHUB_REPOSITORY"]
    exigir(env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_REF"] == "refs/heads/main"
           and env["GITHUB_WORKFLOW_REF"] == f"{r}/.github/workflows/{FLUXO}@refs/heads/main"
           and gh(r, "/git/ref/heads/main")["object"]["sha"] == env["GITHUB_SHA"], "CONTROLE")
    rev, aprovado = env["REVISAO"], env["APROVACAO"]
    p, fs, original = carregar(r, rev, aprovado)
    exigir(str(p["destino_id"]) == env["GITHUB_REPOSITORY_ID"], "DESTINO")
    if p["versao"] == 2:
        exigir(p["anterior"]["controle"] == env["GITHUB_SHA"], "CONTROLE")
        conferir_pontas(p)
    return p, fs, original


def preparar(saida=None):
    p, fs, original = controle()
    env = os.environ
    meta = destino(p["destino"], reserva=env["REVISAO"], atual=env["GITHUB_RUN_ID"], novo=p)
    exigir(meta.items() <= p.items(), "DESTINO")
    prova(p["url"], p["arquivos"], ["", "index.html"], "PREPARACAO")
    exigir(gh(p["destino"], "/git/ref/heads/main")["object"]["sha"] == env["GITHUB_SHA"], "PONTA")
    if saida is not None:
        # Preservar a representação que já funcionou no provedor, inclusive diretórios e datas.
        with Path(saida).open("xb") as tar:
            tar.write(original)
        exigir(hash256(Path(saida).read_bytes()) == hash256(original), "TAR_DIVERGENTE")
    print("Conferidos", len(fs), "arquivos da implantação", p["implantacao"])


def conferir_sucessora(p, aprovado, *, atual=None):
    """O mesmo índice em outra implantação não comprova a renovação."""
    if p["versao"] != 2:
        return
    r, anterior = p["destino"], p["anterior"]
    rid, pages = repo(r, True)
    exigir(rid == p["destino_id"] and not pages["cname"]
           and pages["html_url"].rstrip("/")+"/" == p["previa"], "DESTINO")
    conferir_pontas(p)
    rev = gh(r, "/git/ref/heads/"+SUCESSORA)["object"]["sha"]
    if atual:
        exigir(rev == os.environ["REVISAO"], "RESERVA_DIVERGENTE")
    else:
        exigir(carregar(r, rev, aprovado)[0] == p, "RESERVA_DIVERGENTE")
    d = implantacoes(r)[0]
    exigir(d["id"] != anterior["implantacao"] and d["sha"] == anterior["controle"], "IMPLANTACAO_PREVIA")
    conferir_previa(r, rid, p["previa"], d, estado(r, d), rev, atual=atual)


def confirmar(p, rotas=(), tentativas=1):
    nomes = list(dict.fromkeys(["", "index.html", *rotas]))
    exigir(all(n in p["arquivos"] for n in nomes if n), "ROTA")
    exigir(tentativas > 0, "TENTATIVAS")
    for i in range(tentativas):
        prova(p["url"], p["arquivos"], nomes, "ORIGEM")
        try:
            prova(p["previa"], p["arquivos"], nomes, "PREVIA")
        except (ValueError, OSError):
            if i+1 == tentativas:
                raise
            time.sleep(10)
            continue
        prova(p["url"], p["arquivos"], [""], "REVALIDACAO")
        print("HTTPS confirmado em ambas as URLs", p["previa"], p["sha"], "rotas", len(nomes))
        print("Manter origem ativa até comprovar continuidade independente e retorno.")
        return


def contingencia(p, url, rotas):
    partes = urlsplit(url)
    exigir(partes.scheme == "https" and partes.hostname and not partes.username and not partes.password
           and not partes.query and not partes.fragment and partes.port in (443, None)
           and partes.hostname.rstrip(".") not in (urlsplit(p["url"]).hostname, urlsplit(p["previa"]).hostname)
           and rotas, "CONTINGENCIA")
    prova(url.rstrip("/")+"/", p["arquivos"], ["", "index.html", *rotas], "CONTINGENCIA")
    print("Conteúdo de contingência confirmado. Exigir teste externo de roteamento e retorno antes do corte.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="acao", required=True)
    cap = sub.add_parser("capturar")
    cap.add_argument("origem")
    cap.add_argument("destino")
    cap.add_argument("artefato", type=int)
    cap.add_argument("pasta", type=Path)
    cap.add_argument("--anterior", nargs=3, metavar=("REVISAO", "APROVACAO", "IMPLANTACAO"),
                     help="renovar uma única prévia ativa com uma segunda reserva imutável")
    cap.add_argument("--zip", type=Path, help="cópia local ainda vinculada à implantação ativa")
    for comando in ("reservar", "verificar"):
        parser = sub.add_parser(comando)
        parser.add_argument("pasta", type=Path)
        parser.add_argument("aprovacao")
    rec = sub.add_parser("reconciliar", help="conferir uma reserva já enviada, sem escrita")
    rec.add_argument("destino")
    rec.add_argument("revisao")
    rec.add_argument("aprovacao")
    parser.add_argument("--rota", action="append", default=[])
    parser.add_argument("--contingencia", help="URL HTTPS independente para provar retorno sem troca de domínio")
    sub.add_parser("preparar")
    sub.add_parser("revalidar")
    sub.add_parser("provar")
    args = cli.parse_args()
    if args.acao == "capturar":
        capturar(args.origem, args.destino, args.artefato, args.pasta, anterior=args.anterior,
                 cache=args.zip.read_bytes() if args.zip else None)
    elif args.acao == "reconciliar":
        exigir(re.fullmatch(SHA, args.revisao), "REVISAO")
        rid, _ = repo(args.destino, True)
        p, _, _ = carregar(args.destino, args.revisao, args.aprovacao)
        exigir(rid == p["destino_id"] and gh(args.destino, "/git/ref/heads/"+ramo(p))["object"]["sha"]
               == args.revisao, "RESERVA_DIVERGENTE")
        exigir(origem(p["origem"], p["artefato"]).items() <= p.items(), "ORIGEM_ALTERADA")
        conferir_pontas(p)
        prova(p["url"], p["arquivos"], ["", "index.html"], "RECONCILIACAO")
        print("Reserva remota verificada", args.revisao)
    elif args.acao == "reservar":
        reservar(args.pasta, args.aprovacao)
    elif args.acao == "verificar":
        p, _, _ = validar((args.pasta/PLANO).read_bytes(), (args.pasta/ZIP).read_bytes(), args.aprovacao)
        exigir(origem(p["origem"], p["artefato"]).items() <= p.items(), "ORIGEM_ALTERADA")
        rid, pages = repo(p["destino"], True)
        exigir(rid == p["destino_id"] and pages["html_url"] == p["previa"] and not pages["cname"], "DESTINO")
        confirmar(p, args.rota)
        conferir_sucessora(p, args.aprovacao)
        if args.contingencia:
            contingencia(p, args.contingencia, args.rota)
        else:
            print("Prévia verificada. Corte bloqueado sem prova de contingência.")
    elif args.acao == "provar":
        p = controle()[0]
        confirmar(p, tentativas=24)
        conferir_sucessora(p, os.environ["APROVACAO"], atual=os.environ["GITHUB_RUN_ID"])
    else:
        preparar("artifact.tar" if args.acao == "preparar" else None)


if __name__ == "__main__":
    try:
        main()
    except (OSError, LookupError, ValueError, TypeError, subprocess.SubprocessError,
            tarfile.TarError, zipfile.BadZipFile) as e:
        codigo = str(e) if type(e) is ValueError and re.fullmatch("[A-Z0-9_]+", str(e)) else type(e).__name__
        sys.exit("Transição interrompida (" + codigo + "). Preserve a origem e confira as duas pontas.")
