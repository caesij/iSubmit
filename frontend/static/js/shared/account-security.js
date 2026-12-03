/* Extracted without changing parser execution order. */
(() => {
    document.querySelectorAll('.password-toggle').forEach(function (toggle) {
        const input = toggle.parentElement.querySelector('input');
        if (!input) return;

        const labelSubject = (toggle.getAttribute('aria-label') || 'password')
            .replace(/^(show|hide)\s+/i, '') || 'password';

        const syncToggleState = function () {
            const showing = input.type === 'text';
            toggle.classList.toggle('is-hidden', !showing);
            toggle.setAttribute('aria-pressed', String(showing));
            const action = (showing ? 'Hide ' : 'Show ') + labelSubject;
            toggle.setAttribute('aria-label', action);
            toggle.setAttribute('title', action);
        };

        // Password fields start concealed, so show the crossed-out eye immediately.
        syncToggleState();

        toggle.addEventListener('click', function () {
            input.type = input.type === 'password' ? 'text' : 'password';
            syncToggleState();
        });
    });

    function bindPasswordRequirements() {
        const field = document.querySelector('[data-password-check-url]');
        if (!field) return;

        const input = field.querySelector('input');
        const panel = field.querySelector('[data-password-requirements]') || field.querySelector('.password-requirements');
        const status = field.querySelector('[data-password-requirements-status]');
        const form = field.closest('form');
        const csrfToken = form && form.querySelector('input[name="csrfmiddlewaretoken"]');
        if (!input || !panel || !status || !csrfToken) return;

        let debounceTimer = null;
        let activeRequest = null;
        let requestVersion = 0;
        let panelHeightFrame = null;

        const rules = Array.from(panel.querySelectorAll('[data-password-rule]'));

        // Keep the requirements panel anchored below the field at all times.
        // Only its available height changes for small screens/soft keyboards; it never flips above.
        const updatePanelAvailableHeight = function () {
            if (!panel.classList.contains('is-open')) return;

            const fieldRect = field.getBoundingClientRect();
            const visualViewport = window.visualViewport;
            const visibleTop = visualViewport ? visualViewport.offsetTop : 0;
            const visibleBottom = visibleTop + (visualViewport ? visualViewport.height : window.innerHeight);
            const availableBelow = Math.max(96, Math.floor(visibleBottom - fieldRect.bottom - 22));
            panel.style.setProperty('--password-requirements-available-height', availableBelow + 'px');
        };
        const schedulePanelHeightUpdate = function () {
            if (panelHeightFrame !== null) window.cancelAnimationFrame(panelHeightFrame);
            panelHeightFrame = window.requestAnimationFrame(function () {
                panelHeightFrame = null;
                updatePanelAvailableHeight();
            });
        };
        const setPanelOpen = function (open) {
            field.classList.toggle('requirements-active', open);
            panel.classList.toggle('is-open', open);
            panel.setAttribute('aria-hidden', String(!open));
            if (open) {
                schedulePanelHeightUpdate();
            }
        };

        // Resize/scroll events may reduce the visible space below the input, especially
        // when the mobile keyboard opens. Restrict the panel height without changing sides.
        window.addEventListener('resize', schedulePanelHeightUpdate, { passive: true });
        window.addEventListener('scroll', schedulePanelHeightUpdate, { passive: true, capture: true });
        if (window.visualViewport) {
            window.visualViewport.addEventListener('resize', schedulePanelHeightUpdate, { passive: true });
            window.visualViewport.addEventListener('scroll', schedulePanelHeightUpdate, { passive: true });
        }

        const resetRuleStates = function () {
            rules.forEach(function (rule) {
                rule.classList.remove('is-valid', 'is-invalid');
                rule.classList.add('is-pending');
                const icon = rule.querySelector('.password-rule-icon');
                if (icon) icon.textContent = '•';
            });
        };

        const renderRuleStates = function (checks) {
            let passed = 0;
            rules.forEach(function (rule) {
                const key = rule.dataset.passwordRule;
                const result = checks[key];
                rule.classList.remove('is-pending', 'is-valid', 'is-invalid');
                const icon = rule.querySelector('.password-rule-icon');

                if (result === true) {
                    rule.classList.add('is-valid');
                    passed += 1;
                    if (icon) icon.textContent = '✓';
                } else if (result === false) {
                    rule.classList.add('is-invalid');
                    if (icon) icon.textContent = '!';
                } else {
                    rule.classList.add('is-pending');
                    if (icon) icon.textContent = '•';
                }
            });

            const total = rules.length;
            status.textContent = total && passed === total
                ? 'All password requirements are met.'
                : passed + ' of ' + total + ' requirements met.';
        };

        const validatePassword = function () {
            const password = input.value;
            window.clearTimeout(debounceTimer);
            requestVersion += 1;
            const currentVersion = requestVersion;

            if (activeRequest) {
                activeRequest.abort();
                activeRequest = null;
            }

            if (!password) {
                resetRuleStates();
                status.textContent = 'Start typing to check each requirement.';
                return;
            }

            status.textContent = 'Checking your password…';
            debounceTimer = window.setTimeout(function () {
                activeRequest = new AbortController();
                const body = new URLSearchParams();
                body.set('password', password);
                body.set('csrfmiddlewaretoken', csrfToken.value);

                window.fetch(field.dataset.passwordCheckUrl, {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: {
                        'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
                        'X-Requested-With': 'XMLHttpRequest'
                    },
                    body: body.toString(),
                    signal: activeRequest.signal
                }).then(function (response) {
                    if (!response.ok) throw new Error('Password validation request failed.');
                    return response.json();
                }).then(function (data) {
                    if (currentVersion !== requestVersion) return;
                    renderRuleStates(data.checks || {});
                }).catch(function (error) {
                    if (error.name === 'AbortError' || currentVersion !== requestVersion) return;
                    resetRuleStates();
                    status.textContent = 'Live checks are unavailable. Submit to validate your password.';
                });
            }, 220);
        };

        input.addEventListener('focus', function () {
            setPanelOpen(true);
            validatePassword();
        });
        input.addEventListener('input', function () {
            setPanelOpen(true);
            const serverErrors = panel.querySelector('[data-password-server-errors]');
            if (serverErrors) serverErrors.remove();
            validatePassword();
        });
        input.addEventListener('blur', function () {
            window.setTimeout(function () {
                if (!field.contains(document.activeElement)) setPanelOpen(false);
            }, 0);
        });

    }

    function bindSessionSelection() {
        const form = document.getElementById('session-selection-form');
        const button = document.getElementById('logout-selected');
        if (!form || !button) return;
        const checkboxes = Array.from(document.querySelectorAll('.session-checkbox:not(:disabled)'));
        checkboxes.forEach(function (checkbox) {
            checkbox.onchange = function () {
                form.querySelectorAll('input[name="record_ids"]').forEach(function (input) {
                    input.remove();
                });
                checkboxes.filter(function (item) { return item.checked; }).forEach(function (item) {
                    const input = document.createElement('input');
                    input.type = 'hidden';
                    input.name = 'record_ids';
                    input.value = item.value;
                    form.appendChild(input);
                });
                button.disabled = !checkboxes.some(function (item) { return item.checked; });
            };
        });
    }

    bindPasswordRequirements();
    bindSessionSelection();
    document.addEventListener('security-activity-updated', function () {
        window.location.reload();
    });
})();
