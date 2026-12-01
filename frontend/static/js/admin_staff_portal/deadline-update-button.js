document.addEventListener('DOMContentLoaded', () => {
    const button = document.querySelector('[data-no-active-deadlines]');
    if (!button) return;
    button.addEventListener('click', () => {
        window.showPortalMessage(
            'There are no active submission requirements with upcoming deadlines to update.',
            'info'
        );
    });
});
