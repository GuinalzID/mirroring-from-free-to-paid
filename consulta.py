# GuinalzID/mirroring-from-free-to-paid · FT-032 · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Porta de entrada opcional no Actions do consumidor. Somente leituras da API."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


OFICIAL = {"repo":"GuinalzID/mirroring-from-free-to-paid","id":1514350869}


def conferir(ok):
    if not ok:
        raise ValueError("Consulta inconclusiva")


def hash_json(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=True).encode()).hexdigest()


def unicos(pares):
    conferir(len(dict(pares))==len(pares))
    return dict(pares)


def api(lado,repo,path):
    conferir(re.fullmatch(r"[\w-]+/[\w.-]+",repo,re.ASCII))
    token = os.environ["ATUALIZAR_"+lado.upper()]
    conferir(token)
    env = {k:v for k,v in os.environ.items() if k.upper() in ("PATH","SYSTEMROOT","TEMP","TMP","WINDIR")}
    env.update(GH_TOKEN=token, GH_HOST="github.com", GH_PROMPT_DISABLED="1",GH_NO_UPDATE_NOTIFIER="1")
    resp = subprocess.run(["gh","api","--hostname","github.com","repos/"+repo+path],env=env,
                          capture_output=True,timeout=60,check=True)
    return json.loads(resp.stdout,object_pairs_hook=unicos)


def identidade(p,info,privado):
    if not privado and (p["repo"].lower()==OFICIAL["repo"].lower() or p["id"]==OFICIAL["id"]):
        conferir(p==OFICIAL and info.get("private") is False)
    conferir(info["id"]==p["id"] and info["full_name"]==p["repo"] and not info["archived"]
             and not info["fork"] and (not privado or (info["private"] and info["default_branch"]==p["branch"])))


def consultar(c,env,ler=api):
    if c["ativo"] is False or c["pausa"] is True:
        return "sem_alteracoes"
    if env.get("GITHUB_EVENT_NAME")!="schedule":
        return "reconciliar"
    fonte = c["fonte"]["repo"]
    release = ler("fonte",fonte,"/releases/latest")
    conferir(not release["draft"] and not release["prerelease"] and env["GITHUB_ACTIONS"]=="true")
    lados = ("destino",) if c.get("pre_migracao") else ("destino","origem")
    host = env["GITHUB_REPOSITORY"]
    p, = [c[k] for k in lados if c[k]["repo"]==host]
    conferir(str(p["id"])==env["GITHUB_REPOSITORY_ID"] and env["GITHUB_REF"]=="refs/heads/"+p["branch"])
    ramo = "mirror-estado-"+str(c["origem"]["id"])+"-"+str(c["destino"]["id"])
    if c.get("pre_migracao"):
        ramo += "-pre"
    arvore = ler("estado",host,"/git/trees/"+ramo)
    conferir(not arvore["truncated"])
    folha, = arvore["tree"]
    conferir(folha["path"]=="estado.json" and folha["mode"]=="100644" and folha["type"]=="blob"
             and re.fullmatch("[a-f0-9]{40}",folha["sha"]) and folha["size"]<=512000)
    blob = ler("estado",host,"/git/blobs/"+folha["sha"])
    conferir(blob["encoding"]=="base64" and blob["sha"]==folha["sha"])
    e = json.loads(base64.b64decode(blob["content"]),object_pairs_hook=unicos)
    if (not e or "pendente" in e or e.get("resultado") not in ("sem alteracoes","confirmado")
            or e.get("politica_verificada")!=hash_json(c) or not e.get("selo")):
        return "reconciliar"
    conferir(e["selo"]==hash_json({k:e[k] for k in
             ("politica_verificada","pontas","plano","release","examinada","instalada","referencias")}))
    meta = e["release"]
    v = e["examinada"]
    conferir(v==meta["versao"] and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+",v))
    if release["tag_name"]!="v"+v:
        return "reconciliar"
    item, = [x for x in release["assets"] if x["name"]=="guinalzid-mirroring-from-free-to-paid-"+v+".zip"]
    conferir(release["id"]==meta["id"] and item["id"]==meta["anexo"] and item["state"]=="uploaded"
             and item["digest"]=="sha256:"+meta["zip"] and item["size"]==meta["bytes"]
             and release["target_commitish"]==meta["tag"])
    identidade(c["fonte"],ler("fonte",fonte,""),False)
    ref = ler("fonte",fonte,"/git/ref/tags/v"+v)["object"]
    conferir(ref["type"]=="commit" and ref["sha"]==meta["tag"])
    for lado in lados:
        p = c[lado]
        identidade(p,ler(lado,p["repo"],""),True)
        ponta = ler(lado,p["repo"],"/git/ref/heads/"+p["branch"])["object"]
        if ponta["sha"]!=e["pontas"][lado]:
            return "reconciliar"
    return "sem_alteracoes"


if __name__=="__main__":
    try:
        print(consultar(json.loads(Path(sys.argv[1]).read_bytes(),object_pairs_hook=unicos),os.environ))
    except Exception as erro:
        sys.exit("Falha na consulta de atualização: "+type(erro).__name__)
