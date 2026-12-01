/* Original PCM music mixer. No Python, allocation or I/O in the audio callback. */
#include <windows.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct {
    CRITICAL_SECTION lock;
    const int16_t *pcm;
    size_t frames, position;
    int rate, channels, remaining;
    double gain, target, step;
} Music;

__declspec(dllexport) Music *music_create(int rate, int channels) {
    if (rate <= 0 || channels < 1 || channels > 8) return NULL;
    Music *m = (Music *)calloc(1, sizeof(Music));
    if (!m) return NULL;
    InitializeCriticalSection(&m->lock);
    m->rate = rate; m->channels = channels;
    return m;
}

__declspec(dllexport) void music_play(Music *m, const int16_t *pcm, size_t frames) {
    EnterCriticalSection(&m->lock);
    m->pcm = pcm; m->frames = frames; m->position = 0;
    m->gain = m->target = m->step = 0; m->remaining = 0;
    LeaveCriticalSection(&m->lock);
}

__declspec(dllexport) void music_gain(Music *m, double target, int milliseconds) {
    if (target < 0) target = 0;
    if (target > 1) target = 1;
    EnterCriticalSection(&m->lock);
    /* Repeated identical targets must not restart and extend the ramp. */
    if (m->target != target || milliseconds == 0) {
        m->target = target;
        m->remaining = milliseconds > 0 ? m->rate * milliseconds / 1000 : 0;
        if (m->remaining) m->step = (target - m->gain) / m->remaining;
        else { m->gain = target; m->step = 0; }
    }
    LeaveCriticalSection(&m->lock);
}

__declspec(dllexport) int music_silent(Music *m) {
    int silent;
    EnterCriticalSection(&m->lock);
    silent = m->gain < 0.00000001 && m->remaining == 0;
    LeaveCriticalSection(&m->lock);
    return silent;
}

__declspec(dllexport) double music_current_gain(Music *m) {
    double gain;
    EnterCriticalSection(&m->lock); gain = m->gain; LeaveCriticalSection(&m->lock);
    return gain;
}

__declspec(dllexport) void music_render(void *context, unsigned char *stream, int bytes) {
    Music *m = (Music *)context;
    if (!m) return;
    EnterCriticalSection(&m->lock);
    if (m->pcm && m->frames) {
        int16_t *out = (int16_t *)stream;
        int count = bytes / (2 * m->channels);
        for (int i = 0; i < count; ++i) {
            if (m->remaining > 0) {
                m->gain += m->step;
                if (--m->remaining == 0) m->gain = m->target;
            }
            for (int c = 0; c < m->channels; ++c) {
                double value = m->pcm[m->position * m->channels + c] * m->gain;
                out[i * m->channels + c] = (int16_t)(value + (value >= 0 ? 0.5 : -0.5));
            }
            if (++m->position == m->frames) m->position = 0;
        }
    }
    LeaveCriticalSection(&m->lock);
}

__declspec(dllexport) void music_destroy(Music *m) {
    if (m) { DeleteCriticalSection(&m->lock); free(m); }
}
