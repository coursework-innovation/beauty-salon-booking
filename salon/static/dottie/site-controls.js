'use strict';

for (const control of document.querySelectorAll('[data-budget-control]')) {
    const input = control.querySelector('input');
    const buttons = control.querySelectorAll('[data-budget-step]');

    function step(amount) {
        const value = input.value.trim().replace(',', '.');
        const cents = Math.round((Number(value) || 0) * 100);
        input.value = String(Math.min(9999999999, Math.max(0, cents + amount * 100)) / 100);
    }

    for (const button of buttons) {
        button.hidden = false;
        button.addEventListener('click', () => step(Number(button.dataset.budgetStep)));
    }

    input.addEventListener('focus', () => input.select());
    input.addEventListener('mousedown', (event) => {
        if (event.button === 0 && document.activeElement !== input) {
            event.preventDefault();
            input.focus();
        }
    });
    input.addEventListener('keydown', (event) => {
        if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
            event.preventDefault();
            step(event.key === 'ArrowUp' ? 100 : -100);
        }
    });
    input.form.addEventListener('submit', () => {
        input.value = input.value.trim().replace(',', '.');
    });
}

const audio = document.querySelector('[data-site-audio]');
const positionKey = 'dottie:position:' + audio.getAttribute('src');
audio.volume = 0.3;
audio.autoplay = true;

function playMusic() {
    if (audio.paused) {
        audio.play().catch(() => {});
    }
}

function restorePosition() {
    const position = Number(sessionStorage.getItem(positionKey));
    if (position > 0 && position < audio.duration) {
        audio.currentTime = position;
    }
}

audio.addEventListener('loadedmetadata', restorePosition);
if (audio.readyState >= 1) {
    restorePosition();
}
window.addEventListener('pagehide', () => {
    if (audio.currentTime > 0) {
        sessionStorage.setItem(positionKey, String(audio.currentTime));
    }
});
window.addEventListener('pageshow', playMusic);
document.addEventListener('click', playMusic, {capture: true});
document.addEventListener('keydown', playMusic, {capture: true});

playMusic();

const settings = document.querySelector('[data-radio-settings]');
document.querySelector('[data-radio-open]')?.addEventListener('click', () => settings.showModal());
