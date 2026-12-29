# GuinalzID/mirroring-from-free-to-paid · FT-030 · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Supervisor externo. Usa o instalador confiável ao seu lado, nunca o código do candidato."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instalar
from workflows import mirror as motor

OFICIAL = {"repo":"GuinalzID/mirroring-from-free-to-paid","id":1514350869}
LADOS = ("destino", "origem")
FASES = ("pre", "migrar", "testar", "pos", "recuperar")
SEMVER = r"(?:0|[1-9]\d{0,7})\.(?:0|[1-9]\d{0,7})\.(?:0|[1-9]\d{0,7})"
ARQUIVOS = {"instalar.py", "atualizar.py"} | {"workflows/"+n for n in instalar.ATUAIS}


class Bloqueio(ValueError):
    pass


def exigir(ok, codigo):
    if not ok:
        raise Bloqueio(codigo)


def numero(v):
    exigir(isinstance(v, str) and re.fullmatch(SEMVER, v), "VERSAO")
    return tuple(map(int, v.split(".")))


def digest(b):
    return hashlib.sha256(b).hexdigest()


def ler(b):
    return json.loads(b, object_pairs_hook=motor.unicos)


def serializar(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=True).encode()



def lados(c):
    return ("destino",) if c.get("pre_migracao") else LADOS


def validar_mapa(p):
    regra = p["integridade"]
    exigir(isinstance(regra,dict) and set(regra)=={"arquivo","campos"}, "MAPA")
    nome,campos = regra["arquivo"],regra["campos"]
    exigir(isinstance(nome,str) and len(nome)<=200 and nome.endswith(".json")
           and all(re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*",parte)
                   for parte in nome.split("/"))
           and not re.search(r"(?i)(workflows?|credentials?|tokens?|secrets?|passwd|password|auth|keyfile|"
                             r"(^|/)(package(-lock)?|destino|mirror|settings|tasks|launch|composer)\.json$)",nome),
           "CAMINHO_INTEGRIDADE")
    permitidos = {"versao","zip"} | {"sha256:"+n for n in p["componentes"]}
    exigir(isinstance(campos,dict) and 0<len(campos)<=32
           and all(re.fullmatch(r"(?:/[a-zA-Z0-9_.-]{1,80}){1,10}",k)
                   and isinstance(v,str) and v in permitidos for k,v in campos.items()),"CAMPOS")


def ajustar(bruto,campos,antes,depois):
    """Localizar escalares sem reserializar qualquer outro byte do documento."""
    exigir(len(bruto)<=128_000 and not motor.SEGREDO.search(bruto),"METADADOS")
    texto = bruto.decode("utf-8")
    obj = ler(texto)
    exigir(isinstance(obj,dict),"METADADOS")
    decoder = json.JSONDecoder()
    trocas = {}
    def pular(i):
        return re.compile(r"[ \n\r\t]*").match(texto,i).end()
    def percorrer(i,caminho,profundidade):
        exigir(profundidade<=16,"PROFUNDIDADE")
        i = pular(i)
        if texto[i]=="{":
            j = pular(i+1)
            while texto[j]!="}":
                k,j = decoder.raw_decode(texto,j)
                exigir(re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}",k)
                       and not re.search(r"(?i)password|senha|credential|token|secret|auth|private.?key|api.?key",k),
                       "CHAVE_INSEGURA")
                j = pular(percorrer(pular(j)+1,caminho+"/"+k,profundidade+1))
                if texto[j]==",":
                    j = pular(j+1)
            return j+1
        valor,j = decoder.raw_decode(texto,i)
        exigir(not isinstance(valor,list) and (not isinstance(valor,str) or
               not re.search(r"(?i)bearer\s|://[^/]*@|-----BEGIN|github_pat_|gh[pousr]_",valor)), "METADADOS")
        if caminho in campos:
            tipo = campos[caminho]
            exigir(tipo in antes and tipo in depois and valor==antes[tipo],"REFERENCIA_DIVERGENTE")
            if valor!=depois[tipo]:
                trocas[caminho] = (i,j,json.dumps(depois[tipo]))
            else:
                trocas[caminho] = (i,j,texto[i:j])
        return j
    percorrer(0,"",0)
    exigir(trocas.keys()==campos.keys(),"CAMPO_AUSENTE")
    for i,j,valor in sorted(trocas.values(),reverse=True):
        texto = texto[:i]+valor+texto[j:]
    return texto.encode("utf-8")


def referencias(meta,dados,instalados):
    return {"versao":meta["versao"],"zip":meta["zip"],
            **{"sha256:"+n:digest(dados[n]) for n in instalados}}


def sincronizar(api,lado,p,base,arvore,arquivos,hashes,antigo,novo,anterior,release):
    regra = p["integridade"]
    nome = regra["arquivo"]
    exigir(not any(n!=nome and n.casefold()==nome.casefold() for n in arvore)
           and arvore.get(nome,[None])[0]=="100644","ARQUIVO_INTEGRIDADE")
    bruto = api.arquivo(lado,nome,base)
    exigir(blobs({nome:bruto})[nome]==arvore[nome],"BLOB_INTEGRIDADE")
    originais = referencias(anterior,antigo,hashes)
    proximos = referencias(release,novo,hashes) if arquivos else originais
    candidato = ajustar(bruto,regra["campos"],originais,proximos)
    if candidato!=bruto:
        arquivos[nome]=candidato
    return nome,bruto,candidato


def protecao_linear(api,lado,ref):
    owner,repo = api.c[lado]["repo"].split("/")
    consulta = """query($owner:String!, $repo:String!, $ref:String!) {
      repository(owner:$owner,name:$repo) {ref(qualifiedName:$ref) {branchProtectionRule {
        isAdminEnforced requiresLinearHistory allowsDeletions allowsForcePushes
        requiresApprovingReviews requiresStatusChecks requiresCommitSignatures
        requiresConversationResolution requiresDeployments restrictsPushes lockBranch requiresCodeOwnerReviews
      }}}
    }"""
    vars_ = dict(owner=owner,repo=repo,ref="refs/heads/"+ref)
    dados = api.api(lado,"graphql",dict(query=consulta,variables=vars_))
    regra = dados["data"]["repository"]["ref"]["branchProtectionRule"]
    exigir(not dados.get("errors") and regra and regra.get("isAdminEnforced") is True
           and regra.get("requiresLinearHistory") is True
           and all(regra.get(k) is False for k in ("allowsDeletions","allowsForcePushes",
                   "requiresApprovingReviews","requiresStatusChecks","requiresCommitSignatures",
                   "requiresConversationResolution","requiresDeployments","restrictsPushes","lockBranch",
                   "requiresCodeOwnerReviews"))
           and api.api(lado,"/rules/branches/"+ref)==[], "PROTECAO_INCOMPATIVEL")



def contrato_linear(c,lado):
    copia = dict(c)
    for k in LADOS:
        copia[k]={n:v for n,v in c[k].items() if n!="atestado_linear"}
    return {"esquema":1, "lado":lado, "repo":c[lado]["repo"], "id":c[lado]["id"],
            "branch":c[lado]["branch"], "politica":digest(serializar(copia)),
            "regra":"linear-administradores-sem-forca-sem-exclusao-v1"}


def validar_atestado(c,lado):
    p=c[lado]
    registro=p["atestado_linear"]
    exigir(p.get("protecao_linear") is True and not proposta(c)
           and isinstance(registro,dict) and type(registro.get("verificado_em")) is int
           and 0 <= time.time()-registro["verificado_em"] <= 366*86400
           and re.fullmatch("[0-9a-f]{40}",registro.get("revisao","")),"ATESTADO_INVALIDO")
    esperado=contrato_linear(c,lado) | {k:registro[k] for k in ("verificado_em","revisao")}
    exigir(serializar(registro)==serializar(esperado | {"sha256":digest(serializar(esperado))}),
           "ATESTADO_DIVERGENTE")


