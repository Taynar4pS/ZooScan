import argparse
import json
import sys

from pathlib import Path

import torch
import torch.nn.functional as F

from PIL import Image

from model import build_model, get_device, CLASS_NAMES
from preprocessing import create_eval_transform


# =========================================================
# CONFIGURAÇÕES
# =========================================================

ROOT_DIR = Path(__file__).resolve().parent

CHECKPOINT_DIR = ROOT_DIR / "checkpoints"

IMAGE_SIZE = 224

# Experimento usado por padrão na inferência.
DEFAULT_EXPERIMENT = "exp3"


# =========================================================
# CARREGAR MODELO
# =========================================================

def load_model(fold, experiment, device):

    checkpoint_path = (
        CHECKPOINT_DIR /
        f"resnet18_{fold}_{experiment}_best.pth"
    )

    if not checkpoint_path.exists():
        raise FileNotFoundError(
            f"Checkpoint não encontrado: {checkpoint_path}"
        )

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

    return model, checkpoint


# =========================================================
# PROCESSAR IMAGEM
# =========================================================

def preprocess_image(image_path):

    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(
            f"Imagem não encontrada: {image_path}"
        )

    transform = create_eval_transform(
        image_size=IMAGE_SIZE
    )

    with Image.open(image_path) as image:

        image = image.convert("RGB")

        tensor = transform(image)

    return tensor.unsqueeze(0)


# =========================================================
# REALIZAR PREDIÇÃO
# =========================================================

def predict_image(model, image_tensor, device):

    image_tensor = image_tensor.to(device)

    with torch.no_grad():

        outputs = model(image_tensor)

        probabilities = F.softmax(
            outputs,
            dim=1
        )[0]

    results = {
        class_name: float(probabilities[index].item())
        for index, class_name in enumerate(CLASS_NAMES)
    }

    predicted_class = max(
        results,
        key=results.get
    )

    return {
        "predicted_class": predicted_class,
        "confidence": results[predicted_class],
        "probabilities": results
    }


# =========================================================
# FUNÇÃO PRINCIPAL
# =========================================================

def main():

    parser = argparse.ArgumentParser(
        description="Sistema de inferência do ZooScan"
    )

    parser.add_argument(
        "--image",
        required=True,
        help="Caminho da imagem a ser analisada"
    )

    parser.add_argument(
        "--fold",
        default="fold1",
        help="Fold do modelo treinado"
    )

    parser.add_argument(
        "--experiment",
        default=DEFAULT_EXPERIMENT,
        help="Experimento do modelo (exp2, exp3, ...)"
    )

    args = parser.parse_args()

    if args.fold not in {
        f"fold{i}" for i in range(1, 6)
    }:
        raise ValueError(
            "Fold inválido. Utilize fold1 até fold5."
        )

    device = get_device()

    model, checkpoint = load_model(
        args.fold,
        args.experiment,
        device
    )

    image_tensor = preprocess_image(
        args.image
    )

    prediction = predict_image(
        model,
        image_tensor,
        device
    )

    response = {
        "status": "success",
        "model": "ResNet18",
        "experiment": args.experiment,
        "fold": args.fold,
        "checkpoint_epoch": checkpoint["epoch"],
        "predicted_class": prediction["predicted_class"],
        "confidence": prediction["confidence"],
        "probabilities": prediction["probabilities"],
        "notice": (
            "Resultado experimental de classificação de imagem. "
            "Não representa diagnóstico clínico."
        )
    }

    print(
        json.dumps(
            response,
            ensure_ascii=False,
            indent=4
        )
    )


# =========================================================
# EXECUÇÃO
# =========================================================

if __name__ == "__main__":

    try:
        main()

    except Exception as error:

        print(
            json.dumps({
                "status": "error",
                "message": str(error)
            }, ensure_ascii=False),
            file=sys.stderr
        )

        sys.exit(1)