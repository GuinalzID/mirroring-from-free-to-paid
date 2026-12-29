# GuinalzID/mirroring-from-free-to-paid · FT-032 · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Gerar os arquivos de confiança no anfitrião privado. Sem efeitos remotos."""
from pathlib import Path
import json
import re
import atualizar as a
import instalar as i

PASTA = i.BASE+"/supervisor/"
FLUXO = ".github/workflows/"+i.PRODUTO+"-atualizar.yml"
AGENTE = ("instalar.py","atualizar.py","consulta.py","workflows/mirror.py")


def montar(caminho, hooks, fonte):
    dados = i.leitura(caminho)
    a.exigir(dados and len(dados)<=64000 and not a.motor.SEGREDO.search(dados),"POLITICA")
    c = a.ler(dados)
    a.validar(c)
    arquivos = {"politica.json":dados.replace(b"\r\n",b"\n")}
    for n in AGENTE:
        arquivos[n] = i.leitura(fonte/n).replace(b"\r\n",b"\n")
    for cmd in c.get("hooks",{}).values():
        a.exigir(len(cmd)>=4 and cmd[:3]==["/usr/bin/python3","-I","-B"] and
                 re.fullmatch(r"@hooks/[A-Za-z0-9_-]+\.py",cmd[3]),"HOOK_SUPERVISOR")
        a.exigir(hooks is not None,"PASTA_HOOKS")
        i.conferir(hooks)
        nome = cmd[3][1:]
        arquivo = i.leitura(hooks/Path(nome).name)
        a.exigir(arquivo and len(arquivo)<=128000 and not a.motor.SEGREDO.search(arquivo),"HOOK")
        arquivos[nome]=arquivo.replace(b"\r\n",b"\n")
    par = str(c["origem"]["id"])+"-"+str(c["destino"]["id"])
    hashes = {k:a.digest(b) for k,b in arquivos.items()}
    fluxo = (fonte/"workflows/atualizar.yml").read_text(encoding="utf-8")
    fluxo = fluxo.replace("@PAR@",par).replace("@MINUTO@",str(int(a.digest(par.encode())[:8],16)%60))
    fluxo = fluxo.replace("@FONTE@", "github.token" if c["fonte"]==a.OFICIAL else "secrets.ATUALIZAR_FONTE")
    fluxo = fluxo.replace("@HASHES@",json.dumps(hashes,sort_keys=True))
    fluxo = fluxo.replace("@ORIGEM@","" if c.get("pre_migracao") else
                          "          ATUALIZAR_ORIGEM: $"+"{{ secrets.ATUALIZAR_ORIGEM }}")
    return {PASTA+n:b for n,b in arquivos.items()} | {FLUXO:fluxo.encode()}


def instalar(raiz,politica,hooks,anterior,aplicar,relatar,politica_anterior=None):
    a.exigir(politica is not None,"POLITICA_AUSENTE")
    atual = montar(politica,hooks,Path(__file__).resolve().parent)
    antigos = montar(politica_anterior or politica,hooks,anterior) if anterior else {}
    if antigos:
        for lado in ("origem","destino","fonte"):
            base = a.ler(antigos[PASTA+"politica.json"])[lado]
            nova = a.ler(atual[PASTA+"politica.json"])[lado]
            a.exigir(all(nova.get(k)==base.get(k) for k in ("id","repo","branch")),"PAR_DIVERGENTE")
    plano = {}
    for n,b in atual.items():
        antes = i.leitura(i.componente(raiz,n))
        if antes==b:
            continue
        if antes is not None and antes!=antigos.get(n):
            raise ValueError("Controle local divergente em "+n)
        if relatar:
            print("Atualizar" if antes is not None else "Criar",n)
        plano[n]=(antes,b)
    if aplicar:
        i.aplicar_plano(raiz,plano,True)
    return list(plano)
