"""A video in the Conversation, as the person sees it before and while it
plays."""

from pathlib import Path

from gi.repository import Adw, Gio, Gtk

from thoth.ui.videos import Videos


def _pressed(button: Gtk.Button) -> None:
    # Found from the button: a handler that held the face would be a cycle
    # through GTK, which Python's collector cannot see, and keep it for good.
    face = button.get_ancestor(VideoFace)
    assert isinstance(face, VideoFace)
    face.play()


class VideoFace(Adw.Bin):
    """A play button, and a player only once it is pressed: each player holds
    about 23 open files, and GLib aborts the window when it can open no more."""

    def __init__(self, path: Path, name: str, videos: Videos) -> None:
        super().__init__()
        self._path = path
        self._videos = videos
        self._player: Gtk.Video | None = None
        self._button = Gtk.Button(
            icon_name="media-playback-start-symbolic",
            tooltip_text=f"Play {name}",
            halign=Gtk.Align.CENTER,
            valign=Gtk.Align.CENTER,
        )
        self._button.add_css_class("circular")
        self._button.add_css_class("osd")
        self._button.connect("clicked", _pressed)
        self._layers = Gtk.Overlay(child=Gtk.Box(hexpand=True, vexpand=True))
        self._layers.add_overlay(self._button)
        self.set_child(self._layers)
        # Gtk.Video plays on when it is no longer shown; its sound must not.
        self.connect("unmap", VideoFace.pause)

    def play(self) -> None:
        self._videos.plays(self)
        self._player = Gtk.Video(
            file=Gio.File.new_for_path(str(self._path)), autoplay=True
        )
        self._button.set_visible(False)
        self._layers.add_overlay(self._player)

    def rest(self) -> None:
        """Close the player, back to the play button."""
        if self._player is not None:
            self._layers.remove_overlay(self._player)
            self._player = None
        self._button.set_visible(True)

    def pause(self) -> None:
        stream = self._player.get_media_stream() if self._player is not None else None
        if stream is not None:
            stream.pause()
