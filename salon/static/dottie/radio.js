'use strict';

(() => {
    const radio = document.querySelector('[data-dottie-radio]');
    if (!radio) {
        return;
    }

    const toggle = radio.querySelector('.dottie-radio-toggle');
    const panel = radio.querySelector('.dottie-radio-panel');
    const dismiss = radio.querySelector('.dottie-radio-close');
    const button = radio.querySelector('.dottie-radio-play');
    const audio = radio.querySelector('audio');
    const volume = radio.querySelector('input[type="range"]');
    const file = radio.querySelector('input[type="file"]');
    const title = radio.querySelector('[data-radio-title]');
    const status = radio.querySelector('.dottie-radio-status');
    const stateKey = 'dottie-radio';
    let localUrl;
    let resumePending = false;
    let playingRequested = false;

    function loadState() {
        try {
            return JSON.parse(sessionStorage.getItem(stateKey)) || {};
        } catch {
            return {};
        }
    }

    function saveState() {
        try {
            sessionStorage.setItem(stateKey, JSON.stringify({
                playing: playingRequested && !localUrl,
                time: localUrl ? 0 : audio.currentTime,
                volume: audio.volume,
            }));
        } catch {}
    }

    function updatePlayback() {
        const playing = !audio.paused && !audio.ended;
        radio.classList.toggle('is-playing', playing);
        button.textContent = playing ? 'Пауза Ⅱ' : 'Слушать ▶';
        button.setAttribute('aria-pressed', String(playing));
    }

    function closeRadio() {
        panel.hidden = true;
        toggle.setAttribute('aria-expanded', 'false');
        toggle.focus();
    }

    async function play(resuming = false) {
        resumePending = false;
        playingRequested = true;
        try {
            await audio.play();
            status.textContent = '';
        } catch (error) {
            resumePending = resuming && error.name === 'NotAllowedError';
            playingRequested = resumePending;
            status.textContent = resumePending
                ? 'Нажми «Слушать», чтобы продолжить.'
                : 'Не удалось воспроизвести запись. Можно выбрать другой аудиофайл.';
        }
        saveState();
    }

    toggle.addEventListener('click', () => {
        if (panel.hidden) {
            panel.hidden = false;
            toggle.setAttribute('aria-expanded', 'true');
        } else {
            closeRadio();
        }
    });
    dismiss.addEventListener('click', closeRadio);
    radio.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && !panel.hidden) {
            closeRadio();
        }
    });
    button.addEventListener('click', () => {
        if (!audio.paused) {
            playingRequested = false;
            resumePending = false;
            audio.pause();
            saveState();
        } else {
            play();
        }
    });
    file.addEventListener('change', () => {
        const choice = file.files[0];
        if (!choice) {
            return;
        }
        playingRequested = false;
        resumePending = false;
        audio.pause();
        if (localUrl) {
            URL.revokeObjectURL(localUrl);
        }
        localUrl = URL.createObjectURL(choice);
        audio.src = localUrl;
        title.textContent = choice.name;
        status.textContent = 'Файл выбран. Нажми «Слушать».';
        saveState();
    });
    volume.addEventListener('input', () => {
        audio.volume = Number(volume.value) / 100;
        saveState();
    });
    for (const event of ['play', 'pause', 'ended']) {
        audio.addEventListener(event, updatePlayback);
    }
    window.addEventListener('pagehide', saveState);
    document.addEventListener('click', (event) => {
        if (resumePending && !radio.contains(event.target)) {
            play(true);
        }
    });

    const saved = loadState();
    audio.volume = Number.isFinite(saved.volume) ? Math.min(1, Math.max(0, saved.volume)) : 0.28;
    volume.value = Math.round(100 * audio.volume);
    if (Number.isFinite(saved.time) && saved.time > 0) {
        audio.currentTime = saved.time;
    }
    if (saved.playing) {
        play(true);
    }
})();
