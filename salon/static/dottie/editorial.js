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

for (const field of document.querySelectorAll('[data-dottie-budget]')) {
    const input = field.querySelector('input');
    let enteringWithPointer = false;

    input.addEventListener('pointerdown', () => {
        enteringWithPointer = document.activeElement !== input;
    });
    input.addEventListener('focus', () => input.select());
    input.addEventListener('click', () => {
        if (enteringWithPointer) {
            input.select();
            enteringWithPointer = false;
        }
    });
    for (const button of field.querySelectorAll('[data-budget-step]')) {
        button.addEventListener('click', () => {
            const current = Number(input.value.replace(',', '.'));
            const next = (Number.isFinite(current) ? current : 0) + Number(button.dataset.budgetStep);
            input.value = String(Math.min(99999999.99, Math.max(0, Number(next.toFixed(2)))));
        });
    }
    input.form.addEventListener('submit', () => {
        input.value = input.value.trim().replace(',', '.');
    });
}

(() => {
    const journal = document.querySelector('[data-dottie-journal]');
    const dialog = journal?.querySelector('dialog');
    if (!dialog) {
        return;
    }
    const image = dialog.querySelector('[data-issue-image]');
    const heading = dialog.querySelector('h2');
    let opener;
    for (const button of journal.querySelectorAll('[data-issue]')) {
        button.addEventListener('click', () => {
            const name = `Beauty Journal · Выпуск ${button.dataset.issue}`;
            heading.textContent = name;
            image.src = button.querySelector('img').src;
            image.alt = `Обложка выпуска ${button.dataset.issue}`;
            opener = button;
            dialog.showModal();
        });
    }
    dialog.addEventListener('close', () => opener?.focus());
})();
