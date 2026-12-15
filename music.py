"""Generate an original, beat-synchronised mono backing track."""
import numpy as np
import wave


def soundtrack(path, duration, style):
    sr = 44100
    audio = np.zeros(sr * duration)
    rng = np.random.default_rng(311)
    # Six beats per shot in the 15 s arrangement.
    beat = duration / {10: 20, 15: 24, 20: 32}[duration]
    roots = [50, 45, 47, 43] if style != 'night' else [45, 41, 48, 43]
    for i in range(round(duration / beat)):
        start = round(i * beat * sr)
        wavelet = audio[start:start + int(2.5 * sr)]
        t = np.arange(len(wavelet)) / sr
        root = roots[int(4*i*beat/duration)]
        freq = 440 * 2 ** ((root - 69)/12)
        if i % 2 == 0:
            wavelet += .36*np.sin(2*np.pi*(49*t - 2.1*np.exp(-44*t))) * np.exp(-14*t)
            wavelet += .17*np.sin(np.pi*freq*t) * np.exp(-3*t) * (1-np.exp(-40*t))
        for step in [0, 7, 14]:
            wavelet += .056*np.sin(2*np.pi*freq*2**(step/12)*t) * np.exp(-2*t)*(1-np.exp(-7*t))
        f = freq * 2**([12, 19, 26, 19, 24, 19, 14, 19][i%8]/12)
        wavelet += (.12*np.sin(2*np.pi*f*t)+.028*np.sin(4*np.pi*f*t))*np.exp(-5*t)*(1-np.exp(-90*t))
        noise = np.diff(rng.normal(size=len(t)+1))
        wavelet += .022 * noise * np.exp(-52*np.abs(t-beat/2))
    audio[-sr:] *= np.linspace(1,0,sr)
    audio[:600] *= np.linspace(0,1,600)
    with wave.open(str(path),'wb') as out:
        out.setparams((1,2,sr,0,"NONE",""))
        out.writeframes((audio.clip(-1,1)*29000).astype('<i2').tobytes())
