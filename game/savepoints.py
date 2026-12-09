"""Manual snapshots are independent of autosaves and never written on death."""
from datetime import datetime, timezone, timedelta
import math

RUN_FILES = ('save.json', 'world-state.json', 'chests.json', 'gates.json',
             'tutorial-bird.json', 'tutorial-progress.json')
STAT_NAMES = ('strength', 'agility', 'intelligence', 'luck')


def numeric(value, low, high):
    return (type(value) in (int, float) and math.isfinite(value)
            and low <= value <= high)


def save_world(field):
    player = field.player
    monsters = []
    for kind, specs, actors in (('slime', field.layout.get('enemies', []), field.enemies),
                                 ('lich', field.layout.get('liches', []), field.liches)):
        living = {actor.spawn_id: actor for actor in actors}
        for index, spec in enumerate(specs):
            identity = spec.get('id', -index - 1)
            actor = living.get(identity)
            record = {'id': identity, 'kind': kind, 'hp': actor.hp if actor else 0}
            if actor is not None:
                record.update(max_hp=actor.max_hp,
                              stats={name: getattr(actor, name, 0) for name in STAT_NAMES},
                              x=actor.x, y=actor.y, facing=actor.facing)
            monsters.append(record)
    field.app.storage.write('world-state.json', {
        'version': 1, 'scene': field.layout.get('mapId'),
        'revision': field.layout.get('stageRevision', 0),
        'player': {'hp': player.hp, 'max_hp': player.max_hp,
                   'stats': {name: getattr(player, name) for name in STAT_NAMES}},
        'monsters': monsters,
        'drops': [{'item': drop.item_id, 'x': drop.x, 'feet': drop.feet}
                  for drop in field.dropped_items]})


def restore_world(field):
    data = field.app.storage.read('world-state.json', {})
    if (data.get('scene') != field.layout.get('mapId')
            or data.get('revision', 0) != field.layout.get('stageRevision', 0)):
        return
    player = data.get('player', {})
    if isinstance(player, dict):
        maximum = player.get('max_hp')
        if numeric(maximum, 1, 10000) and numeric(player.get('hp'), 1, maximum):
            field.player.max_hp, field.player.hp = int(maximum), int(player['hp'])
        restore_stats(field.player, player.get('stats'))
    records = data.get('monsters', [])
    if not isinstance(records, list):
        return
    records = {(r.get('kind'), r.get('id')): r for r in records if isinstance(r, dict)
               and type(r.get('id')) is int and r.get('kind') in ('slime', 'lich')}
    for kind, actors in (('slime', field.enemies), ('lich', field.liches)):
        for actor in actors[:]:
            record = records.get((kind, actor.spawn_id), {})
            hp = record.get('hp')
            if hp == 0:
                actors.remove(actor)
            elif numeric(hp, 1, 10000):
                maximum = record.get('max_hp', actor.max_hp)
                if numeric(maximum, hp, 10000):
                    actor.max_hp, actor.hp = int(maximum), int(hp)
                    restore_stats(actor, record.get('stats'))
                    if (numeric(record.get('x'), actor.left, actor.right)
                            and numeric(record.get('y'), 0, field.layout['height'])):
                        actor.x, actor.y = float(record['x']), float(record['y'])
                    if record.get('facing') in (-1, 1):
                        actor.facing = record['facing']
    drops = data.get('drops')
    if isinstance(drops, list):
        from game.items import ITEMS, DroppedItem
        field.dropped_items[:] = [DroppedItem(d['item'], d['x'], d['feet']) for d in drops
                                 if isinstance(d, dict) and isinstance(d.get('item'), str)
                                 and d['item'] in ITEMS and numeric(d.get('x'), 0, field.width)
                                 and numeric(d.get('feet'), 0, field.layout['height'] + 32)]


def restore_stats(actor, values):
    if isinstance(values, dict):
        for name in STAT_NAMES:
            if numeric(values.get(name), 0, 1000):
                setattr(actor, name, int(values[name]))


def valid_slot(record, scene=None):
    if not isinstance(record, dict) or record.get('version') != 1:
        return False
    if not isinstance(record.get('scene'), str) or not record['scene']:
        return False
    if scene is not None and record.get('scene') != scene:
        return False
    if (not isinstance(record.get('time'), str) or len(record['time']) > 32
            or not numeric(record.get('hp'), 1, 10000)
            or not numeric(record.get('x'), 0, 1000000)):
        return False
    files = record.get('files', {})
    if not isinstance(files, dict) or not all(isinstance(files.get(n), dict) for n in RUN_FILES):
        return False
    position = files['save.json']
    player = files['world-state.json'].get('player', {})
    return (position.get('version') == 4 and isinstance(player, dict)
            and numeric(position.get('x'), 0, 1000000)
            and numeric(position.get('y'), 0, 1000000)
            and numeric(player.get('hp'), 1, 10000))


def slots(storage, scene=None):
    values = storage.read('manual-saves.json', {}).get('slots', [])
    values = values[:3] if isinstance(values, list) else []
    values += [None] * (3 - len(values))
    return [value if valid_slot(value, scene) else None for value in values]


def capture(storage):
    return {name: storage.read(name, {}) for name in RUN_FILES}


def apply_files(storage, files):
    # Only these known run files can be restored; settings and manual saves stay intact.
    for name in RUN_FILES:
        storage.write(name, files[name])


def write_slot(field, index):
    if not 0 <= index < 3:
        raise ValueError('저장 슬롯을 확인해 주세요.')
    if (field.player.hp <= 0 or field.encounter is not None or not field.player.grounded
            or field.dialogue.active):
        raise ValueError('전투가 끝난 뒤 바닥에 서서 저장해 주세요.')
    if any(actor.hp > 0 and abs(actor.x - field.x) < 224 and abs(actor.y - field.y) < 64
           for actor in (*field.enemies, *field.liches)):
        raise ValueError('적과 떨어진 안전한 곳에서 저장해 주세요.')
    if field.lich_projectiles:
        raise ValueError('날아오는 마법이 사라진 뒤 저장해 주세요.')
    field.save()
    values = slots(field.app.storage)
    timestamp = datetime.now(timezone(timedelta(hours=9))).strftime('%m/%d %H:%M')
    values[index] = {'version': 1, 'scene': field.layout.get('mapId'),
                     'revision': field.layout.get('stageRevision', 0),
                     'time': timestamp, 'name': field.layout.get('name', '스테이지 1'),
                     'x': round(field.x), 'hp': field.player.hp,
                     'files': capture(field.app.storage)}
    field.app.storage.write('manual-saves.json', {'version': 1, 'slots': values})


def load_slot(app, index):
    from game.scenes.field import FieldScene
    record = slots(app.storage)[index]
    if record is None:
        raise ValueError('불러올 수 있는 저장 지점이 없습니다.')
    from game.config import ROOT
    previous_map = app.map_path
    scene = record.get('scene')
    if scene == app.start_map_path.stem:
        target = app.start_map_path
    elif scene in ('dungeon_01', 'dungeon_02'):
        target = ROOT / 'maps' / (scene + '.tmj')
    else:
        raise ValueError('지원하지 않는 스테이지의 저장입니다.')
    previous = capture(app.storage)
    try:
        app.select_map(target)
        apply_files(app.storage, record['files'])
        field = FieldScene(app, app.storage.load_position())
        if record.get('revision') != field.layout.get('stageRevision', 0):
            raise ValueError('맵 구성이 변경된 저장입니다. 처음부터 시작해 주세요.')
        return field
    except Exception:
        app.select_map(previous_map)
        apply_files(app.storage, previous)
        raise
