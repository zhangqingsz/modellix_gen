from settings import load_settings, save_settings


def get_api_key() -> str:
    return load_settings().get("api_key", "")


def set_api_key(key: str) -> None:
    save_settings({"api_key": key})
