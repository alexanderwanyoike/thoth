from thoth.titles import title_of


def test_a_title_is_the_first_line_of_the_question() -> None:
    assert title_of("Make a timer\nwith a bell") == "Make a timer"


def test_a_question_of_pictures_alone_has_a_title() -> None:
    """Review of #191: a picture sent with no text broke every title."""
    assert title_of("") == "Pictures and videos"
    assert title_of("  \n ") == "Pictures and videos"
