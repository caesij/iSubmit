/* Extracted without changing parser execution order. */
(() => {
    document.addEventListener("DOMContentLoaded", function () {
        const deleteModal = document.getElementById("delete-confirm-modal");
        const confirmDeleteButton = document.getElementById("confirm-delete-button");
        let deleteFormToSubmit = null;

        const programSearch = document.querySelector("[data-program-search]");
        const programRows = Array.from(document.querySelectorAll("[data-program-row]"));
        const searchEmpty = document.querySelector("[data-program-search-empty]");

        const applyProgramSearch = () => {
            if (!programSearch) return;
            const query = programSearch.value.trim().toLocaleLowerCase();
            let visibleCount = 0;
            programRows.forEach(row => {
                const matches = row.textContent.toLocaleLowerCase().includes(query);
                row.hidden = !matches;
                if (matches) visibleCount += 1;
            });
            if (searchEmpty) searchEmpty.hidden = visibleCount > 0 || !query;
        };
        const programSearchButton = document.querySelector('[data-program-search-submit]');
        programSearchButton?.addEventListener('click', applyProgramSearch);
        programSearch?.addEventListener('keydown', event => {
            if (event.key === 'Enter') {
                event.preventDefault();
                applyProgramSearch();
            }
        });

        const addProgramForm = document.querySelector(".program-add-card");
        if (addProgramForm) addProgramForm.addEventListener("submit", function () {
            const button = this.querySelector("button[type='submit']");
            button.disabled = true;
            button.textContent = "Adding...";
        });

        document.querySelectorAll('[data-program-row]').forEach(row => {
            const fields = [...row.querySelectorAll('input[form]')];
            const original = fields.map(input => input.value);
            const edit = row.querySelector('[data-program-edit]');
            if (!edit) return;
            const cancel = row.querySelector('[data-program-cancel]');
            const save = row.querySelector('.program-save-button');
            const manage = row.querySelector('.program-manage-link');
            const deletion = row.querySelector('.program-delete-form');
            fields.forEach(input => {
                input.id = `${input.form.id}-${input.name}`;
                input.setAttribute('aria-label', input.name.replaceAll('_', ' '));
            });
            function setEditing(editing) {
                row.classList.toggle('is-editing', editing);
                fields.forEach(input => { input.hidden = !editing; input.disabled = !editing; });
                row.querySelectorAll('[data-program-display]').forEach(text => { text.hidden = editing; });
                edit.hidden = editing;
                manage.hidden = editing;
                deletion.hidden = editing;
                save.hidden = !editing;
                save.disabled = !editing;
                cancel.hidden = !editing;
                cancel.disabled = !editing;
            }
            edit.addEventListener('click', () => { setEditing(true); fields[0].focus(); });
            cancel.addEventListener('click', () => {
                fields.forEach((input, index) => { input.value = original[index]; });
                setEditing(false);
                edit.focus();
            });
            row.addEventListener('keydown', event => {
                if (event.key === 'Escape' && row.classList.contains('is-editing')) { event.preventDefault(); cancel.click(); }
            });
            setEditing(false);
        });

        document.querySelectorAll("[id^='update-program-']").forEach(function (form) {
            form.addEventListener("submit", function () {
                const button = this.querySelector("button[type='submit']");
                button.disabled = true;
                button.textContent = "Saving...";
            });
        });

        document.querySelectorAll(".program-delete-button").forEach(function (button) {
            button.closest("form").addEventListener("submit", function (event) {
                event.preventDefault();
                deleteFormToSubmit = this;
                deleteModal.hidden = false;
                document.body.classList.add("program-modal-open");
                confirmDeleteButton.focus();
            });
        });

        function closeDeleteModal() {
            deleteModal.hidden = true;
            document.body.classList.remove("program-modal-open");
            deleteFormToSubmit = null;
        }

        document.querySelectorAll("[data-confirm-cancel]").forEach(function (button) {
            button.addEventListener("click", closeDeleteModal);
        });

        confirmDeleteButton.addEventListener("click", function () {
            if (!deleteFormToSubmit) {
                return;
            }

            const deleteButton = deleteFormToSubmit.querySelector(".program-delete-button");
            deleteButton.disabled = true;
            deleteButton.textContent = "Deleting...";
            deleteFormToSubmit.submit();
        });

        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape" && !deleteModal.hidden) {
                closeDeleteModal();
            }
        });
    });
})();
