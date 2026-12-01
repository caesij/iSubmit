/* Extracted without changing parser execution order. */
(() => {
    function toggleActionMenu(event) {
        event.stopPropagation();

        const button = event.target.closest('[data-action-menu-toggle]');
        const menu = button.nextElementSibling;
        const isVisible = getComputedStyle(menu).display !== 'none';

        document.querySelectorAll('.action-menu').forEach(function (item) {
            window.portalStyle(item).display = 'none';
            const trigger = item.previousElementSibling;
            if (trigger) {
                trigger.setAttribute('aria-expanded', 'false');
            }
        });

        if (!isVisible) {
            const rect = button.getBoundingClientRect();
            const menuWidth = menu.offsetWidth || 150;

            window.portalStyle(menu).top = (rect.bottom + 5) + 'px';
            window.portalStyle(menu).left = Math.max(
                8,
                Math.min(
                    rect.right - menuWidth,
                    window.innerWidth - menuWidth - 8
                )
            ) + 'px';

            window.portalStyle(menu).display = 'block';
            button.setAttribute('aria-expanded', 'true');
        }
    }

    document.addEventListener('click', function (event) {
        if (event.target.closest('[data-action-menu-toggle]')) return;
        document.querySelectorAll('.action-menu').forEach(function (menu) {
            window.portalStyle(menu).display = 'none';
            const trigger = menu.previousElementSibling;
            if (trigger) {
                trigger.setAttribute('aria-expanded', 'false');
            }
        });
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') {
            document.querySelectorAll('.action-menu').forEach(function (menu) {
                window.portalStyle(menu).display = 'none';
                const trigger = menu.previousElementSibling;
                if (trigger) {
                    trigger.setAttribute('aria-expanded', 'false');
                }
            });
        }
    });
    // Run before document bubble listeners, matching the former target handler.
    document.addEventListener('click', event => { if (event.target.closest('[data-action-menu-toggle]')) toggleActionMenu(event); }, true);
})();
