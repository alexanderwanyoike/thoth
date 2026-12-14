"""A video in the Conversation, as the person sees it before and while it
plays."""

from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from thoth.ui.videos import Videos


def _pressed(button: Gtk.Button) -> None:
    # Found from the button: a handler that held the face would be a cycle
    # through GTK, which Python's collector cannot see, and keep it for good.
    face = button.get_ancestor(VideoFace)
    assert isinstance(face, VideoFace)
    face.play()


def _appeared(face: VideoFace) -> None:
    face.ask_for_still()


def _key(
    keys: Gtk.EventControllerKey, key: int, _code: int, _state: Gdk.ModifierType
) -> bool:
    """Gtk.Video takes no keys, and its controls show only for the pointer."""
    player = keys.get_widget()
    assert isinstance(player, Gtk.Video)
    stream = player.get_media_stream()
    if stream is None or key not in (Gdk.KEY_space, Gdk.KEY_Return, Gdk.KEY_KP_Enter):
        return False
    stream.set_playing(not stream.get_playing())
    return True


def _disappeared(face: VideoFace) -> None:
    # Later, as a turn takes a video off and puts it back at once when the
    # answer around it grows, and what plays must play on.
    GLib.idle_add(face.leave)


class VideoFace(Adw.Bin):
    """A still frame with a play button, and a player only once it is pressed:
    each player holds about 23 open files, and GLib aborts the window when it
    can open no more."""

    def __init__(self, path: Path, name: str, videos: Videos) -> None:
        super().__init__()
        self.path = path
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
        self._still = Gtk.Picture(
            alternative_text=name, content_fit=Gtk.ContentFit.CONTAIN
        )
        self._layers = Gtk.Overlay(child=self._still)
        self._layers.add_overlay(self._button)
        self.set_child(self._layers)
        self.connect("unmap", _disappeared)
        self.connect("map", _appeared)

    def ask_for_still(self) -> None:
        if self._still.get_paintable() is None:
            self._videos.stills.want(self)

    def show_still(self, still: Gdk.Texture) -> None:
        self._still.set_paintable(still)

    def play(self) -> None:
        self._videos.plays(self)
        self._player = Gtk.Video(file=Gio.File.new_for_path(str(self.path)))
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", _key)
        self._player.add_controller(keys)
        self._layers.add_overlay(self._player)
        # The button goes with the focus on it, and the player's controls
        # cannot take it until the pointer shows them.
        if self._button.is_focus():
            self._player.set_focusable(True)
            self._player.grab_focus()
        self._button.set_visible(False)
        # Not autoplay, which plays a paused video each time it is mapped.
        stream = self._player.get_media_stream()
        if stream is not None:
            stream.play()

    def leave(self) -> bool:
        """Gtk.Video plays on when it is no longer shown; its sound must not."""
        if not self.get_mapped():
            self.pause()
        return False

    def rest(self) -> None:
        """Close the player, back to the still."""
        if self._player is not None:
            self._layers.remove_overlay(self._player)
            self._player = None
        self._button.set_visible(True)

    def pause(self) -> None:
        stream = self._player.get_media_stream() if self._player is not None else None
        if stream is not None:
            stream.pause()
