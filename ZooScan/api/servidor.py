
import os
import sys
import time
import uuid

from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from secrets import compare_digest

import torch
import torch.nn.functional as F

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from PIL import Image, UnidentifiedImageError
from starlette.datastructures import UploadFile

# =========================================================
# CAMINHOS E CONFIGURAÇÕES
# =========================================================

ROOT_DIR = Path(__file__).resolve().parents[2]

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from model import build_model, get_device, CLASS_NAMES
from preprocessing import create_eval_transform

CHECKPOINT_PATH = (
    ROOT_DIR
    / "checkpoints"
    / "resnet18_fold1_baseline_best.pth"
)

IMAGE_SIZE = 224
MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
MIN_IMAGE_SIDE = 64

MODEL_NAME = "ResNet18"
MODEL_VERSION = "1.0.0-baseline-fold1"

ALLOWED_FORMATS = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp"
}


# =========================================================
# CARREGAMENTO DO MODELO
# =========================================================

def load_model():

    if not CHECKPOINT_PATH.exists():
        raise FileNotFoundError(
            f"Checkpoint não encontrado: {CHECKPOINT_PATH}"
        )

    device = get_device()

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

    transform = create_eval_transform(
        image_size=IMAGE_SIZE
    )

    return {
        "model": model,
        "device": device,
        "transform": transform,
        "checkpoint": checkpoint
    }


@asynccontextmanager
async def lifespan(app: FastAPI):

    app.state.inference = None

    try:
        print("Carregando modelo ZooScan...")

        app.state.inference = load_model()

        print("Modelo carregado com sucesso.")

    except Exception as error:
        print(f"ERRO AO CARREGAR MODELO: {error}")

    yield


app = FastAPI(
    title="ZooScan API",
    description="API experimental de classificação de imagens.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None
)


# =========================================================
# AUTENTICAÇÃO
# =========================================================

def authenticate(request: Request):

    expected_key = os.getenv("ZOOSCAN_API_KEY")

    if not expected_key:
        return False, "internal_error", (
            "Chave da API não configurada."
        )

    received_key = request.headers.get("X-API-Key", "")

    if not compare_digest(received_key, expected_key):
        return False, "unauthorized", (
            "Chave de API ausente ou inválida."
        )

    return True, None, None


# =========================================================
# RESPOSTAS DE ERRO
# =========================================================

def error_response(
    status_code,
    code,
    message,
    request_id
):

    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id
            }
        }
    )


# =========================================================
# IDENTIFICADOR DA REQUISIÇÃO
# =========================================================

def get_request_id(request: Request):

    return (
        request.headers.get("X-Request-ID")
        or str(uuid.uuid4())
    )


# =========================================================
# VALIDAR E PREPARAR IMAGEM
# =========================================================

def prepare_image(image_bytes):

    try:

        with Image.open(BytesIO(image_bytes)) as image:

            image_format = image.format

            if image_format not in ALLOWED_FORMATS:
                raise ValueError("unsupported_media_type")

            width, height = image.size

            if min(width, height) < MIN_IMAGE_SIDE:
                raise ValueError("invalid_image")

            if width * height > MAX_IMAGE_PIXELS:
                raise ValueError("invalid_image")

            image.load()

            image_rgb = image.convert("RGB")

            return image_rgb, image_format

    except ValueError:
        raise

    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError
    ):
        raise ValueError("invalid_image")


# =========================================================
# REALIZAR INFERÊNCIA
# =========================================================

def predict_image(image, inference):

    model = inference["model"]
    device = inference["device"]
    transform = inference["transform"]

    image_tensor = transform(image).unsqueeze(0)
    image_tensor = image_tensor.to(device)

    with torch.no_grad():

        outputs = model(image_tensor)

        scores = F.softmax(
            outputs,
            dim=1
        )[0]

    predictions = []

    for index, class_name in enumerate(CLASS_NAMES):

        predictions.append({
            "label": class_name.lower(),
            "label_display": class_name,
            "score": float(scores[index].item())
        })

    predictions.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return predictions


