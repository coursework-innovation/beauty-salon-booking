export default function setupRails(signal) {
    for (const rail of document.querySelectorAll('.master-rail')) {
        const track = rail.querySelector('.rail-track');
        const prev = rail.querySelector('.previous');
        const next = rail.querySelector('.next');

        if (!track || !prev || !next) {
            continue;
        }

        function refresh() {
            prev.hidden = track.scrollLeft <= 2;
            next.hidden = track.scrollLeft + track.clientWidth >= track.scrollWidth - 2;
        }

        function move(direction) {
            const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
            track.scrollBy({
                left: direction * (track.clientWidth + 12),
                behavior: reducedMotion ? 'instant' : 'smooth'
            });
        }

        prev.addEventListener('click', () => move(-1));
        next.addEventListener('click', () => move(1));
        track.addEventListener('scroll', refresh, { passive: true });

        if ('ResizeObserver' in window) {
            const observer = new ResizeObserver(refresh);
            observer.observe(track);
            signal.addEventListener('abort', () => observer.disconnect(), {once: true});
        } else {
            window.addEventListener('resize', refresh, {signal});
        }

        refresh();
    }
}
