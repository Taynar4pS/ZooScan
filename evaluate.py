
from pathlib import Path

import torch
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score
)

from dataset import build_dataloaders
from model import build_model, get_device, CLASS_NAMES


# =========================================================
# CONFIGURAÇÕES
# =========================================================

ROOT_DIR = Path(__file__).resolve().parent

CHECKPOINT_DIR = ROOT_DIR / "checkpoints"
RESULTS_DIR = ROOT_DIR / "results"

FOLD = "fold1"

BATCH_SIZE = 8
IMAGE_SIZE = 224
NUM_WORKERS = 0

CHECKPOINT_PATH = (
    CHECKPOINT_DIR / f"resnet18_{FOLD}_best.pth"
)


# =========================================================
# CARREGAR MODELO TREINADO
# =========================================================

def load_trained_model(device):

    if not CHECKPOINT_PATH.exists():
        raise FileNotFoundError(
            f"Checkpoint não encontrado: {CHECKPOINT_PATH}"
        )

    print("\nCarregando checkpoint...")

    checkpoint = torch.load(
        CHECKPOINT_PATH,
        map_location=device,
        weights_only=True
    )

    model = build_model(
        num_classes=len(CLASS_NAMES),
        pretrained=False,
        freeze_backbone=False
    )

    model.load_state_dict(
        checkpoint["model_state_dict"]
    )

    model = model.to(device)
    model.eval()

    print("Modelo carregado com sucesso!")
    print(f"Época do melhor modelo: {checkpoint['epoch']}")
    print(f"Validation Loss: {checkpoint['valid_loss']:.4f}")

    return model, checkpoint


# =========================================================
# REALIZAR PREDIÇÕES
# =========================================================

def predict(model, dataloader, device):

    all_labels = []
    all_predictions = []
    all_probabilities = []

    model.eval()

    with torch.no_grad():

        for images, labels in dataloader:

            images = images.to(device)

            outputs = model(images)

            probabilities = torch.softmax(
                outputs,
                dim=1
            )

            predictions = torch.argmax(
                probabilities,
                dim=1
            )

            all_labels.extend(
                labels.numpy()
            )

            all_predictions.extend(
                predictions.cpu().numpy()
            )

            all_probabilities.extend(
                probabilities.cpu().numpy()
            )

    return (
        np.array(all_labels),
        np.array(all_predictions),
        np.array(all_probabilities)
    )


# =========================================================
# CALCULAR MÉTRICAS
# =========================================================

def calculate_metrics(real, predicted):

    return {
        "accuracy": accuracy_score(real, predicted),
        "precision_macro": precision_score(
            real,
            predicted,
            average="macro",
            zero_division=0
        ),
        "recall_macro": recall_score(
            real,
            predicted,
            average="macro",
            zero_division=0
        ),
        "f1_macro": f1_score(
            real,
            predicted,
            average="macro",
            zero_division=0
        ),
        "f1_weighted": f1_score(
            real,
            predicted,
            average="weighted",
            zero_division=0
        )
    }


# =========================================================
# RELATÓRIO POR CLASSE
# =========================================================

def generate_classification_report(real, predicted):

    report = classification_report(
        real,
        predicted,
        labels=list(range(len(CLASS_NAMES))),
        target_names=CLASS_NAMES,
        output_dict=True,
        zero_division=0
    )

    dataframe = pd.DataFrame(report).transpose()

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (
        RESULTS_DIR /
        f"relatorio_classificacao_{FOLD}.csv"
    )

    dataframe.to_csv(
        output_path,
        encoding="utf-8-sig"
    )

    print("\nRELATÓRIO POR CLASSE")
    print("-" * 60)

    print(
        classification_report(
            real,
            predicted,
            labels=list(range(len(CLASS_NAMES))),
            target_names=CLASS_NAMES,
            zero_division=0
        )
    )

    print(f"Relatório salvo em: {output_path}")


# =========================================================
# MATRIZ DE CONFUSÃO
# =========================================================

