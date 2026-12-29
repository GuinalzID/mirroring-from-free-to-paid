# GuinalzID/mirroring-from-free-to-paid · FT-010 · RCF.md · licença pendente
"""Mesclar somente os arquivos do produto. Sem rede, remoção ou substituição."""
import argparse
import os
from tempfile import NamedTemporaryFile
from pathlib import Path

PRODUTO = "guinalzid-mirroring-from-free-to-paid"
BASE = ".github/guinalzid/mirroring-from-free-to-paid"
MODELOS = ("mirror.py", "mirror-reusable.yml", "push.yml", "publish.yml")


def conferir(caminho):
    if caminho.is_symlink() or caminho.is_junction() or caminho.is_mount():
        raise ValueError(f"Vínculo ou montagem recusada em {caminho}")


def gravar(destino, dados):
    """Publicar o arquivo completo por vínculo exclusivo no mesmo sistema de arquivos."""
    with NamedTemporaryFile(dir=destino.parent, prefix=".guinalzid-", delete=False) as temp:
        nome = Path(temp.name)
        try:
            temp.write(dados)
            temp.flush()
            os.fsync(temp.fileno())
            temp.close()
            os.link(nome, destino)
        finally:
            temp.close()
            nome.unlink(missing_ok=True)


def instalar(raiz, *, envio=False, pages=False, transicao=False, aplicar=False):
    raiz = raiz.absolute()
    if ".." in raiz.parts or not raiz.is_dir() or not (raiz / ".git").exists():
        raise ValueError("Informe a raiz de um repositório Git existente.")
    conferir(raiz)
    if raiz.resolve() != raiz:
        raise ValueError("Use o caminho físico da raiz.")
    modelos = Path(__file__).resolve().parent / "workflows"
    conferir(modelos)
    selecionados = [MODELOS[0]] if envio or pages or not transicao else []
    if transicao:
        selecionados.extend(("transicao.py", "transicao.yml"))
    if envio:
        selecionados.extend(MODELOS[1:3])
    if pages:
        selecionados.append(MODELOS[3])
    criar = {}
    for nome in selecionados:
        relativo = BASE + "/" + nome if nome.endswith(".py") else ".github/workflows/" + PRODUTO + "-" + nome
        fonte = modelos / nome
        conferir(fonte)
        dados = fonte.read_bytes()
        if not dados:
            raise ValueError(f"Modelo vazio em {nome}")
        destino = raiz
        for parte in Path(relativo).parts:
            if destino.exists():
                if not destino.is_dir() or (destino != raiz and (destino / ".git").exists()):
                    raise ValueError(f"Diretório incompatível em {destino}")
                if any(p.name.casefold() == parte.casefold() and p.name != parte for p in destino.iterdir()):
                    raise ValueError(f"Grafia incompatível para {parte} em {destino}")
            destino /= parte
            conferir(destino)
        if destino.exists():
            if not destino.is_file() or destino.stat().st_nlink != 1 or destino.read_bytes() != dados:
                raise ValueError(f"Colisão em {relativo}. Revise a diferença antes de instalar.")
        else:
            criar[destino] = dados
    # Só iniciar depois de verificar o conjunto inteiro. A criação exclusiva evita sobrescritas.
    if aplicar:
        for destino, dados in criar.items():
            destino.parent.mkdir(parents=True, exist_ok=True)
            for pasta in destino.parents:
                conferir(pasta)
                if pasta == raiz:
                    break
            gravar(destino, dados)
    return [p.relative_to(raiz).as_posix() for p in criar]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    parser.add_argument("--envio", action="store_true", help="incluir os modelos de push e envio")
    parser.add_argument("--pages", action="store_true", help="incluir o modelo opcional do Pages")
    parser.add_argument("--transicao", action="store_true", help="pré-publicação isolada no destino")
    parser.add_argument("--aplicar", action="store_true", help="criar os ausentes após a conferência")
    args = parser.parse_args()
    try:
        novos = instalar(**vars(args))
    except (ValueError, OSError) as erro:
        parser.exit(1, f"Instalação interrompida. {erro}\n")
    for item in novos:
        print("Criado" if args.aplicar else "Criar", item)
    print(len(novos), "arquivo(s).", "Aplicado." if args.aplicar else "Simulação sem escrita.")
