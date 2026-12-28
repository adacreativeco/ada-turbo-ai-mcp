/* ================================================================
   ZERO-ASSET WEB AUDIO 8-BIT CHIPTUNE SYNTHESIZER (MUTED DEFAULT)
   ================================================================ */
(function () {
    let audioCtx = null;
    let soundEnabled = localStorage.getItem('ada_sound_enabled') === '1';

    function getCtx() {
        if (!soundEnabled) return null;
        if (!audioCtx) {
            const Ctx = window.AudioContext || window.webkitAudioContext;
            if (!Ctx) return null;
            audioCtx = new Ctx();
        }
        if (audioCtx.state === 'suspended') {
            audioCtx.resume().catch(() => {});
        }
        return audioCtx;
    }

    function beep(freq, dur, type = 'square', gainVal = 0.04, delay = 0) {
        const ctx = getCtx();
        if (!ctx) return;
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = type;
        osc.frequency.setValueAtTime(freq, ctx.currentTime + delay);
        gain.gain.setValueAtTime(gainVal, ctx.currentTime + delay);
        gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + delay + dur);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(ctx.currentTime + delay);
        osc.stop(ctx.currentTime + delay + dur);
    }

    window.ADAAudio = {
        isEnabled: () => soundEnabled,
        toggle() {
            soundEnabled = !soundEnabled;
            localStorage.setItem('ada_sound_enabled', soundEnabled ? '1' : '0');
            if (soundEnabled) beep(523.25, 0.07, 'square', 0.04);
            return soundEnabled;
        },
        playClick() { beep(440, 0.04, 'square', 0.025); },
        playDispatch() {
            beep(392, 0.06, 'square', 0.035, 0);
            beep(523.25, 0.09, 'square', 0.035, 0.06);
        },
        playComplete() {
            beep(523.25, 0.07, 'triangle', 0.05, 0);
            beep(659.25, 0.07, 'triangle', 0.05, 0.07);
            beep(783.99, 0.12, 'triangle', 0.05, 0.14);
        },
        playError() {
            beep(196, 0.12, 'sawtooth', 0.04, 0);
            beep(146.83, 0.16, 'sawtooth', 0.04, 0.1);
        }
    };
})();
