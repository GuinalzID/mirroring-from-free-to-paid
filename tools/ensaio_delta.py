# GuinalzID/mirroring-from-free-to-paid · FT-046 · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Medição opcional em laboratórios privados descartáveis. Nunca usa o par de produção."""
import argparse
import json
import re
import secrets
import subprocess
import time
import types

from workflows import mirror


def medir(modulo, cfg, sha, versao):
    medidas = [0] * 6
    ramo = cfg["branch_destino"]

    def canal(lado, i):
        def api(path, body=None, method=None):
            cmd = ["gh", "api", "repos/" + cfg[lado] + path]
            data = None
            if body is not None:
                if i == 0 or path not in ("/git/blobs", "/git/trees", "/git/commits",
                                           "/git/refs", "/git/refs/heads/" + ramo):
                    raise ValueError("Fora do laboratório")
                if path == "/git/refs" and body["ref"] != "refs/heads/" + ramo:
                    raise ValueError("Referência")
                if method == "PATCH" and body["force"] is not False:
                    raise ValueError("Avanço")
                cmd += ["--method", method or "POST", "--input", "-"]
                data = (json.dumps(body) if versao == "13" else
                        json.dumps(body, ensure_ascii=False, separators=(",", ":"))).encode()
            resposta = subprocess.check_output(cmd, input=data, timeout=45)
            medidas[i] += 1
            medidas[i+1] += len(data or b"")
            medidas[i+2] += len(resposta)
            return json.loads(resposta)
        return api

    origem, destino = canal("origem", 0), canal("destino", 3)
    for lado, api in [("origem", origem), ("destino", destino)]:
        repo = api("")
        mirror.exigir(repo["full_name"] == cfg[lado] and repo["id"] == cfg[lado+"_id"]
                      and repo["private"] and not repo["fork"] and repo["default_branch"] == "main")
    if destino("")["has_pages"]:
        mirror.exigir(destino("/pages")["build_type"] == "workflow")
    raiz = destino("/git/trees", {"tree": [dict(path=".nojekyll", type="blob", mode="100644", content="")]})
    pai = destino("/git/commits", dict(message="Laboratorio #21", tree=raiz["sha"], parents=[]))["sha"]
    destino("/git/refs", dict(ref="refs/heads/" + ramo, sha=pai))
    print("laboratorio", versao, ramo, flush=True)
    a = {mirror.CONFIG: json.dumps(cfg).encode(), ".nojekyll": b"", "a.txt": b"A"*1024,
         "b.txt": b"B"*1024, "c.txt": b"C"*1024}
    b = a | {"a.txt": b"D"*1024}
    c = b | {"extra.txt": b"E"*1024}
    d = b | {"novo.txt": b"B"*1024}
    del d["b.txt"]
    e = d | {n: x.lower() for n, x in d.items() if n.endswith(".txt")}
    for caso, itens in [("inicial", a), ("igual", a), ("unitaria", b), ("inclusao", c),
                        ("remocao", b), ("renomeacao", d), ("massa", e), ("recusa", a)]:
        medidas[:] = [0]*6
        inicio = time.monotonic()
        try:
            novo = modulo.publicar(origem, destino, cfg, sha, itens)
        except modulo.Recusa as erro:
            if caso != "recusa" or str(erro) != "REMOCAO_NAO_AUTORIZADA":
                raise
            novo = pai
        else:
            mirror.exigir(caso != "recusa" and (novo == pai) == (caso == "igual"))
        print(versao, caso, *medidas, round(time.monotonic()-inicio, 2), int(pai != novo), flush=True)
        pai = novo
    mirror.exigir(destino("/git/ref/heads/" + ramo)["object"]["sha"] == pai)
    _, itens = mirror.ler_revisao(destino, cfg, pai)
    mirror.exigir(itens == {n: mirror.objeto(x) for n, x in e.items()})

    # Uma falha antes do PATCH deve ser inócua e a retomada deve ser idempotente.
    alterado = e | {"a.txt": b"retomada"}
    def interromper(path, corpo=None, metodo=None):
        if metodo == "PATCH":
            raise TimeoutError("Falha injetada antes de atualizar a referência")
        return destino(path, corpo, metodo)
    try:
        modulo.publicar(origem, interromper, cfg, sha, alterado)
    except TimeoutError:
        mirror.exigir(destino("/git/ref/heads/" + ramo)["object"]["sha"] == pai)
    else:
        raise AssertionError("Falha esperada")
    retomado = modulo.publicar(origem, destino, cfg, sha, alterado)
    mirror.exigir(retomado != pai and modulo.publicar(origem, destino, cfg, sha, alterado) == retomado)
    print(versao, "retomada OK", flush=True)

    # Concorrente real após a última leitura. A segunda escrita não pode ser forçada.
    def concorrer(path, corpo=None, metodo=None):
        nonlocal ganhador
        if metodo == "PATCH":
            ganhador = modulo.publicar(origem, destino, cfg, sha, e)
        return destino(path, corpo, metodo)
    ganhador = None
    try:
        modulo.publicar(origem, concorrer, cfg, sha, e | {"a.txt": b"concorrente"})
    except subprocess.CalledProcessError:
        mirror.exigir(ganhador and destino("/git/ref/heads/" + ramo)["object"]["sha"] == ganhador)
    else:
        raise AssertionError("Corrida não bloqueada")
    print(versao, "concorrencia OK", flush=True)


def main():
    parser = argparse.ArgumentParser()
    for lado in ("origem", "destino"):
        parser.add_argument("--"+lado, required=True)
        parser.add_argument("--"+lado+"-id", type=int, required=True)
    parser.add_argument("--criar-branches-de-teste", action="store_true", required=True)
    opts = vars(parser.parse_args())
    opts.pop("criar_branches_de_teste")
    mirror.identidades(opts)
    antigo = types.ModuleType("anterior")
    codigo = subprocess.check_output(["git", "show", "v0.0.13:workflows/mirror.py"])
    mirror.exigir(mirror.objeto(codigo) == "8524ac1ed47395d48b203979b1cc15f4e3efedbf")
    exec(compile(codigo, "v0.0.13", "exec"), antigo.__dict__)
    sha = subprocess.check_output(["gh", "api", "repos/"+opts["origem"]+"/git/ref/heads/main",
                                   "--jq", ".object.sha"]).decode().strip()
    mirror.exigir(re.fullmatch("[0-9a-f]{40}", sha))
    for versao, modulo in [("13", antigo), ("14", mirror)]:
        cfg = dict(opts, perfil="projeto", publicar=False, branch_destino="ensaio21-"+secrets.token_hex(5),
                   remocoes=["b.txt", "extra.txt"])
        medir(modulo, cfg, sha, versao)


if __name__ == "__main__":
    main()