def conferir_servidor(api,lado,b):
    p=api.c[lado]
    ref=p["branch"]
    protecao=b["protection"]
    checks=protecao["required_status_checks"]
    exigir(b["name"]==ref and b["protected"] is True and protecao["enabled"] is True
           and checks["enforcement_level"]=="off" and checks["contexts"]==[] and checks["checks"]==[]
           and api.api(lado,"/rules/branches/"+ref)==[], "PROTECAO_INCOMPATIVEL")
    owner,repo=p["repo"].split("/")
    consulta="""query($owner:String!, $repo:String!, $ref:String!) {
      repository(owner:$owner,name:$repo) {databaseId isPrivate viewerPermission
        ref(qualifiedName:$ref) {target {oid}}}
    }"""
    variaveis=dict(owner=owner,repo=repo,ref="refs/heads/"+ref)
    r=api.api(lado,"graphql",dict(query=consulta,variables=variaveis))["data"]["repository"]
    exigir(r["databaseId"]==p["id"] and r["isPrivate"] is True
           and r["viewerPermission"] in ("WRITE","MAINTAIN","ADMIN")
           and r["ref"]["target"]["oid"]==b["commit"]["sha"], "ACESSO_OU_REVISAO")


def atestar(c,lado):
    exigir(lado in lados(c) and not proposta(c) and c[lado].get("protecao_linear") is True,"PROTECAO")
    api=Github(c,True)
    for k in lados(c):
        api.identidade(k)
    ref=c[lado]["branch"]
    b=api.api(lado,"/branches/"+ref)
    conferir_servidor(api,lado,b)
    protecao_linear(api,lado,ref)
    exigir(api.api(lado,"/branches/"+ref)["commit"]["sha"]==b["commit"]["sha"],"PONTA_ALTERADA")
    valor=contrato_linear(c,lado) | dict(revisao=b["commit"]["sha"],verificado_em=int(time.time()))
    return valor | {"sha256":digest(serializar(valor))}


def validar(c):
    obrigatorias = {"esquema","ativo","pausa","modo","aprovacao","fonte","origem","destino","intervalo",
                    "canal","instalada","hooks","espera","entrega","incompativel"}
    exigir(obrigatorias <= c.keys() <= obrigatorias | {"fixar","permitir","bloquear","pre_migracao"}
           and type(c["esquema"]) is int and c["esquema"] == 1 and c["incompativel"] == "bloquear"
           and c["canal"] == "estavel" and c["modo"] in ("automatico","pr")
           and c["entrega"] in ("controle","replica","publicacao")
           and all(type(c[k]) is bool for k in ("ativo","pausa","aprovacao")), "CONFIGURACAO")
    for k in ("espera","intervalo"):
        exigir(type(c[k]) is int and 60 <= c[k] <= (3600 if k == "espera" else 86400), "PRAZO")
    exigir(type(c.get("pre_migracao",False)) is bool,"PRE_MIGRACAO")
    if c.get("pre_migracao"):
        exigir(c["modo"]=="pr" and c["aprovacao"] and c["entrega"]=="controle"
               and "integridade" not in c["destino"]
               and set(c["destino"]["componentes"]) <= {"mirror.py","transicao.py"}
               and c["origem"]["componentes"]==[] and set(c["origem"])=={"repo","id","branch","componentes"},
               "PRE_MIGRACAO")
    numero(c["instalada"])
    if "fixar" in c:
        numero(c["fixar"])
    for campo in ("permitir","bloquear"):
        exigir(isinstance(c.get(campo, []),list), "VERSOES")
        for v in c.get(campo, []):
            numero(v)
    fonte = c["fonte"]
    if fonte.get("id")==OFICIAL["id"] or str(fonte.get("repo")).lower()==OFICIAL["repo"].lower():
        exigir(fonte==OFICIAL,"IDENTIDADE_FONTE")
    for lado in (*LADOS,"fonte"):
        p = c[lado]
        exigir((set(p)=={"repo","id"} if lado=="fonte" else
                {"repo","id","branch","componentes"} <= p.keys() <=
                {"repo","id","branch","componentes","integridade","protecao_linear","atestado_linear"})
               and re.fullmatch(r"[\w-]+/[\w.-]+", p["repo"], re.ASCII)
               and type(p["id"]) is int and p["id"] > 0, "IDENTIDADE")
        if lado in LADOS:
            exigir(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", p["branch"])
                   and isinstance(p["componentes"],list) and (lado not in lados(c) or "mirror.py" in p["componentes"])
                   and set(p["componentes"]) <= instalar.ATUAIS.keys(), "SELECAO")
            if "integridade" in p:
                validar_mapa(p)
            if "atestado_linear" in p:
                validar_atestado(c,lado)
            if "protecao_linear" in p:
                exigir(p["protecao_linear"] is True and not proposta(c),"PROTECAO")
    exigir(len({c[k]["id"] for k in (*LADOS,"fonte")}) == 3, "PAR")
    exigir(isinstance(c["hooks"],dict) and c["hooks"].keys() <= set(FASES), "HOOKS")
    for cmd in c["hooks"].values():
        exigir(isinstance(cmd,list) and cmd and all(isinstance(a,str) for a in cmd)
               and (cmd[:3]==["/usr/bin/python3","-I","-B"] or
                    (Path(cmd[0]).is_absolute() and Path(cmd[0]).is_file())), "COMANDO")


def escolher(lista, c, piso):
    elegiveis = [v for v in lista if numero(v) >= numero(piso)
                 and c.get("fixar",v) == v and v not in c.get("bloquear",[])
                 and ("permitir" not in c or v in c["permitir"])]
    return max(elegiveis, key=numero, default=None)


def pacote(b, v, meta, *, completo=False):
    exigir(len(b) == meta["size"] and len(b) <= 2_000_000 and digest(b) == meta["sha256"], "ZIP")
    prefixo = instalar.PRODUTO+"-"+v+"/"
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        legado = numero(v) < (0,0,8)
        nomes = ARQUIVOS - {"atualizar.py"} if legado else ARQUIVOS | {"componentes.json"}
        if numero(v) >= (0,0,9):
            nomes = nomes | {"adesao.py","consulta.py","workflows/atualizar.yml"}
        if numero(v) < (0,0,5):
            nomes -= {"workflows/transicao.py","workflows/transicao.yml"}
        exigir(len(z.namelist()) == len(nomes) and set(z.namelist()) == {prefixo+n for n in nomes}
               and all(i.orig_filename == i.filename and i.external_attr >> 16 == 0o100644
                       and 0 < i.file_size < 500_000 for i in z.infolist()), "INVENTARIO_ZIP")
        dados = {n:z.read(prefixo+n) for n in nomes}
    if legado:
        exigir(all(digest(dados["workflows/"+n]) in instalar.ANTERIORES[n]
                   for n in instalar.ATUAIS if "workflows/"+n in dados), "LEGADO")
    else:
        contrato = ler(dados.pop("componentes.json"))
        exigir(serializar(contrato) == serializar({"esquema":1,"protocolo":1,"versao":v,
                            "arquivos":{n:{"sha256":digest(d),"bytes":len(d)} for n,d in dados.items()}}),
               "MIGRACAO_NECESSARIA")
    if completo:
        return dados
    return {n:dados["workflows/"+n] for n in instalar.ATUAIS if "workflows/"+n in dados}


def ambiente():
    return {k:v for k,v in os.environ.items() if k.upper() in ("PATH","SYSTEMROOT","WINDIR","TEMP","TMP","LANG","PATHEXT")}


