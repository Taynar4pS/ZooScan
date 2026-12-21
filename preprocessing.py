
from torchvision import transforms
from torchvision.transforms import InterpolationMode


# ============================================================
# CONFIGURAÇÕES
# ============================================================

IMAGE_SIZE = 224

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


# ============================================================
# TRANSFORMAÇÕES DE TREINAMENTO - EXPERIMENTO 2
# ============================================================

def create_train_transform(image_size=IMAGE_SIZE):

    return transforms.Compose([

        transforms.Resize(
            (image_size, image_size),
            interpolation=InterpolationMode.BILINEAR
        ),

        transforms.RandomHorizontalFlip(p=0.5),

        transforms.RandomRotation(
            degrees=10,
            interpolation=InterpolationMode.BILINEAR
        ),

        transforms.ToTensor(),

        transforms.Normalize(
            mean=IMAGENET_MEAN,
            std=IMAGENET_STD
        ),

    ])


# ============================================================
# TRANSFORMAÇÕES DE VALIDAÇÃO E TESTE
# ============================================================

def create_eval_transform(image_size=IMAGE_SIZE):

    return transforms.Compose([

        transforms.Resize(
            (image_size, image_size),
            interpolation=InterpolationMode.BILINEAR
        ),

        transforms.ToTensor(),

        transforms.Normalize(
            mean=IMAGENET_MEAN,
            std=IMAGENET_STD
        ),

    ])


# ============================================================
# CONSTRUÇÃO DAS TRANSFORMAÇÕES
# ============================================================

def create_transforms(image_size=IMAGE_SIZE):

    return {
        "train": create_train_transform(image_size),
        "valid": create_eval_transform(image_size),
        "test": create_eval_transform(image_size),
    }


# ============================================================
# TESTE DIRETO
# ============================================================

if __name__ == "__main__":

    from PIL import Image

    print("=" * 55)
    print("TESTE DO PREPROCESSING - EXPERIMENTO 2")
    print("=" * 55)

    train_transform = create_train_transform()
    eval_transform = create_eval_transform()

    test_image = Image.new(
        "RGB",
        (300, 300),
        color=(120, 150, 180)
    )

    train_result = train_transform(test_image)
    eval_result = eval_transform(test_image)

    print("\nTransformação de treino:")
    print("Formato:", tuple(train_result.shape))
    print("Tipo:", train_result.dtype)

    print("\nTransformação de validação/teste:")
    print("Formato:", tuple(eval_result.shape))
    print("Tipo:", eval_result.dtype)

    print("\nPREPROCESSING EXPERIMENTO 2 TESTADO COM SUCESSO!")
