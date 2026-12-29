# GuinalzID/mirroring-from-free-to-paid · FT-030 · RCF.md · licença pendente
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instalar
from workflows import mirror as motor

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


def validar(c):
    obrigatorias = {"esquema","ativo","pausa","modo","aprovacao","fonte","origem","destino","intervalo",
                    "canal","instalada","hooks","espera","entrega","incompativel"}
    exigir(obrigatorias <= c.keys() <= obrigatorias | {"fixar","permitir","bloquear"}
           and type(c["esquema"]) is int and c["esquema"] == 1 and c["incompativel"] == "bloquear"
           and c["canal"] == "estavel" and c["modo"] in ("automatico","pr")
           and c["entrega"] in ("controle","replica","publicacao")
           and all(type(c[k]) is bool for k in ("ativo","pausa","aprovacao")), "CONFIGURACAO")
    for k in ("espera","intervalo"):
        exigir(type(c[k]) is int and 60 <= c[k] <= (3600 if k == "espera" else 86400), "PRAZO")
    numero(c["instalada"])
    if "fixar" in c:
        numero(c["fixar"])
    for campo in ("permitir","bloquear"):
        exigir(isinstance(c.get(campo, []),list), "VERSOES")
        for v in c.get(campo, []):
            numero(v)
    for lado in (*LADOS,"fonte"):
        p = c[lado]
        exigir(set(p) == ({"repo","id"} if lado == "fonte" else {"repo","id","branch","componentes"})
               and re.fullmatch(r"[\w-]+/[\w.-]+", p["repo"], re.ASCII)
               and type(p["id"]) is int and p["id"] > 0, "IDENTIDADE")
        if lado in LADOS:
            exigir(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", p["branch"])
                   and isinstance(p["componentes"],list) and "mirror.py" in p["componentes"]
                   and set(p["componentes"]) <= instalar.ATUAIS.keys(), "SELECAO")
    exigir(len({c[k]["id"] for k in (*LADOS,"fonte")}) == 3, "PAR")
    exigir(c["hooks"].keys() <= set(FASES) and "testar" in c["hooks"], "HOOKS")
    for cmd in c["hooks"].values():
        exigir(isinstance(cmd,list) and cmd and all(isinstance(a,str) for a in cmd)
               and Path(cmd[0]).is_absolute() and Path(cmd[0]).is_file(), "COMANDO")


def escolher(lista, c, piso):
    elegiveis = [v for v in lista if numero(v) >= numero(piso)
                 and c.get("fixar",v) == v and v not in c.get("bloquear",[])
                 and ("permitir" not in c or v in c["permitir"])]
    return max(elegiveis, key=numero, default=None)


def pacote(b, v, meta):
    exigir(len(b) == meta["size"] and len(b) <= 2_000_000 and digest(b) == meta["sha256"], "ZIP")
    prefixo = instalar.PRODUTO+"-"+v+"/"
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        legado = numero(v) < (0,0,8)
        nomes = ARQUIVOS - {"atualizar.py"} if legado else ARQUIVOS | {"componentes.json"}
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
    return {n:dados["workflows/"+n] for n in instalar.ATUAIS if "workflows/"+n in dados}


def ambiente():
    return {k:v for k,v in os.environ.items() if k.upper() in ("PATH","SYSTEMROOT","WINDIR","TEMP","TMP","LANG","PATHEXT")}


