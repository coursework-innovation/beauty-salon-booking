'use strict';

(() => {
    const gallery = document.querySelector('[data-dottie-master-pages]');
    const pager = gallery?.querySelector('[data-master-pager]');
    if (!pager) {
        return;
    }

    const pages = Array.from(gallery.querySelectorAll('[data-dottie-master-page]'));
    const previous = pager.querySelector('[data-master-previous]');
    const next = pager.querySelector('[data-master-next]');
    const status = pager.querySelector('[data-master-page-status]');
    let current = 0;

    function showPage(index) {
        if (index < 0 || index >= pages.length) {
            return;
        }

        current = index;
        pages.forEach((page, number) => {
            page.hidden = number !== current;
        });
        previous.setAttribute('aria-disabled', String(current === 0));
        next.setAttribute('aria-disabled', String(current === pages.length - 1));
        status.textContent = `Страница ${current + 1} из ${pages.length}`;
    }

    previous.addEventListener('click', () => showPage(current - 1));
    next.addEventListener('click', () => showPage(current + 1));
    showPage(0);
    pager.hidden = false;
})();

(() => {
    const lanes = document.querySelectorAll('[data-dottie-trucks] .dottie-truck-lane');
    if (!lanes.length || !('IntersectionObserver' in window)) {
        return;
    }

    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    const observer = new IntersectionObserver((entries) => {
        for (const entry of entries) {
            entry.target.classList.toggle('is-away', entry.intersectionRatio < 0.3);
        }
    }, {threshold: [0, 0.3]});

    function syncMotion() {
        observer.disconnect();
        for (const lane of lanes) {
            const bounds = lane.getBoundingClientRect();
            lane.classList.toggle('is-away', !motion.matches &&
                (bounds.bottom <= 0 || bounds.top >= innerHeight));
            if (!motion.matches) {
                observer.observe(lane);
            }
        }
    }

    syncMotion();
    motion.addEventListener('change', syncMotion);
})();

(() => {
    const booking = document.querySelector('[data-booking-illustrations]');
    if (!booking) {
        return;
    }

    const form = booking.querySelector('form[method="get"]');
    const empty = booking.querySelector('[data-booking-art-empty]');
    const times = booking.querySelector('[data-booking-times]');
    const update = booking.querySelector('[data-booking-update]');
    const filters = ['service', 'master', 'day'].map((name) => form.elements.namedItem(name));
    const initial = filters.map((input) => input.value);
    const choices = ['service', 'master'].map((name) => {
        const figure = booking.querySelector(`[data-booking-figure="${name}"]`);
        return {
            input: booking.querySelector(`select[name="${name}"]`),
            figure,
            image: figure.querySelector('img'),
            caption: figure.querySelector('figcaption'),
        };
    });

    function render() {
        for (const {input, figure, image, caption} of choices) {
            const option = input.selectedOptions[0];
            const source = option?.dataset.art;
            figure.hidden = !source;
            if (source) {
                image.setAttribute('src', source);
            } else {
                image.removeAttribute('src');
            }
            caption.textContent = source ? option.textContent.trim() : '';
        }
        empty.hidden = choices.some(({figure}) => !figure.hidden);
        const changed = filters.some((input, index) => input.value !== initial[index]);
        update.hidden = !changed;
        times.hidden = changed;
    }

    for (const filter of filters) {
        filter.addEventListener('change', render);
    }
    render();
})();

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
    let localUrl;

    function updateVolume() {
        audio.volume = Number(volume.value) / 100;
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
        audio.pause();
        toggle.focus();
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
    button.addEventListener('click', async () => {
        if (!audio.paused) {
            audio.pause();
            return;
        }
        try {
            await audio.play();
            status.textContent = '';
        } catch {
            status.textContent = 'Не удалось воспроизвести запись. Можно выбрать другой аудиофайл.';
        }
    });
    file.addEventListener('change', () => {
        const choice = file.files[0];
        if (!choice) {
            return;
        }
        audio.pause();
        if (localUrl) {
            URL.revokeObjectURL(localUrl);
        }
        localUrl = URL.createObjectURL(choice);
        audio.src = localUrl;
        title.textContent = choice.name;
        status.textContent = 'Файл выбран. Нажми «Слушать».';
    });
    volume.addEventListener('input', updateVolume);
    for (const event of ['play', 'pause', 'ended']) {
        audio.addEventListener(event, updatePlayback);
    }
    updateVolume();
})();
