
from pathlib import Path
import csv
import hashlib

import torch
from torch.utils.data import Dataset, DataLoader
from PIL import Image

from preprocessing import create_transforms


# ============================================================
# CONFIGURAÇÕES GERAIS
# ============================================================

ROOT_DIR = Path(__file__).resolve().parent

ORIGINAL_DIR = (
    ROOT_DIR
    / "Original Images"
    / "Original Images"
    / "FOLDS"
)

AUGMENTED_DIR = (
    ROOT_DIR
    / "Augmented Images"
    / "Augmented Images"
    / "FOLDS_AUG"
)

MANIFEST_PATH = (
    ROOT_DIR
    / "auditoria_duplicatas"
    / "manifesto_exclusao_treino.csv"
)

CLASS_NAMES = [
    "Chickenpox",
    "Cowpox",
    "Healthy",
    "HFMD",
    "Measles",
    "Monkeypox",
]

CLASS_TO_IDX = {
    class_name: index
    for index, class_name in enumerate(CLASS_NAMES)
}

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


# ============================================================
# HASH SHA-256
# ============================================================

def calculate_sha256(image_path):

    sha256 = hashlib.sha256()

    with open(image_path, "rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):
            sha256.update(chunk)

    return sha256.hexdigest().upper()


# ============================================================
# NORMALIZAÇÃO DE CAMINHOS
# ============================================================

def normalize_path(path):

    return (
        str(path)
        .replace("/", "\\")
        .strip()
        .casefold()
    )


# ============================================================
# LEITURA DO MANIFESTO DE EXCLUSÃO
# ============================================================

def load_exclusion_manifest(fold):

    if not MANIFEST_PATH.exists():

        raise FileNotFoundError(
            f"Manifesto não encontrado: {MANIFEST_PATH}"
        )

    excluded_paths = set()

    with open(
        MANIFEST_PATH,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        required_columns = {
            "Hash",
            "Fold",
            "Tipo",
            "Caminho",
            "Motivo",
        }

        if not required_columns.issubset(
            reader.fieldnames or []
        ):

            raise ValueError(
                "O manifesto não possui todas as colunas esperadas."
            )

        for row in reader:

            if (
                row["Fold"].strip().casefold()
                == fold.casefold()
            ):

                excluded_paths.add(
                    normalize_path(row["Caminho"])
                )

    return excluded_paths


# ============================================================
# LOCALIZAÇÃO DAS IMAGENS
# ============================================================

def collect_images(directory):

    if not directory.exists():

        raise FileNotFoundError(
            f"Diretório não encontrado: {directory}"
        )

    records = []

    for class_name in CLASS_NAMES:

        class_dir = directory / class_name

        if not class_dir.exists():

            raise FileNotFoundError(
                f"Diretório da classe não encontrado: {class_dir}"
            )

        image_paths = sorted(

            path
            for path in class_dir.rglob("*")

            if (
                path.is_file()
                and path.suffix.lower() in IMAGE_EXTENSIONS
            )
        )

        for image_path in image_paths:

            records.append(
                (
                    image_path,
                    CLASS_TO_IDX[class_name]
                )
            )

    return records


# ============================================================
# REMOÇÃO LÓGICA DE DUPLICATAS
# ============================================================

def deduplicate_records(records, hash_cache):

    unique_records = []

    seen_hashes = set()

    removed_count = 0

    for image_path, label in records:

        image_path = Path(image_path)

        image_hash = hash_cache.get(image_path)

        if image_hash is None:

            image_hash = calculate_sha256(image_path)

            hash_cache[image_path] = image_hash

        if image_hash in seen_hashes:

            removed_count += 1
            continue

        seen_hashes.add(image_hash)

        unique_records.append(
            (image_path, label)
        )

    return unique_records, removed_count


# ============================================================
# DATASET PYTORCH
# ============================================================

class ZooScanDataset(Dataset):

    def __init__(self, records, transform=None):

        self.records = records
        self.transform = transform

    def __len__(self):

        return len(self.records)

    def __getitem__(self, index):

        image_path, label = self.records[index]

        try:

            with Image.open(image_path) as image:

                image = image.convert("RGB")

        except Exception as error:

            raise RuntimeError(
                f"Erro ao carregar imagem: {image_path}"
            ) from error

        if self.transform is not None:

            image = self.transform(image)

        return image, label


# ============================================================
# CONSTRUÇÃO DOS DATASETS E DATALOADERS
# ============================================================

def build_dataloaders(
    fold="fold1",
    batch_size=32,
    image_size=224,
    num_workers=0,
):

    """
    Constrói Train, Valid e Test.

    Regras:

    1. Originais definem os três splits.
    2. Imagens aumentadas entram somente no Train.
    3. O manifesto é aplicado ao Train.
    4. Hashes de Valid e Test são protegidos contra
       vazamento para o Train do mesmo fold.
    5. Duplicatas exatas são removidas logicamente.
    6. Cada conjunto recebe sua transformação apropriada.
    7. Nenhum arquivo original é modificado.
    """

    valid_folds = [
        f"fold{i}"
        for i in range(1, 6)
    ]

    if fold not in valid_folds:

        raise ValueError(
            "Fold inválido. Utilize fold1, fold2, fold3, fold4 ou fold5."
        )

    print("\n" + "=" * 60)
    print(f"CONSTRUINDO DATASETS - {fold.upper()}")
    print("=" * 60)

    hash_cache = {}

    # --------------------------------------------------------
    # 1. LOCALIZAR DIRETÓRIOS
    # --------------------------------------------------------

    original_fold_dir = ORIGINAL_DIR / fold

    augmented_fold_dir = (
        AUGMENTED_DIR / f"{fold}_AUG"
    )

    # --------------------------------------------------------
    # 2. CARREGAR IMAGENS ORIGINAIS
    # --------------------------------------------------------

    original_train = collect_images(
        original_fold_dir / "Train"
    )

    valid_records = collect_images(
        original_fold_dir / "Valid"
    )

    test_records = collect_images(
        original_fold_dir / "Test"
    )

    # --------------------------------------------------------
    # 3. CARREGAR IMAGENS AUMENTADAS
    # --------------------------------------------------------

    augmented_train = collect_images(
        augmented_fold_dir / "Train"
    )

    # Originais têm prioridade sobre aumentadas.
    train_candidates = (
        original_train + augmented_train
    )

    # --------------------------------------------------------
    # 4. CARREGAR MANIFESTO
    # --------------------------------------------------------

    excluded_paths = load_exclusion_manifest(fold)

    # --------------------------------------------------------
    # 5. DEDUPLICAR VALID E TEST
    # --------------------------------------------------------

    valid_records, removed_valid = deduplicate_records(
        valid_records,
        hash_cache
    )

    test_records, removed_test = deduplicate_records(
        test_records,
        hash_cache
    )

    # --------------------------------------------------------
    # 6. IDENTIFICAR HASHES PROTEGIDOS
    # --------------------------------------------------------

    evaluation_hashes = set()

    for image_path, _ in valid_records + test_records:

        image_hash = hash_cache.get(image_path)

        if image_hash is None:

            image_hash = calculate_sha256(image_path)

            hash_cache[image_path] = image_hash

        evaluation_hashes.add(image_hash)

    # --------------------------------------------------------
    # 7. FILTRAR TRAIN
    # --------------------------------------------------------

    filtered_train = []

    seen_train_hashes = set()

    removed_by_manifest = 0
    removed_by_leakage = 0
    removed_train_duplicates = 0

    for image_path, label in train_candidates:

        normalized_path = normalize_path(
            image_path.relative_to(ROOT_DIR)
        )

        # Exclusão explícita pelo manifesto.
        if normalized_path in excluded_paths:

            removed_by_manifest += 1
            continue

        image_hash = hash_cache.get(image_path)

        if image_hash is None:

            image_hash = calculate_sha256(image_path)

            hash_cache[image_path] = image_hash

        # Proteger Valid e Test contra cópias no Train.
        if image_hash in evaluation_hashes:

            removed_by_leakage += 1
            continue

        # Deduplicar dentro do próprio Train.
        if image_hash in seen_train_hashes:

            removed_train_duplicates += 1
            continue

        seen_train_hashes.add(image_hash)

        filtered_train.append(
            (image_path, label)
        )

    # --------------------------------------------------------
    # 8. VALIDAR RESULTADOS
    # --------------------------------------------------------

    if not filtered_train:

        raise RuntimeError(
            "O conjunto Train ficou vazio após a curadoria."
        )

    if not valid_records:

        raise RuntimeError(
            "O conjunto Valid está vazio."
        )

    if not test_records:

        raise RuntimeError(
            "O conjunto Test está vazio."
        )

    # --------------------------------------------------------
    # 9. CRIAR TRANSFORMAÇÕES
    # --------------------------------------------------------

    dataset_transforms = create_transforms(
        image_size=image_size
    )

    # --------------------------------------------------------
    # 10. CRIAR DATASETS
    # --------------------------------------------------------

    train_dataset = ZooScanDataset(
        filtered_train,
        dataset_transforms["train"]
    )

    valid_dataset = ZooScanDataset(
        valid_records,
        dataset_transforms["valid"]
    )

    test_dataset = ZooScanDataset(
        test_records,
        dataset_transforms["test"]
    )

    # --------------------------------------------------------
    # 11. CRIAR DATALOADERS
    # --------------------------------------------------------

    pin_memory = torch.cuda.is_available()

    train_loader = DataLoader(
        train_dataset,
        batch_size=batch_size,
        shuffle=True,
        num_workers=num_workers,
        pin_memory=pin_memory,
        drop_last=False
    )

    valid_loader = DataLoader(
        valid_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=pin_memory,
        drop_last=False
    )

    test_loader = DataLoader(
        test_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=pin_memory,
        drop_last=False
    )

    # --------------------------------------------------------
    # 12. RELATÓRIO DA CURADORIA
    # --------------------------------------------------------

    print("\nRESULTADO DA CURADORIA")
    print("-" * 45)

    print(
        f"Train original encontrado: {len(original_train)}"
    )

    print(
        f"Train aumentado encontrado: {len(augmented_train)}"
    )

    print(
        f"Exclusões pelo manifesto: {removed_by_manifest}"
    )

    print(
        f"Exclusões por vazamento: {removed_by_leakage}"
    )

    print(
        f"Duplicatas removidas do Train: {removed_train_duplicates}"
    )

    print(
        f"Duplicatas removidas do Valid: {removed_valid}"
    )

    print(
        f"Duplicatas removidas do Test: {removed_test}"
    )

    print("-" * 45)

    print(
        f"TRAIN FINAL: {len(train_dataset)} imagens"
    )

    print(
        f"VALID FINAL: {len(valid_dataset)} imagens"
    )

    print(
        f"TEST FINAL: {len(test_dataset)} imagens"
    )

    print("-" * 45)

    print(
        f"Classes: {len(CLASS_NAMES)}"
    )

    print(
        f"Resolução: {image_size}x{image_size}"
    )

    print(
        f"Batch size: {batch_size}"
    )

    print(
        f"Dispositivo disponível: "
        f"{'CUDA' if pin_memory else 'CPU'}"
    )

    print("\nDATASETS CONSTRUÍDOS COM SUCESSO!")

    return train_loader, valid_loader, test_loader


# ============================================================
# TESTE DIRETO DO ARQUIVO
# ============================================================

if __name__ == "__main__":

    train_loader, valid_loader, test_loader = (
        build_dataloaders(
            fold="fold1",
            batch_size=8,
            image_size=224,
            num_workers=0
        )
    )

    images, labels = next(iter(train_loader))

    print("\nTESTE DO PRIMEIRO LOTE")
    print("-" * 45)

    print(
        f"Formato das imagens: {tuple(images.shape)}"
    )

    print(
        f"Formato dos rótulos: {tuple(labels.shape)}"
    )

    print(
        f"Rótulos encontrados: {labels.tolist()}"
    )

    print("\nTESTE DO DATASET CONCLUÍDO!")
