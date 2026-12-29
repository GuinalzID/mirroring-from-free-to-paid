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


def _modelos(caminho, hooks, fonte):
    """Renderizar os mesmos bytes para comparar a instalação com a distribuição confiável."""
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
    fluxo = (fonte/"workflows/atualizar.yml").read_text(encoding="utf-8")
    return renderizar(c,arquivos,fluxo)


def renderizar(c,arquivos,fluxo):
    """Produzir o mesmo inventário de instalação e de conferência de adoção."""
    par = str(c["origem"]["id"])+"-"+str(c["destino"]["id"])
    hashes = {k:a.digest(b) for k,b in arquivos.items()}
    minuto = str(int(a.digest(par.encode())[:8],16)%60)
    fluxo = fluxo.replace("@PAR@",par).replace("@MINUTO@",minuto)
    fluxo = fluxo.replace("@FONTE@", "github.token" if c["fonte"]==a.OFICIAL else "secrets.ATUALIZAR_FONTE")
    fluxo = fluxo.replace("@HASHES@",json.dumps(hashes,sort_keys=True))
    fluxo = fluxo.replace("@ORIGEM@","" if c.get("pre_migracao") else
                          "          ATUALIZAR_ORIGEM: $"+"{{ secrets.ATUALIZAR_ORIGEM }}")
    chave = "  # @AGENDA@\n"
    if chave in fluxo:
        a.exigir(fluxo.count(chave)==1,"MODELO_AGENDA")
        cron = f"  schedule:\n    - cron: '{minuto} * * * *'\n"
        modelos = {"manual":fluxo.replace(chave,"").encode(),
                   "horaria":fluxo.replace(chave,cron).encode()}
    else:
        # Até a v0.0.12 o cron era obrigatório. Reconhecê-lo não prova adesão.
        modelos = {"legada":fluxo.encode()}
    return {PASTA+n:b for n,b in arquivos.items()}, modelos


def montar(caminho, hooks, fonte, agenda=None):
    arquivos, modelos = _modelos(caminho,hooks,fonte)
    modo = agenda if agenda is not None else ("legada" if "legada" in modelos else "manual")
    a.exigir(modo in modelos,"AGENDA_INVALIDA")
    return arquivos | {FLUXO:modelos[modo]}


def instalar(raiz,politica,hooks,anterior,aplicar,relatar,politica_anterior=None,agenda=None):
    a.exigir(politica is not None,"POLITICA_AUSENTE")
    atual, modelos = _modelos(politica,hooks,Path(__file__).resolve().parent)
    antigos, anteriores = _modelos(politica_anterior or politica,hooks,anterior) if anterior else ({},{})
    a.exigir(agenda in (None,"manual","horaria"),"AGENDA_INVALIDA")
    existente = i.leitura(i.componente(raiz,FLUXO))
    if existente is not None:
        # Aceitar apenas um YAML integralmente reproduzível, inclusive em reconfiguração.
        modo = next((m for opcoes in (modelos,anteriores) for m,b in opcoes.items() if b==existente),None)
        if modo is None:
            raise ValueError("Controle local divergente em "+FLUXO)
        if agenda is None and modo=="horaria":
            agenda = modo
    agenda = agenda or "manual"
    atual[FLUXO] = modelos[agenda]
    if relatar:
        print("Agenda do supervisor",agenda)
    if antigos:
        for lado in ("origem","destino","fonte"):
            base = a.ler(antigos[PASTA+"politica.json"])[lado]
            nova = a.ler(atual[PASTA+"politica.json"])[lado]
            a.exigir(all(nova.get(k)==base.get(k) for k in ("id","repo","branch")),"PAR_DIVERGENTE")
    antigos[FLUXO] = existente
    plano = {}
    for n,b in atual.items():
        antes = i.leitura(i.componente(raiz,n))
        if n==FLUXO and antes!=existente:
            raise ValueError("Controle alterado durante a instalação")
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
