(() => {
    const SEARCH_FIELDS = 'input[type="search"], input[name="q"], input[name="search"]';
    const FILTER_FIELDS = 'select, input[type="date"], input[type="datetime-local"], input[type="month"], input[type="week"], input[type="time"], input[type="number"], input[type="checkbox"], input[type="radio"]';

    function initializeAutoFilters() {
        document.querySelectorAll('form').forEach(form => {
            if (form.method.toLowerCase() !== 'get') return;
            if (form.matches('[data-global-search], .global-search, .main-search-form, [data-no-auto-filter]')) return;

            const filterFields = form.querySelectorAll(FILTER_FIELDS);
            if (!filterFields.length) return;

            // Keep the last server-applied search term. Changing a filter must not
            // submit text that the user has typed but has not explicitly searched.
            const searchFields = Array.from(form.querySelectorAll(SEARCH_FIELDS)).map(field => ({
                field,
                appliedValue: field.value
            }));

            form.addEventListener('change', event => {
                if (!event.target.matches(FILTER_FIELDS)) return;
                if (form.dataset.autoFilterSubmitting === 'true') return;

                searchFields.forEach(({ field, appliedValue }) => {
                    field.value = appliedValue;
                });

                form.dataset.autoFilterSubmitting = 'true';
                if (typeof form.requestSubmit === 'function') {
                    form.requestSubmit();
                } else {
                    form.submit();
                }
            });
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initializeAutoFilters, { once: true });
    } else {
        initializeAutoFilters();
    }
})();
