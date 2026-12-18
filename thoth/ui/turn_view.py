"""One turn of a Conversation: the question, its answer's blocks, steps,
tasks, changes and cards. Every widget here only carries CSS classes; how
they look is the Skin's, in which colour the Theme's."""

import time
from collections.abc import Callable
from datetime import datetime

from gi.repository import Gtk, GtkSource, Pango

from thoth.conversations import State, Turn
from thoth.markdown import (
    Block,
    Embed,
    InlineStyle,
    parse,
    unchanged_prefix,
)
from thoth.ui.activity_record import ActivityRecord
from thoth.ui.answer_selection import AnswerSelection
from thoth.ui.embed_source import EmbedSource
from thoth.ui.go_back_choices import GoBackChoices
from thoth.ui.made_pictures import MADE_LARGEST, made_pictures
from thoth.ui.markdown_blocks import block_widget
from thoth.ui.question_pictures import QuestionPictures
from thoth.ui.task_list import task_list
from thoth.ui.turn_cards import TurnCards
from thoth.ui.working_row import WorkingRow

_NO_CHOICES = GoBackChoices()
_NO_EMBEDS = EmbedSource()


def _edit(pencil: Gtk.Button) -> None:
    # Found from the button: a handler that held the view would be a cycle
    # through GTK, which Python's collector cannot see, and keep it for good.
    view = pencil.get_ancestor(TurnView)
    assert isinstance(view, TurnView)
    view.edit()


