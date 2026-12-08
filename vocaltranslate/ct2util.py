def resolve_device(setting, status=None):
    wanted = (setting or "auto").lower()
    if wanted in ("auto", "cuda"):
        try:
            import ctranslate2

            if ctranslate2.get_cuda_device_count() > 0:
                return "cuda", "float16"
        except Exception:
            pass
        if wanted == "cuda" and status:
            status("No CUDA graphics card was found, using the CPU instead.")
    return "cpu", "int8"
