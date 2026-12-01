"""Quiet dungeon ambience and event-driven, rate-limited SDL sound cues."""
import json
import time
import pico2d as p2d
from pico2d import pico2d as backend
from game.config import ASSETS


# The approved heavy swing's strongest 10ms window begins 0.13s into the WAV.
SWING_PEAK_SECONDS = .13


def play_sound(app, cue, *, x=None, loop=False, fade_in_ms=0):
    audio = getattr(app, 'audio', None)
    if audio is not None:
        if loop or fade_in_ms:
            return audio.play(cue, x=x, loop=loop, fade_in_ms=fade_in_ms,
                              owner=getattr(app, 'scene', None))
        return audio.play(cue, x=x)


def stop_sound(app, token, *, fade_ms=0):
    audio = getattr(app, 'audio', None)
    if audio is not None:
        audio.stop(token, fade_ms=fade_ms)


class GameAudio:
    def __init__(self, sfx_volume=100, bgm_volume=100):
        self.enabled = bool(backend.audio_on)
        self.sfx_volume = max(0, min(100, round(sfx_volume)))
        self.bgm_volume = max(0, min(100, round(bgm_volume)))
        self.sounds = {}
        self.music = {}
        self.last_played = {}
        self.channel_tokens = {}
        self.loop_voices = {}
        self.serial = 0
        self.current_music = None
        self.music_volume = 0.0
        self.field = None
        self.missing = []
        self.manifest = json.loads((ASSETS / 'audio/manifest.json').read_text(encoding='utf-8'))
        if not self.enabled:
            return
        p2d.Mix_AllocateChannels(24)
        for name, spec in self.manifest['sounds'].items():
            try:
                sound = p2d.load_wav(str(ASSETS / 'audio' / spec['file']))
                sound.set_volume(round(spec['volume'] * self.sfx_volume / 100))
                self.sounds[name] = sound
            except (OSError, RuntimeError):
                self.missing.append(name)
        for name, spec in self.manifest['music'].items():
            try:
                self.music[name] = p2d.load_music(str(ASSETS / 'audio' / spec['file']))
            except (OSError, RuntimeError):
                self.missing.append(name)
        if self.missing:
            print('Audio unavailable:', ', '.join(self.missing))

    def set_volumes(self, *, sfx=None, bgm=None):
        if sfx is not None:
            self.sfx_volume = max(0, min(100, round(sfx)))
            # Chunk gain also updates active voices without changing fading channels.
            for cue, sound in self.sounds.items():
                sound.set_volume(round(self.manifest['sounds'][cue]['volume'] * self.sfx_volume / 100))
        if bgm is not None:
            self.bgm_volume = max(0, min(100, round(bgm)))
            if self.enabled:
                p2d.Mix_VolumeMusic(round(self.music_volume * self.bgm_volume / 100))

    def play(self, cue, *, x=None, loop=False, fade_in_ms=0, owner=None):
        sound = self.sounds.get(cue)
        if not self.enabled or sound is None:
            return
        now = time.monotonic()
        cooldown = self.manifest['sounds'][cue]['cooldown']
        if now - self.last_played.get(cue, -999) < cooldown:
            return
        gain = 1.0
        if x is not None and self.field is not None:
            distance = abs(x - self.field.player.x)
            if distance > 560:
                return
            gain = max(.16, 1 - max(0, distance - 70) / 500)
        # Configure a free voice before starting it. Setting Mix_Volume after
        # Mix_FadeInChannel overrides its initial silence and can create clicks.
        channel = next((index for index in range(24) if not p2d.Mix_Playing(index)), None)
        if channel is None:
            return
        p2d.Mix_Volume(channel, round(128 * gain))
        repeats = -1 if loop else 0
        channel = (p2d.Mix_FadeInChannel(channel, sound.wav, repeats, int(fade_in_ms))
                   if fade_in_ms > 0 else p2d.Mix_PlayChannel(channel, sound.wav, repeats))
        if channel >= 0:
            self.last_played[cue] = now
            self.serial += 1
            token = (channel, self.serial)
            self.channel_tokens[channel] = token
            self.loop_voices.pop(channel, None)
            if loop:
                self.loop_voices[channel] = (token, owner)
            return token

    def stop(self, token, *, fade_ms=0):
        # A finished voice's channel may have been reused for another cue.
        if token is not None and self.channel_tokens.get(token[0]) == token:
            if fade_ms > 0:
                p2d.Mix_FadeOutChannel(token[0], int(fade_ms))
            else:
                p2d.Mix_HaltChannel(token[0])
            self.channel_tokens.pop(token[0], None)
            self.loop_voices.pop(token[0], None)

    def update(self, scene, dt):
        if not self.enabled:
            return
        paused = False
        # Menu overlays retain the underlying ambience; transitions switch at
        # their existing scene handoff instead of restarting music every frame.
        while type(scene).__name__ in ('PauseScene', 'SettingsScene'):
            paused = True
            scene = scene.previous
        name = type(scene).__name__
        if name in ('MeleeTransitionScene', 'MeleeExitScene'):
            scene = scene.destination
            name = type(scene).__name__
        # A looping charge belongs to its battle, including while paused.
        # Fade it away when that scene is replaced or its exit fade begins.
        for channel, (token, owner) in tuple(self.loop_voices.items()):
            if owner is not scene:
                self.stop(token, fade_ms=180)
        self.field = scene if name == 'FieldScene' else getattr(scene, 'field', None)
        desired = 'dungeon' if name == 'FieldScene' else 'battle' if name == 'MeleeScene' else None
        if desired not in self.music:
            desired = None
        dialogue = getattr(scene, 'dialogue', None)
        duck = .5 if paused else .62 if dialogue is not None and dialogue.active else 1.0
        target = self.manifest['music'][desired]['volume'] * duck if desired is not None else 0
        if desired != self.current_music:
            target = 0
        step = max(0.0, dt) * 100
        self.music_volume += max(-step, min(step, target - self.music_volume))
        p2d.Mix_VolumeMusic(round(self.music_volume * self.bgm_volume / 100))
        if self.music_volume <= .01 and desired != self.current_music:
            p2d.Mix_HaltMusic()
            self.current_music = desired
            if desired is not None:
                self.music[desired].repeat_play()
                self.music[desired].set_volume(0)

    def close(self):
        if self.enabled:
            p2d.Mix_HaltMusic()
            p2d.Mix_HaltChannel(-1)
        self.field = None
        self.channel_tokens.clear()
        self.loop_voices.clear()
        self.sounds.clear()
        self.music.clear()
        self.enabled = False
