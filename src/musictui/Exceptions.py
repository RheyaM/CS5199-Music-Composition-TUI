"""All custom exceptions used"""


class InvalidCharException(Exception):
    """Raised when an invalid character is input in string mode"""

    default_message = "An invalid character was input"

    def __init__(self, message: str | None = None, ch: str | None = None) -> None:
        super().__init__(message or self.default_message)
        self.ch = ch


class ExitTextBoxException(Exception):
    """Raised when the user inputs h to exit string_mode"""

    def __init__(self, *args: object) -> None:
        super().__init__(*args)


class NoLengthGivenException(Exception):
    """Raised when no note length is provided in string_mode"""

    def __init__(self, *args: object) -> None:
        super().__init__(*args)


class InvalidStringFormat(Exception):
    """Raised when the string does not match the expected format"""

    default = "String does not match expected format"

    def __init__(self, string: str | None = None) -> None:
        super().__init__(string or self.default)
        self.string = string


class EndOfPad(Exception):
    """Raised when the end of the pad is reached during writing"""

    def __init__(self, x: int | None = None):
        super().__init__("End of pad reached")
        self.x = x

class InvalidLengthFormat(InvalidStringFormat):
    """Raised when the length in the string representation is not valid"""

    def __init__(self, string: str | None = None) -> None:
        super().__init__("Invalid length: " + string)

class MissingStringFormat(InvalidStringFormat):
    """Raised when a mandatory part of the string representation is missing"""

    def __init__(self, string: str | None = None) -> None:
        super().__init__("Missing String Format: " + string)

# Future Exceptions to go here
