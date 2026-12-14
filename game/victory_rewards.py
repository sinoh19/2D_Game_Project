"""One persisted three-way reward choice per completed field encounter."""
from random import choice

from game.items import HOLY_WATER, POTION, RING_IDS


def make_rewards():
    return [{'item': POTION, 'count': 2},
            {'item': HOLY_WATER, 'count': 1},
            {'item': choice(RING_IDS), 'count': 1}]


def restore_rewards(value):
    if not isinstance(value, list) or len(value) != 3:
        return None
    allowed = ((POTION,), (HOLY_WATER,), RING_IDS)
    amounts = (2, 1, 1)
    result = []
    for record, ids, count in zip(value, allowed, amounts):
        if (not isinstance(record, dict) or record.get('item') not in ids
                or type(record.get('count')) is not int or record['count'] != count):
            return None
        result.append({'item': record['item'], 'count': count})
    return result
