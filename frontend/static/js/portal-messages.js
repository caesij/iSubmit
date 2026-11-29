(() => {
    const dismissToast = (toast) => {
        if (!toast || toast.dataset.dismissing === 'true') return;
        toast.dataset.dismissing = 'true';
        toast.classList.add('is-dismissing');
        window.setTimeout(() => toast.remove(), 220);
    };

    const wireToast = (toast) => {
        if (!toast || toast.dataset.toastBound === 'true') return;
        toast.dataset.toastBound = 'true';
        toast.querySelector('[data-dismiss-toast]')?.addEventListener('click', () => dismissToast(toast));
        window.setTimeout(() => dismissToast(toast), 5200);
    };

    window.showPortalMessage = (message, type = 'info') => {
        const supportedTypes = ['success', 'error', 'warning', 'info'];
        const safeType = supportedTypes.includes(type) ? type : 'info';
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
        toast.className = `portal-toast portal-toast-${safeType}`;
        toast.dataset.portalToast = '';
        toast.setAttribute('role', safeType === 'error' ? 'alert' : 'status');

        const text = document.createElement('span');
        text.className = 'portal-toast-message';
        text.textContent = String(message || '');

        const dismiss = document.createElement('button');
        dismiss.type = 'button';
        dismiss.className = 'portal-toast-dismiss';
        dismiss.dataset.dismissToast = '';
        dismiss.setAttribute('aria-label', 'Dismiss message');
        dismiss.textContent = '×';

        toast.append(text, dismiss);
        stack.appendChild(toast);
        wireToast(toast);
        return toast;
    };

    document.addEventListener('DOMContentLoaded', () => {
        document.querySelectorAll('[data-portal-toast]').forEach(wireToast);
    });
})();
