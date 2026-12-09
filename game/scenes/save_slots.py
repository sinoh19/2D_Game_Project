"""Three manual save slots, also used as the death recovery choices."""
import pico2d as p2d
from game import drawing, savepoints
from game.config import SCALE


class SaveSlotsScene:
    BOUNDS = tuple((110, 96 + i * 47, 530, 135 + i * 47) for i in range(3))
    BACK = (210, 253, 430, 287)

    def __init__(self, app, previous=None, mode='load', field=None):
        self.app, self.previous, self.mode = app, previous, mode
        self.field = field
        self.values = savepoints.slots(app.storage)
        first = next((i for i, value in enumerate(self.values) if value), 3)
        self.selected = next((i for i, value in enumerate(self.values)
                              if value and value['scene'] == app.map_path.stem), first)
        if mode == 'save':
            self.selected = next((i for i, value in enumerate(self.values) if value is None),
                                 0 if self.selected == 3 else self.selected)
        self.message = ''
        self.elapsed = 0.0

    def update(self, dt):
        self.elapsed += max(0.0, dt)

    def activate(self, index):
        if self.mode == 'death' and self.elapsed < .6:
            return
        if index == 3:
            if self.mode == 'death':
                self.app.start_new_game()
            else:
                self.app.scene = self.previous
            return
        if self.mode == 'save':
            try:
                savepoints.write_slot(self.field, index)
                self.values = savepoints.slots(self.app.storage)
                self.message = f'{index + 1}번 슬롯에 저장했습니다.'
            except (OSError, ValueError) as error:
                self.message = str(error)
        elif self.values[index] is not None:
            from game.scenes.loading import LoadingScene
            self.app.scene = LoadingScene(self.app, lambda: savepoints.load_slot(self.app, index))

    def handle_event(self, event):
        if (self.mode == 'death' and not any(self.values) and event.type == p2d.SDL_KEYDOWN
                and event.key in (p2d.SDLK_UP, p2d.SDLK_DOWN, p2d.SDLK_w, p2d.SDLK_s)):
            self.selected = 3
            return
        if event.type == p2d.SDL_KEYDOWN:
            if event.key == p2d.SDLK_ESCAPE and self.mode != 'death':
                self.app.scene = self.previous
            elif event.key in (p2d.SDLK_DOWN, p2d.SDLK_s):
                self.selected = (self.selected + 1) % 4
            elif event.key in (p2d.SDLK_UP, p2d.SDLK_w):
                self.selected = (self.selected - 1) % 4
            elif event.key in (p2d.SDLK_RETURN, p2d.SDLK_SPACE):
                self.activate(self.selected)
            elif event.key in (p2d.SDLK_1, p2d.SDLK_2, p2d.SDLK_3):
                self.activate((p2d.SDLK_1, p2d.SDLK_2, p2d.SDLK_3).index(event.key))
        elif event.type in (p2d.SDL_MOUSEMOTION, p2d.SDL_MOUSEBUTTONDOWN):
            bounds = (*self.BOUNDS, self.BACK)
            index = next((i for i, box in enumerate(bounds)
                          if drawing.contains(box, event.x / SCALE, event.y / SCALE)), None)
            if self.mode == 'death' and not any(self.values) and index != 3:
                index = None
            if index is not None:
                self.selected = index
                if event.type == p2d.SDL_MOUSEBUTTONDOWN and event.button == p2d.SDL_BUTTON_LEFT:
                    self.activate(index)

    def centered(self, y, text, color=(235, 228, 212)):
        font = self.app.resources.small
        drawing.text(font, 320 - font.measure(text)[0] / 2, y, text, color)

    def draw(self):
        if self.mode == 'death' and self.elapsed < .6 and self.previous is not None:
            self.previous.draw()
            drawing.black_overlay(min(1.0, self.elapsed / .6))
            return
        drawing.rectangle((0, 0, 639, 359), (5, 6, 10), filled=True)
        drawing.rectangle((92, 35, 548, 326), (20, 21, 31), filled=True)
        drawing.rectangle((92, 35, 548, 326), (174, 134, 81))
        title = ('용병이 쓰러졌습니다' if self.mode == 'death' else
                 '저장할 슬롯 선택' if self.mode == 'save' else '저장 지점 선택')
        self.centered(66, title, (233, 195, 126))
        no_save = self.mode == 'death' and not any(self.values)
        if no_save:
            self.centered(145, '세이브를 생활화 합시다', (235, 203, 154))
            self.centered(180, '저장 지점이 없어 처음부터 시작합니다.')
        else:
            self.centered(84, '저장 지점의 체력과 아이템, 던전 진행이 복원됩니다.', (166, 164, 176))
            for i, (box, value) in enumerate(zip(self.BOUNDS, self.values)):
                selected = self.selected == i
                drawing.rectangle(box, (60, 45, 33) if selected else (29, 30, 42), filled=True)
                drawing.rectangle(box, (224, 189, 121) if selected else (95, 83, 68))
                if value:
                    stage = '2단계' if value['scene'] == 'dungeon_02' else '1단계'
                    text = f'{i + 1}  {stage}  ·  {value["time"]}'
                    detail = f'HP {value["hp"]}  ·  위치 {value["x"]}'
                    drawing.text(self.app.resources.small, 122, box[1] + 14, text)
                    drawing.text(self.app.resources.compact, 122, box[1] + 31, detail)
                else:
                    drawing.text(self.app.resources.small, 122, box[1] + 24, f'{i + 1}  빈 저장 슬롯')
        drawing.rectangle(self.BACK, (60, 45, 33) if self.selected == 3 else (29, 30, 42), filled=True)
        drawing.rectangle(self.BACK, (174, 134, 81))
        self.centered(276, '처음부터 시작' if self.mode == 'death' else '돌아가기')
        self.centered(310, self.message, (229, 174, 134))