class Github:
    def __init__(self,c):
        self.c = c

    def api(self, lado, path, corpo=None, binario=False):
        env = ambiente()
        token = os.environ.get("ATUALIZAR_"+lado.upper())
        exigir(token, "CREDENCIAL_"+lado.upper())
        env.update(GH_TOKEN=token, GH_HOST="github.com", GH_PROMPT_DISABLED="1",
                   GH_NO_UPDATE_NOTIFIER="1", GH_NO_EXTENSION_UPDATE_NOTIFIER="1")
        alvo = "graphql" if path == "graphql" else "repos/"+self.c[lado]["repo"]+path
        cmd = ["gh","api","--hostname","github.com",alvo]
        if corpo is not None:
            cmd.extend(["--input","-"])
        if binario:
            cmd.extend(["-H","Accept: application/octet-stream"])
        res = subprocess.run(cmd, input=serializar(corpo) if corpo is not None else b"",
                             env=env, capture_output=True, timeout=60)
        exigir(not res.returncode, "API_"+lado.upper()+"_"+("ESCRITA" if corpo else "LEITURA"))
        return res.stdout if binario else ler(res.stdout)

    def identidade(self, lado):
        info, p = self.api(lado,""), self.c[lado]
        exigir(info["id"] == p["id"] and info["full_name"] == p["repo"] and not info["archived"]
               and not info["fork"] and (lado == "fonte" or
               (info["private"] is True and info["default_branch"] == p["branch"])), "IDENTIDADE_"+lado.upper())

    def releases(self):
        self.identidade("fonte")
        return [r["tag_name"][1:] for r in self.api("fonte","/releases?per_page=100")
                if not r["draft"] and not r["prerelease"] and re.fullmatch("v"+SEMVER,r["tag_name"])]

    def tag(self,v):
        ref = self.api("fonte","/git/ref/tags/v"+v)["object"]
        exigir(ref["type"]=="commit" and re.fullmatch("[a-f0-9]{40}",ref["sha"]), "TAG")
        return ref["sha"]

    def arquivo(self,lado,n,sha):
        item = self.api(lado,"/contents/"+n+"?ref="+sha)
        exigir(item["type"]=="file" and item["path"]==n and item["encoding"]=="base64", "ARQUIVO")
        return base64.b64decode(item["content"].replace("\n",""), validate=True)

    def baixar(self,v):
        tag = self.tag(v)
        rel = self.api("fonte","/releases/tags/v"+v)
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
        return pacote(b,v,item), {"versao":v,"tag":tag,"commit":pai,"zip":digest(b)}

    def ponta(self,lado):
        b = self.api(lado,"/branches/"+self.c[lado]["branch"])
        exigir(b["name"]==self.c[lado]["branch"] and (proposta(self.c) or not b["protected"]),
               "BRANCH_PROTEGIDA_USE_PR")
        return b["commit"]["sha"]

    def arvore(self,lado,sha):
        r = self.api(lado,"/git/trees/"+sha+"?recursive=1")
        exigir(r["truncated"] is False,"ARVORE_INCOMPLETA")
        return {i["path"]:[i["mode"],i["sha"]] for i in r["tree"] if i["type"]!="tree"}

    def commit(self,lado,branch,antes,arquivos,titulo):
        q = """mutation($input:CreateCommitOnBranchInput!){
        createCommitOnBranch(input:$input){commit{oid}}}"""
        dados = dict(branch=dict(repositoryNameWithOwner=self.c[lado]["repo"],branchName=branch),
                     expectedHeadOid=antes,message=dict(headline=titulo),
                     fileChanges={"additions":[dict(path=p,contents=base64.b64encode(b).decode())
                                               for p,b in arquivos.items()]})
        return self.api(lado,"graphql",{"query":q,"variables":{"input":dados}})["data"]["createCommitOnBranch"]["commit"]["oid"]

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


def inventariar(c, api, versao, antigo, novo, bases):
    plano, mudancas = {}, {}
    for lado in LADOS:
        arvore = api.arvore(lado,bases[lado])
        arquivos, hashes = planejar(arvore,c[lado]["componentes"],antigo,novo)
        mudancas[lado] = arquivos
        def resumo(a):
            return digest(serializar(a))
        plano[lado] = dict(base=bases[lado], antes=resumo(arvore), depois=resumo(arvore | blobs(arquivos)),
                           componentes=hashes, alterar=sorted(arquivos), workflows=any(p.endswith(".yml") for p in arquivos))
    bruto = api.arquivo("origem",motor.CONFIG,bases["origem"])
    cfg,nome = motor.configuracao(bruto)
    cfg = dict(cfg,destino=nome)
    exigir(all(cfg[k]==c[k]["repo"] and cfg[k+"_id"]==c[k]["id"] for k in LADOS)
           and motor.branches(cfg)[0] == c["origem"]["branch"], "PAR_DIVERGENTE")
    if c["entrega"] != "controle":
        exigir(motor.habilitada(cfg)==(c["entrega"]=="publicacao"), "ENTREGA_INCOMPATIVEL")
    return plano,mudancas,cfg,bruto


