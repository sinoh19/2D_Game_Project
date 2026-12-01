"""Sample-accurate music gain using the bundled Windows x64 PCM callback."""
import ctypes
from pathlib import Path
import pico2d as p2d


class SmoothMusic:
    def __init__(self):
        rate, fmt, channels = ctypes.c_int(), ctypes.c_uint16(), ctypes.c_int()
        if not p2d.Mix_QuerySpec(ctypes.byref(rate), ctypes.byref(fmt), ctypes.byref(channels)):
            raise RuntimeError('SDL audio device is not open')
        if fmt.value != p2d.AUDIO_S16SYS:
            raise RuntimeError('Smooth music requires signed 16-bit native PCM')
        self.channels = channels.value
        self.active_chunk = None
        self.dll = ctypes.CDLL(str(Path(__file__).parent / 'native' / 'smooth_music_win64.dll'))
        self.dll.music_create.argtypes = [ctypes.c_int, ctypes.c_int]
        self.dll.music_create.restype = ctypes.c_void_p
        self.dll.music_play.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
        self.dll.music_gain.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_int]
        self.dll.music_silent.argtypes = [ctypes.c_void_p]
        self.dll.music_silent.restype = ctypes.c_int
        self.dll.music_current_gain.argtypes = [ctypes.c_void_p]
        self.dll.music_current_gain.restype = ctypes.c_double
        self.dll.music_destroy.argtypes = [ctypes.c_void_p]
        for name in ('music_play', 'music_gain', 'music_destroy'):
            getattr(self.dll, name).restype = None
        self.context = self.dll.music_create(rate.value, channels.value)
        if not self.context:
            raise RuntimeError('Could not allocate smooth music state')
        # CFUNCTYPE wraps a native address, not a Python callable. No GIL entry.
        self.callback = p2d.mix_func(ctypes.cast(self.dll.music_render, ctypes.c_void_p).value)
        p2d.Mix_HookMusic(self.callback, self.context)

    def play(self, chunk):
        data = chunk.wav.contents
        # SDL decoded the OGG to the current device's PCM format during loading.
        self.dll.music_play(self.context, data.abuf, data.alen // (2 * self.channels))
        self.active_chunk = chunk

    def set_gain(self, gain, milliseconds=60):
        self.dll.music_gain(self.context, float(gain), int(milliseconds))

    def silent(self):
        return bool(self.dll.music_silent(self.context))

    def current_gain(self):
        return self.dll.music_current_gain(self.context)

    def stop(self):
        self.dll.music_play(self.context, None, 0)
        self.active_chunk = None

    def close(self):
        if self.context:
            # Unhook while SDL synchronizes its audio thread, then release PCM/state.
            p2d.Mix_HookMusic(p2d.mix_func(), None)
            self.dll.music_destroy(self.context)
            self.context = None
            self.active_chunk = None
