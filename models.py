# Modellix model registry
# Maps display label → API model path
# Edit this file to add or remove default models.

# Text-to-image models
MODELS: dict[str, str] = {
    # Alibaba
    "Alibaba — Qwen Image":           "alibaba/qwen-image",
    "Alibaba — Qwen Image Plus":      "alibaba/qwen-image-plus",
    "Alibaba — Wan 2.2 T2I Flash":    "alibaba/wan2.2-t2i-flash",
    "Alibaba — Wan 2.2 T2I Plus":     "alibaba/wan2.2-t2i-plus",
    "Alibaba — Wan 2.5 T2I Preview":  "alibaba/wan2.5-t2i-preview",
    "Alibaba — Wan 2.6 T2I":          "alibaba/wan2.6-t2i",
    "Alibaba — Wanx 2.1 T2I Plus":    "alibaba/wanx2.1-t2i-plus",
    "Alibaba — Wanx 2.1 T2I Turbo":   "alibaba/wanx2.1-t2i-turbo",
    # ByteDance
    "ByteDance — Seedream 4.0":       "bytedance/seedream-4.0-t2i",
    "ByteDance — Seedream 4.5":       "bytedance/seedream-4.5-t2i",
    "ByteDance — Seedream 5.0 Lite":  "bytedance/seedream-5.0-lite",
    # Google
    "Google — Imagen 4.0 Fast":       "google/imagen-4.0-fast-generate-001",
    "Google — Imagen 4.0":            "google/imagen-4.0-generate-001",
    "Google — Imagen 4.0 Ultra":      "google/imagen-4.0-ultra-generate-001",
    "Google — Nano Banana":           "google/nano-banana",
    "Google — Nano Banana 2":         "google/nano-banana-2",
    "Google — Nano Banana Pro":       "google/nano-banana-pro",
    # Kuaishou
    "Kuaishou — Kling V1 T2I":        "kling/kling-v1-t2i",
    "Kuaishou — Kling V1.5 T2I":      "kling/kling-v1.5-t2i",
    "Kuaishou — Kling V2 T2I":        "kling/kling-v2-t2i",
    "Kuaishou — Kling V2.1 T2I":      "kling/kling-v2.1-t2i",
    # MiniMax
    "MiniMax — Image-01 T2I":         "minimax/minimax-image-01-t2i",
}

# Image-to-video models
VIDEO_MODELS: dict[str, str] = {
    # Alibaba
    "Alibaba — Wan 2.2 I2V Flash":          "alibaba/wan2.2-i2v-flash",
    "Alibaba — Wan 2.2 I2V Plus":           "alibaba/wan2.2-i2v-plus",
    "Alibaba — Wan 2.6 I2V":                "alibaba/wan2.6-i2v",
    "Alibaba — Wan 2.6 I2V Flash":          "alibaba/wan2.6-i2v-flash",
    "Alibaba — Wanx 2.1 I2V Plus":          "alibaba/wanx2.1-i2v-plus",
    "Alibaba — Wanx 2.1 I2V Turbo":         "alibaba/wanx2.1-i2v-turbo",
    "Alibaba — Wanx 2.5 I2V Preview":       "alibaba/wanx2.5-i2v-preview",
    # ByteDance
    "ByteDance — Seedance 1.0 Pro Fast I2V": "bytedance/seedance-1.0-pro-fast-i2v",
    "ByteDance — Seedance 1.0 Pro I2V":      "bytedance/seedance-1.0-pro-i2v",
    "ByteDance — Seedance 1.5 Pro I2V":      "bytedance/seedance-1.5-pro-i2v",
    "ByteDance — Seedance 2.0 Fast I2V":     "bytedance/seedance-2.0-fast-i2v",
    "ByteDance — Seedance 2.0 I2V":          "bytedance/seedance-2.0-i2v",
    # Google
    "Google — Veo 2 I2V":                   "google/veo-2-i2v",
    "Google — Veo 3.0 Fast I2V":            "google/veo-3.0-fast-i2v",
    "Google — Veo 3.0 I2V":                 "google/veo-3.0-i2v",
    "Google — Veo 3.1 Fast I2V":            "google/veo-3.1-fast-i2v",
    "Google — Veo 3.1 I2V":                 "google/veo-3.1-i2v",
    # Kuaishou
    "Kuaishou — Kling V1 I2V":              "kling/kling-v1-i2v",
    "Kuaishou — Kling V1.5 I2V":            "kling/kling-v1.5-i2v",
    "Kuaishou — Kling V1.6 I2V":            "kling/kling-v1.6-i2v",
    "Kuaishou — Kling V2 Master I2V":       "kling/kling-v2-master-i2v",
    "Kuaishou — Kling V2.1 I2V":            "kling/kling-v2.1-i2v",
    "Kuaishou — Kling V2.1 Master I2V":     "kling/kling-v2.1-master-i2v",
    "Kuaishou — Kling V2.5 Turbo I2V":      "kling/kling-v2.5-turbo-i2v",
    "Kuaishou — Kling V2.6 I2V":            "kling/kling-v2.6-i2v",
    # MiniMax
    "MiniMax — Hailuo 02 I2V":              "minimax/hailuo-02-i2v",
    "MiniMax — Hailuo 2.3 Fast I2V":        "minimax/hailuo-2.3-fast-i2v",
    "MiniMax — Hailuo 2.3 I2V":             "minimax/hailuo-2.3-i2v",
    "MiniMax — I2V-01":                     "minimax/minimax-i2v-01",
    "MiniMax — I2V-01 Director":            "minimax/minimax-i2v-01-director",
    "MiniMax — I2V-01 Live":                "minimax/minimax-i2v-01-live",
}

