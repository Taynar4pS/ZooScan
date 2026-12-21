
from pathlib import Path

import pandas as pd
import torch
import torch.nn as nn

from sklearn.metrics import accuracy_score, f1_score

from dataset import build_dataloaders
from model import build_model, get_device, CLASS_NAMES


# ============================================================
# CONFIGURAÇÕES
# ============================================================

EXPERIMENT = "exp2"
FOLD = "fold1"

BATCH_SIZE = 8
IMAGE_SIZE = 224

NUM_EPOCHS = 10
LEARNING_RATE = 0.001
WEIGHT_DECAY = 0.001
PATIENCE = 4

CHECKPOINT_DIR = Path("checkpoints")
RESULTS_DIR = Path("results")

CHECKPOINT_PATH = (
    CHECKPOINT_DIR /
    f"resnet18_{FOLD}_{EXPERIMENT}_best.pth"
)

HISTORY_PATH = (
    RESULTS_DIR /
    f"historico_{FOLD}_{EXPERIMENT}.csv"
)


# ============================================================
# PREPARAÇÃO
# ============================================================

def prepare_directories():
    CHECKPOINT_DIR.mkdir(exist_ok=True)
    RESULTS_DIR.mkdir(exist_ok=True)


def calculate_metrics(labels, predictions):
    accuracy = accuracy_score(labels, predictions)

    f1_macro = f1_score(
        labels,
        predictions,
        average="macro",
        zero_division=0
    )

    return accuracy, f1_macro


# ============================================================
# TREINAMENTO
# ============================================================

def train_one_epoch(model, loader, criterion, optimizer, device):

    model.train()

    # Mantém o backbone congelado também em relação
    # às estatísticas internas das camadas BatchNorm.
    for name, module in model.named_children():
        if name != "fc":
            module.eval()

    total_loss = 0.0
    all_labels = []
    all_predictions = []

    for images, labels in loader:

        images = images.to(device)
        labels = labels.to(device)

        optimizer.zero_grad()

        outputs = model(images)
        loss = criterion(outputs, labels)

        loss.backward()
        optimizer.step()

        batch_size = labels.size(0)
        total_loss += loss.item() * batch_size

        predictions = torch.argmax(outputs, dim=1)

        all_labels.extend(labels.cpu().tolist())
        all_predictions.extend(predictions.cpu().tolist())

    average_loss = total_loss / len(loader.dataset)

    accuracy, f1_macro = calculate_metrics(
        all_labels,
        all_predictions
    )

    return average_loss, accuracy, f1_macro


# ============================================================
# VALIDAÇÃO
# ============================================================

def validate(model, loader, criterion, device):

    model.eval()

    total_loss = 0.0
    all_labels = []
    all_predictions = []

    with torch.no_grad():

        for images, labels in loader:

            images = images.to(device)
            labels = labels.to(device)

            outputs = model(images)
            loss = criterion(outputs, labels)

            batch_size = labels.size(0)
            total_loss += loss.item() * batch_size

            predictions = torch.argmax(outputs, dim=1)

            all_labels.extend(labels.cpu().tolist())
            all_predictions.extend(predictions.cpu().tolist())

    average_loss = total_loss / len(loader.dataset)

    accuracy, f1_macro = calculate_metrics(
        all_labels,
        all_predictions
    )

    return average_loss, accuracy, f1_macro


# ============================================================
# SALVAMENTO DO HISTÓRICO
# ============================================================

def save_history(history):

    dataframe = pd.DataFrame(history)

    dataframe.to_csv(
        HISTORY_PATH,
        index=False,
        encoding="utf-8-sig"
    )


# ============================================================
# EXECUÇÃO PRINCIPAL
# ============================================================

