from markdown_it import MarkdownIt


class AnswerParser(MarkdownIt):
    """CommonMark as a web page reads it, except that an answer may name files
    on this computer, which a web page refuses. They are never clickable:
    inline markup makes only web and mail links."""

    def validateLink(self, url: str) -> bool:
        return url.strip().lower().startswith("file:") or super().validateLink(url)
