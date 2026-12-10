export default function setupSiteControls() {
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

    const settings = document.querySelector('[data-radio-settings]');
    document.querySelector('[data-radio-open]')?.addEventListener('click', () => settings.showModal());

    document.getElementById('manage-promos')?.addEventListener('change', (event) => {
        const scope = event.target;
        if (!scope.matches('select[name="scope"]')) return;

        const services = scope.form.elements.namedItem('service');
        const selected = services.selectedOptions[0];
        const personal = scope.value === 'master';
        for (const option of services.querySelectorAll('[data-salon-only]')) {
            option.hidden = personal;
            option.disabled = personal;
        }
        if (selected?.disabled) services.value = '';
    });
}
