/* Extracted without changing parser execution order. */
(() => {
    // Clicking anywhere on a row (except its links and buttons) opens the period.
    document.addEventListener("click", function (event) {
        const row = event.target.closest("tr[data-href]");

        if (row && !event.target.closest("a, button, form, .dropdown")) {
            window.location.href = row.dataset.href;
        }
    });
})();
