export default function setupJournalPage(signal) {
    const library = document.querySelector('[data-journal-library]');
    if (!library) {
        return;
    }

    setupJournal(library, signal);
    const inlineReader = library.querySelector('[data-journal-inline]');
    if (inlineReader) {
        setupFeaturedReader(library, inlineReader, signal);
    }
}

async function loadJournalEdition(url, signal) {
    const response = await fetch(url, {signal});
    if (!response.ok) {
        throw new Error('Не удалось загрузить выпуск.');
    }
    return response.json();
}

function recordJournalView(edition, csrf) {
    if (edition.view_url) {
        const body = new URLSearchParams({csrf});
        fetch(edition.view_url, {method: 'POST', body, keepalive: true}).catch(() => {});
    }
}

function setupFeaturedReader(library, reader, signal) {
    const book = reader.querySelector('[data-journal-book]');
    const pages = reader.querySelector('[data-inline-pages]');
    const coverImage = pages.querySelector('img').src;
    const previous = reader.querySelector('[data-inline-previous]');
    const next = reader.querySelector('[data-inline-next]');
    const status = reader.querySelector('[data-inline-status]');
    const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
    let edition;
    let firstPage = 0;
    let counted = false;

    function animateOpening(leftPage) {
        const turn = document.createElement('div');
        turn.className = 'journal-turning-cover';
        turn.setAttribute('aria-hidden', 'true');

        const front = new Image();
        front.src = coverImage;
        front.alt = '';
        const back = leftPage.cloneNode();
        back.alt = '';
        turn.append(front, back);
        turn.addEventListener('animationend', () => {
            turn.remove();
            pages.classList.remove('is-opening');
        }, {once: true});

        pages.classList.add('is-opening');
        pages.append(turn);
    }

    function renderPages(opening = false) {
        const closed = firstPage === 0;
        const pageCount = closed ? 1 : 2;
        const images = edition.pages.slice(firstPage, firstPage + pageCount).map((page, offset) => {
            const image = new Image();
            image.alt = `Страница ${firstPage + offset + 1}`;
            image.decoding = 'async';
            image.style.aspectRatio = page.ratio;
            image.src = page.image;
            return image;
        });
        const leaves = images.map(image => {
            const leaf = document.createElement('figure');
            leaf.className = 'journal-book-leaf';
            leaf.append(image);
            return leaf;
        });
        if (closed && edition.pages.length > 1) {
            const open = document.createElement('button');
            open.type = 'button';
            open.className = 'journal-open-cover';
            open.setAttribute('aria-label', 'Открыть журнал');
            open.append(images[0]);
            open.addEventListener('click', () => {
                turnPage(1);
                (next.disabled ? previous : next).focus({preventScroll: true});
            });
            leaves[0].append(open);
        } else if (!closed && leaves.length === 1) {
            const blank = document.createElement('figure');
            blank.className = 'journal-book-leaf';
            blank.setAttribute('aria-hidden', 'true');
            leaves.push(blank);
        }
        book.toggleAttribute('data-closed', closed);
        pages.classList.remove('is-opening');
        pages.replaceChildren(...leaves);
        if (opening && !closed && !reducedMotion.matches) {
            animateOpening(images[0]);
        }

        const total = edition.pages.length;
        const lastPage = firstPage + images.length;
        previous.disabled = firstPage === 0;
        next.disabled = lastPage === total;
        if (edition.cover_only) {
            status.textContent = 'Пока доступна только обложка.';
        } else if (images.length === 2) {
            status.textContent = `Страницы ${firstPage + 1}–${lastPage} из ${total}`;
        } else {
            status.textContent = `Страница ${firstPage + 1} из ${total}`;
        }
    }

    async function loadBook() {
        next.disabled = true;
        status.textContent = 'Загружаем страницы…';
        try {
            edition = await loadJournalEdition(reader.dataset.editionUrl, signal);
            firstPage = edition.pages.length > 1 ? 1 : 0;
            renderPages(true);
        } catch {
            edition = undefined;
            status.textContent = 'Не удалось загрузить выпуск. Нажми ›, чтобы повторить.';
            next.disabled = false;
        }
    }

    function turnPage(direction) {
        const opening = firstPage === 0;
        firstPage = opening ? 1 : Math.max(0, firstPage + direction * 2);
        renderPages(opening);
        if (!counted) {
            recordJournalView(edition, library.dataset.journalCsrf);
            counted = true;
        }
    }

    previous.addEventListener('click', () => turnPage(-1));
    next.addEventListener('click', () => edition ? turnPage(1) : loadBook());

    const observer = new IntersectionObserver((entries) => {
        if (entries.some(entry => entry.isIntersecting)) {
            observer.disconnect();
            loadBook();
        }
    }, {rootMargin: '220px 0px'});
    observer.observe(reader);
    signal.addEventListener('abort', () => observer.disconnect(), {once: true});
}

