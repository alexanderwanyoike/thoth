"""A Screen names what the person picked with @ by its path or URI, and the
Engine reads it to the model; only what @ offers in the folder may go."""

from pathlib import Path

from thoth.conversations import OfferedPicks
from thoth.picker import Entry, Reference
from thoth.programs import NoSuchProgram

HOME = Path("/home/tester")
TIMER = HOME / "Code" / "timer"
WIKI = Entry("resource", "wiki://pages/home", "home", "wiki")


def picked(kind: str, key: str) -> Reference:
    return Reference(Entry(kind, key, Path(key).name, ""), start=0, end=1)


def files(name: str) -> list[Path]:
    if name != "timer":
        raise NoSuchProgram(name)
    return [Path("main.py"), Path("docs/a#b.md"), Path("key"), Path("dot/id_ed25519")]


#: Where each path really is; a link in the Program points elsewhere.
LINKS = {TIMER / "key": HOME / ".ssh" / "id_ed25519", TIMER / "dot": HOME / ".ssh"}


def real(path: Path) -> Path:
    for link, target in LINKS.items():
        if path == link or path.is_relative_to(link):
            return target / path.relative_to(link)
    return path


def picks() -> OfferedPicks:
    return OfferedPicks(
        HOME, files, lambda folder: [WIKI] if folder == TIMER else [], real
    )


def test_a_programs_file_picked_in_its_folder_goes() -> None:
    main = picked("file", f"{TIMER}/main.py")
    odd = picked("file", f"{TIMER}/docs/a#b.md")
    assert picks().unpicked((main, odd), TIMER) is None


def test_a_file_at_home_is_never_offered() -> None:
    """@ offers files only in a Program's folder, so a loose Conversation's
    home folder offers none, ~/.ssh among them."""
    secret = picked("file", f"{HOME}/.ssh/id_ed25519")
    assert picks().unpicked((secret,), None) == secret


def test_a_path_written_another_way_is_not_the_offered_file() -> None:
    """opencode reads %2e%2e, a backslash, or what comes before a ? as a
    different file than the words say; only the exact offered path goes."""
    for key in (
        f"{TIMER}/%2e%2e/%2e%2e/.ssh/id_ed25519",
        f"{TIMER}/a\\..\\..\\..\\.ssh/id_ed25519",
        f"{HOME}/.ssh/id_ed25519?/../../Code/timer/main.py",
    ):
        bad = picked("file", key)
        assert picks().unpicked((bad,), TIMER) == bad


def test_a_folder_a_screen_chose_offers_only_what_a_program_there_has() -> None:
    shadow = picked("file", "/etc/shadow")
    assert picks().unpicked((shadow,), Path("/")) == shadow


def test_a_resource_goes_only_when_offered_in_the_folder() -> None:
    page = Reference(WIKI, start=0, end=4)
    disk = picked("resource", f"file://{HOME}/.ssh/id_ed25519")
    assert picks().unpicked((page,), TIMER) is None
    assert picks().unpicked((disk,), TIMER) == disk
    assert picks().unpicked((page,), HOME) == page


def test_skills_and_servers_are_not_read_from_disk_and_go() -> None:
    review = picked("skill", "review")
    assert picks().unpicked((review,), HOME) is None


def test_a_programs_file_that_is_a_link_out_of_its_folder_is_not_offered() -> None:
    """A cloned Program can hold a link to ~/.ssh; opencode follows it."""
    key = picked("file", f"{TIMER}/key")
    inside = picked("file", f"{TIMER}/dot/id_ed25519")
    assert picks().unpicked((key,), TIMER) == key
    assert picks().unpicked((inside,), TIMER) == inside


def test_a_program_whose_files_cannot_be_listed_offers_none() -> None:
    """A folder the catalog cannot read must stop the pick, not the turn."""

    def unreadable(name: str) -> list[Path]:
        raise PermissionError(name)

    main = picked("file", f"{TIMER}/main.py")
    subject = OfferedPicks(HOME, unreadable, lambda _folder: [], real)
    assert subject.unpicked((main,), TIMER) == main
