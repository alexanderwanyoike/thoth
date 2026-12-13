"""Answers parsed into blocks the drawer draws, with inline text as Pango markup."""

from __future__ import annotations

from pathlib import Path

import pytest

from thoth.markdown import (
    PAD,
    Code,
    Embed,
    Heading,
    InlineStyle,
    ListBlock,
    ListItem,
    Paragraph,
    Quote,
    Rule,
    Table,
    embed_file,
    first_line,
    parse,
    unchanged_prefix,
)

STYLE = InlineStyle(code_foreground="#e8e8e8", code_background="#2a2a2f")
CODE = '<span font_family="monospace" foreground="#e8e8e8" background="#2a2a2f">'


def only(text: str) -> object:
    (block,) = parse(text, STYLE)
    return block


class TestInline:
    def test_emphasis_becomes_pango_markup(self) -> None:
        assert only("a **b** *c* ~~d~~") == Paragraph("a <b>b</b> <i>c</i> <s>d</s>")

    def test_inline_code_is_monospace_on_its_own_background(self) -> None:
        assert only("run `ls -la` now") == Paragraph(
            f"run {CODE}{PAD}ls -la{PAD}</span> now"
        )

    def test_text_is_escaped_so_markup_in_an_answer_cannot_break_the_view(
        self,
    ) -> None:
        assert only("1 < 2 & 3 > 0") == Paragraph("1 &lt; 2 &amp; 3 &gt; 0")

    def test_html_in_an_answer_is_shown_not_interpreted(self) -> None:
        assert only("<b>loud</b>") == Paragraph("&lt;b&gt;loud&lt;/b&gt;")

    def test_a_line_break_inside_a_paragraph_is_a_space(self) -> None:
        assert only("one line\nand the next") == Paragraph("one line and the next")

    @pytest.mark.parametrize("ending", ["  \n", "\\\n"])
    def test_a_hard_break_stays_a_new_line(self, ending: str) -> None:
        assert only(f"one line{ending}and the next") == Paragraph(
            "one line\nand the next"
        )

    def test_code_is_escaped_too(self) -> None:
        assert only("`a<b>`") == Paragraph(f"{CODE}{PAD}a&lt;b&gt;{PAD}</span>")

    def test_web_links_are_links(self) -> None:
        assert only("[docs](https://wiki.archlinux.org/)") == Paragraph(
            '<a href="https://wiki.archlinux.org/">docs</a>'
        )

    @pytest.mark.parametrize(
        "target", ["file:///etc/shadow", "javascript:alert(1)", "/etc/passwd"]
    )
    def test_links_that_are_not_web_or_mail_are_only_text(self, target: str) -> None:
        block = only(f"[here]({target})")
        assert isinstance(block, Paragraph)
        assert "<a" not in block.markup
        assert "here" in block.markup

    def test_a_quote_in_a_link_cannot_escape_its_attribute(self) -> None:
        assert only('[x](https://a.org/"onclick)') == Paragraph(
            '<a href="https://a.org/%22onclick">x</a>'
        )


class TestBlocks:
    def test_headings_keep_their_level(self) -> None:
        assert parse("# One\n\n### Three", STYLE) == [
            Heading(1, "One"),
            Heading(3, "Three"),
        ]

    def test_a_fenced_block_is_code_with_its_language(self) -> None:
        assert only("```bash\nls -la\necho hi\n```") == Code("bash", "ls -la\necho hi")

    def test_a_fence_without_a_language_is_plain_code(self) -> None:
        assert only("```\nplain\n```") == Code(None, "plain")

    def test_an_unclosed_fence_is_code_so_far_while_it_streams(self) -> None:
        assert only("```python\nprint(") == Code("python", "print(")

    def test_bullets_and_numbers(self) -> None:
        assert only("- a\n- **b**") == ListBlock(
            (ListItem(0, "•", "a"), ListItem(0, "•", "<b>b</b>"))
        )
        assert only("3. c\n4. d") == ListBlock(
            (ListItem(0, "3.", "c"), ListItem(0, "4.", "d"))
        )

    def test_nested_lists_are_indented(self) -> None:
        assert only("- a\n  - b\n- c") == ListBlock(
            (ListItem(0, "•", "a"), ListItem(1, "◦", "b"), ListItem(0, "•", "c"))
        )

    def test_a_quote(self) -> None:
        assert only("> careful *now*") == Quote("careful <i>now</i>")

    def test_a_quote_inside_a_quote_is_one_quote_line_by_line(self) -> None:
        assert only("> one\n>\n> > two\n>\n> three") == Quote("one\ntwo\nthree")

    def test_only_the_first_paragraph_of_a_list_item_is_shown(self) -> None:
        assert only("- first\n\n  second\n- next") == ListBlock(
            (ListItem(0, "•", "first"), ListItem(0, "•", "next"))
        )

    def test_a_list_in_a_quote_comes_first_and_its_later_paragraphs_quote(
        self,
    ) -> None:
        assert parse("> - a\n>\n>   b\n> - c", STYLE) == [
            ListBlock((ListItem(0, "•", "a"), ListItem(0, "•", "c"))),
            Quote("b"),
        ]

    def test_a_table(self) -> None:
        assert only("| Package | Size |\n|---|---:|\n| gimp | 210 MB |") == Table(
            ("Package", "Size"), (("gimp", "210 MB"),)
        )

    def test_a_rule(self) -> None:
        assert parse("a\n\n---\n\nb", STYLE) == [Paragraph("a"), Rule(), Paragraph("b")]


