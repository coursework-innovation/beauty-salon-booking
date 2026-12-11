function setupGallery() {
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
}

function setupTrucks(signal) {
    const lanes = document.querySelectorAll('[data-dottie-trucks] .dottie-truck-lane');
    if (!lanes.length) {
        return;
    }

    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    let frame = 0;

    function syncMotion() {
        frame = 0;
        for (const lane of lanes) {
            const {top, bottom, height} = lane.getBoundingClientRect();
            const visible = Math.min(bottom, innerHeight) - Math.max(top, 0);
            const outside = !motion.matches && visible < height * 0.3;
            lane.classList.toggle('is-away', outside);
            lane.classList.toggle('is-passed', outside && top < 0);
        }
    }

    function scheduleMotion() {
        if (!frame) {
            frame = requestAnimationFrame(syncMotion);
        }
    }

    syncMotion();
    window.addEventListener('scroll', scheduleMotion, {passive: true, signal});
    window.addEventListener('resize', scheduleMotion, {signal});
    motion.addEventListener('change', scheduleMotion, {signal});
    signal.addEventListener('abort', () => cancelAnimationFrame(frame), {once: true});
}

function setupBooking() {
    const booking = document.querySelector('[data-booking-illustrations]');
    if (!booking) {
        return;
    }

    const form = booking.querySelector('form[method="get"]');
    const empty = booking.querySelector('[data-booking-art-empty]');
    const times = booking.querySelector('[data-booking-times]');
    const update = booking.querySelector('[data-booking-update]');
    const conflict = booking.querySelector('[data-booking-conflict]');
    if (conflict && typeof conflict.showModal === 'function') {
        conflict.removeAttribute('open');
        conflict.showModal();
        conflict.addEventListener('close', () => {
            const nextField = times.querySelector('input[name="time"]') ?? form.elements.namedItem('day');
            nextField.focus();
        }, {once: true});
    }

    const filters = Array.from(form.querySelectorAll('select, input[type="date"]'));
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
}

export default function setupEditorial(signal) {
    setupGallery();
    setupTrucks(signal);
    setupBooking();
}