def executar_hook(c,fase,plano,novo):
    if fase not in c["hooks"]:
        return
    with tempfile.TemporaryDirectory() as d:
        pasta = Path(d)
        for n,dados in novo.items():
            (pasta/n).write_bytes(dados)
        # Nenhum segredo ou credencial do supervisor no ambiente do subprocesso.
        r = subprocess.run(c["hooks"][fase], input=serializar(dict(fase=fase,plano=plano)),
                           env=ambiente(),cwd=d,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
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


def reconciliar(c, api, estado, salvar, simular=False, retomar=False):
    validar(c)
    if not c["ativo"] or c["pausa"]:
        return {"resultado":"pausado"}
    politica_base = digest(serializar({k:c[k] for k in (*LADOS,"fonte")}))
    exigir(estado.get("par",politica_base)==politica_base,"ADESAO_DIVERGENTE")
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
    novo, release = api.baixar(v)
    exigir(v!=piso or estado.get("release",release)==release,"RELEASE_ALTERADA")
    if pend:
        exigir(pend["release"]==release,"RELEASE_ALTERADA")
    anterior, origem = (novo,release) if v==piso else api.baixar(piso)
    exigir(estado.get("release",origem)==origem,"BASE_ALTERADA")
    for lado in LADOS:
        api.identidade(lado)
    atuais = {k:api.ponta(k) for k in LADOS}
    bases = pend["bases"] if pend else atuais.copy()
    plano,mudancas,cfg,bruto = inventariar(c,api,v,anterior,novo,bases)
    relatorio = dict(release=release, anterior=piso, plano=plano, modo="pr" if proposta(c) else "automatico",
                     permissoes="contents:write se houver troca, workflows:write se indicado, pull_requests:write para PR",
                     protocolo=1,migracoes=[])
    if simular:
        return dict(relatorio,resultado="simulacao",pendente=bool(pend),pontas=atuais)
    if not any(mudancas.values()) and not pend:
        estado.setdefault("instalada",c["instalada"])
        estado.update(examinada=v,release=release,plano=plano)
        salvar()
        return dict(relatorio,resultado="sem alteracoes")
    if not pend:
        pend = dict(release=release,bases=bases,politica=digest(serializar(c)),aplicados={},testes=[],tentativas=0)
        estado["pendente"] = pend
        salvar()
    pend["tentativas"] = 1 if retomar else pend["tentativas"]+1
    salvar()

    def conferir():
        for lado in LADOS:
            api.identidade(lado)
            exigir(api.ponta(lado)==atuais[lado],"CONCORRENCIA_"+lado.upper())
        exigir(api.tag(v)==release["tag"],"TAG_ALTERADA")

    def verificar(lado,rev):
        exigir(digest(serializar(api.arvore(lado,rev)))==plano[lado]["depois"],"INVENTARIO_"+lado.upper())

    def hook(fase):
        executar_hook(c,fase,relatorio | {"pontas":atuais},novo)
        if fase in c["hooks"]:
            if fase not in pend["testes"]:
                pend["testes"].append(fase)
            salvar()

    for lado in LADOS:
        if atuais[lado]!=bases[lado]:
            verificar(lado,atuais[lado])
            exigir(mudancas[lado] and (pend["aplicados"].get(lado)==atuais[lado]
                   or pend.get("em_curso")==lado), "CONCORRENCIA")
            pend["aplicados"][lado]=atuais[lado]
        else:
            exigir(lado not in pend["aplicados"],"PONTA_RECUOU")
    try:
        for fase in ("pre","migrar","testar"):
            hook(fase)
        for lado in LADOS:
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
        for lado in LADOS:
            verificar(lado,atuais[lado])
        recibo = prova(c,api,cfg,bruto,atuais)
        hook("pos")
        conferir()
    except Exception as erro:
        # Após resposta incerta, reconciliar pelo inventário completo na próxima consulta.
        # Nunca reverter uma ponta que outra pessoa já avançou ou um PR aprovado.
        if isinstance(erro,Bloqueio) and str(erro).startswith("HOOK_") and not proposta(c) and c["entrega"]=="controle":
            for lado in reversed(LADOS):
                if lado in pend["aplicados"]:
                    conferir()
                    restaurar = {instalar.relativo_modelo(n):anterior[n] for n in anterior
                                 if instalar.relativo_modelo(n) in mudancas[lado]}
                    rev = api.commit(lado,c[lado]["branch"],atuais[lado],restaurar,"revert: mirror v"+v)
                    exigir(digest(serializar(api.arvore(lado,rev)))==plano[lado]["antes"],"REVERSAO")
                    atuais[lado]=rev
                    pend["bases"][lado]=rev
                    del pend["aplicados"][lado]
                    pend.pop("em_curso",None)
                    salvar()
        hook("recuperar")
        raise
    estado.update(examinada=v,instalada=v,release=release,plano=plano,pontas=atuais,
                  testes=pend["testes"],recibo=recibo)
    del estado["pendente"]
    salvar()
    return dict(relatorio,resultado="confirmado",pontas=atuais,testes=estado["testes"],recibo=recibo)

def ciclo(c, pasta, aplicar, retomar=False):
    validar(c)
    chave = "-".join(str(i) for i in sorted(c[k]["id"] for k in LADOS))
    caminho = pasta/(chave+".json")
    def carregar():
        return ler(caminho.read_bytes()) if caminho.exists() else {}
    if not aplicar:
        return reconciliar(c,Github(c),carregar(),None,simular=True)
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
        evento = digest(serializar(resultado))
        if evento != estado.get("ultimo"):
            with (pasta/(chave+".jsonl")).open("ab") as log:
                log.write(serializar(dict(instante=int(time.time()),**resultado))+b"\n")
            estado["ultimo"]=evento
            salvar()
            return resultado
        return dict(resultado=resultado["resultado"],repetido=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("politica",type=Path)
    p.add_argument("estado",type=Path)
    p.add_argument("--aplicar",action="store_true")
    p.add_argument("--vigiar",action="store_true")
    p.add_argument("--retomar",action="store_true")
    args = p.parse_args()
    while True:
        c = ler(args.politica.read_bytes())
        resultado = ciclo(c,args.estado,args.aplicar,args.retomar)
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