class TestEmbeds:
    """Pictures and videos an answer shows, which the window draws in place."""

    def test_an_image_is_a_picture_block(self) -> None:
        assert only("![a shot](/home/tester/shot.png)") == Embed(
            "/home/tester/shot.png", "a shot", "image"
        )

    def test_a_picture_follows_the_text_it_was_written_in(self) -> None:
        assert parse("Here it is:\n![a shot](/home/tester/shot.png)", STYLE) == [
            Paragraph("Here it is:"),
            Embed("/home/tester/shot.png", "a shot", "image"),
        ]

    @pytest.mark.parametrize("name", ("demo.mp4", "demo.webm", "demo.MOV", "demo.mkv"))
    def test_an_image_of_a_video_file_is_a_video(self, name: str) -> None:
        assert only(f"![the demo](/home/tester/{name})") == Embed(
            f"/home/tester/{name}", "the demo", "video"
        )

    def test_a_link_to_a_picture_or_a_video_shows_it_after_its_text(self) -> None:
        assert parse("See [the demo](/home/tester/demo.mp4).", STYLE) == [
            Paragraph("See the demo."),
            Embed("/home/tester/demo.mp4", "the demo", "video"),
        ]

    def test_a_link_to_anything_else_shows_nothing_more(self) -> None:
        assert parse("See [notes](/home/tester/notes.txt).", STYLE) == [
            Paragraph("See notes.")
        ]

    def test_a_picture_in_a_list_follows_the_list(self) -> None:
        """A list is drawn as one block, so its pictures come after it."""
        assert parse("- before\n- ![after](/home/tester/after.png)", STYLE) == [
            ListBlock((ListItem(0, "\u2022", "before"), ListItem(0, "\u2022", ""))),
            Embed("/home/tester/after.png", "after", "image"),
        ]

    def test_a_picture_in_a_quote_follows_the_quote(self) -> None:
        assert parse("> look\n> ![it](/home/tester/it.png)", STYLE) == [
            Quote("look"),
            Embed("/home/tester/it.png", "it", "image"),
        ]

    @pytest.mark.parametrize(
        "markdown",
        (
            "![a shot](file:///home/tester/shot.png)",
            "[a shot](file:///home/tester/shot.png)",
        ),
    )
    def test_a_file_uri_is_a_picture_too(self, markdown: str) -> None:
        """The parser refuses file links by default, as a web page must."""
        (*_, last) = parse(markdown, STYLE)
        assert last == Embed("file:///home/tester/shot.png", "a shot", "image")

    def test_a_picture_on_the_web_is_shown(self) -> None:
        """Many have no extension in their address, so an image is a picture
        whatever its address ends with."""
        assert parse("![a shot](https://example.test/render?id=7)", STYLE) == [
            Embed("https://example.test/render?id=7", "a shot", "image")
        ]

    def test_a_link_to_a_video_on_the_web_is_shown_after_its_link(self) -> None:
        assert parse("[the demo](https://example.test/demo.mp4)", STYLE) == [
            Paragraph('<a href="https://example.test/demo.mp4">the demo</a>'),
            Embed("https://example.test/demo.mp4", "the demo", "video"),
        ]

    @pytest.mark.parametrize(
        "markdown",
        ("![a shot](http://example.test/shot.png)", "![a shot](ftp://e.test/s.png)"),
        ids=("http", "ftp"),
    )
    def test_a_picture_not_sent_securely_is_a_link_to_it(self, markdown: str) -> None:
        """Only https is fetched: what comes over plain http can be changed
        on the way."""
        (block,) = parse(markdown, STYLE)
        assert isinstance(block, Paragraph)
        assert "a shot" in block.markup

    def test_a_picture_written_into_the_answer_shows_its_words(self) -> None:
        assert parse("![a red dot](data:image/png;base64,iVBORw0KGgo=)", STYLE) == [
            Paragraph("a red dot")
        ]

    def test_a_picture_keeps_its_place_in_the_text(self) -> None:
        assert parse("See ![a](/home/tester/a.png) here", STYLE) == [
            Paragraph("See"),
            Embed("/home/tester/a.png", "a", "image"),
            Paragraph("here"),
        ]

    def test_a_paragraph_that_starts_with_a_picture_shows_it_first(self) -> None:
        assert parse("![a](/home/tester/a.png) and text", STYLE) == [
            Embed("/home/tester/a.png", "a", "image"),
            Paragraph("and text"),
        ]

    def test_a_picture_that_links_to_a_video_is_the_video(self) -> None:
        assert parse("[![a](/home/tester/a.png)](/home/tester/a.mp4)", STYLE) == [
            Embed("/home/tester/a.mp4", "a", "video")
        ]

    def test_a_picture_in_a_heading_follows_the_heading(self) -> None:
        assert parse("# Timer ![a](/home/tester/a.png)", STYLE) == [
            Heading(1, "Timer"),
            Embed("/home/tester/a.png", "a", "image"),
        ]

    def test_a_picture_in_a_table_follows_the_table(self) -> None:
        assert parse("| Look |\n|---|\n| ![a](/home/tester/a.png) |", STYLE) == [
            Table(("Look",), (("",),)),
            Embed("/home/tester/a.png", "a", "image"),
        ]

    def test_a_picture_inside_bold_text_follows_the_paragraph(self) -> None:
        """Split there, each run would hold half of a markup tag."""
        assert parse("**bold ![p](/home/tester/p.png) more**", STYLE) == [
            Paragraph("<b>bold  more</b>"),
            Embed("/home/tester/p.png", "p", "image"),
        ]

    def test_a_paragraph_that_is_only_a_bold_picture_leaves_no_empty_text(
        self,
    ) -> None:
        """An empty pair of tags would draw as a blank line above it."""
        assert parse("**![p](/home/tester/p.png)**", STYLE) == [
            Embed("/home/tester/p.png", "p", "image")
        ]

    def test_a_picture_that_is_a_web_links_text_keeps_the_link_its_words(
        self,
    ) -> None:
        assert parse(
            "[![p](/home/tester/p.png)](https://example.test/page)", STYLE
        ) == [
            Paragraph('<a href="https://example.test/page">p</a>'),
            Embed("/home/tester/p.png", "p", "image"),
        ]

    def test_a_picture_in_a_heading_in_a_quote_follows_the_quote(self) -> None:
        (*_, quote, embed) = parse("> # H ![p](/home/tester/p.png)\n> body", STYLE)
        assert (quote, embed) == (
            Quote("body"),
            Embed("/home/tester/p.png", "p", "image"),
        )