def publica(path,binario):
    # Apenas a API oficial, sem encaminhar a sessão do operador ou qualquer token.
    aceitar = "application/octet-stream" if binario else "application/vnd.github+json"
    req = Request("https://api.github.com/repos/"+OFICIAL["repo"]+path,
                  headers={"Accept":aceitar,"User-Agent":instalar.PRODUTO})
    try:
        with urlopen(req,timeout=60) as resposta:
            limite = 2_000_000 if binario else 4_000_000
            dados = resposta.read(limite+1)
            exigir(len(dados)<=limite,"LIMITE_FONTE")
            return dados if binario else ler(dados)
    except HTTPError as erro:
        raise Bloqueio("API_FONTE_LEITURA_HTTP_"+str(erro.code)) from None
    except (URLError,OSError,ValueError):
        raise Bloqueio("API_FONTE_LEITURA") from None


MUTACAO_COMMIT = """mutation($input:CreateCommitOnBranchInput!){
        createCommitOnBranch(input:$input){commit{oid}}}"""


class Github:
    def __init__(self,c,diagnostico=False):
        self.c = c
        self.diagnostico = diagnostico

    def api(self, lado, path, corpo=None, binario=False):
        env = ambiente()
        token = os.environ.get("ATUALIZAR_"+lado.upper())
        leitura = corpo is None or (path=="graphql" and corpo["query"].lstrip().startswith("query("))
        if lado=="fonte":
            exigir(corpo is None and path!="graphql","FONTE_SOMENTE_LEITURA")
            if not self.diagnostico and self.c["fonte"]==OFICIAL and os.getenv("GITHUB_ACTIONS")!="true":
                return publica(path,binario)
        if self.diagnostico:
            if not leitura:
                exigir(lado=="estado" and path=="graphql" and getattr(self,"_checkpoint",None) is not None
                       and corpo=={"query":MUTACAO_COMMIT,"variables":{"input":self._checkpoint}}
                       and os.getenv("GITHUB_ACTIONS")!="true","DIAGNOSTICO")
                del self._checkpoint
            env.update({k:v for k,v in os.environ.items() if k in
                        ("HOME","USERPROFILE","APPDATA","LOCALAPPDATA","XDG_CONFIG_HOME","GH_CONFIG_DIR")})
        else:
            exigir(token, "CREDENCIAL_"+lado.upper())
            env["GH_TOKEN"]=token
        env.update(GH_HOST="github.com", GH_PROMPT_DISABLED="1",
                   GH_NO_UPDATE_NOTIFIER="1", GH_NO_EXTENSION_UPDATE_NOTIFIER="1")
        alvo = "graphql" if path == "graphql" else "repos/"+self.c[lado]["repo"]+path
        cmd = ["gh","api","--hostname","github.com",alvo]
        if corpo is not None:
            cmd.extend(["--input","-"])
        if binario:
            cmd.extend(["-H","Accept: application/octet-stream"])
        res = subprocess.run(cmd, input=serializar(corpo) if corpo is not None else b"",
                             env=env, capture_output=True, timeout=60)
        resposta = None
        if not binario and res.stdout:
            try:
                resposta = ler(res.stdout)
            except ValueError:
                pass
        erros = resposta.get("errors") if path=="graphql" and isinstance(resposta,dict) else None
        if res.returncode or erros or (not binario and resposta is None):
            codigo = "API_"+lado.upper()+("_LEITURA" if leitura else "_ESCRITA")
            if path=="graphql":
                codigo += "_GRAPHQL"
            if isinstance(erros,list) and any(isinstance(e,dict) and e.get("type")=="FORBIDDEN" for e in erros):
                codigo += "_FORBIDDEN"
            else:
                http = re.search(rb"HTTP (401|403|404|409|422|429|5[0-9]{2})",res.stderr)
                if http:
                    codigo += "_HTTP_"+http[1].decode("ascii")
            raise Bloqueio(codigo)
        return res.stdout if binario else resposta

    def identidade(self, lado):
        info, p = self.api(lado,""), self.c[lado]
        if lado=="fonte" and p==OFICIAL:
            exigir(info.get("private") is False,"FONTE_NAO_PUBLICA")
        exigir(info["id"] == p["id"] and info["full_name"] == p["repo"] and not info["archived"]
               and not info["fork"] and (lado == "fonte" or
               (info["private"] is True and info["default_branch"] == p["branch"])), "IDENTIDADE_"+lado.upper())

    def releases(self):
        if self.c["fonte"]==OFICIAL and not {"fixar","permitir","bloquear"}.intersection(self.c):
            r = self.api("fonte","/releases/latest")
            self.identidade("fonte")
            exigir(not r["draft"] and not r["prerelease"] and re.fullmatch("v"+SEMVER,r["tag_name"]),
                   "RELEASE")
            self.catalogo = {r["tag_name"][1:]:r}
            return list(self.catalogo)
        self.identidade("fonte")
        self.catalogo = {r["tag_name"][1:]:r for r in self.api("fonte","/releases?per_page=100")
                         if not r["draft"] and not r["prerelease"] and re.fullmatch("v"+SEMVER,r["tag_name"])}
        return list(self.catalogo)

    def conferir_publicacao(self,meta):
        v = meta["versao"]
        r = self.catalogo[v]
        anexo, = [a for a in r["assets"] if a["name"]==instalar.PRODUTO+"-"+v+".zip"]
        exigir(r["target_commitish"]==meta["tag"]==self.tag(v)
               and r["id"]==meta["id"] and anexo["id"]==meta["anexo"] and anexo["state"]=="uploaded"
               and anexo["size"]==meta["bytes"] and anexo["digest"]=="sha256:"+meta["zip"],"RELEASE_ALTERADA")

    def tag(self,v):
        ref = self.api("fonte","/git/ref/tags/v"+v)["object"]
        exigir(ref["type"]=="commit" and re.fullmatch("[a-f0-9]{40}",ref["sha"]), "TAG")
        return ref["sha"]

    def arquivo(self,lado,n,sha):
        item = self.api(lado,"/contents/"+n+"?ref="+sha)
        exigir(item["type"]=="file" and item["path"]==n and item["encoding"]=="base64", "ARQUIVO")
        return base64.b64decode(item["content"].replace("\n",""), validate=True)

    def baixar(self,v, *, completo=False):
        tag = self.tag(v)
        rel = getattr(self,"catalogo",{}).get(v) or self.api("fonte","/releases/tags/v"+v)
        exigir(rel["tag_name"] == "v"+v and rel["target_commitish"] == tag
               and not rel["draft"] and not rel["prerelease"], "RELEASE")
        manifest = ler(self.arquivo("fonte","dist/releases/v"+v+"/release.json",tag))
        pai = tag
        for _ in range(2):
            commit = self.api("fonte","/git/commits/"+pai)
            exigir(commit["sha"] == pai and len(commit["parents"])==1,"HISTORICO")
            pai = commit["parents"][0]["sha"]
        exigir(manifest["version"] == v and manifest["commit"] == pai,"VINCULO")
        nome = instalar.PRODUTO+"-"+v+".zip"
        item, = [i for i in manifest["assets"] if i["name"]==nome]
        asset, = [i for i in rel["assets"] if i["name"]==nome]
        exigir(asset["state"]=="uploaded" and 0 < asset["size"] == item["size"] <= 2_000_000
               and asset["digest"]=="sha256:"+item["sha256"], "ANEXO")
        b = self.api("fonte","/releases/assets/"+str(asset["id"]),binario=True)
        return pacote(b,v,item,completo=completo), {"versao":v,"tag":tag,"commit":pai,"zip":digest(b),
                                 "id":rel["id"],"anexo":asset["id"],"bytes":len(b)}

    def ponta(self,lado):
        b = self.api(lado,"/branches/"+self.c[lado]["branch"])
        exigir(b["name"]==self.c[lado]["branch"],"BRANCH")
        if self.c[lado].get("protecao_linear"):
            exigir(b["protected"] is True,"PROTECAO_AUSENTE")
            if "atestado_linear" in self.c[lado]:
                validar_atestado(self.c,lado)
                conferir_servidor(self,lado,b)
            else:
                protecao_linear(self,lado,b["name"])
        else:
            exigir(proposta(self.c) or b["protected"] is False,"BRANCH_PROTEGIDA_USE_PR")
        return b["commit"]["sha"]

    def arvore(self,lado,sha):
        r = self.api(lado,"/git/trees/"+sha+"?recursive=1")
        exigir(r["truncated"] is False,"ARVORE_INCOMPLETA")
        return {i["path"]:[i["mode"],i["sha"]] for i in r["tree"] if i["type"]!="tree"}

    def dados_commit(self,lado,branch,antes,arquivos,titulo):
        return dict(branch=dict(repositoryNameWithOwner=self.c[lado]["repo"],branchName=branch),
                     expectedHeadOid=antes,message=dict(headline=titulo),
                     fileChanges={"additions":[dict(path=p,contents=base64.b64encode(b).decode())
                                               for p,b in arquivos.items()]})

    def commit(self,lado,branch,antes,arquivos,titulo):
        dados = self.dados_commit(lado,branch,antes,arquivos,titulo)
        return self.api(lado,"graphql",{"query":MUTACAO_COMMIT,"variables":{"input":dados}})["data"]["createCommitOnBranch"]["commit"]["oid"]

    def propor(self,lado,antes,v,arquivos,titulo):
        b = "mirror-update-"+v
        repo,base = self.c[lado]["repo"],self.c[lado]["branch"]
        refs = self.api(lado,"/git/matching-refs/heads/"+b)
        if not refs:
            self.api(lado,"/git/refs",{"ref":"refs/heads/"+b,"sha":antes})
            sha = antes
        else:
            ref, = [r for r in refs if r["ref"]=="refs/heads/"+b]
            sha = ref["object"]["sha"]
        if sha == antes:
            exigir(self.ponta(lado)==antes,"CONCORRENCIA")
            sha = self.commit(lado,b,antes,arquivos,titulo)
        esperado = self.arvore(lado,antes) | blobs(arquivos)
        exigir(self.arvore(lado,sha)==esperado and self.ponta(lado)==antes,"PROPOSTA_DIVERGENTE")
        prs = self.api(lado,"/pulls?state=all&head="+repo.split("/")[0]+":"+b+"&base="+base)
        if prs:
            exigir(len(prs)==1 and prs[0]["state"]=="open" and prs[0]["head"]["sha"]==sha,"PR_ENCERRADO")
            return prs[0]["number"]
        return self.api(lado,"/pulls",dict(title=titulo,head=b,base=base,
                        body="Atualização de componentes oficiais. Confira os testes e o inventário antes do merge."))["number"]

