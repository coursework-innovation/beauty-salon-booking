(() => {
    'use strict';

    const toggle = document.querySelector('[data-site-music-toggle]');
    const audio = document.querySelector('[data-site-audio]');
    if (!toggle || !audio) {
        return;
    }

    const preferenceKey = 'dottie:music';
    const positionKey = 'dottie:position:' + audio.getAttribute('src');

    function read(area, key) {
        try {
            return window[area].getItem(key);
        } catch {
            return null;
        }
    }

    function write(area, key, value) {
        try {
            window[area].setItem(key, value);
        } catch {
            // музыка работает и при закрытом доступе к хранилищу
        }
    }

    let enabled = read('localStorage', preferenceKey) !== 'off';

    function updateButton() {
        const playing = !audio.paused && !audio.ended;
        toggle.setAttribute('aria-pressed', String(playing));
        toggle.title = playing ? 'Выключить музыку' : 'Включить музыку';
    }

    function playMusic() {
        if (enabled && audio.paused) {
            audio.play().catch(updateButton);
        }
    }

    function restorePosition() {
        const position = Number(read('sessionStorage', positionKey));
        if (position > 0 && position < audio.duration) {
            audio.currentTime = position;
        }
    }

    function rememberPosition() {
        if (audio.currentTime > 0) {
            write('sessionStorage', positionKey, String(audio.currentTime));
        }
    }

    function applyPreference() {
        if (enabled) {
            playMusic();
        } else {
            audio.pause();
        }
        updateButton();
    }

    toggle.addEventListener('click', () => {
        enabled = audio.paused;
        write('localStorage', preferenceKey, enabled ? 'on' : 'off');
        if (!enabled) {
            rememberPosition();
        }
        applyPreference();
    });

    for (const event of ['play', 'pause', 'ended', 'error']) {
        audio.addEventListener(event, updateButton);
    }

    audio.volume = 0.3;
    if (audio.readyState >= 1) {
        restorePosition();
    } else {
        audio.addEventListener('loadedmetadata', restorePosition, {once: true});
    }

    window.addEventListener('pagehide', () => {
        rememberPosition();
        audio.pause();
    });

    window.addEventListener('pageshow', (event) => {
        if (event.persisted) {
            restorePosition();
            enabled = read('localStorage', preferenceKey) !== 'off';
        }
        applyPreference();
    });

    window.addEventListener('storage', (event) => {
        if (event.key === preferenceKey) {
            enabled = event.newValue !== 'off';
            applyPreference();
        }
    });

    document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'hidden') {
            rememberPosition();
        }
    });

    document.addEventListener('click', (event) => {
        if (!toggle.contains(event.target)) {
            playMusic();
        }
    }, {capture: true});

    toggle.hidden = false;
    applyPreference();
})();
