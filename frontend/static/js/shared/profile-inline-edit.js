(() => {
    const fieldNames = ['first_name', 'middle_name', 'last_name', 'email'];

    const readValues = (form, names = fieldNames) => Object.fromEntries(
        names.map((name) => {
            const field = form.elements.namedItem(name);
            return [name, field && 'value' in field ? field.value : ''];
        })
    );

    const applyValues = (form, values) => {
        Object.entries(values).forEach(([name, value]) => {
            const field = form.elements.namedItem(name);
            if (field && 'value' in field) field.value = value;
        });
    };

    const getInitialValues = (form) => ({
        first_name: form.dataset.initialFirstName ?? '',
        middle_name: form.dataset.initialMiddleName ?? '',
        last_name: form.dataset.initialLastName ?? '',
        email: form.dataset.initialEmail ?? '',
    });

    const initProfileForm = (form) => {
        if (!form || form.dataset.profileBound === 'true') return;
        form.dataset.profileBound = 'true';

        const editButton = form.querySelector('[data-profile-edit-toggle]');
        const editActions = form.querySelector('[data-profile-edit-actions]');
        const cancelButton = form.querySelector('[data-profile-cancel]');
        const pictureButton = form.querySelector('[data-profile-picture-trigger]');
        const pictureInput = form.querySelector('input[name="profile_picture"]');
        const picturePreview = form.querySelector('[data-profile-photo-preview]');
        let previewUrl = null;

        if (pictureInput) pictureInput.accept = pictureInput.accept || 'image/*';

        const setEditing = (editing) => {
            form.classList.toggle('is-editing', editing);
            form.dataset.startEditing = String(editing);

            if (editButton) {
                editButton.hidden = editing;
                editButton.setAttribute('aria-expanded', String(editing));
            }

            if (editActions) editActions.hidden = !editing;

            form.querySelectorAll('[data-profile-display]').forEach((element) => {
                element.hidden = editing;
            });

            form.querySelectorAll('[data-profile-edit-control]').forEach((element) => {
                element.hidden = !editing;
            });
        };

        const clearPreviewUrl = () => {
            if (previewUrl) {
                URL.revokeObjectURL(previewUrl);
                previewUrl = null;
            }
        };

        const replaceWithServerForm = (html, { preserveDraft = false, wasEditing = false } = {}) => {
            const parsed = new DOMParser().parseFromString(html, 'text/html');
            const serverForm = parsed.querySelector('[data-profile-form]');
            if (!serverForm) return null;

            if (preserveDraft) {
                applyValues(serverForm, preserveDraft);
            }

            const hasServerErrors = Boolean(serverForm.querySelector('.profile-error, .errorlist'));
            serverForm.dataset.startEditing = String(hasServerErrors || wasEditing);
            form.replaceWith(serverForm);
            initProfileForm(serverForm);
            return serverForm;
        };

        editButton?.addEventListener('click', () => {
            setEditing(true);
            form.querySelector('.profile-name-fields input')?.focus();
        });

        cancelButton?.addEventListener('click', () => {
            form.reset();
            clearPreviewUrl();
            const originalSource = picturePreview?.dataset.originalSrc;
            if (picturePreview && originalSource) picturePreview.src = originalSource;
            setEditing(false);
        });

        pictureButton?.addEventListener('click', () => pictureInput?.click());

        pictureInput?.addEventListener('change', async () => {
            const selectedFile = pictureInput.files?.[0];
            if (!selectedFile || !picturePreview) return;

            const wasEditing = form.classList.contains('is-editing');
            const draftValues = wasEditing ? readValues(form) : null;
            const previousSource = picturePreview.src;
            const nextPreviewUrl = URL.createObjectURL(selectedFile);
            clearPreviewUrl();
            previewUrl = nextPreviewUrl;
            picturePreview.src = previewUrl;

            const submitControls = Array.from(form.querySelectorAll('button'));
            const uploadStatus = form.querySelector('[data-profile-upload-status]');
            const payload = new FormData(form);
            submitControls.forEach((button) => { button.disabled = true; });
            pictureInput.disabled = true;
            form.setAttribute('aria-busy', 'true');
            if (uploadStatus) uploadStatus.textContent = 'Uploading profile picture…';

            try {
                // Save only the selected photo. Unsaved name/email edits stay as drafts.
                Object.entries(getInitialValues(form)).forEach(([name, value]) => payload.set(name, value));

                const response = await fetch(form.action || window.location.href, {
                    method: 'POST',
                    body: payload,
                    credentials: 'same-origin',
                    headers: {
                        'Accept': 'text/html',
                        'X-Requested-With': 'XMLHttpRequest',
                    },
                });
                const html = await response.text();

                if (response.ok && response.redirected) {
                    const updatedForm = replaceWithServerForm(html, {
                        preserveDraft: draftValues || false,
                        wasEditing,
                    });
                    if (!updatedForm) throw new Error('The profile response could not be read.');
                    clearPreviewUrl();
                    window.showPortalMessage?.('Profile picture updated successfully.', 'success');
                    return;
                }

                const parsed = new DOMParser().parseFromString(html, 'text/html');
                const errorMessage = parsed.querySelector('.portal-toast-error .portal-toast-message')?.textContent?.trim();
                const failedForm = replaceWithServerForm(html, {
                    preserveDraft: draftValues || false,
                    wasEditing,
                });
                if (!failedForm) throw new Error('The profile response could not be read.');
                clearPreviewUrl();
                window.showPortalMessage?.(
                    errorMessage || 'Your profile picture could not be saved. Please check the selected image and try again.',
                    'error'
                );
            } catch (error) {
                clearPreviewUrl();
                picturePreview.src = previousSource;
                pictureInput.value = '';
                form.removeAttribute('aria-busy');
                pictureInput.disabled = false;
                submitControls.forEach((button) => { button.disabled = false; });
                if (uploadStatus) uploadStatus.textContent = '';
                window.showPortalMessage?.(
                    'Your profile picture could not be saved. Please try again.',
                    'error'
                );
            }
        });

        setEditing(form.dataset.startEditing === 'true');
    };

    document.querySelectorAll('[data-profile-form]').forEach(initProfileForm);
})();