def proposta(c):
    return c["modo"]=="pr" or c["aprovacao"]


def blobs(arquivos):
    return {p:["100644",motor.objeto(b)] for p,b in arquivos.items()}


def planejar(arvore, selecao, anterior, candidato):
    arquivos, hashes = {}, {}
    for n in selecao:
        path = instalar.relativo_modelo(n)
        exigir(not any(nome!=path and nome.casefold()==path.casefold() for nome in arvore),"COLISAO_"+n)
        item = arvore.get(path)
        if item is None:
            exigir(n!="mirror.py", "MOTOR_AUSENTE")
            continue
        exigir(n in anterior and n in candidato, "MIGRACAO_NECESSARIA")
        exigir(item == ["100644",motor.objeto(anterior[n])], "DIVERGENTE_"+n)
        hashes[n] = digest(candidato[n])
        if anterior[n] != candidato[n]:
            arquivos[path] = candidato[n]
    return arquivos, hashes


def inventariar(c, api, anteriores, release, antigo, novo, bases, copias, testes):
    plano, mudancas = {}, {}
    for lado in lados(c):
        arvore = api.arvore(lado,bases[lado])
        arquivos, hashes = planejar(arvore,c[lado]["componentes"],antigo,novo)
        if "integridade" in c[lado]:
            nome,original,candidato = sincronizar(api,lado,c[lado],bases[lado],arvore,arquivos,hashes,
                                                  antigo,novo,anteriores[lado],release)
            copias[lado] = {nome:original}
            testes[lado+"/"+nome] = candidato
        mudancas[lado] = arquivos
        def resumo(a):
            return digest(serializar(a))
        plano[lado] = dict(base=bases[lado], antes=resumo(arvore), depois=resumo(arvore | blobs(arquivos)),
                           componentes=hashes, alterar=sorted(arquivos), workflows=any(p.endswith(".yml") for p in arquivos))
        if lado in copias:
            plano[lado]["integridade"] = dict(arquivo=nome, antes=digest(original), depois=digest(candidato),
                                                campos=c[lado]["integridade"]["campos"])
    if c.get("pre_migracao"):
        return plano,mudancas,None,None
    bruto = api.arquivo("origem",motor.CONFIG,bases["origem"])
    cfg,nome = motor.configuracao(bruto)
    cfg = dict(cfg,destino=nome)
    exigir(all(cfg[k]==c[k]["repo"] and cfg[k+"_id"]==c[k]["id"] for k in LADOS)
           and motor.branches(cfg)[0] == c["origem"]["branch"], "PAR_DIVERGENTE")
    if c["entrega"] != "controle":
        exigir(motor.habilitada(cfg)==(c["entrega"]=="publicacao"), "ENTREGA_INCOMPATIVEL")
    return plano,mudancas,cfg,bruto


def executar_hook(c,fase,plano,novo):
    if fase=="testar":
        for n,b in novo.items():
            if n.endswith(".py"):
                compile(b,n,"exec")
    if fase not in c["hooks"]:
        return
    with tempfile.TemporaryDirectory() as d:
        pasta = Path(d)
        for n,dados in novo.items():
            (pasta/n).parent.mkdir(parents=True,exist_ok=True)
            (pasta/n).write_bytes(dados)
        # Nenhum segredo ou credencial do supervisor no ambiente do subprocesso.
        cmd = list(c["hooks"][fase])
        if len(cmd)>3 and cmd[3].startswith("@hooks/"):
            exigir(re.fullmatch(r"@hooks/[A-Za-z0-9_-]+\.py",cmd[3]),"HOOK")
            cmd[3]=str(Path(__file__).resolve().parent/cmd[3][1:])
        env = ambiente()
        if os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("TMPDIR"):
            env["TMPDIR"]=os.environ["TMPDIR"]
        r = subprocess.run(cmd, input=serializar(dict(fase=fase,plano=plano)),
                           env=env,cwd=d,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           timeout=c["espera"])
        exigir(r.returncode==0,"HOOK_"+fase.upper())


def prova(c,api,cfg,bruto,pontas):
    if c["entrega"]=="controle":
        return {}
    prazo = time.monotonic()+c["espera"]
    branch = motor.branches(cfg)[1]
    def destino(path):
        return api.api("destino",path)
    def conferir():
        exigir(all(api.ponta(k)==pontas[k] for k in LADOS)
               and destino("/git/ref/heads/"+branch)["object"]["sha"]==rep,"SUPERADA")
    while time.monotonic()<prazo:
        rep = destino("/git/ref/heads/"+branch)["object"]["sha"]
        commit = destino("/git/commits/"+rep)
        if commit["message"].rstrip().endswith(" "+pontas["origem"]):
            arvore = motor.validar_revisao(destino,cfg,rep)
            exigir(api.arquivo("destino",motor.CONFIG,rep)==bruto,"CONFIG_REPLICA")
            conferir()
            if not motor.habilitada(cfg):
                return {"replica":rep,"arvore":arvore}
            projeto = cfg.get("perfil")=="projeto"
            fluxo = motor.FLUXOS[cfg.get("perfil","pages")]
            runs = destino("/actions/workflows/"+fluxo+"/runs?event=workflow_dispatch&per_page=100")
            for run in runs["workflow_runs"]:
                if run["display_title"]!="publish-"+rep or run["head_sha"]!=pontas["destino"]:
                    continue
                indice,extras = None,{}
                if not projeto:
                    def blob(nome):
                        item = destino("/git/blobs/"+itens[nome])
                        b = base64.b64decode(item["content"])
                        exigir(motor.objeto(b)==itens[nome],"BLOB")
                        return b
                    itens = motor.inventario(destino,arvore)
                    indice = blob("index.html")
                    extras = {n:blob(n) for n in cfg.get("politica_publica",{}).get("arquivos",{})}
                motor.acompanhar(destino,run["id"],rep,indice,conferir,prazo-time.monotonic(),
                                 projeto=projeto,adicionais=extras)
                return {"replica":rep,"arvore":arvore,"run":run["id"]}
        time.sleep(min(10,max(0,prazo-time.monotonic())))
    raise Bloqueio("ENTREGA_PENDENTE")


