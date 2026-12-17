"""Random text generator."""

import random
import string

SPECIAL_CHARACTERS = "!@#$%^&*()-_=+[]{};:,.?/"


def generate_text(
    length: int,
    *,
    use_russian: bool,
    use_english: bool,
    use_digits: bool,
    use_special_chars: bool,
    use_uppercase: bool,
    use_lowercase: bool,
    allow_spaces: bool = False,
) -> str:
    """Generate random text using the selected character groups and case."""

    if isinstance(length, bool) or not isinstance(length, int):
        raise TypeError("length must be an integer")

    if length <= 0:
        raise ValueError("length must be greater than zero")

    flags = (
        ("use_russian", use_russian),
        ("use_english", use_english),
        ("use_digits", use_digits),
        ("use_special_chars", use_special_chars),
        ("use_uppercase", use_uppercase),
        ("use_lowercase", use_lowercase),
        ("allow_spaces", allow_spaces),
    )

    for name, value in flags:
        if not isinstance(value, bool):
            raise TypeError(f"{name} must be a boolean")

    # First group: character categories.
    if not any(
        (
            use_russian,
            use_english,
            use_digits,
            use_special_chars,
        )
    ):
        use_russian = True
        use_english = True
        use_digits = True
        use_special_chars = True

    # Second group: letter case.
    if not use_uppercase and not use_lowercase:
        use_uppercase = True
        use_lowercase = True

    alphabet = ""

    if use_russian:
        russian_lower = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"

        if use_lowercase:
            alphabet += russian_lower

        if use_uppercase:
            alphabet += russian_lower.upper()

    if use_english:
        if use_lowercase:
            alphabet += string.ascii_lowercase

        if use_uppercase:
            alphabet += string.ascii_uppercase

    if use_digits:
        alphabet += string.digits

    if use_special_chars:
        alphabet += SPECIAL_CHARACTERS

    if allow_spaces:
        alphabet += " "

    if not alphabet:
        raise ValueError("At least one effective character set must be selected")

    return "".join(random.choices(alphabet, k=length))
