"""One error type for everything a person can get wrong."""

from __future__ import annotations

MESSAGES = {
    "required": "{field}: please fill this in.",
    "too_long": "{field}: keep it under {max} characters.",
    "not_a_number": "{field}: '{value}' isn't a number.",
    "out_of_range": "{field}: use a number from {min} to {max}.",
    "unknown_choice": "{field}: '{value}' isn't one of the choices.",
    "duplicate_name": "{field}: '{value}' is already on the list.",
    "too_many": "{field}: the most you can have is {max}.",
    "no_weight": "{field}: at least one part that always counts needs a weight above 0.",
    "not_found": "{field}: there is none with that number.",
    "not_empty": "Your grade book already has courses in it.",
    "not_a_backup": "That file isn't a Course Grades Tracker backup.",
    "newer_backup": "That backup was made by a newer version of the app.",
    "nothing_to_import": "There were no courses to add.",
    "unreadable_table": "I couldn't find a course name column in that table.",
}


class InvalidInput(ValueError):
    """Input that can't be accepted. `code` picks the message, in any language."""

    def __init__(self, code: str, field: str = "", **details: object) -> None:
        self.code = code
        self.field = field
        self.details = {name: str(value) for name, value in details.items()}
        label = field.replace("_", " ")
        super().__init__(MESSAGES[code].format(field=label.capitalize(), **self.details))


class NotFound(InvalidInput):
    def __init__(self, field: str) -> None:
        super().__init__("not_found", field)
