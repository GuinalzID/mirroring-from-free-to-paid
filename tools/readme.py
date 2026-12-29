# GuinalzID/mirroring-from-free-to-paid · FT-044 · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Manter o README da biblioteca. Não é instalado nos consumidores."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from workflows import mirror

INICIO = "<!-- limites:inicio -->"
FIM = "<!-- limites:fim -->"
GUIA = RAIZ / "README.md"


def fontes(raiz):
    # O release incrementa a versão do manifesto sem mudar o comportamento.
    arquivos = {p for p in raiz.glob("*.py") if not p.name.startswith("test_")}
    arquivos.update([raiz/"LICENSE", raiz/"package.json"])
    for pasta in ("workflows", ".github/workflows", ".ia.rules/hooks"):
        arquivos.update(p for p in (raiz/pasta).rglob("*") if p.is_file()
                        and "__pycache__" not in p.parts)
    for p in sorted(arquivos, key=lambda p: p.relative_to(raiz).as_posix()):
        dados = p.read_bytes().replace(b"\r\n", b"\n")
        if p.name == "package.json":
            meta = json.loads(dados)
            meta.pop("version", None)
            dados = json.dumps(meta, sort_keys=True).encode()
        yield p.relative_to(raiz).as_posix(), hashlib.sha256(dados).hexdigest()


def assinatura(raiz):
    return hashlib.sha256(json.dumps(list(fontes(raiz))).encode()).hexdigest()


def tabela():
    linhas = ["| Política | Perfis | Arquivos | Por arquivo | Total |",
              "| --- | --- | ---: | ---: | ---: |"]
    for nome, (quantidade, item, total) in mirror.LIMITES.items():
        perfis = []
        for perfil in ("pages", "projeto", "artefatos"):
            try:
                mirror.limites(perfil, nome)
            except ValueError:
                continue
            perfis.append(f"`{perfil}`")
        linhas.append(f"| `{nome}` | {', '.join(perfis)} | {quantidade} | "
                      f"{item / 1_000_000:g} MB | {total / 1_000_000:g} MB |")
    return "\n".join(linhas)


def sincronizar(texto, raiz=RAIZ):
    if texto.count(INICIO) != 1 or texto.count(FIM) != 1 or texto.index(INICIO) >= texto.index(FIM):
        raise ValueError("Confira os delimitadores da tabela de limites.")
    antes, resto = texto.split(INICIO)
    _, depois = resto.split(FIM)
    return f"{antes}{INICIO}\n<!-- produto: {assinatura(raiz)} -->\n\n{tabela()}\n\n{FIM}{depois}"


def visivel(texto):
    sem_comentarios = re.sub(r"<!--.*?-->", "", texto, flags=re.S)
    sem_versoes = re.sub(r"v?\d+\.\d+\.\d+", "versao", sem_comentarios)
    return re.findall(r"\w+", sem_versoes.casefold())


def validar_mudanca(antes, atual):
    def marca(documento):
        return re.findall(r"<!-- produto: ([0-9a-f]{64}) -->", documento)
    if marca(antes) != marca(atual) and visivel(antes) == visivel(atual):
        raise ValueError("Produto alterado. Atualize a explicação ou o exemplo afetado no README.")


def validar_links(texto):
    for link in re.findall(r"\]\(([^)\s]+)\)", texto):
        if link.startswith("https://"):
            continue
        caminho, _, ancora = unquote(link).partition("#")
        arquivo = (RAIZ/caminho).resolve() if caminho else GUIA
        if not arquivo.is_relative_to(RAIZ) or not arquivo.is_file():
            raise ValueError(f"Link local inválido: {link}")
        if ancora:
            doc = arquivo.read_text(encoding="utf-8") if caminho else texto
            titulos = re.findall(r"^#{1,6} (.+)$", doc, re.M)
            if ancora not in [re.sub(r"[^\w -]", "", t.lower()).replace(" ", "-") for t in titulos]:
                raise ValueError(f"Seção ausente: {link}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--atualizar", action="store_true", help="gerar a tabela e registrar o estado do produto")
    parser.add_argument("--base", help="SHA anterior ao push ou base do PR para conferir o texto visível")
    args = parser.parse_args()
    if GUIA.is_symlink() or GUIA.stat().st_nlink != 1:
        raise ValueError("O README deve ser um arquivo regular sem vínculos.")
    texto = GUIA.read_text(encoding="utf-8")
    esperado = sincronizar(texto)
    if texto != esperado and not args.atualizar:
        raise ValueError("README desatualizado. Revise o guia e rode python -I -B tools/readme.py --atualizar")
    validar_links(esperado)
    if args.base and args.base != "0"*40:
        if not re.fullmatch("[0-9a-f]{40}", args.base):
            raise ValueError("SHA de comparação inválido.")
        antes = subprocess.check_output(["git","show",args.base+":README.md"],cwd=RAIZ).decode("utf-8")
        validar_mudanca(antes,esperado)
    if texto != esperado:
        GUIA.write_text(esperado,encoding="utf-8",newline="\n")
        print("Tabela e assinatura atualizadas. Confira o diff e revise o texto.")
    else:
        print("README conferido.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError,OSError,subprocess.CalledProcessError) as erro:
        sys.exit(str(erro))
