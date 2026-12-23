"""
Lookups against the locally imported EVE Static Data Export (eve_sde)
"""

# Third Party
from eve_sde.models import ItemType


def find_item_type(name: str | None, partial: bool = False) -> ItemType | None:
    """
    Finds an item type by name, optionally falling back to a partial match.

    The SDE also carries unpublished types (NPC variants, test items) that can share a
    name with the real one, so published types win. Unpublished types still match when
    nothing else does: some, such as the Customs Office, exist in game.
    """
    if not name:
        return None
    ordered = ItemType.objects.order_by("-published", "id")
    item_type = ordered.filter(name__iexact=name).first()
    if item_type is None and partial:
        item_type = ordered.filter(name__icontains=name).first()
    return item_type
