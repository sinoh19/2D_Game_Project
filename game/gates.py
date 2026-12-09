"""Stage exits and internal passages with persistent rising lift gates."""
import math
from game import drawing
from game.config import SCALE, WINDOW_HEIGHT
from game.items import ITEMS
from game.audio import play_sound

INTERACTION_DISTANCE = 76
GUIDE_BLOCK_NOTICE = '문 앞에 무언가가 막고 있는 것 같다.'


class LiftGate:
    def __init__(self, spec, opened=False):
        self.spec=spec
        self.state='open' if opened else 'closed'
        self.clock=1.52 if opened else 0.0

    @property
    def height(self):return self.spec['bottom']-self.spec['openingTop']

    @property
    def lift(self):
        if self.state=='open':return self.height
        if self.state=='closed':return 0
        t=max(0.0,min(1.0,(self.clock-.12)/1.4))
        return min(self.height,math.floor(self.height*(t*t*(3-2*t))/2)*2)

    @property
    def rect(self):
        s=self.spec;bottom=s['bottom']-self.lift
        if bottom<=s['openingTop']:return None
        return (s['gateX'],s['openingTop'],s['gateX']+s['gateWidth'],bottom)

    def begin(self):
        if self.state!='closed':return False
        self.state='opening';self.clock=0.0
        return True

    def update(self,dt):
        if self.state=='opening':
            self.clock=min(1.52,self.clock+dt)
            if self.clock>=1.52:self.state='open'


