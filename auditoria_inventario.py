
from pathlib import Path
import hashlib
import csv
from collections import Counter

# Diretório principal do projeto
BASE_DIR = Path(__file__).resolve().parent

# Classes principais e coleção auxiliar
PASTAS = {
    "Monkeypox": "classe",
    "Healthy": "classe",
    "Esporotricose": "classe",
    "Leish": "classe",
    "Others": "auxiliar"
}

EXTENSOES_IMAGEM = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"
}

ARQUIVO_SAIDA = BASE_DIR / "inventario_atual.csv"


def calcular_md5(caminho):
    """Calcula o hash MD5 de um arquivo."""
    hash_md5 = hashlib.md5()

    with open(caminho, "rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
            hash_md5.update(bloco)

    return hash_md5.hexdigest()


def gerar_inventario():
    registros = []

    for nome_pasta, tipo in PASTAS.items():
        pasta = BASE_DIR / nome_pasta

        if not pasta.exists():
            print(f"[AVISO] Pasta não encontrada: {nome_pasta}")
            continue

        for arquivo in pasta.rglob("*"):

            if not arquivo.is_file():
                continue

            if arquivo.suffix.lower() not in EXTENSOES_IMAGEM:
                continue

            try:
                registro = {
                    "arquivo": arquivo.name,
                    "caminho_relativo": str(
                        arquivo.relative_to(BASE_DIR)
                    ),
                    "classe_atual": nome_pasta,
                    "tipo_colecao": tipo,
                    "extensao": arquivo.suffix.lower(),
                    "tamanho_bytes": arquivo.stat().st_size,
                    "md5": calcular_md5(arquivo)
                }

                registros.append(registro)

            except (OSError, PermissionError) as erro:
                print(f"[ERRO] {arquivo}: {erro}")

    campos = [
        "arquivo",
        "caminho_relativo",
        "classe_atual",
        "tipo_colecao",
        "extensao",
        "tamanho_bytes",
        "md5"
    ]

    with open(
        ARQUIVO_SAIDA,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as arquivo_csv:

        escritor = csv.DictWriter(
            arquivo_csv,
            fieldnames=campos,
            delimiter=";"
        )

        escritor.writeheader()
        escritor.writerows(registros)

    return registros


def exibir_resumo(registros):
    contagem = Counter(
        registro["classe_atual"]
        for registro in registros
    )

    hashes = Counter(
        registro["md5"]
        for registro in registros
    )

    duplicatas = sum(
        quantidade - 1
        for quantidade in hashes.values()
        if quantidade > 1
    )

    print("\n========== INVENTÁRIO ZOOSCAN ==========")

    for pasta in PASTAS:
        print(f"{pasta}: {contagem.get(pasta, 0)} imagens")

    print("----------------------------------------")
    print(f"Total de imagens: {len(registros)}")
    print(f"Arquivos com hash repetido além da primeira cópia: {duplicatas}")
    print(f"Relatório salvo em: {ARQUIVO_SAIDA.name}")
    print("========================================")


if __name__ == "__main__":
    inventario = gerar_inventario()
    exibir_resumo(inventario)