def selo(estado):
    return digest(serializar({k:estado[k] for k in
                  ("politica_verificada","pontas","plano","release","examinada","instalada","referencias")}))


def reconciliar(c, api, estado, salvar, simular=False, retomar=False):
    validar(c)
    if not c["ativo"] or c["pausa"]:
        return {"resultado":"pausado"}
    politica_base = digest(serializar({k:c[k] for k in (*LADOS,"fonte")}))
    exigir(estado.get("par",politica_base)==politica_base,"ADESAO_DIVERGENTE")
    if estado.get("selo"):
        exigir(selo(estado)==estado["selo"],"RECIBO_INVALIDO")
    if not simular:
        estado["par"]=politica_base
    piso = estado.get("examinada",c["instalada"])
    exigir(numero(piso)>=numero(c["instalada"]),"DOWNGRADE")
    if "fixar" in c:
        exigir(numero(c["fixar"])>=numero(piso),"DOWNGRADE")
    pend = estado.get("pendente")
    if pend and not simular and not retomar:
        exigir(pend["tentativas"]<3,"LIMITE_TENTATIVAS")
    versoes = api.releases()
    if pend:
        v = pend["release"]["versao"]
        exigir(escolher([v],c,piso)==v and pend["politica"]==digest(serializar(c)), "POLITICA_ALTERADA")
    else:
        v = escolher(versoes,c,piso)
    if not v:
        return {"resultado":"sem elegivel"}
    exigir(numero(v)[:2]==numero(piso)[:2],"MIGRACAO_NECESSARIA")
    politica = digest(serializar(c))
    if (estado.get("selo") and not pend and not retomar and v==piso and estado.get("politica_verificada")==politica
            and estado.get("resultado") in ("confirmado","sem alteracoes")
            and estado.get("release",{}).get("versao")==v and estado.get("pontas")):
        api.conferir_publicacao(estado["release"])
        for lado in lados(c):
            api.identidade(lado)
        if all(api.ponta(k)==estado["pontas"].get(k) for k in lados(c)):
            return dict(resultado="simulacao" if simular else "sem alteracoes", leve=True,repetido=True,
                        release=estado["release"], pontas=estado["pontas"],
                        plano={k:dict(estado["plano"][k],alterar=[],antes=estado["plano"][k]["depois"])
                               for k in lados(c)})
    novo, release = api.baixar(v)
    def mesma_base(meta):
        return all(meta.get(k)==valor for k,valor in estado.get("release",meta).items())
    exigir(v!=piso or mesma_base(release),"RELEASE_ALTERADA")
    if pend:
        exigir(pend["release"]==release,"RELEASE_ALTERADA")
    anterior, origem = (novo,release) if v==piso else api.baixar(piso)
    exigir(mesma_base(origem),"BASE_ALTERADA")
    for lado in lados(c):
        api.identidade(lado)
    atuais = {k:api.ponta(k) for k in lados(c)}
    bases = pend["bases"] if pend else atuais.copy()
    anteriores = estado.get("referencias",{})
    efetivas = {}
    for lado in lados(c):
        meta = anteriores.get(lado,origem)
        exigir(numero(c["instalada"])<=numero(meta["versao"])<=numero(piso),"BASE_REFERENCIA")
        if meta!=origem:
            prev,confirmada = api.baixar(meta["versao"])
            exigir(meta==confirmada and all(prev.get(n)==anterior.get(n) for n in c[lado]["componentes"]
                   if n in estado.get("plano",{}).get(lado,{}).get("componentes",{})), "BASE_REFERENCIA")
        efetivas[lado]=meta
    copias,testes = {},{}
    plano,mudancas,cfg,bruto = inventariar(c,api,efetivas,release,anterior,novo,bases,copias,testes)
    referencias_finais = {k:release if mudancas[k] else efetivas[k] for k in lados(c) if "integridade" in c[k]}
    relatorio = dict(release=release, anterior=piso, plano=plano, modo="pr" if proposta(c) else "automatico",
                     permissoes="contents:write se houver troca, workflows:write se indicado, pull_requests:write para PR",
                     protocolo=1,migracoes=[])
    def validar_retomada(registro):
        for lado in lados(c):
            if atuais[lado]!=bases[lado]:
                exigir(digest(serializar(api.arvore(lado,atuais[lado])))==plano[lado]["depois"],
                       "INVENTARIO_"+lado.upper())
                exigir(mudancas[lado] and (registro["aplicados"].get(lado)==atuais[lado]
                       or registro.get("em_curso")==lado),"CONCORRENCIA")
            else:
                exigir(lado not in registro["aplicados"],"PONTA_RECUOU")

    if simular:
        if pend:
            validar_retomada(pend)
        return dict(relatorio,resultado="simulacao",pendente=bool(pend),pontas=atuais)
    if not any(mudancas.values()) and not pend:
        estado.setdefault("instalada",c["instalada"])
        estado.update(politica_verificada=politica,pontas=atuais,resultado="sem alteracoes")
        estado.update(examinada=v,release=release,plano=plano,referencias=referencias_finais)
        estado["selo"]=selo(estado)
        salvar()
        return dict(relatorio,resultado="sem alteracoes")
    if not pend:
        pend = dict(release=release,bases=bases,politica=digest(serializar(c)),aplicados={},testes=[],tentativas=0)
        estado["pendente"] = pend
        salvar()
    pend["tentativas"] = 1 if retomar else pend["tentativas"]+1
    salvar()

    def conferir():
        for lado in lados(c):
            api.identidade(lado)
            exigir(api.ponta(lado)==atuais[lado],"CONCORRENCIA_"+lado.upper())
        exigir(api.tag(v)==release["tag"],"TAG_ALTERADA")

    def verificar(lado,rev):
        exigir(digest(serializar(api.arvore(lado,rev)))==plano[lado]["depois"],"INVENTARIO_"+lado.upper())

    def hook(fase):
        executar_hook(c,fase,relatorio | {"pontas":atuais},novo | testes)
        if fase in c["hooks"]:
            if fase not in pend["testes"]:
                pend["testes"].append(fase)
            salvar()

    validar_retomada(pend)
    for lado in lados(c):
        if atuais[lado]!=bases[lado]:
            pend["aplicados"][lado]=atuais[lado]
    try:
        for fase in ("pre","migrar","testar"):
            hook(fase)
        for lado in lados(c):
            if not mudancas[lado] or lado in pend["aplicados"]:
                continue
            conferir()
            pend["em_curso"] = lado
            salvar()
            titulo = "chore: mirror v"+v+" "+release["tag"][:12]
            if proposta(c):
                pr = api.propor(lado,atuais[lado],v,mudancas[lado],titulo)
                pend["tentativas"]=0
                salvar()
                return dict(relatorio,resultado="aguardar merge",lado=lado,pr=pr)
            rev = api.commit(lado,c[lado]["branch"],atuais[lado],mudancas[lado],titulo)
            atuais[lado] = rev
            verificar(lado,rev)
            pend["aplicados"][lado]=rev
            salvar()
            if lado=="destino":
                hook("testar")
        conferir()
        for lado in lados(c):
            verificar(lado,atuais[lado])
        recibo = prova(c,api,cfg,bruto,atuais)
        hook("pos")
        conferir()
    except Exception as erro:
        # Após resposta incerta, reconciliar pelo inventário completo na próxima consulta.
        # Nunca reverter uma ponta que outra pessoa já avançou ou um PR aprovado.
        if isinstance(erro,Bloqueio) and str(erro).startswith("HOOK_") and not proposta(c) and c["entrega"]=="controle":
            for lado in reversed(lados(c)):
                if lado in pend["aplicados"]:
                    conferir()
                    restaurar = {instalar.relativo_modelo(n):anterior[n] for n in anterior
                                 if instalar.relativo_modelo(n) in mudancas[lado]}
                    restaurar.update({n:b for n,b in copias.get(lado,{}).items() if n in mudancas[lado]})
                    rev = api.commit(lado,c[lado]["branch"],atuais[lado],restaurar,"revert: mirror v"+v)
                    exigir(digest(serializar(api.arvore(lado,rev)))==plano[lado]["antes"],"REVERSAO")
                    atuais[lado]=rev
                    pend["bases"][lado]=rev
                    del pend["aplicados"][lado]
                    pend.pop("em_curso",None)
                    salvar()
        hook("recuperar")
        raise
    estado.update(examinada=v,instalada=v,release=release,plano=plano,pontas=atuais,referencias=referencias_finais,
                  testes=pend["testes"],recibo=recibo)
    estado.update(politica_verificada=politica,resultado="confirmado")
    estado["selo"]=selo(estado)
    del estado["pendente"]
    salvar()
    return dict(relatorio,resultado="confirmado",pontas=atuais,testes=estado["testes"],recibo=recibo)

