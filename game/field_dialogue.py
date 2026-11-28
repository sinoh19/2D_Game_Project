"""A bottom-of-screen, typewriter dialogue window over the paused field."""
import json

import pico2d as p2d

from game import drawing
from game.config import ROOT


class FieldDialogue:
    CHARACTERS_PER_SECOND = 35
    TEXT_WIDTH = 568
    ROWS_PER_PAGE = 3

    def __init__(self, app):
        self.app = app
        script = ROOT / 'data' / 'tutorial_bird_dialogue.json'
        entries = json.loads(script.read_text(encoding='utf-8-sig'))
        if not isinstance(entries, list) or not entries:
            raise ValueError('해골 새 대사 파일에는 하나 이상의 대사가 필요합니다.')
        self.pages = []
        for entry in entries:
            if (not isinstance(entry, dict) or not all(
                    isinstance(entry.get(key), str) and entry[key].strip()
                    for key in ('speaker', 'text'))):
                raise ValueError('해골 새 대사는 speaker와 text 문자열로 지정하세요.')
            rows = self.wrap(entry['text'])
            for start in range(0, len(rows), self.ROWS_PER_PAGE):
                self.pages.append((entry['speaker'], rows[start:start + self.ROWS_PER_PAGE]))
        self.active = False
        self.index = 0
        self.progress = 0.0
        self.held = set()
        self.on_complete = None

    def wrap(self, text):
        rows = []
        for paragraph in text.split('\n'):
            remaining = paragraph
            if not remaining:
                rows.append('')
            while remaining:
                end = 1
                while (end < len(remaining)
                       and self.app.resources.normal.measure(remaining[:end + 1])[0] <= self.TEXT_WIDTH):
                    end += 1
                if end < len(remaining):
                    space = remaining.rfind(' ', 0, end + 1)
                    if space > 0:
                        end = space
                rows.append(remaining[:end])
                remaining = remaining[end:].lstrip(' ')
        return rows

    @property
    def character_count(self):
        return sum(len(row) for row in self.pages[self.index][1])

    def open(self, on_complete):
        self.index = 0
        self.progress = 0.0
        self.active = True
        self.on_complete = on_complete
        # The opening F press must be released before it advances dialogue.
        self.held = {p2d.SDLK_f}

    def close(self):
        self.active = False
        self.held.clear()
        self.on_complete = None

    def advance(self):
        if self.progress < self.character_count:
            self.progress = float(self.character_count)
        elif self.index + 1 < len(self.pages):
            self.index += 1
            self.progress = 0.0
        else:
            callback = self.on_complete
            self.close()
            if callback is not None:
                callback()

    def handle_event(self, event):
        if event.type == p2d.SDL_KEYUP:
            self.held.discard(event.key)
        elif event.type == p2d.SDL_WINDOWEVENT and getattr(event, 'event', None) == p2d.SDL_WINDOWEVENT_FOCUS_LOST:
            self.held.clear()
        elif event.type == p2d.SDL_KEYDOWN:
            if event.key in self.held or getattr(event, 'repeat', 0):
                return
            self.held.add(event.key)
            if event.key == p2d.SDLK_ESCAPE:
                self.close()
            elif event.key in (p2d.SDLK_f, p2d.SDLK_SPACE, p2d.SDLK_RETURN):
                self.advance()
        elif event.type == p2d.SDL_MOUSEBUTTONDOWN and event.button == p2d.SDL_BUTTON_LEFT:
            self.advance()

    def update(self, dt):
        self.progress = min(float(self.character_count),
                            self.progress + max(0.0, dt) * self.CHARACTERS_PER_SECOND)

    def draw(self):
        drawing.black_overlay(.16)
        drawing.rectangle((14, 246, 625, 354), (14, 16, 23), filled=True)
        drawing.rectangle((14, 246, 625, 354), (174, 134, 81))
        drawing.rectangle((18, 250, 621, 350), (65, 62, 68))
        for x in (14, 622):
            for y in (246, 351):
                drawing.rectangle((x, y, x + 3, y + 3), (224, 189, 121), filled=True)
        speaker, rows = self.pages[self.index]
        font = self.app.resources.normal
        name_width = max(70, font.measure(speaker)[0] + 20)
        drawing.rectangle((28, 234, 28 + name_width, 255), (24, 23, 31), filled=True)
        drawing.rectangle((28, 234, 28 + name_width, 255), (174, 134, 81))
        drawing.text(font, 38, 245, speaker, (224, 189, 121))
        visible = int(self.progress)
        for row, text in enumerate(rows):
            drawing.text(font, 36, 275 + row * 18, text[:max(0, visible)], (238, 235, 226))
            visible -= len(text)
        if self.progress >= self.character_count:
            label = '대화 끝' if self.index + 1 == len(self.pages) else '다음'
            drawing.text(self.app.resources.compact, 390, 337, f'F / SPACE / 클릭  {label}', (190, 177, 151))
