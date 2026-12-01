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
        const removePictureButton = form.querySelector('[data-profile-picture-remove]');
        const pictureInput = form.querySelector('input[name="profile_picture"]');
        const removePictureInput = form.querySelector('input[name="remove_profile_picture"]');
        const picturePreview = form.querySelector('[data-profile-photo-preview]');
        let previewUrl = null;

        if (picturePreview && !picturePreview.dataset.originalSrc) {
            picturePreview.dataset.originalSrc = picturePreview.src;
        }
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

            if (preserveDraft) applyValues(serverForm, preserveDraft);

            const hasServerErrors = Boolean(serverForm.querySelector('.profile-error, .errorlist'));
            serverForm.dataset.startEditing = String(hasServerErrors || wasEditing);
            form.replaceWith(serverForm);
            initProfileForm(serverForm);
            return serverForm;
        };

        const submitPictureChange = async ({ remove = false, selectedFile = null } = {}) => {
            if (!picturePreview || (!remove && !selectedFile)) return;

            const wasEditing = form.classList.contains('is-editing');
            const draftValues = wasEditing ? readValues(form) : null;
            const previousSource = picturePreview.src;

            clearPreviewUrl();
            if (remove) {
                picturePreview.src = picturePreview.dataset.defaultSrc || previousSource;
                if (pictureInput) pictureInput.value = '';
                if (removePictureInput) removePictureInput.value = 'true';
            } else {
                previewUrl = URL.createObjectURL(selectedFile);
                picturePreview.src = previewUrl;
                if (removePictureInput) removePictureInput.value = 'false';
            }

            const payload = new FormData(form);
            // Save only the photo change; unsaved name/email edits remain as drafts.
            Object.entries(getInitialValues(form)).forEach(([name, value]) => payload.set(name, value));

            const submitControls = Array.from(form.querySelectorAll('button'));
            const uploadStatus = form.querySelector('[data-profile-upload-status]');
            submitControls.forEach((button) => { button.disabled = true; });
            if (pictureInput) pictureInput.disabled = true;
            form.setAttribute('aria-busy', 'true');
            if (uploadStatus) {
                uploadStatus.textContent = remove ? 'Removing profile picture…' : 'Uploading profile picture…';
            }

            try {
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
                    window.showPortalMessage?.(
                        remove ? 'Profile picture removed successfully.' : 'Profile picture updated successfully.',
                        'success'
                    );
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
                    errorMessage || (remove
                        ? 'Your profile picture could not be removed. Please try again.'
                        : 'Your profile picture could not be saved. Please check the selected image and try again.'),
                    'error'
                );
            } catch (error) {
                clearPreviewUrl();
                picturePreview.src = previousSource;
                if (pictureInput) {
                    pictureInput.value = '';
                    pictureInput.disabled = false;
                }
                if (removePictureInput) removePictureInput.value = 'false';
                form.removeAttribute('aria-busy');
                submitControls.forEach((button) => { button.disabled = false; });
                if (uploadStatus) uploadStatus.textContent = '';
                window.showPortalMessage?.(
                    remove
                        ? 'Your profile picture could not be removed. Please try again.'
                        : 'Your profile picture could not be saved. Please try again.',
                    'error'
                );
            }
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
        removePictureButton?.addEventListener('click', () => {
            if (!window.confirm('Remove your current profile picture?')) return;
            void submitPictureChange({ remove: true });
        });

        pictureInput?.addEventListener('change', () => {
            const selectedFile = pictureInput.files?.[0];
            if (selectedFile) void submitPictureChange({ selectedFile });
        });

        setEditing(form.dataset.startEditing === 'true');
    };

    document.querySelectorAll('[data-profile-form]').forEach(initProfileForm);
})();