class Diario:
    """Ponta Git exclusiva por par. O CAS do commit também protege contra dois runners."""
    def __init__(self,c,iniciar=False,leitura=False,local=None):
        self.leitura = leitura
        exigir(not (iniciar and leitura),"DIAGNOSTICO")
        nome = os.environ.get("GITHUB_REPOSITORY")
        if local is not None:
            exigir(leitura and local in lados(c) and os.getenv("GITHUB_ACTIONS")!="true","DIAGNOSTICO_LOCAL")
            hospedeiro = c[local]
        else:
            hospedeiro, = [c[k] for k in lados(c) if c[k]["repo"]==nome]
            exigir(os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("GITHUB_EVENT_NAME")
                   in ("schedule","workflow_dispatch") and os.environ.get("GITHUB_REF")=="refs/heads/"+hospedeiro["branch"]
                   and os.environ.get("GITHUB_REPOSITORY_ID")==str(hospedeiro["id"]),"ANFITRIAO")
        self.branch = "mirror-estado-"+str(c["origem"]["id"])+"-"+str(c["destino"]["id"])
        if c.get("pre_migracao"):
            self.branch += "-pre"
        exigir(self.branch!=hospedeiro["branch"],"ESTADO_RESERVADO")
        self.api = Github({"estado":hospedeiro},diagnostico=local is not None)
        self.api.identidade("estado")
        if leitura:
            # Somente uma lista vazia confirma a ausência. Falhas de acesso são fatais.
            refs = self.api.api("estado","/git/matching-refs/heads/"+self.branch)
            if refs==[]:
                self.sha,self.estado = None,{}
                return
            exigir(isinstance(refs,list),"INVENTARIO_ESTADO")
            exata, = [r for r in refs if r["ref"]=="refs/heads/"+self.branch]
            alvo = exata["object"]
            exigir(alvo["type"]=="commit" and re.fullmatch("[a-f0-9]{40}",alvo["sha"]),"ESTADO_INVALIDO")
        if iniciar:
            exigir(os.environ["GITHUB_EVENT_NAME"]=="workflow_dispatch" and os.environ.get("MIRROR_INICIAR")=="true",
                   "INICIALIZACAO_MANUAL")
            refs = self.api.api("estado","/git/matching-refs/heads/"+self.branch)
            if not any(item["ref"]=="refs/heads/"+self.branch for item in refs):
                tree = self.api.api("estado","/git/trees",{"tree":[dict(path="estado.json",mode="100644",
                                                                  type="blob",content="{}\n")]})
                raiz = self.api.api("estado","/git/commits",dict(tree=tree["sha"],parents=[],
                                                               message="mirror: iniciar estado isolado"))
                self.api.api("estado","/git/refs",dict(ref="refs/heads/"+self.branch,sha=raiz["sha"]))
                exigir(self.ponta()==raiz["sha"] and self.conferir(raiz["sha"])==b"{}\n","ESTADO_INICIAL")
        self.sha = self.ponta()
        if leitura:
            exigir(self.sha==alvo["sha"],"CONCORRENCIA_ESTADO")
        self.bruto = self.conferir(self.sha)
        self.estado = ler(self.bruto)
        exigir(isinstance(self.estado,dict),"ESTADO_INVALIDO")

    def ponta(self):
        return self.api.api("estado","/git/ref/heads/"+self.branch)["object"]["sha"]

    def conferir(self,sha):
        dados = self.api.arquivo("estado","estado.json",sha)
        exigir(len(dados)<=512000 and self.api.arvore("estado",sha)==blobs({"estado.json":dados}),
               "INVENTARIO_ESTADO")
        return dados

    def adotar(self,estado):
        exigir(self.leitura and self.api.diagnostico and self.sha and self.branch.endswith("-pre")
               and os.getenv("GITHUB_ACTIONS")!="true","ADOCAO_LOCAL")
        dados = serializar(estado)+b"\n"
        exigir(len(dados)<=512000 and not motor.SEGREDO.search(dados),"ESTADO_INVALIDO")
        titulo = "mirror: adotar PR oficial"
        self.api._checkpoint = self.api.dados_commit("estado",self.branch,self.sha,{"estado.json":dados},titulo)
        try:
            exigir(self.ponta()==self.sha,"CONCORRENCIA_ESTADO")
            sha = self.api.commit("estado",self.branch,self.sha,{"estado.json":dados},titulo)
        finally:
            self.api._checkpoint = None
        exigir(self.ponta()==sha and self.conferir(sha)==dados,"ESTADO_NAO_CONFIRMADO")
        self.sha,self.bruto,self.estado = sha,dados,estado

    def salvar(self):
        exigir(not self.leitura,"DIAGNOSTICO")
        dados = serializar(self.estado)+b"\n"
        exigir(len(dados)<=512000 and not motor.SEGREDO.search(dados),"ESTADO_INVALIDO")
        if dados==self.bruto:
            return
        exigir(self.ponta()==self.sha,"CONCORRENCIA_ESTADO")
        sha = self.api.commit("estado",self.branch,self.sha,{"estado.json":dados},"mirror: checkpoint")
        exigir(self.ponta()==sha and self.conferir(sha)==dados,"ESTADO_NAO_CONFIRMADO")
        self.sha,self.bruto = sha,dados


