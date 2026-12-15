"""All custom exceptions used"""


class InvalidCharException(Exception):
    """Raised when an invalid character is input in string mode"""

    default_message = "An invalid character was input"

    def __init__(self, message=None, ch=None) -> None:
        super().__init__(message or self.default_message)
        self.ch = ch


class ExitTextBoxException(Exception):
    """Raised when the user inputs h to exit string_mode"""

    def __init__(self, *args) -> None:
        super().__init__(*args)


class NoLengthGivenException(Exception):
    """Raised when no note length is provided in string_mode"""

    def __init__(self, *args) -> None:
        super().__init__(*args)


class InvalidStringFormat(Exception):
    """Raised when the string does not match the expected format"""

    def __init__(self, *args, string=None) -> None:
        super().__init__(*args)
        self.string = string


# Future Exceptions to go here
