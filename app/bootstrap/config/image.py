# Configurações de processamento de imagem
# Referência: docs/BACKLOG/IMGDIET.MD

# Dimensões máximas para redimensionamento (mantendo proporção)
MAX_WIDTH = 1654
MAX_HEIGHT = 2339

# Tamanho mínimo (bytes) para ignorar o redimensionamento (200KB)
MIN_SIZE_SKIP = 200_000

# Qualidade alvo para compressão WebP (PSNR)
TARGET_PSNR = 40

# Qualidade do WebP quando o alvo acima não é alcançado (LC-119)
WEBP_QUALITY_FALLBACK = 80