def main():

    print("=" * 60)
    print("TREINAMENTO ZOOSCAN - EXPERIMENTO 2")
    print("=" * 60)

    prepare_directories()

    device = get_device()

    print(f"\nDispositivo: {device}")
    print(f"Experimento: {EXPERIMENT}")
    print(f"Fold: {FOLD}")
    print(f"Épocas máximas: {NUM_EPOCHS}")
    print(f"Learning rate: {LEARNING_RATE}")
    print("Backbone congelado: SIM")

    # --------------------------------------------------------
    # DATASETS
    # --------------------------------------------------------

    print("\nCarregando datasets...")

    train_loader, valid_loader, test_loader = build_dataloaders(
        fold=FOLD,
        batch_size=BATCH_SIZE,
        image_size=IMAGE_SIZE,
        num_workers=0
    )

    print("\nDatasets carregados.")
    print(f"Treino: {len(train_loader.dataset)}")
    print(f"Validação: {len(valid_loader.dataset)}")

    # --------------------------------------------------------
    # MODELO
    # --------------------------------------------------------

    print("\nCarregando ResNet18...")

    model = build_model(
        num_classes=len(CLASS_NAMES),
        pretrained=True,
        freeze_backbone=True
    )

    model = model.to(device)

    trainable_parameters = sum(
        parameter.numel()
        for parameter in model.parameters()
        if parameter.requires_grad
    )

    total_parameters = sum(
        parameter.numel()
        for parameter in model.parameters()
    )

    print(f"Parâmetros totais: {total_parameters:,}")
    print(f"Parâmetros treináveis: {trainable_parameters:,}")

    # --------------------------------------------------------
    # OTIMIZADOR
    # --------------------------------------------------------

    criterion = nn.CrossEntropyLoss()

    optimizer = torch.optim.AdamW(
        filter(lambda p: p.requires_grad, model.parameters()),
        lr=LEARNING_RATE,
        weight_decay=WEIGHT_DECAY
    )

    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer,
        mode="min",
        factor=0.5,
        patience=2
    )

    # --------------------------------------------------------
    # CONTROLE DO TREINAMENTO
    # --------------------------------------------------------

    history = []

    best_valid_loss = float("inf")
    epochs_without_improvement = 0

    # --------------------------------------------------------
    # ÉPOCAS
    # --------------------------------------------------------

    for epoch in range(1, NUM_EPOCHS + 1):

        print("\n" + "=" * 60)
        print(f"ÉPOCA {epoch}/{NUM_EPOCHS}")
        print("=" * 60)

        train_loss, train_accuracy, train_f1 = train_one_epoch(
            model,
            train_loader,
            criterion,
            optimizer,
            device
        )

        valid_loss, valid_accuracy, valid_f1 = validate(
            model,
            valid_loader,
            criterion,
            device
        )

        scheduler.step(valid_loss)

        current_lr = optimizer.param_groups[0]["lr"]

        print("\nRESULTADOS")

        print(
            f"Train Loss: {train_loss:.4f} | "
            f"Train Accuracy: {train_accuracy:.4f} | "
            f"Train F1-macro: {train_f1:.4f}"
        )

        print(
            f"Valid Loss: {valid_loss:.4f} | "
            f"Valid Accuracy: {valid_accuracy:.4f} | "
            f"Valid F1-macro: {valid_f1:.4f}"
        )

        print(f"Learning Rate: {current_lr:.8f}")

        history.append({
            "experiment": EXPERIMENT,
            "fold": FOLD,
            "epoch": epoch,
            "train_loss": train_loss,
            "train_accuracy": train_accuracy,
            "train_f1_macro": train_f1,
            "valid_loss": valid_loss,
            "valid_accuracy": valid_accuracy,
            "valid_f1_macro": valid_f1,
            "learning_rate": current_lr
        })

        save_history(history)

        # ----------------------------------------------------
        # MELHOR CHECKPOINT
        # ----------------------------------------------------

        if valid_loss < best_valid_loss:

            best_valid_loss = valid_loss
            epochs_without_improvement = 0

            torch.save(
                {
                    "experiment": EXPERIMENT,
                    "epoch": epoch,
                    "fold": FOLD,
                    "model_name": "ResNet18",
                    "class_names": CLASS_NAMES,
                    "model_state_dict": model.state_dict(),
                    "optimizer_state_dict": optimizer.state_dict(),
                    "valid_loss": valid_loss,
                    "valid_accuracy": valid_accuracy,
                    "valid_f1_macro": valid_f1,
                    "freeze_backbone": True
                },
                CHECKPOINT_PATH
            )

            print("\nMelhor checkpoint atualizado!")

        else:

            epochs_without_improvement += 1

            print(
                "\nSem melhora na validação: "
                f"{epochs_without_improvement}/{PATIENCE}"
            )

        # ----------------------------------------------------
        # EARLY STOPPING
        # ----------------------------------------------------

        if epochs_without_improvement >= PATIENCE:

            print("\nEarly stopping acionado.")
            break

    # --------------------------------------------------------
    # FINALIZAÇÃO
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("TREINAMENTO EXPERIMENTO 2 FINALIZADO")
    print("=" * 60)

    print(f"Melhor Validation Loss: {best_valid_loss:.4f}")
    print(f"Checkpoint: {CHECKPOINT_PATH}")
    print(f"Histórico: {HISTORY_PATH}")

    print("\nO conjunto de teste não foi utilizado no treinamento.")

    print("\nPróximo passo: analisar os resultados de validação.")


if __name__ == "__main__":
    main()