def ciclo(c, pasta, aplicar, retomar=False, diagnostico=False, remoto=False, anfitriao=None):
    validar(c)
    exigir(not diagnostico or not (aplicar or retomar or remoto),"DIAGNOSTICO")
    exigir(anfitriao is None or diagnostico,"DIAGNOSTICO_LOCAL")
    if not c["ativo"] or c["pausa"]:
        return {"resultado":"pausado"}
    if remoto or anfitriao is not None:
        diario = Diario(c,leitura=not aplicar,local=anfitriao)
        if not aplicar:
            estado = diario.estado
            if estado:
                exigir("par" in estado and (estado.get("selo") or
                       (estado.get("pendente") and "examinada" not in estado) or
                       (estado.get("resultado")=="bloqueado" and "examinada" not in estado)),
                       "ESTADO_INVALIDO")
            resultado = reconciliar(c,Github(c,diagnostico),estado,None,simular=True,retomar=True)
            if diario.sha is None:
                exigir(diario.api.api("estado","/git/matching-refs/heads/"+diario.branch)==[],
                       "CONCORRENCIA_ESTADO")
            else:
                exigir(diario.ponta()==diario.sha,"CONCORRENCIA_ESTADO")
            return resultado
        try:
            resultado = reconciliar(c,Github(c),diario.estado,diario.salvar,retomar=retomar)
        except Exception as e:
            resultado = dict(resultado="bloqueado",codigo=str(e) if isinstance(e,Bloqueio) else type(e).__name__)
        if resultado.get("leve"):
            return resultado
        evento = digest(serializar(resultado))
        if diario.estado.get("ultimo")!=evento:
            diario.estado.update(ultimo=evento,resultado=resultado["resultado"],codigo=resultado.get("codigo"))
            diario.salvar()
        return resultado
    chave = "-".join(str(i) for i in sorted(c[k]["id"] for k in LADOS))
    if c.get("pre_migracao"):
        chave += "-pre"
    caminho = pasta/(chave+".json")
    def carregar():
        return ler(caminho.read_bytes()) if caminho.exists() else {}
    if not aplicar:
        return reconciliar(c,Github(c,diagnostico),carregar(),None,simular=True,retomar=retomar)
    pasta.mkdir(exist_ok=True,parents=True,mode=0o700)
    with (pasta/(chave+".lock")).open("a+b") as trava:
        if os.name=="nt":
            import msvcrt
            trava.seek(0)
            msvcrt.locking(trava.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(trava,fcntl.LOCK_EX|fcntl.LOCK_NB)
        estado = carregar()
        def salvar():
            with tempfile.NamedTemporaryFile(dir=pasta,delete=False) as f:
                f.write(serializar(estado))
                f.flush()
                os.fsync(f.fileno())
            os.replace(f.name,caminho)
        try:
            resultado = reconciliar(c,Github(c),estado,salvar,retomar=retomar)
        except Exception as e:
            resultado = dict(resultado="bloqueado",codigo=str(e) if isinstance(e,Bloqueio) else type(e).__name__)
        if resultado.get("leve"):
            return resultado
        evento = digest(serializar(resultado))
        if evento != estado.get("ultimo"):
            estado["resultado"]=resultado["resultado"]
            with (pasta/(chave+".jsonl")).open("ab") as log:
                log.write(serializar(dict(instante=int(time.time()),**resultado))+b"\n")
            estado["ultimo"]=evento
            salvar()
            return resultado
        return dict(resultado=resultado["resultado"],repetido=True)


def contexto_adocao(api, c, pr, revisao):
    """Atribuir um PR já integrado ao destino, sem confiar em uma branch de proposta."""
    d = c["destino"]
    info = api.api("destino","")
    permissoes = info["permissions"]
    exigir(info["id"] == d["id"] and info["full_name"] == d["repo"] and info["private"] is True
           and not info["archived"] and not info["fork"] and info["default_branch"] == d["branch"]
           and permissoes.get("pull") is True and permissoes.get("push") is True, "AUTORIDADE_DESTINO")
    b = api.api("destino","/branches/"+d["branch"])
    exigir(b["name"] == d["branch"] and b["protected"] is True, "PROTECAO_AUSENTE")
    ponta = b["commit"]["sha"]
    p = api.api("destino","/pulls/"+str(pr))
    exigir(p["number"] == pr and p["merged"] is True and p["state"] == "closed"
           and p["base"]["repo"]["id"] == d["id"] and p["base"]["ref"] == d["branch"]
           and p["merge_commit_sha"] == revisao and p["merged_by"]["id"] > 0, "PR_NAO_COMPROVADO")
    return dict(pr=pr, revisao=revisao, ponta=ponta, autor_merge=p["merged_by"]["id"],
                proposta=p["head"]["sha"], permissoes=permissoes,
                protecao=digest(serializar(b.get("protection",{}))))


def conferir_ancestral(api, antes, depois):
    if antes != depois:
        r = api.api("destino","/compare/"+antes+"..."+depois+"?per_page=1")
        exigir(r["status"]=="ahead" and r["merge_base_commit"]["sha"]==antes, "HISTORICO_DIVERGENTE")


def validar_supervisor(c, api, ponta, base, atual, pacote_completo):
    """Permitir a manutenção do agente apenas se integralmente reproduzível pelo modelo oficial."""
    import adesao
    arquivos = {n:pacote_completo[n] for n in adesao.AGENTE}
    nomes = {"politica.json"}
    for cmd in c["hooks"].values():
        exigir(len(cmd)>=4 and cmd[:3]==["/usr/bin/python3","-I","-B"]
               and re.fullmatch(r"@hooks/[A-Za-z0-9_-]+\.py",cmd[3]), "HOOK_SUPERVISOR")
        nomes.add(cmd[3][1:])
    for n in sorted(nomes):
        path = adesao.PASTA+n
        dados = api.arquivo("destino",path,ponta)
        exigir(base.get(path)==atual.get(path)==blobs({path:dados})[path],"CONFIGURACAO_DIVERGENTE")
        arquivos[n] = dados
    exigir(serializar(ler(arquivos["politica.json"]))==serializar(c),"POLITICA_ALTERADA")
    fluxo = pacote_completo["workflows/atualizar.yml"].decode("utf-8")
    modelos, opcoes = adesao.renderizar(c,arquivos,fluxo)
    # Nunca admitir uma agenda nova pela adoção.
    exigir("manual" in opcoes,"SUPERVISOR_MANUAL")
    return blobs(modelos | {adesao.FLUXO:opcoes["manual"]})


def adotar(c, api, diario, pr, revisao, versao, aprovacao=None, *, supervisor_base=None, publicar_base=None):
    """FT-050 · Reconhecer instalação externa comprovada sem executar scripts do consumidor."""
    validar(c)
    exigir(os.getenv("GITHUB_ACTIONS")!="true" and c.get("pre_migracao") and c["fonte"]==OFICIAL
           and type(pr) is int and pr>0 and re.fullmatch("[a-f0-9]{40}",revisao), "ADOCAO_LOCAL")
    exigir(diario.sha and diario.leitura and diario.branch==
           f"mirror-estado-{c['origem']['id']}-{c['destino']['id']}-pre","DIARIO_OBRIGATORIO")
    atual = diario.estado
    exigir("pendente" not in atual and atual.get("selo") and atual["selo"]==selo(atual),"RECIBO_INVALIDO")
    anterior = atual.get("adocao",{})
    repetir = (anterior.get("pr"),anterior.get("revisao"),anterior.get("versao")) == (pr,revisao,versao)
    origem = anterior["diario"] if repetir else diario.sha
    e = ler(diario.conferir(origem)) if repetir else atual
    politica = digest(serializar(c))
    par = digest(serializar({k:c[k] for k in (*LADOS,"fonte")}))
    exigir(e.get("par")==par and e.get("politica_verificada")==politica,"POLITICA_ALTERADA")
    exigir(e.get("resultado") in ("confirmado","sem alteracoes") and "pendente" not in e and
           e.get("selo")==selo(e) and e["referencias"]=={} and set(e["pontas"])==set(e["plano"])=={"destino"},
           "RECIBO_INVALIDO")
    piso = e["examinada"]
    exigir(numero(c["instalada"])<=numero(e["instalada"])<=numero(piso)<numero(versao)
           and numero(piso)[:2]==numero(versao)[:2] and escolher([versao],c,piso)==versao,"VERSAO_INELEGIVEL")
    dados = contexto_adocao(api,c,pr,revisao)
    ponta, base = dados["ponta"], e["pontas"]["destino"]
    api.identidade("fonte")
    antigo, meta = api.baixar(piso)
    exigir(meta==e["release"],"BASE_ALTERADA")
    pacote_completo, release = api.baixar(versao,completo=True)
    novo = {n:pacote_completo["workflows/"+n] for n in instalar.ATUAIS}
    selecao = c["destino"]["componentes"]
    anterior_plano = e["plano"]["destino"]
    exigir(len(set(selecao))==len(selecao) and anterior_plano["componentes"]==
           {n:digest(antigo[n]) for n in selecao},"SELECAO_INCOMPLETA")
    commit = api.api("destino","/git/commits/"+revisao)
    exigir(commit["sha"]==revisao and len(commit["parents"]) in (1,2),"PR_NAO_COMPROVADO")
    pai = commit["parents"][0]["sha"]
    conferir_ancestral(api,base,pai)
    conferir_ancestral(api,revisao,ponta)
    arvores = {sha:api.arvore("destino",sha) for sha in dict.fromkeys((base,pai,revisao,ponta))}
    inicial, final = arvores[base], arvores[ponta]
    exigir(digest(serializar(inicial))==anterior_plano["depois"],"INVENTARIO_ANTERIOR")
    trocas, hashes = planejar(inicial,selecao,antigo,novo)
    exigir(trocas and set(hashes)==set(selecao),"SELECAO_INCOMPLETA")
    auxiliares = {}
    # O workflow legado pode ter sido corrigido manualmente no mesmo PR. Nunca incluí-lo na seleção.
    if publicar_base is not None:
        exigir(numero(publicar_base)<=numero(piso),"VERSAO_AUXILIAR")
        historico, auxiliares["publish.yml"] = api.baixar(publicar_base)
        caminho = instalar.relativo_modelo("publish.yml")
        exigir(inicial.get(caminho)==blobs({caminho:historico["publish.yml"]})[caminho]
               and historico["publish.yml"]!=novo["publish.yml"],"WORKFLOW_ANTERIOR")
        trocas[caminho] = novo["publish.yml"]
    delta = blobs(trocas)
    previsto = inicial | delta
    if final!=previsto:
        previsto |= validar_supervisor(c,api,ponta,inicial,final,pacote_completo)
    exigir(final==previsto,"INVENTARIO_DESTINO")
    sem_trocas = final | {k:inicial[k] for k in trocas}
    if supervisor_base is not None:
        exigir(numero(piso)<=numero(supervisor_base)<numero(versao),"VERSAO_AUXILIAR")
        pacote_pai, auxiliares["supervisor"] = api.baixar(supervisor_base,completo=True)
        antes_pr = inicial | validar_supervisor(c,api,pai,inicial,arvores[pai],pacote_pai)
        exigir(arvores[pai]==antes_pr,"SUPERVISOR_ANTERIOR")
    else:
        exigir(arvores[pai] in (inicial,sem_trocas),"PR_DIVERGENTE")
    exigir(arvores[revisao] in (arvores[pai] | delta,final),"PR_DIVERGENTE")
    plano = dict(base=base,antes=anterior_plano["depois"],depois=digest(serializar(final)),
                 componentes=hashes,alterar=sorted(trocas),workflows=publicar_base is not None)
    prova = dict(dados,versao=versao,diario=origem,selo=e["selo"],politica=politica,par=par,
                 anterior=meta,release=release,plano=plano,auxiliares=auxiliares,
                 inventarios={k:digest(serializar(t)) for k,t in arvores.items()})
    codigo = digest(serializar(prova))
    exigir(aprovacao is None or codigo==aprovacao,"APROVACAO_DIVERGENTE")
    novo_estado = dict(par=par,politica_verificada=politica,pontas={"destino":ponta},plano={"destino":plano},
                       release=release,examinada=versao,instalada=versao,referencias={},resultado="confirmado",
                       adocao=dict(prova,aprovacao=codigo))
    novo_estado["selo"] = selo(novo_estado)
    exigir(contexto_adocao(api,c,pr,revisao)==dados and diario.ponta()==diario.sha,"CONCORRENCIA")
    if repetir:
        exigir(atual==novo_estado,"RECIBO_INVALIDO")
        return dict(resultado="sem alteracoes",repetido=True,aprovacao=codigo)
    if aprovacao is None:
        return dict(resultado="simulacao",aprovacao=codigo,prova=prova)
    diario.adotar(novo_estado)
    exigir(contexto_adocao(api,c,pr,revisao)==dados,"CONCORRENCIA_APOS_CHECKPOINT")
    return dict(resultado="adotado",aprovacao=codigo,diario=diario.sha)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("politica",type=Path)
    p.add_argument("estado",type=Path)
    p.add_argument("--aplicar",action="store_true")
    p.add_argument("--vigiar",action="store_true")
    p.add_argument("--retomar",action="store_true")
    p.add_argument("--diagnostico-gh",action="store_true",help="simular com a sessão local do gh")
    p.add_argument("--estado-github",action="store_true",help="checkpoints em branch exclusiva no Actions privado")
    p.add_argument("--diario-de",choices=LADOS,help="ler o diário remoto do anfitrião com --diagnostico-gh")
    p.add_argument("--atestar",choices=LADOS,help="conferir proteção clássica pelo operador local")
    p.add_argument("--iniciar",action="store_true")
    p.add_argument("--adotar-pr",type=int,help="simular adoção local de PR já integrado no controle privado")
    p.add_argument("--revisao",help="SHA completo da integração do PR")
    p.add_argument("--versao",help="release oficial integrada, sem v")
    p.add_argument("--supervisor-base",help="versão oficial manual do supervisor antes do PR")
    p.add_argument("--publicar-base",help="versão oficial anterior do publish.yml também corrigido pelo PR")
    p.add_argument("--aprovar-adocao",help="SHA-256 da simulação revisada, exige --aplicar")
    args = p.parse_args()
    if any(v is not None for v in (args.adotar_pr,args.revisao,args.versao,args.aprovar_adocao,
                                   args.supervisor_base,args.publicar_base)):
        exigir(args.adotar_pr and args.revisao and args.versao and args.diario_de=="destino"
               and args.aplicar==(args.aprovar_adocao is not None)
               and not (args.atestar or args.diagnostico_gh or args.estado_github or args.vigiar
                        or args.retomar or args.iniciar) and os.getenv("GITHUB_ACTIONS")!="true","ADOCAO_LOCAL")
        c = ler(args.politica.read_bytes())
        validar(c)
        exigir(c.get("pre_migracao") and c["fonte"]==OFICIAL,"PRE_MIGRACAO")
        diario = Diario(c,leitura=True,local="destino")
        resultado = adotar(c,Github(c,diagnostico=True),diario,args.adotar_pr,args.revisao,
                           args.versao,args.aprovar_adocao,supervisor_base=args.supervisor_base,
                           publicar_base=args.publicar_base)
        print(json.dumps(resultado,sort_keys=True))
        return 0
    exigir(not args.diario_de or (args.diagnostico_gh and not args.atestar),"DIAGNOSTICO_LOCAL")
    exigir(not (args.vigiar and (args.estado_github or args.diagnostico_gh)),"MODO_INCOMPATIVEL")
    exigir(not args.diagnostico_gh or os.environ.get("GITHUB_ACTIONS")!="true","DIAGNOSTICO_LOCAL")
    while True:
        c = ler(args.politica.read_bytes())
        if args.atestar:
            exigir(args.diagnostico_gh and not (args.aplicar or args.retomar or args.iniciar or args.estado_github),
                   "ATESTADO_LOCAL")
            c[args.atestar].pop("atestado_linear",None)
            validar(c)
            print(json.dumps(atestar(c,args.atestar),sort_keys=True))
            return 0
        if args.iniciar:
            validar(c)
            exigir(c["ativo"] and not c["pausa"] and args.estado_github and not
                   (args.diagnostico_gh or args.aplicar or args.retomar or args.vigiar),"INICIALIZACAO")
            print("Estado conferido",Diario(c,iniciar=True).branch)
            return 0
        resultado = ciclo(c,args.estado,args.aplicar,args.retomar,args.diagnostico_gh,args.estado_github,args.diario_de)
        if not resultado.get("repetido") or not args.vigiar:
            print(json.dumps(resultado,ensure_ascii=True),flush=True)
        if not args.vigiar:
            return int(resultado["resultado"]=="bloqueado")
        args.retomar = False
        time.sleep(c["intervalo"])


if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception as e:
        sys.exit(str(e) if isinstance(e,Bloqueio) else type(e).__name__)
