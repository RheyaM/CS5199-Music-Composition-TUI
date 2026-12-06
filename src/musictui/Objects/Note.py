class Note:
    def __init__(self, pitch: int) -> None:
        self.pitch = pitch  # Integer (x-coord on the stave)
        self.attribute : str | None = None

    def toggle_attribute(self, newattr : str) -> None:
        """Ammend the note's attribute"""
        if self.attribute == newattr:
            self.attribute = None
        elif newattr != "":
            self.attribute = newattr

    def sharp(self) -> bool:
        """Return True if the note is sharp"""
        if self.attribute == "sharp":
            return True
        return False

    def flat(self) -> bool:
        """Return True if the note is flat"""
        if self.attribute == "flat":
            return True
        return False

    def natural(self) -> bool:
        """Return True if the note is natural"""
        if self.attribute == "sharp":
            return True
        return False