function setupJournal(library, pageSignal) {
    const reader = document.querySelector('[data-journal-reader]');
    const pages = reader.querySelector('[data-journal-pages]');
    const thumbnails = reader.querySelector('[data-journal-thumbs]');
    const message = reader.querySelector('[data-journal-message]');
    const status = reader.querySelector('[data-journal-status]');
    const previous = reader.querySelector('[data-journal-prev]');
    const next = reader.querySelector('[data-journal-next]');
    const fit = reader.querySelector('[data-journal-fit]');
    const wheel = library.querySelector('[data-journal-wheel]');
    let activePage = -1;
    let pageItems = [];
    let thumbItems = [];
    let observers = [];
    let loading;
    let openingLink;
    let scrollFrame;
    let pressedEmptySpace = false;
    let ignoreDragClick = false;

    function clearIssue() {
        loading?.abort();
        observers.forEach(observer => observer.disconnect());
        observers = [];
        pageItems = [];
        thumbItems = [];
        activePage = -1;
        pages.replaceChildren(message);
        pages.classList.remove('is-full-width');
        thumbnails.replaceChildren();
        status.textContent = '';
        previous.setAttribute('aria-disabled', 'true');
        next.setAttribute('aria-disabled', 'true');
        fit.hidden = true;
        fit.setAttribute('aria-pressed', 'false');
        pages.scrollTop = 0;
    }

    function selectPage(index) {
        if (index === activePage || !thumbItems[index]) {
            return;
        }
        thumbItems[activePage]?.removeAttribute('aria-current');
        activePage = index;
        const thumbnail = thumbItems[index];
        thumbnail.setAttribute('aria-current', 'page');
        thumbnail.scrollIntoView({block: 'nearest', inline: 'nearest'});
        status.textContent = `Страница ${index + 1} из ${pageItems.length}`;
        previous.setAttribute('aria-disabled', String(index === 0));
        next.setAttribute('aria-disabled', String(index === pageItems.length - 1));
    }

    function jumpTo(index) {
        const page = pageItems[index];
        if (page) {
            pages.scrollTop = page.offsetTop - pageItems[0].offsetTop;
            selectPage(index);
        }
    }

    function trackScroll() {
        scrollFrame = null;
        if (!pageItems.length) {
            return;
        }
        const {scrollTop, clientHeight, scrollHeight} = pages;
        if (scrollTop > 0 && scrollTop + clientHeight >= scrollHeight - 2) {
            selectPage(pageItems.length - 1);
            return;
        }
        const readingLine = scrollTop + clientHeight * 0.28;
        let start = 0;
        let end = pageItems.length;
        while (end - start > 1) {
            const middle = Math.floor((start + end) / 2);
            if (pageItems[middle].offsetTop <= readingLine) {
                start = middle;
            } else {
                end = middle;
            }
        }
        selectPage(start);
    }

    function stageImage(source, ratio, alt) {
        const image = document.createElement('img');
        image.alt = alt;
        image.decoding = 'async';
        image.dataset.source = source;
        image.style.aspectRatio = ratio;
        return image;
    }

    function loadImages(container, rootMargin) {
        const observer = new IntersectionObserver((entries) => {
            for (const entry of entries) {
                if (entry.isIntersecting) {
                    const image = entry.target;
                    image.src = image.dataset.source;
                    observer.unobserve(image);
                }
            }
        }, {root: container, rootMargin});
        container.querySelectorAll('img').forEach(image => observer.observe(image));
        observers.push(observer);
    }

    function renderIssue(edition) {
        const sheets = document.createDocumentFragment();
        const previews = document.createDocumentFragment();
        edition.pages.forEach((page, index) => {
            const label = `Страница ${index + 1}`;
            const sheet = document.createElement('figure');
            sheet.className = 'journal-reader-sheet';
            sheet.style.setProperty('--journal-page-ratio', page.ratio);
            sheet.append(stageImage(page.image, page.ratio, label));
            sheets.append(sheet);
            pageItems.push(sheet);

            const thumbnail = document.createElement('button');
            thumbnail.className = 'journal-reader-thumb';
            thumbnail.type = 'button';
            thumbnail.dataset.pageIndex = index;
            thumbnail.setAttribute('aria-label', label);
            const number = document.createElement('span');
            number.textContent = index + 1;
            thumbnail.append(stageImage(page.thumb, page.ratio, ''), number);
            previews.append(thumbnail);
            thumbItems.push(thumbnail);
        });
        pages.replaceChildren(sheets);
        thumbnails.replaceChildren(previews);
        loadImages(pages, '420px 0px');
        loadImages(thumbnails, '260px');
        fit.hidden = false;
        selectPage(0);
        if (edition.cover_only) {
            status.textContent = 'Пока доступна только обложка.';
        }
    }

    async function openReader(link) {
        clearIssue();
        openingLink = link;
        reader.querySelector('[data-journal-title]').textContent = link.dataset.journalTitle;
        reader.querySelector('[data-journal-date]').textContent = link.dataset.journalDate;
        message.textContent = 'Загружаем страницы…';
        reader.showModal();

        loading = new AbortController();
        const {signal} = loading;
        try {
            const edition = await loadJournalEdition(link.dataset.journalEdition, signal);
            if (!signal.aborted) {
                renderIssue(edition);
                recordJournalView(edition, library.dataset.journalCsrf);
            }
        } catch {
            if (!signal.aborted) {
                message.textContent = 'Не удалось загрузить страницы. Попробуй открыть журнал ещё раз.';
            }
        }
    }

    library.addEventListener('click', (event) => {
        const link = event.target.closest('[data-journal-edition]');
        if (!link || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) {
            return;
        }
        event.preventDefault();
        if (ignoreDragClick && wheel?.contains(link) && event.detail !== 0) {
            return;
        }
        openReader(link);
    });

    thumbnails.addEventListener('click', (event) => {
        const thumbnail = event.target.closest('[data-page-index]');
        if (thumbnail) {
            jumpTo(Number(thumbnail.dataset.pageIndex));
        }
    });

    pages.addEventListener('scroll', () => {
        if (!scrollFrame) {
            scrollFrame = requestAnimationFrame(trackScroll);
        }
    }, {passive: true});
    previous.addEventListener('click', () => jumpTo(activePage - 1));
    next.addEventListener('click', () => jumpTo(activePage + 1));
    fit.addEventListener('click', () => {
        fit.setAttribute('aria-pressed', String(pages.classList.toggle('is-full-width')));
        jumpTo(activePage);
    });
    reader.querySelector('[data-journal-close]').addEventListener('click', () => reader.close());

    function isEmptySpace(target) {
        return !target.closest('.journal-reader-sheet, .journal-reader-issue, button, [data-journal-status]');
    }

    reader.addEventListener('pointerdown', (event) => {
        pressedEmptySpace = isEmptySpace(event.target);
    });

    reader.addEventListener('click', (event) => {
        if (pressedEmptySpace && isEmptySpace(event.target)) {
            reader.close();
        }
        pressedEmptySpace = false;
    });

    reader.addEventListener('keydown', (event) => {
        if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
            event.preventDefault();
            jumpTo(activePage + (event.key === 'ArrowRight' ? 1 : -1));
        }
    });

    reader.addEventListener('close', () => {
        pressedEmptySpace = false;
        clearIssue();
        openingLink?.focus({preventScroll: true});
    });

    pageSignal.addEventListener('abort', () => {
        clearIssue();
        cancelAnimationFrame(scrollFrame);
    }, {once: true});

    if (wheel) {
        setUpDragging(wheel, openReader, moved => { ignoreDragClick = moved; }, pageSignal);
    }
}

