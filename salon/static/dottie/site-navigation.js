import setupRails from '../rail.js';
import setupEditorial from './editorial.js';
import setupJournalPage from './journal.js';
import setupMasterDialog from './master-dialog.js';
import setupSiteControls from './site-controls.js';

let page = new AbortController();

function setupPage() {
    setupRails(page.signal);
    setupEditorial(page.signal);
    setupJournalPage(page.signal);
    setupMasterDialog(page.signal);
    setupSiteControls();
}

const pages = new Set([
    '/', '/masters', '/services', '/promotions', '/journal', '/journal/materials',
    '/book', '/cabinet', '/manage', '/manage/stats', '/login', '/register', '/docs',
]);
const regions = ['body > header', 'body > main', 'body > footer'];
const styleEnd = document.querySelector('[data-page-style-end]');
let unloading = false;

function loadStyles(next, signal) {
    const previous = new Map(
        Array.from(document.querySelectorAll('[data-page-style]'), link => [link.href, link]),
    );
    const added = [];
    const pending = [];
    const links = Array.from(next.querySelectorAll('[data-page-style]'), source => {
        const existing = previous.get(source.href);
        if (existing) {
            previous.delete(source.href);
            return existing;
        }
        const link = document.importNode(source, true);
        link.media = 'not all';
        added.push(link);
        pending.push(new Promise((resolve, reject) => {
            link.onload = resolve;
            link.onerror = reject;
            signal.addEventListener('abort', reject, {once: true});
        }));
        styleEnd.before(link);
        return link;
    });
    function discard() {
        added.forEach(link => link.remove());
    }
    signal.addEventListener('abort', discard, {once: true});
    return {
        finished: Promise.all(pending),
        apply() {
            signal.removeEventListener('abort', discard);
            previous.forEach(link => link.remove());
            for (const link of links) {
                link.removeAttribute('media');
                styleEnd.before(link);
            }
        },
    };
}

async function renderNavigation(event, url) {
    try {
        const response = await fetch(url, {signal: event.signal, cache: 'no-store'});
        if (!response.headers.get('content-type')?.startsWith('text/html')) {
            throw new Error('ожидалась страница сайта');
        }
        const next = new DOMParser().parseFromString(await response.text(), 'text/html');
        const incoming = regions.map(selector => next.querySelector(selector));
        if (!next.documentElement.hasAttribute('data-dottie-page') || incoming.some(region => !region)) {
            throw new Error('страница использует другой шаблон');
        }

        const styles = loadStyles(next, event.signal);
        await styles.finished;
        event.signal.throwIfAborted();
        page.abort();
        page = new AbortController();

        document.title = next.title;
        if (response.redirected) {
            history.replaceState(history.state, '', response.url);
        }
        styles.apply();
        for (const [index, selector] of regions.entries()) {
            document.querySelector(selector).replaceWith(incoming[index]);
        }
        setupPage();
        const main = document.querySelector('main');
        main.tabIndex = -1;
        main.focus({preventScroll: true});
        event.scroll();
    } catch {
        if (!event.signal.aborted) {
            unloading = true;
            location.replace(url.href);
        }
    }
}

setupPage();

// плеер остаётся за пределами обновляемых областей
window.navigation?.addEventListener('navigate', event => {
    const url = new URL(event.destination.url);
    if (unloading || !event.canIntercept || event.hashChange || event.formData ||
        event.downloadRequest !== null || event.navigationType === 'reload' ||
        url.origin !== location.origin ||
        (!pages.has(url.pathname) && !/^\/masters\/\d+$/.test(url.pathname))) {
        return;
    }

    event.intercept({
        focusReset: 'manual',
        scroll: 'manual',
        handler: () => renderNavigation(event, url),
    });
});
