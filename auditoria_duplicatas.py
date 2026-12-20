
from pathlib import Path
from collections import defaultdict
import hashlib
import csv


# ==========================================================
# CONFIGURAÇÕES
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent

# Somente as bases organizadas.
# As pastas de coleta externas ficam de fora.
PASTAS_ANALISADAS = [
    "Monkeypox",
    "Healthy",
    "Esporotricose",
    "Leish",
    "Others"
]

EXTENSOES_IMAGEM = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".gif",
    ".bmp"
}

ARQUIVO_RELATORIO = BASE_DIR / "relatorio_duplicatas.csv"


# ==========================================================
# FUNÇÕES
# ==========================================================

def calcular_md5(caminho):
    """Calcula o MD5 de um arquivo em blocos."""

    hash_md5 = hashlib.md5()

    with open(caminho, "rb") as arquivo:
        for bloco in iter(
            lambda: arquivo.read(1024 * 1024), b""
        ):
            hash_md5.update(bloco)

    return hash_md5.hexdigest()


def localizar_imagens():
    """Localiza imagens nas cinco bases e subpastas."""

    imagens = []
    erros = []

    for nome_pasta in PASTAS_ANALISADAS:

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
                tamanho = arquivo.stat().st_size
                md5 = calcular_md5(arquivo)

                imagens.append({
                    "arquivo": arquivo.name,
                    "caminho": str(
                        arquivo.relative_to(BASE_DIR)
                    ),
                    "classe": nome_pasta,
                    "extensao": arquivo.suffix.lower(),
                    "tamanho_bytes": tamanho,
                    "md5": md5
                })

            except (OSError, PermissionError) as erro:
                erros.append({
                    "arquivo": str(arquivo),
                    "erro": str(erro)
                })

    return imagens, erros


def identificar_duplicatas(imagens):
    """Agrupa arquivos que possuem exatamente o mesmo MD5."""

    grupos = defaultdict(list)

    for imagem in imagens:
        grupos[imagem["md5"]].append(imagem)

    duplicatas = {
        md5: arquivos
        for md5, arquivos in grupos.items()
        if len(arquivos) > 1
    }

    return duplicatas


def gerar_relatorio(duplicatas):
    """Gera um CSV com todos os arquivos duplicados."""

    campos = [
        "grupo_duplicata",
        "tipo_duplicata",
        "quantidade_no_grupo",
        "classes_envolvidas",
        "arquivo",
        "caminho",
        "extensao",
        "tamanho_bytes",
        "md5",
        "caminhos_do_grupo"
    ]

    with open(
        ARQUIVO_RELATORIO,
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

        for numero, (md5, arquivos) in enumerate(
            sorted(duplicatas.items()),
            start=1
        ):

            grupo_id = f"DUP-{numero:04d}"

            classes = sorted({
                imagem["classe"]
                for imagem in arquivos
            })

            if len(classes) > 1:
                tipo = "Entre classes"
            else:
                tipo = "Dentro da mesma classe"

            caminhos = " | ".join(
                imagem["caminho"]
                for imagem in arquivos
            )

            for imagem in arquivos:

                escritor.writerow({
                    "grupo_duplicata": grupo_id,
                    "tipo_duplicata": tipo,
                    "quantidade_no_grupo": len(arquivos),
                    "classes_envolvidas": " | ".join(classes),
                    "arquivo": imagem["arquivo"],
                    "caminho": imagem["caminho"],
                    "extensao": imagem["extensao"],
                    "tamanho_bytes": imagem["tamanho_bytes"],
                    "md5": md5,
                    "caminhos_do_grupo": caminhos
                })


def exibir_resumo(imagens, duplicatas, erros):
    """Exibe os resultados da auditoria."""

    grupos_mesma_classe = 0
    grupos_entre_classes = 0
    arquivos_duplicados = 0

    for arquivos in duplicatas.values():

        arquivos_duplicados += len(arquivos)

        classes = {
            imagem["classe"]
            for imagem in arquivos
        }

        if len(classes) > 1:
            grupos_entre_classes += 1
        else:
            grupos_mesma_classe += 1

    print("\n")
    print("=" * 55)
    print("       AUDITORIA DE DUPLICATAS - ZOOSCAN")
    print("=" * 55)

    print(f"\nImagens analisadas: {len(imagens)}")

    print(f"Grupos de duplicatas: {len(duplicatas)}")

    print(
        f"Arquivos envolvidos em duplicatas: "
        f"{arquivos_duplicados}"
    )

    print(
        f"Grupos dentro da mesma classe: "
        f"{grupos_mesma_classe}"
    )

    print(
        f"Grupos entre classes diferentes: "
        f"{grupos_entre_classes}"
    )

    print(f"Arquivos com erro de leitura: {len(erros)}")

    print("\nBases analisadas:")

    for pasta in PASTAS_ANALISADAS:
        quantidade = sum(
            1 for imagem in imagens
            if imagem["classe"] == pasta
        )

        print(f"  {pasta}: {quantidade}")

    print("\nRelatório:", ARQUIVO_RELATORIO.name)

    print("=" * 55)


# ==========================================================
# EXECUÇÃO PRINCIPAL
# ==========================================================

if __name__ == "__main__":

    print("Iniciando auditoria de duplicatas...")
    print("Nenhum arquivo será alterado.")

    imagens, erros = localizar_imagens()

    duplicatas = identificar_duplicatas(imagens)

    gerar_relatorio(duplicatas)

    exibir_resumo(imagens, duplicatas, erros)

    if erros:
        print("\nArquivos que não puderam ser analisados:")

        for erro in erros:
            print(f"{erro['arquivo']} -> {erro['erro']}")
