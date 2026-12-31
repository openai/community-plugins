"""Board notes shared by assembly packaging and the standalone BOM builder."""


def board_guide(recipe, config):
    """Only an explicitly mechanical recipe may omit the board guide."""
    mechanical = config.get("mechanical_only", False)
    if type(mechanical) is not bool:
        raise ValueError("mechanical_only must be a boolean")
    if mechanical and ((recipe / "boards").exists() or (recipe / "catalog/procurement.json").exists()
                       or config.get("inspection", {}).get("method") == "whoop-65"):
        raise ValueError("Board assemblies require boards.md. Remove mechanical_only and provide board notes.")
    guide = recipe / "boards.md"
    if guide.is_symlink():
        raise ValueError("Refusing symlink: boards.md")
    if mechanical and not guide.exists():
        return None
    if not guide.is_file():
        raise ValueError("Expected boards.md. For a purely mechanical assembly, set mechanical_only to true in assembly.json.")
    return guide
