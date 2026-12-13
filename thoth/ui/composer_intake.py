"""How pictures and videos reach the composer: pasted, dropped, or chosen
with the attach button. What becomes of them is ComposerAttachments' to
decide."""

from collections.abc import Iterable
from pathlib import Path
from uuid import uuid4

from gi.repository import Gdk, Gio, GLib, GObject, Gtk

from thoth.ui.composer_attachments import ComposerAttachments

#: The name a pasted picture goes by; it has no file of its own.
PASTED = "Pasted picture.png"
#: What the attach button's dialog offers.
MEDIA = ("image/*", "video/*")


def _media(file: Gio.File) -> bool:
    """A picture or a video on this computer: only those can be attached."""
    if file.get_path() is None:
        return False
    kind, _uncertain = Gio.content_type_guess(file.get_basename(), None)
    mime = Gio.content_type_get_mime_type(kind) or ""
    return mime.startswith(("image/", "video/"))


def _offers(formats: Gdk.ContentFormats, wanted: GObject.GType | type) -> bool:
    """Whether the clipboard can give ``wanted``: another program offers mime
    types, and this program offers its own types, for example a subclass of a
    texture."""
    readable = formats.union_deserialize_gtypes().get_gtypes() or []
    return any(each.is_a(wanted) for each in readable)


class ComposerIntake:
    def __init__(
        self, entry: Gtk.TextView, attachments: ComposerAttachments, scratch: Path
    ) -> None:
        self._attachments = attachments
        self._scratch = scratch
        entry.connect("paste-clipboard", self._pasting)
        self.drop_target = Gtk.DropTarget(
            actions=Gdk.DragAction.COPY,
            propagation_phase=Gtk.PropagationPhase.CAPTURE,
        )
        self.drop_target.set_gtypes([Gdk.FileList, Gdk.Texture])
        self.drop_target.connect("drop", self.dropped)

    def _pasting(self, entry: Gtk.TextView) -> None:
        clipboard = entry.get_clipboard()
        formats = clipboard.get_formats()
        if _offers(formats, Gdk.FileList):
            # Copied files that are not pictures or videos paste as their
            # paths, as they did before.
            entry.stop_emission_by_name("paste-clipboard")
            clipboard.read_value_async(
                Gdk.FileList, GLib.PRIORITY_DEFAULT, None, self._files_read, entry
            )
        elif _offers(formats, Gdk.Texture) and not _offers(
            formats, GObject.TYPE_STRING
        ):
            # A picture that also comes as text, for example spreadsheet cells,
            # pastes as its text.
            entry.stop_emission_by_name("paste-clipboard")
            clipboard.read_texture_async(None, self._texture_read)

    def _files_read(
        self, clipboard: Gdk.Clipboard, result: Gio.AsyncResult, entry: Gtk.TextView
    ) -> None:
        try:
            files = clipboard.read_value_finish(result).get_files()
        except GLib.Error:
            return
        if any(_media(each) for each in files):
            self.chosen(files)
        else:
            entry.get_buffer().paste_clipboard(clipboard, None, entry.get_editable())

    def _texture_read(self, clipboard: Gdk.Clipboard, result: Gio.AsyncResult) -> None:
        try:
            texture = clipboard.read_texture_finish(result)
        except GLib.Error:
            return
        if texture is not None:
            self._add_texture(texture)

    def _add_texture(self, texture: Gdk.Texture) -> None:
        self._scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        written = self._scratch / f"{uuid4().hex}.png"
        if texture.save_to_png(str(written)):
            self._attachments.add_pasted(written, PASTED)

    def dropped(self, _target: object, value: object, _x: float, _y: float) -> bool:
        if isinstance(value, Gdk.FileList):
            self.chosen(value.get_files())
            return True
        if isinstance(value, Gdk.Texture):
            self._add_texture(value)
            return True
        return False

    def chosen(self, files: Iterable[Gio.File]) -> None:
        for each in files:
            path = each.get_path()
            if path is None:
                self._attachments.not_here(each.get_basename() or each.get_uri())
            else:
                self._attachments.add(Path(path), each.get_basename() or path)

    def open_dialog(self, parent: Gtk.Window | None) -> None:
        media = Gtk.FileFilter(name="Pictures and videos")
        for mime in MEDIA:
            media.add_mime_type(mime)
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(media)
        dialog = Gtk.FileDialog(
            title="Attach pictures or videos", filters=filters, default_filter=media
        )
        dialog.open_multiple(parent, None, self._dialog_closed)

    def _dialog_closed(self, dialog: Gtk.FileDialog, result: Gio.AsyncResult) -> None:
        try:
            files = dialog.open_multiple_finish(result)
        except GLib.Error:
            return
        if files is not None:
            self.chosen(files)