# =========================================================
# METADADOS DO MODELO
# =========================================================

def get_model_info():

    return {
        "name": MODEL_NAME,
        "version": MODEL_VERSION,
        "experimental": True,
        "score_type": "softmax"
    }


def get_model_classes():

    return [
        {
            "label": class_name.lower(),
            "label_display": class_name
        }
        for class_name in CLASS_NAMES
    ]


# =========================================================
# GET /v1/health
# =========================================================

@app.get("/v1/health")
async def health(request: Request):

    request_id = get_request_id(request)

    authenticated, code, message = authenticate(request)

    if not authenticated:

        return error_response(
            401 if code == "unauthorized" else 500,
            code,
            message,
            request_id
        )

    if request.app.state.inference is None:

        return JSONResponse(
            status_code=503,
            content={
                "status": "unavailable",
                "contract_version": "1.0",
                "model_loaded": False
            }
        )

    return {
        "status": "ok",
        "contract_version": "1.0",
        "model_loaded": True,
        "model": {
            **get_model_info(),
            "classes": get_model_classes()
        }
    }


# =========================================================
# POST /v1/analyze
# =========================================================

@app.post("/v1/analyze")
async def analyze(request: Request):

    request_id = get_request_id(request)

    authenticated, code, message = authenticate(request)

    if not authenticated:

        return error_response(
            401 if code == "unauthorized" else 500,
            code,
            message,
            request_id
        )

    inference = request.app.state.inference

    if inference is None:

        return error_response(
            503,
            "model_unavailable",
            "Modelo não carregado.",
            request_id
        )

    # Receber arquivo multipart

    try:

        form = await request.form()

        files = form.getlist("image")

        if (
            len(files) != 1
            or not isinstance(files[0], UploadFile)
            or len(form) != 1
        ):

            return error_response(
                400,
                "invalid_request",
                "Envie exatamente um arquivo no campo image.",
                request_id
            )

        uploaded_file = files[0]

        image_bytes = await uploaded_file.read(
            MAX_FILE_SIZE + 1
        )

        if len(image_bytes) > MAX_FILE_SIZE:

            return error_response(
                413,
                "file_too_large",
                "Imagem acima do limite permitido.",
                request_id
            )

        if not image_bytes:

            return error_response(
                422,
                "invalid_image",
                "Arquivo de imagem vazio.",
                request_id
            )

    except Exception as error:

        print(f"ERRO AO RECEBER IMAGEM: {error}")

        return error_response(
            400,
            "invalid_request",
            "Não foi possível receber o arquivo.",
            request_id
        )

    # Validar imagem real

    try:

        image, image_format = prepare_image(image_bytes)

    except ValueError as error:

        if str(error) == "unsupported_media_type":

            return error_response(
                415,
                "unsupported_media_type",
                "Formato de imagem não permitido.",
                request_id
            )

        return error_response(
            422,
            "invalid_image",
            "Imagem inválida ou com dimensões não permitidas.",
            request_id
        )

    # Conferir MIME declarado

    expected_mime = ALLOWED_FORMATS[image_format]

    if uploaded_file.content_type not in (
        None,
        expected_mime
    ):

        return error_response(
            415,
            "unsupported_media_type",
            "Tipo MIME incompatível com o conteúdo da imagem.",
            request_id
        )

    # Executar inferência

    start_time = time.perf_counter()

    try:

        predictions = predict_image(
            image,
            inference
        )

        processing_ms = int(
            (time.perf_counter() - start_time) * 1000
        )

        print(
            f"request_id={request_id} "
            f"size={len(image_bytes)} "
            f"processing_ms={processing_ms} "
            f"result_status=classified"
        )

        return {
            "contract_version": "1.0",
            "request_id": request_id,
            "result_status": "classified",
            "model": get_model_info(),
            "predictions": predictions,
            "warnings": [],
            "processing_ms": processing_ms
        }

    except Exception as error:

        print(
            f"ERRO request_id={request_id}: {error}"
        )

        return error_response(
            500,
            "internal_error",
            "Falha durante a inferência.",
            request_id
        )