class SidePassages:
    def __init__(self,scene,restore=True):
        self.scene=scene
        data=scene.app.storage.read('gates.json',{}) if restore else {}
        self.map_id=scene.layout.get('mapId','dungeon_01')
        opened=data.get('opened',[]) if data.get('scene')==self.map_id else []
        if not isinstance(opened,list):opened=[]
        self.gates=[LiftGate(s,s['id'] in opened) for s in scene.layout.get('sidePassages',[])]
        self.base_solids=list(scene.layout['solids'])
        self.base_solids += [(g.spec['left'],g.spec.get('top',0),g.spec['right'],g.spec['openingTop']) for g in self.gates]
        self.sync()

    def sync(self):
        self.scene.solids[:]=self.base_solids+[g.rect for g in self.gates if g.rect is not None]

    def nearby(self):
        player=self.scene.player
        candidates=[g for g in self.gates if abs(player.x-(g.spec['gateX']+g.spec['gateWidth']/2))<=INTERACTION_DISTANCE
                    and abs(player.y-g.spec['bottom'])<=24]
        return min(candidates,key=lambda g:abs(player.x-g.spec['gateX'])) if candidates else None

    def guide_blocked_gate(self):
        guide = getattr(self.scene, 'tutorial_bird', None)
        if guide is None or guide.state in ('hidden', 'following'):
            return None
        gate = min((gate for gate in self.gates if gate.spec.get('requiredKey')
                    and not gate.spec.get('isExit', False)),
                   key=lambda gate: gate.spec['gateX'], default=None)
        return gate if gate is not None and gate.state == 'closed' else None

    def guide_stop_x(self, gate):
        center = gate.spec['gateX'] + gate.spec['gateWidth'] / 2
        # Stop the player's leading edge before the normal interaction range.
        return center - INTERACTION_DISTANCE - self.scene.player.HALF_WIDTH - 1

    def guide_block_notice(self):
        self.scene.map_notice = GUIDE_BLOCK_NOTICE
        self.scene.map_notice_time = 2.5

    def restrict_before_guide(self):
        gate = self.guide_blocked_gate()
        if gate is None:
            return
        player = self.scene.player
        limit = self.guide_stop_x(gate)
        if player.x > limit:
            # Player-only restriction: jumps and dashes cannot bypass it, and
            # no invisible collider is added to props, monsters or projectiles.
            player.x = limit
            player.dash_time = None
            player.moving = False
            player.grounded = player.supported()
            self.guide_block_notice()

    def interact(self):
        blocked = self.guide_blocked_gate()
        if blocked is not None and self.scene.player.x >= self.guide_stop_x(blocked) - 18:
            self.guide_block_notice()
            return True
        gate=self.nearby()
        if gate is None or not self.scene.player.grounded or gate.state!='closed':
            return False
        if gate.spec.get('requiresLichDefeat') and any(lich.hp > 0 for lich in self.scene.liches):
            self.scene.map_notice = '리치를 쓰러뜨려야 출구를 열 수 있습니다.'
            self.scene.map_notice_time = 2.5
            return True
        required_key=gate.spec.get('requiredKey','')
        if required_key and required_key not in self.scene.chests.bag:
            self.scene.map_notice=f'잠긴 문입니다. {ITEMS[required_key].name}가 필요합니다.'
            self.scene.map_notice_time=2.5
            return True
        if not gate.begin():
            return False
        play_sound(self.scene.app, 'gate', x=gate.spec['gateX'])
        if required_key:
            self.scene.map_notice=f'{ITEMS[required_key].name}로 문을 열었습니다.'
            self.scene.map_notice_time=2.5
        self.save()
        return True

    def update(self,dt):
        for gate in self.gates:gate.update(dt)
        self.sync()

    def reached_exit(self):
        player = self.scene.player
        return any(
            gate.spec.get('isExit', gate.spec['id'] == 'exit' and gate.spec['side'] == 'right')
            and gate.state == 'open'
            and (player.x >= gate.spec['gateX'] + gate.spec['gateWidth'] / 2
                 if gate.spec['side'] == 'right'
                 else player.x <= gate.spec['gateX'] + gate.spec['gateWidth'] / 2)
            and gate.spec['openingTop'] + player.HEIGHT <= player.y <= gate.spec['bottom'] + 16
            for gate in self.gates
        )

    def save(self):
        # A gate already being opened resumes fully open, rather than trapping
        # a player who saved while standing in its opening.
        opened=[g.spec['id'] for g in self.gates if g.state!='closed']
        self.scene.app.storage.write('gates.json',{'version':1,'scene':self.map_id,'opened':opened})

    def draw(self,camera):
        assets=self.scene.assets
        for gate in self.gates:
            s=gate.spec
            if s['right']<camera or s['left']>camera+assets.view_width:continue
            # Keep the shared dungeon panorama visible through the passage.
            # Draw the gate behind the stone. A four-pixel continuation
            # enters the header pocket, closing the tiny alpha-edge gap
            # without shifting the panel's floor contact or collider.
            gx=s['gateX']-camera;w=s['gateWidth']
            remaining=max(0,gate.height-gate.lift)
            if remaining:
                jitter=1 if gate.state=='opening' and int(gate.clock*24)%3==1 else 0
                panel=assets.images['lift_gate']
                source_height=max(1,min(panel.h,round(panel.h*remaining/gate.height)))
                panel.clip_draw(0,0,panel.w,source_height,(gx+w/2+jitter)*SCALE,
                    WINDOW_HEIGHT-(s['openingTop']+remaining/2)*SCALE,w*SCALE,remaining*SCALE)
                panel.clip_draw(0,min(panel.h-4,source_height),panel.w,4,(gx+w/2+jitter)*SCALE,
                    WINDOW_HEIGHT-(s['openingTop']-2)*SCALE,w*SCALE,4*SCALE)
            cap_top=s['openingTop']-32
            for x in range(s['left'],s['right'],32):
                edge=None
                if s['side'] in ('left','center') and x==s['right']-32:edge='right'
                if s['side'] in ('right','center') and x==s['left']:edge='left'
                for y in range(s.get('top',0),cap_top,32):
                    key='passage_wall_'+edge if edge else 'Fill'
                    assets.tile(key,x,y,32,min(32,cap_top-y),camera)
                # The underside and exposed side share the original rock
                # material and an actual bottom corner, without an overhang.
                cap='passage_corner_b'+('r' if edge=='right' else 'l') if edge else 'passage_ceiling'
                assets.tile(cap,x,cap_top,32,32,camera)

    def draw_hint(self):
        gate=self.nearby()
        if gate is None or gate.state != 'closed':
            return
        label = 'F'
        font = self.scene.app.resources.small
        width, height = font.measure(label)
        x = max(10, min(630 - width, round(self.scene.x - self.scene.camera_x - width / 2)))
        y = max(34, round(self.scene.y - 68))
        top = y - height // 2
        drawing.rectangle((x - 5, top - 3, x + width + 4, top + height + 2),
                          (18, 19, 25), filled=True)
        drawing.text(font, x, y, label, (210, 205, 183))