DEFAULT_VIDEO_MODEL = "ByteDance — Seedance 2.0 I2V"

# Text-to-video models
T2V_MODELS: dict[str, str] = {
    # Alibaba
    "Alibaba — Wan 2.6 T2V":                   "alibaba/wan2.6-t2v",
    # ByteDance
    "ByteDance — Seedance 1.0 Pro Fast T2V":    "bytedance/seedance-1.0-pro-fast-t2v",
    "ByteDance — Seedance 1.0 Pro T2V":         "bytedance/seedance-1.0-pro-t2v",
    "ByteDance — Seedance 1.5 Pro T2V":         "bytedance/seedance-1.5-pro-t2v",
    # Google
    "Google — Veo 2 T2V":                      "google/veo-2-t2v",
    "Google — Veo 3 Fast T2V":                 "google/veo-3-fast-t2v",
    "Google — Veo 3 T2V":                      "google/veo-3-t2v",
    "Google — Veo 3.1 Fast T2V":               "google/veo-3.1-fast-t2v",
    "Google — Veo 3.1 T2V":                    "google/veo-3.1-t2v",
    # Kuaishou
    "Kuaishou — Kling V1 T2V":                 "kling/kling-v1-t2v",
    "Kuaishou — Kling V1.6 T2V":               "kling/kling-v1.6-t2v",
    "Kuaishou — Kling V2 Master T2V":          "kling/kling-v2-master-t2v",
    "Kuaishou — Kling V2.1 Master T2V":        "kling/kling-v2.1-master-t2v",
    "Kuaishou — Kling V2.5 Turbo T2V":         "kling/kling-v2.5-turbo-t2v",
    "Kuaishou — Kling V2.6 T2V":               "kling/kling-v2.6-t2v",
    # MiniMax
    "MiniMax — Hailuo 02 T2V":                 "minimax/hailuo-02-t2v",
    "MiniMax — Hailuo 2.3 T2V":                "minimax/hailuo-2.3-t2v",
}
DEFAULT_T2V_MODEL = "ByteDance — Seedance 1.5 Pro T2V"

# Image-to-image models
I2I_MODELS: dict[str, str] = {
    # ByteDance
    "ByteDance — Seedream 4.0 I2I":             "bytedance/seedream-4.0-i2i",
    "ByteDance — Seedream 4.5 I2I":             "bytedance/seedream-4.5-i2i",
    # Kuaishou
    "Kuaishou — Kling V1 I2I":                  "kling/kling-v1-i2i",
    "Kuaishou — Kling V1.5 I2I":                "kling/kling-v1.5-i2i",
    "Kuaishou — Kling V2 I2I":                  "kling/kling-v2-i2i",
    "Kuaishou — Kling V2 New I2I":              "kling/kling-v2-new-i2i",
    "Kuaishou — Kling V2.1 I2I":                "kling/kling-v2.1-i2i",
    # MiniMax
    "MiniMax — Image-01 I2I":                   "minimax/minimax-image-01-i2i",
    "MiniMax — Image-01 Live I2I":              "minimax/minimax-image-01-live-i2i",
}
DEFAULT_I2I_MODEL = "ByteDance — Seedream 4.5 I2I"
