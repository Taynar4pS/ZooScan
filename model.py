
import torch
import torch.nn as nn

from torchvision import models
from torchvision.models import ResNet18_Weights


# ============================================================
# CONFIGURAÇÕES
# ============================================================

NUM_CLASSES = 6

CLASS_NAMES = [
    "Chickenpox",
    "Cowpox",
    "Healthy",
    "HFMD",
    "Measles",
    "Monkeypox",
]

MODEL_NAME = "ResNet18"


# ============================================================
# CONSTRUÇÃO DO MODELO
# ============================================================

def build_model(
    num_classes=NUM_CLASSES,
    pretrained=True,
    freeze_backbone=False
):
    """
    Constrói uma ResNet18 adaptada para classificação
    das classes do ZooScan.

    Parâmetros:
        num_classes:
            Quantidade de classes de saída.

        pretrained:
            Utiliza pesos pré-treinados do ImageNet
            quando True.

        freeze_backbone:
            Congela as camadas convolucionais quando True.
    """

    if num_classes <= 0:
        raise ValueError(
            "O número de classes deve ser maior que zero."
        )

    # --------------------------------------------------------
    # 1. CARREGAR RESNET18
    # --------------------------------------------------------

    if pretrained:

        weights = ResNet18_Weights.DEFAULT

    else:

        weights = None

    model = models.resnet18(
        weights=weights
    )

    # --------------------------------------------------------
    # 2. CONGELAR CAMADAS, SE SOLICITADO
    # --------------------------------------------------------

    if freeze_backbone:

        for parameter in model.parameters():

            parameter.requires_grad = False

    # --------------------------------------------------------
    # 3. SUBSTITUIR CAMADA DE CLASSIFICAÇÃO
    # --------------------------------------------------------

    input_features = model.fc.in_features

    model.fc = nn.Linear(
        input_features,
        num_classes
    )

    # A nova camada precisa permanecer treinável.
    for parameter in model.fc.parameters():

        parameter.requires_grad = True

    return model


# ============================================================
# CONFIGURAÇÃO DO DISPOSITIVO
# ============================================================

def get_device():

    if torch.cuda.is_available():

        device = torch.device("cuda")

    else:

        device = torch.device("cpu")

    return device


# ============================================================
# RESUMO DO MODELO
# ============================================================

def print_model_summary(model, device):

    total_parameters = sum(
        parameter.numel()
        for parameter in model.parameters()
    )

    trainable_parameters = sum(
        parameter.numel()
        for parameter in model.parameters()
        if parameter.requires_grad
    )

    frozen_parameters = (
        total_parameters - trainable_parameters
    )

    print("\nRESUMO DO MODELO")
    print("-" * 50)

    print(f"Arquitetura: {MODEL_NAME}")

    print(f"Classes de saída: {NUM_CLASSES}")

    print(f"Dispositivo: {device}")

    print(
        f"Parâmetros totais: {total_parameters:,}"
    )

    print(
        f"Parâmetros treináveis: {trainable_parameters:,}"
    )

    print(
        f"Parâmetros congelados: {frozen_parameters:,}"
    )

    print("-" * 50)


# ============================================================
# TESTE DIRETO DO ARQUIVO
# ============================================================

if __name__ == "__main__":

    print("=" * 55)
    print("TESTE DO MODELO ZOOSCAN")
    print("=" * 55)

    device = get_device()

    print(f"\nDispositivo selecionado: {device}")

    print("\nCarregando ResNet18...")

    try:

        model = build_model(
            num_classes=NUM_CLASSES,
            pretrained=True,
            freeze_backbone=False
        )

    except Exception as error:

        raise RuntimeError(
            "Não foi possível carregar os pesos pré-treinados "
            "da ResNet18. Verifique a conexão com a internet. "
            "Se necessário, teste build_model(pretrained=False)."
        ) from error

    model = model.to(device)

    print("\nModelo carregado com sucesso!")

    print_model_summary(
        model,
        device
    )

    # --------------------------------------------------------
    # TESTE DE ENTRADA E SAÍDA
    # --------------------------------------------------------

    model.eval()

    test_input = torch.randn(
        1,
        3,
        224,
        224
    ).to(device)

    with torch.no_grad():

        output = model(test_input)

    print("\nTESTE DE INFERÊNCIA")
    print("-" * 50)

    print(
        f"Entrada: {tuple(test_input.shape)}"
    )

    print(
        f"Saída: {tuple(output.shape)}"
    )

    print(
        f"Quantidade de classes: {output.shape[1]}"
    )

    print("\nCLASSES DO ZOOSCAN")

    for index, class_name in enumerate(CLASS_NAMES):

        print(f"{index}: {class_name}")

    if output.shape != (1, NUM_CLASSES):

        raise RuntimeError(
            "A saída do modelo não corresponde às seis classes."
        )

    print("\nMODELO ZOOSCAN TESTADO COM SUCESSO!")
