import pytest

from app.domain.initials import initials


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Marie Dupont", "MD"),
        ("marie dupont", "MD"),
        ("Jean-Luc", "JL"),
        ("Jean-Luc Mbarga", "JM"),
        ("Émilie Ngo", "ÉN"),
        ("émile Owona", "ÉO"),
        ("Ludwig van Beethoven", "LB"),
        ("Marie de la Fontaine", "MF"),
        ("van Gogh", "VG"),
        ("Cher", "CH"),
        ("  ali  ", "AL"),
        ("A", "A"),
        ("\U0001f525\U0001f525", "?"),
        ("", "?"),
        ("   ", "?"),
        ("李小龙", "李"),
        ("Zoë \U0001f525 Ateba", "ZA"),
        ("O'Neil Fon", "OF"),
        ("_admin_", "AD"),
    ],
)
def test_initials(name: str, expected: str) -> None:
    assert initials(name) == expected


def test_initials_never_exceed_two_characters_for_long_names() -> None:
    assert initials("Ngozi Chiamaka Adaeze Okonkwo Eze") == "NE"
