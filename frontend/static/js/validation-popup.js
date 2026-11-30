(() => {
    const dialog = document.getElementById('validation-popup');
    if (!dialog) return;
    const body = dialog.querySelector('[data-validation-popup-body]');
    document.addEventListener('click', event => {
        const trigger = event.target.closest('[data-open-validation]');
        if (!trigger) return;
        const template = trigger.nextElementSibling;
        if (!template?.matches('template[data-validation-content]')) return;
        body.replaceChildren(template.content.cloneNode(true));
        dialog.showModal();
    });
    dialog.querySelector('[data-close-validation]').addEventListener('click', () => dialog.close());
    dialog.addEventListener('click', event => {
        if (event.target !== dialog) return;
        const rect = dialog.getBoundingClientRect();
        if (event.clientX < rect.left || event.clientX > rect.right ||
            event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
    });
})();
