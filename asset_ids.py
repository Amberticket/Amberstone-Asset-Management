from sqlalchemy import update
from sqlalchemy.orm import Session

from ..models import AssetIdSequence


CATEGORY_PREFIXES = {
    "laptop": "LAP",
    "desktop": "DESK",
    "tablet": "TAB",
    "tabs": "TAB",
    "printer": "PRN",
    "printers": "PRN",
    "printer/scanner": "PRN",
    "scanner": "PRN",
    "phone": "PHN",
    "keyboard": "KBD",
    "mouse": "MOU",
    "pendrive": "PEN",
    "harddisk": "HDD",
}


def next_asset_code(db: Session, category: str) -> str:
    key = category.strip().lower()
    prefix = CATEGORY_PREFIXES.get(key)
    if prefix is None:
        raise ValueError(f"Unsupported major asset category: {category}")

    # Atomic increment. The migration seeds one row per prefix. The UPDATE is
    # held in the asset-creation transaction, preventing concurrent duplicates.
    statement = (
        update(AssetIdSequence)
        .where(AssetIdSequence.prefix == prefix)
        .values(last_value=AssetIdSequence.last_value + 1)
        .returning(AssetIdSequence.last_value)
    )
    number = db.scalar(statement)
    if number is None:
        raise RuntimeError(f"Asset ID counter {prefix} is not initialized.")
    return f"{prefix}-{number:03d}"


def reserve_asset_code(db: Session, code: str) -> None:
    """Move the counter past an imported ID so it is never issued again."""
    prefix, _, digits = code.rpartition("-")
    if prefix in CATEGORY_PREFIXES.values() and digits.isdigit():
        db.execute(
            update(AssetIdSequence)
            .where(AssetIdSequence.prefix == prefix, AssetIdSequence.last_value < int(digits))
            .values(last_value=int(digits))
        )
