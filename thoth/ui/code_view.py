"""A block of code in an answer, highlighted in the Theme's colours, with a
copy button."""

from gi.repository import GLib, Gtk, GtkSource

from thoth.markdown import Code

# Fence names as models write them, mapped to GtkSourceView's language ids.
LANGUAGES = {
    "sh": "sh",
    "bash": "sh",
    "shell": "sh",
    "zsh": "sh",
    "console": "sh",
    "py": "python3",
    "python": "python3",
    "python3": "python3",
    "js": "js",
    "javascript": "js",
    "ts": "typescript",
    "typescript": "typescript",
    "json": "json",
    "yaml": "yaml",
    "yml": "yaml",
    "toml": "toml",
    "ini": "ini",
    "diff": "diff",
    "patch": "diff",
    "c": "c",
    "cpp": "cpp",
    "c++": "cpp",
    "rust": "rust",
    "rs": "rust",
    "go": "go",
    "css": "css",
    "html": "html",
    "xml": "xml",
    "markdown": "markdown",
    "md": "markdown",
    "sql": "sql",
    "lua": "lua",
    "java": "java",
    "kotlin": "kotlin",
    "ruby": "ruby",
    "make": "makefile",
    "makefile": "makefile",
    "dockerfile": "dockerfile",
}

COPIED_MS = 1500


class CodeView(Gtk.Box):
    """A code block: its language and a Copy button over highlighted code."""

    def __init__(self, block: Code, scheme: GtkSource.StyleScheme | None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.add_css_class("harness-code")
        self._source = block.source

        name = Gtk.Label(label=block.language or "code", xalign=0, hexpand=True)
        name.add_css_class("harness-meta")
        self._copy = Gtk.Button(label="Copy")
        self._copy.add_css_class("flat")
        self._copy.add_css_class("harness-copy")
        self._copy.connect("clicked", self._copy_source)
        header = Gtk.Box()
        header.add_css_class("harness-code-header")
        header.append(name)
        header.append(self._copy)

        self.buffer = GtkSource.Buffer(text=block.source)
        language_id = LANGUAGES.get((block.language or "").lower())
        if language_id:
            language = GtkSource.LanguageManager.get_default().get_language(language_id)
            if language is not None:
                self.buffer.set_language(language)
        self.buffer.set_highlight_matching_brackets(False)
        if scheme is not None:
            self.buffer.set_style_scheme(scheme)
        # Long lines wrap rather than scroll: inside a scrolled window a text
        # view does not report its full height and the block is clipped, and
        # Copy always takes the source exactly as written.
        view = GtkSource.View(
            buffer=self.buffer,
            editable=False,
            cursor_visible=False,
            monospace=True,
            wrap_mode=Gtk.WrapMode.CHAR,
            left_margin=12,
            right_margin=12,
            top_margin=10,
            bottom_margin=10,
        )
        self.view = view
        view.add_css_class("harness-code-view")
        # A text view lays its lines out in idle time, after it was first
        # measured with none, and is not measured again: the block showed only
        # its margins. One more measure once it is on screen, at a priority
        # below that layout, gives it its full height.
        view.connect(
            "map",
            lambda v: GLib.idle_add(
                self._remeasure, v, priority=GLib.PRIORITY_DEFAULT_IDLE
            ),
        )
        self.append(header)
        self.append(view)

    @staticmethod
    def _remeasure(view: Gtk.Widget) -> bool:
        view.queue_resize()
        return False

    def _copy_source(self, _button: Gtk.Button) -> None:
        self.get_clipboard().set(self._source)
        self._copy.set_label("Copied")
        GLib.timeout_add(COPIED_MS, self._restore)

    def _restore(self) -> bool:
        self._copy.set_label("Copy")
        return False
