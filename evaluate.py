import argparse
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

BATCH_SIZE = 8
IMAGE_SIZE = 224
NUM_WORKERS = 0


# =========================================================
# ARGUMENTOS DA LINHA DE COMANDO
# =========================================================
# Exemplos:
#   python evaluate.py                         (exp3, fold1)
#   python evaluate.py --experiment exp2       (compara com o exp2)
#   python evaluate.py --checkpoint checkpoints\resnet18_fold1_best.pth

def parse_args():

    parser = argparse.ArgumentParser(
        description="Avaliação do ZooScan no conjunto de teste"
    )

    parser.add_argument(
        "--experiment",
        default="exp3",
        help="Nome do experimento (exp2, exp3, ...)"
    )

    parser.add_argument(
        "--fold",
        default="fold1",
        help="Fold avaliado (fold1 até fold5)"
    )

    parser.add_argument(
        "--checkpoint",
        default=None,
        help="Caminho de um checkpoint específico (opcional)"
    )

    return parser.parse_args()


# =========================================================
# CARREGAR MODELO TREINADO
# =========================================================

def load_trained_model(checkpoint_path, device):

    if not checkpoint_path.exists():
        raise FileNotFoundError(
            f"Checkpoint não encontrado: {checkpoint_path}"
        )

    print("\nCarregando checkpoint...")
    print(f"Arquivo: {checkpoint_path}")

    checkpoint = torch.load(
        checkpoint_path,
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
    print(f"Experimento do checkpoint: {checkpoint.get('experiment', 'não informado')}")
    print(f"Época do melhor modelo: {checkpoint.get('epoch', 'não informada')}")

    valid_loss = checkpoint.get("valid_loss")
    valid_accuracy = checkpoint.get("valid_accuracy")

    if valid_loss is not None:
        print(f"Validation Loss: {valid_loss:.4f}")

    if valid_accuracy is not None:
        print(f"Validation Accuracy: {valid_accuracy:.4f}")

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

def generate_classification_report(real, predicted, suffix):

    label_ids = list(range(len(CLASS_NAMES)))

    report = classification_report(
        real,
        predicted,
        labels=label_ids,
        target_names=CLASS_NAMES,
        output_dict=True,
        zero_division=0
    )

    dataframe = pd.DataFrame(report).transpose()

    output_path = (
        RESULTS_DIR /
        f"relatorio_classificacao_{suffix}.csv"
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
            labels=label_ids,
            target_names=CLASS_NAMES,
            zero_division=0
        )
    )

    print(f"Relatório salvo em: {output_path}")


# =========================================================
# MATRIZ DE CONFUSÃO
# =========================================================

def generate_confusion_matrix(real, predicted, suffix):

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

    dataframe.index.name = "Classe real"

    csv_path = (
        RESULTS_DIR /
        f"matriz_confusao_{suffix}.csv"
    )

    dataframe.to_csv(
        csv_path,
        encoding="utf-8-sig"
    )

    print("\nMATRIZ DE CONFUSÃO (linhas = real, colunas = predito)")
    print("-" * 60)
    print(dataframe)

    plt.figure(figsize=(10, 8))

    plt.imshow(
        matrix,
        interpolation="nearest"
    )

    plt.title(f"Matriz de Confusão - ZooScan ({suffix})")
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

    threshold = matrix.max() / 2 if matrix.size else 0

    for row in range(matrix.shape[0]):

        for column in range(matrix.shape[1]):

            plt.text(
                column,
                row,
                str(matrix[row, column]),
                ha="center",
                va="center",
                color="white" if matrix[row, column] > threshold else "black"
            )

    plt.tight_layout()

    image_path = (
        RESULTS_DIR /
        f"matriz_confusao_{suffix}.png"
    )

    plt.savefig(
        image_path,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close()

    print(f"\nMatriz salva em: {csv_path}")
    print(f"Gráfico salvo em: {image_path}")


# =========================================================
# SALVAR MÉTRICAS GERAIS
# =========================================================

def save_metrics(metrics, checkpoint, fold, experiment, suffix):

    results = {
        "experiment": experiment,
        "fold": fold,
        "epoch": checkpoint.get("epoch"),
        "valid_loss": checkpoint.get("valid_loss"),
        "valid_accuracy": checkpoint.get("valid_accuracy"),
        "valid_f1_macro": checkpoint.get("valid_f1_macro"),
        **metrics
    }

    dataframe = pd.DataFrame([results])

    output_path = (
        RESULTS_DIR /
        f"metricas_gerais_{suffix}.csv"
    )

    dataframe.to_csv(
        output_path,
        index=False,
        encoding="utf-8-sig"
    )

    print(f"\nMétricas gerais salvas em: {output_path}")


# =========================================================
# SALVAR PREDIÇÕES
# =========================================================

def save_predictions(real, predicted, probabilities, suffix):

    prediction_data = {
        "classe_real": [
            CLASS_NAMES[index] for index in real
        ],
        "classe_predita": [
            CLASS_NAMES[index] for index in predicted
        ],
        "correto": real == predicted,
        "confianca": probabilities.max(axis=1)
    }

    for index, class_name in enumerate(CLASS_NAMES):

        prediction_data[
            f"probabilidade_{class_name}"
        ] = probabilities[:, index]

    predictions_path = (
        RESULTS_DIR /
        f"predicoes_{suffix}.csv"
    )

    pd.DataFrame(prediction_data).to_csv(
        predictions_path,
        index=False,
        encoding="utf-8-sig"
    )

    print(f"Predições salvas em: {predictions_path}")


# =========================================================
# FUNÇÃO PRINCIPAL
# =========================================================

def main():

    args = parse_args()

    fold = args.fold
    experiment = args.experiment

    if args.checkpoint:
        checkpoint_path = Path(args.checkpoint)
    else:
        checkpoint_path = (
            CHECKPOINT_DIR /
            f"resnet18_{fold}_{experiment}_best.pth"
        )

    suffix = f"{fold}_{experiment}"

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("AVALIAÇÃO DO ZOOSCAN (CONJUNTO DE TESTE)")
    print("=" * 60)

    device = get_device()

    print(f"\nDispositivo: {device}")
    print(f"Fold: {fold}")
    print(f"Experimento: {experiment}")

    # -----------------------------------------------------
    # CARREGAR DATASET
    # -----------------------------------------------------

    print("\nCarregando conjunto de teste...")

    _, _, test_loader = build_dataloaders(
        fold=fold,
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

    model, checkpoint = load_trained_model(
        checkpoint_path,
        device
    )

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
        predicted,
        suffix
    )

    generate_confusion_matrix(
        real,
        predicted,
        suffix
    )

    save_metrics(
        metrics,
        checkpoint,
        fold,
        experiment,
        suffix
    )

    save_predictions(
        real,
        predicted,
        probabilities,
        suffix
    )

    print("\n" + "=" * 60)
    print("AVALIAÇÃO CONCLUÍDA")
    print("=" * 60)

    print(
        "\nAviso: resultados experimentais. "
        "Não representam validação clínica."
    )


# =========================================================
# EXECUÇÃO
# =========================================================

if __name__ == "__main__":

    main()