(() => {
    const dialog = document.getElementById('validation-popup');
    if (!dialog) return;

    const body = dialog.querySelector('[data-validation-popup-body]');
    const closeButton = dialog.querySelector('[data-close-validation]');
    let activeTrigger = null;

    document.addEventListener('click', event => {
        const trigger = event.target.closest('[data-open-validation]');
        if (!trigger) return;

        const template = trigger.nextElementSibling;
        if (!template?.matches('template[data-validation-content]')) return;

        activeTrigger = trigger;
        body.replaceChildren(template.content.cloneNode(true));
        dialog.showModal();
        closeButton.focus();
    });

    closeButton.addEventListener('click', () => dialog.close());

    dialog.addEventListener('click', event => {
        if (event.target !== dialog) return;

        const rect = dialog.getBoundingClientRect();
        const outsideDialog = (
            event.clientX < rect.left || event.clientX > rect.right ||
            event.clientY < rect.top || event.clientY > rect.bottom
        );

        if (outsideDialog) dialog.close();
    });

    dialog.addEventListener('close', () => {
        activeTrigger?.focus();
        activeTrigger = null;
    });
})();
