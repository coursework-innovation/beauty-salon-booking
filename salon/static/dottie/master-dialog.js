export default function setupMasterDialog(signal) {
    const dialog = document.querySelector('[data-master-dialog]');
    if (!dialog || typeof dialog.showModal !== 'function') {
        return;
    }

    const body = dialog.querySelector('[data-master-dialog-body]');
    let opener;
    let startedOutside = false;

    document.addEventListener('click', (event) => {
        const link = event.target.closest('a[data-master-preview]');
        if (!link || dialog.open || event.defaultPrevented || event.button !== 0 ||
            event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) {
            return;
        }

        const template = document.getElementById(link.dataset.masterPreview);
        if (!(template instanceof HTMLTemplateElement)) {
            return;
        }

        event.preventDefault();
        body.replaceChildren(template.content.cloneNode(true));
        body.querySelector('h2').id = 'dottie-master-dialog-title';
        opener = link;
        dialog.showModal();
    }, {signal});

    function onBackdrop(event) {
        if (event.target !== dialog) {
            return false;
        }
        const {left, top, right, bottom} = dialog.getBoundingClientRect();
        return event.clientX < left || event.clientX > right ||
            event.clientY < top || event.clientY > bottom;
    }

    dialog.addEventListener('pointerdown', (event) => {
        startedOutside = onBackdrop(event);
    });

    dialog.addEventListener('click', (event) => {
        if (startedOutside && onBackdrop(event)) {
            dialog.close();
        }
        startedOutside = false;
    });

    dialog.addEventListener('close', () => {
        startedOutside = false;
        opener?.focus();
    });
}
