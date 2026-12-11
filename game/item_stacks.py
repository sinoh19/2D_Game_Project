"""Counts alongside item IDs keep equipment and legacy inventory APIs unchanged."""
from game.items import HOLY_WATER, POTION

STACKABLE = frozenset((POTION, HOLY_WATER))


def normalize_stacks(items, counts=None):
    """Merge consumables in place, preserving the first occupied slot and order."""
    saved = counts if isinstance(counts, list) else []
    amounts = []
    for index, item in enumerate(items):
        value = saved[index] if index < len(saved) else 1
        amount = value if type(value) is int and value > 0 else 1
        amounts.append((amount if item in STACKABLE else 1) if item else 0)
    first = {}
    for index, item in enumerate(items):
        if item not in STACKABLE:
            continue
        if item in first:
            amounts[first[item]] += amounts[index]
            items[index], amounts[index] = None, 0
        else:
            first[item] = index
    return amounts


def grouped_items(items):
    ids = list(items)
    counts = normalize_stacks(ids)
    return ([item for item in ids if item is not None],
            [count for item, count in zip(ids, counts) if item is not None])
