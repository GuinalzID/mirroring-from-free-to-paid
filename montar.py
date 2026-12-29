# GuinalzID/mirroring-from-free-to-paid · FT-010 · montagem pelo hook de release
from io import BytesIO
from pathlib import Path
import hashlib
import json
import re
import sys
from zipfile import ZipFile, ZipInfo


def montar(versao):
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[\w.-]+)?", versao):
        raise ValueError("Versão inválida")
    raiz = Path(__file__).resolve().parent
    nomes = ("instalar.py", "atualizar.py", "workflows/mirror.py", "workflows/push.yml",
             "workflows/mirror-reusable.yml", "workflows/publish.yml",
             "workflows/transicao.py", "workflows/transicao.yml")
    if versao != "0.0.8":
        nomes += ("adesao.py","consulta.py","workflows/atualizar.yml")
    pasta = "guinalzid-mirroring-from-free-to-paid-" + versao + "/"
    pacote = BytesIO()
    contrato = dict(esquema=1, protocolo=1, versao=versao, arquivos={})
    with ZipFile(pacote, "w") as z:
        for nome in nomes:
            arquivo = raiz / nome
            if arquivo.is_symlink() or not arquivo.is_file() or not arquivo.stat().st_size:
                raise ValueError(nome)
            item = ZipInfo(pasta + nome)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            dados = arquivo.read_bytes().replace(b"\r\n", b"\n")
            contrato["arquivos"][nome] = dict(bytes=len(dados), sha256=hashlib.sha256(dados).hexdigest())
            z.writestr(item, dados)
        item = ZipInfo(pasta+"componentes.json")
        item.create_system = 3
        item.external_attr = 0o100644 << 16
        z.writestr(item,json.dumps(contrato,sort_keys=True).encode())
    return pacote.getvalue()


if __name__ == "__main__":
    sys.stdout.buffer.write(montar(sys.argv[1]))