class TurnView(Gtk.Box):
    """One question and its answer, redrawn only where the answer changed."""

    def __init__(
        self,
        turn: Turn,
        cards: TurnCards,
        choices: GoBackChoices = _NO_CHOICES,
        clock: Callable[[], float] = time.monotonic,
        embeds: EmbedSource = _NO_EMBEDS,
    ):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add_css_class("harness-turn")
        self._card_makers = cards
        self._choices = choices
        self._embeds = embeds
        question = Gtk.Label(
            label=turn.question,
            xalign=0,
            wrap=True,
            wrap_mode=Pango.WrapMode.WORD_CHAR,
            selectable=True,
            halign=Gtk.Align.END,
        )
        question.add_css_class("harness-question")
        # A question of pictures alone has no words to put in a bubble.
        question.set_visible(bool(turn.question))
        self._turn = turn
        self._pencil = Gtk.Button(
            icon_name="document-edit-symbolic",
            valign=Gtk.Align.CENTER,
            visible=False,
            tooltip_text="Edit this question: it goes back to "
            "before it, with its files and everything said "
            "since",
        )
        self._pencil.add_css_class("flat")
        self._pencil.add_css_class("harness-quiet")
        self._pencil.connect("clicked", _edit)
        asked = Gtk.Box(spacing=4, halign=Gtk.Align.END)
        asked.add_css_class("harness-question-row")
        asked.append(self._pencil)
        asked.append(question)
        self.pictures = QuestionPictures(embeds.videos, background=embeds.background)
        self.pictures.draw(turn.attachments)
        self.append(self.pictures)
        self.append(asked)
        self.answer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.answer.add_css_class("harness-answer")
        self._selection = AnswerSelection(self.answer)
        self.append(self.answer)
        #: Pictures the answer's tools made or gave back: a painted wallpaper,
        #: or a PNG the model read.
        self.made = QuestionPictures(
            embeds.videos, MADE_LARGEST, Gtk.Align.START, background=embeds.background
        )
        self.append(self.made)
        self.record = ActivityRecord()
        self.append(self.record)
        self.working = WorkingRow(clock)
        self.append(self.working)
        self.extras = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.append(self.extras)
        self._blocks: list[Block] = []
        #: The answer its blocks were read from, and the style they were in.
        self._read: tuple[str, InlineStyle] | None = None
        self._widgets: list[Gtk.Widget] = []

    def edit(self) -> None:
        if self._choices.edit is not None:
            self._choices.edit(self._turn)

    def update(
        self, turn: Turn, style: InlineStyle, scheme: GtkSource.StyleScheme | None
    ) -> None:
        if self._read != (turn.answer, style):
            self._answer(turn.answer, style, scheme)
            self._read = (turn.answer, style)
        self._extras(turn)

    def _answer(
        self, answer: str, style: InlineStyle, scheme: GtkSource.StyleScheme | None
    ) -> None:
        blocks = parse(answer, style)
        keep = unchanged_prefix(self._blocks, blocks)
        # A picture or a video after a block still being written is taken
        # down with it; its widget is kept, so it is not decoded again. A
        # restyle forgets the blocks to draw all anew, so the two can differ.
        shown = {
            block: widget
            for block, widget in zip(
                self._blocks[keep:], self._widgets[keep:], strict=False
            )
            if isinstance(block, Embed)
        }
        for widget in self._widgets[keep:]:
            self.answer.remove(widget)
        self._widgets = self._widgets[:keep]
        for block in blocks[keep:]:
            kept = shown.pop(block, None) if isinstance(block, Embed) else None
            widget = kept or block_widget(
                block,
                scheme,
                self._embeds.folder(),
                self._embeds.fetch,
                self._embeds.videos,
            )
            self.answer.append(widget)
            self._widgets.append(widget)
        self._blocks = blocks
        self._selection.refresh(self.answer)

    @property
    def has_video(self) -> bool:
        """Whether a video is drawn in it, anywhere: the question's, the
        answer's or a tool's."""
        return (
            self.pictures.has_video
            or self.made.has_video
            or any(
                isinstance(block, Embed) and block.kind == "video"
                for block in self._blocks
            )
        )

    def restyle(
        self, turn: Turn, style: InlineStyle, scheme: GtkSource.StyleScheme | None
    ) -> None:
        """Redraw everything, for a Theme switch: inline colours are in markup."""
        self._blocks = []
        self._read = None
        self.update(turn, style, scheme)

    def _changes(self, turn: Turn) -> Gtk.Widget:
        chip = Gtk.Box(spacing=6, halign=Gtk.Align.START)
        chip.add_css_class("harness-chip")
        chip.append(Gtk.Image(icon_name="object-select-symbolic"))
        chip.append(
            Gtk.Label(
                label="  ·  ".join(c.summary for c in turn.changes),
                ellipsize=Pango.EllipsizeMode.END,
                max_width_chars=48,
            )
        )
        return chip

    def _meta_line(self, turn: Turn, said: str) -> Gtk.Widget:
        """The model and time, with the quiet actions on this answer."""
        line = Gtk.Box(spacing=6, halign=Gtk.Align.START)
        meta = Gtk.Label(label=said, xalign=0)
        meta.add_css_class("harness-meta")
        line.append(meta)
        try_again = self._choices.try_again
        if try_again is not None and self._choices.may_try_again(turn):
            again = Gtk.Button(
                icon_name="view-refresh-symbolic",
                tooltip_text="Try this question again: it goes back "
                "to before it, with its files, and is sent again",
            )
            again.add_css_class("flat")
            again.add_css_class("harness-quiet")
            again.connect("clicked", lambda _b: try_again(turn))
            line.append(again)
        return line

    def _extras(self, turn: Turn) -> None:
        self._clear_extras()
        self._turn = turn
        self.pictures.draw(turn.attachments)
        self.made.draw(
            made_pictures(change.picture for change in turn.changes)
            + tuple(picture for step in turn.steps for picture in step.pictures)
            + turn.shown
        )
        # Editing gives back only the words; with none, the question is lost.
        self._pencil.set_visible(
            bool(turn.question)
            and self._choices.edit is not None
            and self._choices.may_go_back(turn)
        )
        self.record.show_steps(turn.steps)
        if turn.state in (State.WAITING, State.ANSWERING):
            self.working.show_doing(turn.doing)
        else:
            self.working.stop()
        for widget in [*self._cards(turn), *self._endings(turn)]:
            self.extras.append(widget)

    def _clear_extras(self) -> None:
        child = self.extras.get_first_child()
        while child is not None:
            following = child.get_next_sibling()
            self.extras.remove(child)
            child = following

    def _cards(self, turn: Turn) -> list[Gtk.Widget]:
        """What an answer brought, in the order it is shown under the answer."""
        cards: list[Gtk.Widget] = []
        if turn.tasks:
            cards.append(task_list(turn.tasks))
        if turn.changes:
            cards.append(self._changes(turn))
        makers = self._card_makers
        cards += [makers.program(name) for name in turn.programs]
        if makers.proposal is not None:
            cards += [makers.proposal(proposal) for proposal in turn.proposals]
        if turn.admin is not None and makers.admin is not None:
            cards.append(makers.admin(turn.admin))
        if turn.held is not None and makers.approval is not None:
            cards.append(makers.approval(turn))
        if turn.form is not None and makers.form is not None:
            cards.append(makers.form(turn))
        return cards

    def _endings(self, turn: Turn) -> list[Gtk.Widget]:
        """How an answer ended: its error, its model and time, and its note."""
        endings: list[Gtk.Widget] = []
        if turn.state is State.FAILED:
            error = Gtk.Label(
                label=turn.error or "The answer failed.",
                xalign=0,
                wrap=True,
                selectable=True,
            )
            error.add_css_class("harness-error")
            endings.append(error)
        if turn.state in (State.DONE, State.STOPPED):
            parts = [turn.model.model] if turn.model else []
            if turn.state is State.STOPPED:
                parts.append("stopped")
            if turn.finished is not None:
                parts.append(datetime.fromtimestamp(turn.finished).strftime("%H:%M"))
            endings.append(self._meta_line(turn, "  ·  ".join(parts)))
        if turn.note:
            note = Gtk.Label(label=turn.note, xalign=0, wrap=True)
            note.add_css_class("harness-step-note")
            endings.append(note)
        return endings