def generate_confusion_matrix(real, predicted):

    matrix = confusion_matrix(
        real,
        predicted,
        labels=list(range(len(CLASS_NAMES)))
    )

    dataframe = pd.DataFrame(
        matrix,
        index=CLASS_NAMES,
        columns=CLASS_NAMES
    )

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    csv_path = (
        RESULTS_DIR /
        f"matriz_confusao_{FOLD}.csv"
    )

    dataframe.to_csv(
        csv_path,
        encoding="utf-8-sig"
    )

    plt.figure(figsize=(10, 8))

    plt.imshow(
        matrix,
        interpolation="nearest"
    )

    plt.title("Matriz de Confusão - ZooScan")
    plt.colorbar()

    positions = np.arange(len(CLASS_NAMES))

    plt.xticks(
        positions,
        CLASS_NAMES,
        rotation=45,
        ha="right"
    )

    plt.yticks(
        positions,
        CLASS_NAMES
    )

    plt.xlabel("Classe Predita")
    plt.ylabel("Classe Real")

    for row in range(matrix.shape[0]):

        for column in range(matrix.shape[1]):

            plt.text(
                column,
                row,
                str(matrix[row, column]),
                ha="center",
                va="center"
            )

    plt.tight_layout()

    image_path = (
        RESULTS_DIR /
        f"matriz_confusao_{FOLD}.png"
    )

    plt.savefig(
        image_path,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close()

    print(f"Matriz salva em: {csv_path}")
    print(f"Gráfico salvo em: {image_path}")


# =========================================================
# SALVAR MÉTRICAS GERAIS
# =========================================================

def save_metrics(metrics, checkpoint):

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    results = {
        "fold": FOLD,
        "epoch": checkpoint["epoch"],
        "valid_loss": checkpoint["valid_loss"],
        "valid_accuracy": checkpoint["valid_accuracy"],
        "valid_f1_macro": checkpoint["valid_f1_macro"],
        **metrics
    }

    dataframe = pd.DataFrame([results])

    output_path = (
        RESULTS_DIR /
        f"metricas_gerais_{FOLD}.csv"
    )

    dataframe.to_csv(
        output_path,
        index=False,
        encoding="utf-8-sig"
    )

    print(f"\nMétricas gerais salvas em: {output_path}")


# =========================================================
# FUNÇÃO PRINCIPAL
# =========================================================

def main():

    print("=" * 60)
    print("AVALIAÇÃO DO ZOOSCAN")
    print("=" * 60)

    device = get_device()

    print(f"\nDispositivo: {device}")
    print(f"Fold: {FOLD}")

    # -----------------------------------------------------
    # CARREGAR DATASET
    # -----------------------------------------------------

    print("\nCarregando conjunto de teste...")

    _, _, test_loader = build_dataloaders(
        fold=FOLD,
        batch_size=BATCH_SIZE,
        image_size=IMAGE_SIZE,
        num_workers=NUM_WORKERS
    )

    print(
        f"Imagens de teste: {len(test_loader.dataset)}"
    )

    # -----------------------------------------------------
    # CARREGAR MODELO
    # -----------------------------------------------------

    model, checkpoint = load_trained_model(device)

    # -----------------------------------------------------
    # PREDIÇÕES
    # -----------------------------------------------------

    print("\nExecutando avaliação...")

    real, predicted, probabilities = predict(
        model,
        test_loader,
        device
    )

    # -----------------------------------------------------
    # MÉTRICAS
    # -----------------------------------------------------

    metrics = calculate_metrics(
        real,
        predicted
    )

    print("\nRESULTADOS GERAIS")
    print("-" * 60)

    for name, value in metrics.items():

        print(f"{name}: {value:.4f}")

    # -----------------------------------------------------
    # RELATÓRIOS
    # -----------------------------------------------------

    generate_classification_report(
        real,
        predicted
    )

    generate_confusion_matrix(
        real,
        predicted
    )

    save_metrics(
        metrics,
        checkpoint
    )

    # -----------------------------------------------------
    # SALVAR PREDIÇÕES E PROBABILIDADES
    # -----------------------------------------------------

    prediction_data = {
        "classe_real": [
            CLASS_NAMES[index] for index in real
        ],
        "classe_predita": [
            CLASS_NAMES[index] for index in predicted
        ]
    }

    for index, class_name in enumerate(CLASS_NAMES):

        prediction_data[
            f"probabilidade_{class_name}"
        ] = probabilities[:, index]

    predictions_df = pd.DataFrame(
        prediction_data
    )

    predictions_path = (
        RESULTS_DIR /
        f"predicoes_{FOLD}.csv"
    )

    predictions_df.to_csv(
        predictions_path,
        index=False,
        encoding="utf-8-sig"
    )

    print(f"\nPredições salvas em: {predictions_path}")

    print("\n" + "=" * 60)
    print("AVALIAÇÃO CONCLUÍDA")
    print("=" * 60)


# =========================================================
# EXECUÇÃO
# =========================================================

if __name__ == "__main__":

    main()
