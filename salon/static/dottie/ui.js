(() => {
    'use strict';

    const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
    const heart = '<svg viewBox="0 0 40 40" aria-hidden="true"><path fill="currentColor" stroke="#fff" stroke-width="1" d="M20 33C16 29 3 21 3 12A9 9 0 0 1 20 8A9 9 0 0 1 37 12C37 21 24 29 20 33Z"/></svg>';
    const kiss = '<svg viewBox="0 0 52 38" aria-hidden="true"><path fill="#d73570" d="M2 19C9 15 13 5 21 7L26 11 31 7C39 5 43 15 50 19 43 28 36 34 26 34S9 28 2 19Z"/><path fill="#fff2ed" d="M5 19Q15 16 26 21Q37 16 47 19Q36 24 26 24Q16 24 5 19Z"/><path fill="none" stroke="#f9a2bb" stroke-width="1.1" d="M13 14l3-3m20 1 3 3M16 28l4 2m12 0 4-2"/></svg>';

    function showEffect(x, y, kind, image) {
        const effect = document.createElement('span');
        effect.className = 'dottie-click-effect dottie-click-effect--' + kind;
        effect.setAttribute('aria-hidden', 'true');
        effect.innerHTML = image;
        effect.style.left = x + 'px';
        effect.style.top = y + 'px';
        document.body.append(effect);
        setTimeout(() => effect.remove(), 750);
    }

    document.addEventListener('click', event => {
        const button = event.target.closest('a[href],button');
        if (!button || button.disabled || reducedMotion.matches || event.defaultPrevented) {
            return;
        }
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) {
            return;
        }
        if (button.closest('.dottie-home')) {
            return;
        }

        const rect = button.getBoundingClientRect();
        const x = event.detail ? event.clientX : rect.left + rect.width / 2;
        const y = event.detail ? event.clientY : rect.top + rect.height / 2;

        showEffect(x - 13, y, 'heart', heart);
        showEffect(x + 13, y, 'kiss', kiss);
    });
})();
