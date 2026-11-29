document.addEventListener('DOMContentLoaded', () => {
    const button = document.querySelector('[data-no-active-deadlines]');
    if (!button) return;

    const dismissToast = (toast) => {
        if (!toast || toast.dataset.dismissing === 'true') return;
        toast.dataset.dismissing = 'true';
        toast.classList.add('is-dismissing');
        window.setTimeout(() => toast.remove(), 220);
    };

    button.addEventListener('click', () => {
        let stack = document.querySelector('[data-portal-toast-stack]');

        if (!stack) {
            stack = document.createElement('div');
            stack.className = 'portal-toast-stack';
            stack.dataset.portalToastStack = '';
            stack.setAttribute('aria-live', 'polite');
            stack.setAttribute('aria-relevant', 'additions');
            document.body.appendChild(stack);
        }

        const toast = document.createElement('div');
        toast.className = 'portal-toast portal-toast-info';
        toast.dataset.portalToast = '';
        toast.setAttribute('role', 'status');

        const message = document.createElement('span');
        message.className = 'portal-toast-message';
        message.textContent = 'There are no active submission requirements with upcoming deadlines to update.';

        const dismiss = document.createElement('button');
        dismiss.type = 'button';
        dismiss.className = 'portal-toast-dismiss';
        dismiss.dataset.dismissToast = '';
        dismiss.setAttribute('aria-label', 'Dismiss message');
        dismiss.textContent = '×';
        dismiss.addEventListener('click', () => dismissToast(toast));

        toast.append(message, dismiss);
        stack.appendChild(toast);
        window.setTimeout(() => dismissToast(toast), 5200);
    });
});