class TestEmbedFile:
    """Where a picture or a video the model named is on the computer."""

    FOLDER = Path("/home/tester/Code/timer")

    @pytest.mark.parametrize(
        ("source", "file"),
        (
            ("/home/tester/shot.png", Path("/home/tester/shot.png")),
            ("file:///home/tester/my%20shot.png", Path("/home/tester/my shot.png")),
            ("out/shot.png", Path("/home/tester/Code/timer/out/shot.png")),
            ("./shot.png", Path("/home/tester/Code/timer/shot.png")),
            ("file://localhost/home/tester/shot.png", Path("/home/tester/shot.png")),
        ),
    )
    def test_a_path_or_a_file_uri_is_a_file(self, source: str, file: Path) -> None:
        assert embed_file(source, self.FOLDER) == file

    @pytest.mark.parametrize(
        ("markdown", "file"),
        (
            ("![a](<my shot.png>)", "/home/tester/Code/timer/my shot.png"),
            ("![a](my%20shot.png)", "/home/tester/Code/timer/my shot.png"),
            (
                "![a](\u0444\u043e\u0442\u043e.png)",
                "/home/tester/Code/timer/\u0444\u043e\u0442\u043e.png",
            ),
            ("![a](shot.png?raw=1#top)", "/home/tester/Code/timer/shot.png"),
            ("![a](</home/tester/my shot.png>)", "/home/tester/my shot.png"),
        ),
    )
    def test_a_path_is_the_file_it_names_as_written(
        self, markdown: str, file: str
    ) -> None:
        """The parser percent-encodes every link; the file has the plain name."""
        (block,) = parse(markdown, STYLE)
        assert isinstance(block, Embed)
        assert embed_file(block.source, self.FOLDER) == Path(file)

    @pytest.mark.parametrize(
        "source",
        (
            "https://example.test/shot.png",
            "ftp://example.test/shot.png",
            "file://example.test/home/tester/shot.png",
        ),
    )
    def test_an_address_on_another_machine_is_not_a_file(self, source: str) -> None:
        assert embed_file(source, self.FOLDER) is None


class TestStreaming:
    def test_finished_blocks_are_kept_and_only_the_growing_one_redrawn(self) -> None:
        before = parse("# Title\n\nFirst para", STYLE)
        after = parse("# Title\n\nFirst paragraph is longer", STYLE)
        assert unchanged_prefix(before, after) == 1

    def test_identical_answers_need_nothing_redrawn(self) -> None:
        blocks = parse("a\n\nb", STYLE)
        assert unchanged_prefix(blocks, list(blocks)) == 2


class TestFirstLine:
    def test_an_answer_with_only_code_has_no_first_line(self) -> None:
        assert first_line("```\nls\n```") == ""
