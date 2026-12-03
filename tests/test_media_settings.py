"""The FAL key and the daily picture limit are set through a use case in
the media module, with in-memory repositories."""

from thoth.media import MediaSettings


class Key:
    def __init__(self) -> None:
        self.saved: str | None = None

    def read(self) -> str | None:
        return self.saved

    def save(self, key: str) -> None:
        self.saved = key

    def remove(self) -> None:
        self.saved = None


class LimitSetting:
    def __init__(self) -> None:
        self.images: int | None = None

    def read(self) -> int | None:
        return self.images

    def set(self, images: int | None) -> None:
        self.images = images


def test_fal_is_connected_once_a_key_is_saved() -> None:
    settings = MediaSettings(Key(), LimitSetting())
    assert settings.connected() is False

    settings.save_key("a-key")

    assert settings.connected() is True


def test_a_key_removed_disconnects_fal() -> None:
    settings = MediaSettings(Key(), LimitSetting())
    settings.save_key("a-key")

    settings.remove_key()

    assert settings.connected() is False


def test_the_daily_limit_is_set_and_turned_off() -> None:
    settings = MediaSettings(Key(), LimitSetting())

    settings.set_limit(20)
    assert settings.limit() == 20

    settings.set_limit(None)
    assert settings.limit() is None