function setUpDragging(wheel, openReader, setMoved, signal) {
    const drop = wheel.querySelector('[data-journal-drop]');
    let drag;

    function canDrop(event) {
        const bounds = drop.getBoundingClientRect();
        const radius = bounds.width / 2;
        return Math.hypot(event.clientX - bounds.left - radius, event.clientY - bounds.top - radius) <= radius;
    }

    wheel.addEventListener('pointerdown', (event) => {
        const link = event.target.closest('[data-journal-edition]');
        if (!link || event.button !== 0 || !event.isPrimary) {
            return;
        }
        setMoved(false);
        drag = {link, pointerId: event.pointerId, x: event.clientX, y: event.clientY};
    });

    wheel.addEventListener('pointermove', (event) => {
        if (!drag || event.pointerId !== drag.pointerId) {
            return;
        }
        if (!drag.preview) {
            if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 9) {
                return;
            }
            drag.preview = document.createElement('img');
            drag.preview.className = 'journal-cover journal-drag-preview';
            drag.preview.alt = '';
            drag.preview.src = drag.link.querySelector('img').src;
            drag.preview.style.width = `${drag.link.offsetWidth}px`;
            drag.preview.style.height = `${drag.link.offsetHeight}px`;
            document.body.append(drag.preview);
            drag.link.classList.add('is-dragged');
            drag.link.setPointerCapture(event.pointerId);
        }
        drag.preview.style.left = `${event.clientX}px`;
        drag.preview.style.top = `${event.clientY}px`;
        drop.classList.toggle('is-ready', canDrop(event));
    });

    function finishDrag(event) {
        if (!drag || event.pointerId !== drag.pointerId) {
            return;
        }
        const {link, preview} = drag;
        drag = null;
        if (preview) {
            preview.remove();
            link.classList.remove('is-dragged');
            drop.classList.remove('is-ready');
            setMoved(true);
            if (event.type === 'pointerup' && canDrop(event)) {
                openReader(link);
            }
        }
    }

    document.addEventListener('pointerup', finishDrag, {signal});
    document.addEventListener('pointercancel', finishDrag, {signal});
    signal.addEventListener('abort', () => drag?.preview?.remove(), {once: true});
}
