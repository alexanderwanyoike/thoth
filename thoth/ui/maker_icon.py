"""Model maker marks shipped in apps/harness/logos."""

_ICONS = {
    "openai": "osiris-provider-openai-symbolic",
    "anthropic": "osiris-maker-anthropic-symbolic",
    "nvidia": "osiris-maker-nvidia-symbolic",
    "deepseek": "osiris-maker-deepseek-symbolic",
    "zhipu": "osiris-maker-zhipu-symbolic",
}


def maker_icon(maker: str | None) -> str | None:
    return _ICONS.get(maker) if maker else None
