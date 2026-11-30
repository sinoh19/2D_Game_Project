"""A bottom-of-screen, typewriter dialogue window over the paused field."""
import json

import pico2d as p2d

from game import drawing
from game.config import ROOT, SCALE


class FieldDialogue:
    CHARACTERS_PER_SECOND = 35
    TEXT_WIDTH = 568
    ROWS_PER_PAGE = 3
    CHOICE_BOUNDS = ((390, 160, 620, 191), (390, 196, 620, 227))

    def __init__(self, app):
        self.app = app
        script = ROOT / 'data' / 'tutorial_bird_dialogue.json'
        data = json.loads(script.read_text(encoding='utf-8-sig'))
        entries = data.get('intro') if isinstance(data, dict) else None
        self.intro_pages = self.build_pages(entries)
        self.after_pages = self.build_pages(data.get('afterAwakening'))
        self.pages = self.intro_pages
        self.choices = data.get('choices')
        if (not isinstance(self.choices, list) or len(self.choices) != 2
                or any(not isinstance(choice, dict)
                       or not isinstance(choice.get('text'), str) or not choice['text'].strip()
                       for choice in self.choices)
                or [choice.get('action') for choice in self.choices] != ['awaken', 'cancel']):
            raise ValueError('해골 새 선택지는 awaken과 cancel 두 항목으로 지정하세요.')
        reaction = data.get('reaction')
        if (not isinstance(reaction, dict) or not isinstance(reaction.get('text'), str)
                or not reaction['text'].strip() or not isinstance(reaction.get('speaker', ''), str)):
            raise ValueError('석상 반응 대사에는 text 문자열이 필요합니다.')
        self.reaction = (reaction.get('speaker', ''), self.wrap(reaction['text']))
        if len(self.reaction[1]) > self.ROWS_PER_PAGE:
            raise ValueError('석상 반응 대사는 대화창 3줄 이내로 지정하세요.')
        self.active = False
        self.phase = 'closed'
        self.selected_choice = 0
        self.index = 0
        self.progress = 0.0
        self.held = set()
        self.on_complete = None
        self.on_after_complete = None

    def build_pages(self, entries):
        if not isinstance(entries, list) or not entries:
            raise ValueError('해골 새 대사 파일에는 하나 이상의 대사가 필요합니다.')
        pages = []
        for entry in entries:
            if (not isinstance(entry, dict) or not all(
                    isinstance(entry.get(key), str) and entry[key].strip()
                    for key in ('speaker', 'text'))):
                raise ValueError('해골 새 대사는 speaker와 text 문자열로 지정하세요.')
            rows = self.wrap(entry['text'])
            for start in range(0, len(rows), self.ROWS_PER_PAGE):
                pages.append((entry['speaker'], rows[start:start + self.ROWS_PER_PAGE]))
        return pages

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
    def current_page(self):
        return self.reaction if self.phase == 'reaction' else self.pages[self.index]

    @property
    def character_count(self):
        return sum(len(row) for row in self.current_page[1])

    def open(self, on_complete, on_after_complete=None):
        self.pages = self.intro_pages
        self.index = 0
        self.progress = 0.0
        self.active = True
        self.phase = 'intro'
        self.selected_choice = 0
        self.on_complete = on_complete
        self.on_after_complete = on_after_complete
        # The opening F press must be released before it advances dialogue.
        self.held = {p2d.SDLK_f}

    def start_after_awakening(self):
        self.pages = self.after_pages
        self.phase = 'after'
        self.index = 0
        self.progress = 0.0

    def open_lines(self, entries, on_complete=None):
        """Use the same dialogue window for field and battle guide lessons."""
        self.pages = self.build_pages(entries)
        self.index = 0
        self.progress = 0.0
        self.active = True
        self.phase = 'guide'
        self.held.clear()
        self.on_complete = None
        self.on_after_complete = on_complete

    def close(self):
        # The chosen awakening must finish before its follow-up conversation.
        if self.phase == 'reaction':
            return
        callback = self.on_after_complete if self.phase in ('after', 'guide') else None
        self.active = False
        self.phase = 'closed'
        self.held.clear()
        self.on_complete = None
        self.on_after_complete = None
        if callback is not None:
            callback()

    def advance(self):
        if self.phase not in ('intro', 'after', 'guide'):
            return
        if self.progress < self.character_count:
            self.progress = float(self.character_count)
        elif self.index + 1 < len(self.pages):
            self.index += 1
            self.progress = 0.0
        elif self.phase == 'intro':
            self.phase = 'choices'
        else:
            self.close()

    def choose(self, index):
        if self.phase != 'choices':
            return
        if self.choices[index]['action'] == 'cancel':
            self.close()
            return
        callback = self.on_complete
        self.on_complete = None
        self.phase = 'reaction'
        self.progress = float(self.character_count)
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
            elif self.phase == 'choices':
                if event.key in (p2d.SDLK_UP, p2d.SDLK_DOWN):
                    self.selected_choice = 1 - self.selected_choice
                elif event.key in (p2d.SDLK_1, p2d.SDLK_2):
                    self.choose(0 if event.key == p2d.SDLK_1 else 1)
                elif event.key in (p2d.SDLK_f, p2d.SDLK_SPACE, p2d.SDLK_RETURN):
                    self.choose(self.selected_choice)
            elif event.key in (p2d.SDLK_f, p2d.SDLK_SPACE, p2d.SDLK_RETURN):
                self.advance()
        elif event.type == p2d.SDL_MOUSEMOTION and self.phase == 'choices':
            for index, bounds in enumerate(self.CHOICE_BOUNDS):
                if drawing.contains(bounds, event.x / SCALE, event.y / SCALE):
                    self.selected_choice = index
                    break
        elif event.type == p2d.SDL_MOUSEBUTTONDOWN and event.button == p2d.SDL_BUTTON_LEFT:
            if self.phase == 'choices':
                for index, bounds in enumerate(self.CHOICE_BOUNDS):
                    if drawing.contains(bounds, event.x / SCALE, event.y / SCALE):
                        self.choose(index)
                        break
            else:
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
        speaker, rows = self.current_page
        font = self.app.resources.normal
        if speaker:
            name_width = max(70, font.measure(speaker)[0] + 20)
            drawing.rectangle((28, 234, 28 + name_width, 255), (24, 23, 31), filled=True)
            drawing.rectangle((28, 234, 28 + name_width, 255), (174, 134, 81))
            drawing.text(font, 38, 245, speaker, (224, 189, 121))
        visible = int(self.progress)
        for row, text in enumerate(rows):
            drawing.text(font, 36, 275 + row * 18, text[:max(0, visible)], (238, 235, 226))
            visible -= len(text)
        if self.phase == 'choices':
            for index, (choice, bounds) in enumerate(zip(self.choices, self.CHOICE_BOUNDS)):
                highlighted = index == self.selected_choice
                drawing.rectangle(bounds, (46, 39, 35) if highlighted else (18, 19, 27), filled=True)
                drawing.rectangle(bounds, (224, 189, 121) if highlighted else (87, 77, 65))
                drawing.text(font, bounds[0] + 12, bounds[1] + 16,
                             f'{index + 1}. {choice["text"]}',
                             (246, 231, 202) if highlighted else (185, 180, 172))
            drawing.text(self.app.resources.compact, 384, 337, '1 / 2 선택 · 방향키 / SPACE / 클릭', (190, 177, 151))
        elif self.phase in ('intro', 'after', 'guide') and self.progress >= self.character_count:
            label = '대화 끝' if self.phase in ('after', 'guide') and self.index + 1 == len(self.pages) else '다음'
            drawing.text(self.app.resources.compact, 390, 337, f'F / SPACE / 클릭  {label}', (190, 177, 151))
