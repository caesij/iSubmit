/* Extracted without changing parser execution order. */
(() => {
    const config = document.currentScript.dataset;
    document.addEventListener("DOMContentLoaded", function () {
        const selectAll = document.getElementById("select-all-requirements");
        const tableBody = document.getElementById("submission-bin-body");
        const removeConfirmation = document.getElementById("remove-file-confirmation");
        const cancelRemoveFile = document.getElementById("cancel-remove-file");
        const confirmRemoveFile = document.getElementById("confirm-remove-file");
        const submitButton = document.getElementById("submit-selected-documents");
        const readinessMessage = document.getElementById("submission-readiness");
        let refreshController = null;
        let pollTimer = null;
        let deadlineTimer = null;
        let pendingRemoveForm = null;
        let activeUploadRow = null;
        const uploadLoading = document.getElementById("upload-loading");

        function showUploadLoading() {
            if (uploadLoading) {
                uploadLoading.hidden = false;
            }
        }

        function getCheckboxes() {
            return Array.from(
                document.querySelectorAll(
                    "#submission-bin-body .requirement-checkbox"
                )
            );
        }

        function isCheckboxReady(checkbox) {
            const textRequired = checkbox.dataset.textRequired === "true";
            const textStatus = checkbox.dataset.textExtractionStatus || "PENDING";
            if (textRequired && textStatus !== "COMPLETED") {
                return false;
            }

            return true;
        }

        function updateSubmitButton() {
            if (!submitButton) return;

            const selected = getCheckboxes().filter(function (checkbox) {
                return checkbox.checked;
            });
            const allReady = selected.length > 0 && selected.every(isCheckboxReady);
            submitButton.disabled = !allReady;

            if (!selected.length) {
                readinessMessage.textContent =
                    "Select documents to check whether they are ready for final submission.";
                return;
            }

            const blocked = selected.find(function (checkbox) {
                return !isCheckboxReady(checkbox);
            });
            if (blocked) {
                const textRequired = blocked.dataset.textRequired === "true";
                const textStatus = blocked.dataset.textExtractionStatus || "PENDING";
                if (textRequired && ["PENDING", "PROCESSING"].includes(textStatus)) {
                    readinessMessage.textContent =
                        "Please wait. Text extraction is still processing for one or more selected documents.";
                } else if (textRequired && textStatus !== "COMPLETED") {
                    readinessMessage.textContent =
                        "A selected document's text extraction failed. Check the requirement settings or replace the document before submitting.";
                } else {
                    readinessMessage.textContent =
                        "A selected document's text extraction has not completed.";
                }
                return;
            }

            readinessMessage.textContent =
                "All selected documents have completed their required checks and are ready to submit.";
        }

        function syncSelectAll() {
            if (selectAll) {
                const checkboxes = getCheckboxes();
                const selectedCount = checkboxes.filter(function (checkbox) {
                    return checkbox.checked;
                }).length;

                selectAll.disabled = checkboxes.length === 0;
                selectAll.checked = checkboxes.length > 0 && selectedCount === checkboxes.length;
                selectAll.indeterminate = selectedCount > 0 && selectedCount < checkboxes.length;
            }
            updateSubmitButton();
        }

        function hasInProgressCheck() {
            return getCheckboxes().some(function (checkbox) {
                const textProcessingInProgress = checkbox.dataset.textRequired === "true" &&
                    ["PENDING", "PROCESSING"].includes(
                        checkbox.dataset.textExtractionStatus || "PENDING"
                    );
                return textProcessingInProgress;
            });
        }

        function scheduleStatusPolling() {
            if (pollTimer) {
                clearTimeout(pollTimer);
                pollTimer = null;
            }
            if (!hasInProgressCheck()) return;

            pollTimer = setTimeout(async function () {
                pollTimer = null;
                await refreshSubmissionBin();
                scheduleStatusPolling();
            }, 2500);
        }

        function scheduleDeadlineRefresh() {
            if (deadlineTimer) {
                clearTimeout(deadlineTimer);
                deadlineTimer = null;
            }

            const deadlines = Array.from(
                document.querySelectorAll(
                    "#submission-bin-body tr[data-slot-id][data-deadline]"
                )
            )
                .map(function (row) {
                    return Date.parse(row.dataset.deadline);
                })
                .filter(function (deadline) {
                    return Number.isFinite(deadline) && deadline > Date.now();
                });

            if (!deadlines.length) return;

            const nextDeadline = Math.min(...deadlines);
            deadlineTimer = setTimeout(async function () {
                deadlineTimer = null;
                await refreshSubmissionBin();
                scheduleDeadlineRefresh();
            }, Math.max(1000, nextDeadline - Date.now() + 50));
        }

        function closeRemoveConfirmation() {
            pendingRemoveForm = null;
            removeConfirmation.hidden = true;
        }

        document.addEventListener("click", function (event) {
            const removeButton = event.target.closest(".remove-file-form button[type='submit']");
            if (removeButton) {
                event.preventDefault();
                pendingRemoveForm = removeButton.form;
                removeConfirmation.hidden = false;
                confirmRemoveFile.focus();
                return;
            }

            if (event.target === removeConfirmation || event.target === cancelRemoveFile) {
                closeRemoveConfirmation();
            }
        });

        confirmRemoveFile.addEventListener("click", function () {
            if (!pendingRemoveForm) return;
            pendingRemoveForm.submit();
        });

        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape" && !removeConfirmation.hidden) {
                closeRemoveConfirmation();
            }
        });

        async function refreshSubmissionBin() {
            if (!tableBody) return;
            if (!removeConfirmation.hidden) {
                return;
            }

            if (refreshController) refreshController.abort();
            refreshController = new AbortController();

            try {
                const response = await fetch(
                    config.submissionBinDataUrl,
                    {
                        method: "GET",
                        cache: "no-store",
                        headers: { "X-Requested-With": "XMLHttpRequest" },
                        signal: refreshController.signal
                    }
                );
                if (!response.ok) throw new Error("We couldn't refresh your submission list.");

                const html = await response.text();
                // Read selections after the request so clicks during refresh are preserved.
                const selectedValues = new Set(
                    getCheckboxes()
                        .filter(function (checkbox) { return checkbox.checked; })
                        .map(function (checkbox) { return checkbox.value; })
                );
                const refreshedBody = document.createElement("tbody");
                refreshedBody.innerHTML = html;
                const refreshedRows = new Map(
                    Array.from(refreshedBody.querySelectorAll("tr[data-slot-id]"))
                        .map(function (row) {
                            return [row.dataset.slotId, row];
                        })
                );

                tableBody.querySelectorAll("tr[data-slot-id]").forEach(function (row) {
                    const refreshedRow = refreshedRows.get(row.dataset.slotId);
                    const hasActiveFile = Array.from(
                        row.querySelectorAll('input[type="file"]')
                    ).some(function (input) {
                        return input.files && input.files.length > 0;
                    });
                    const hasFocusedControl = row.contains(document.activeElement);
                    const hasUploadError = row.querySelector(".upload-size-error");
                    if (
                        refreshedRow &&
                        !hasActiveFile &&
                        !hasFocusedControl &&
                        !hasUploadError &&
                        row !== activeUploadRow &&
                        !row.querySelector("details[open]")
                    ) {
                        row.replaceWith(refreshedRow.cloneNode(true));
                    } else if (
                        !refreshedRow &&
                        !hasActiveFile &&
                        !hasFocusedControl &&
                        row !== activeUploadRow &&
                        !row.querySelector("details[open]")
                    ) {
                        row.remove();
                    }
                });

                const existingIds = new Set(
                    Array.from(
                        tableBody.querySelectorAll("tr[data-slot-id]")
                    ).map(function (row) {
                        return row.dataset.slotId;
                    })
                );
                refreshedRows.forEach(function (row, slotId) {
                    if (!existingIds.has(slotId)) {
                        tableBody.appendChild(row.cloneNode(true));
                    }
                });
                tableBody.querySelectorAll("tr:not([data-slot-id])").forEach(function (row) {
                    row.remove();
                });
                if (!refreshedRows.size && !tableBody.querySelector("tr")) {
                    tableBody.innerHTML = html;
                }

                getCheckboxes().forEach(function (checkbox) {
                    checkbox.checked = selectedValues.has(checkbox.value);
                });
                syncSelectAll();
                scheduleDeadlineRefresh();
            } catch (error) {
                if (error.name !== "AbortError") {
                    console.error("Submission Bin status refresh failed:", error);
                }
            }
        }

        document.addEventListener("change", function (event) {
            const target = event.target;
            if (target.matches("#submission-bin-body input[type='file']")) {
                showUploadLoading();
                setTimeout(function () {
                    activeUploadRow = null;
                }, 0);
            }
            if (target.matches("#submission-bin-body .requirement-checkbox")) {
                syncSelectAll();
            }
        }, true);

        document.addEventListener("submit", function (event) {
            if (event.target.matches("#submission-bin-body form") &&
                event.target.querySelector("input[type='file']")) {
                showUploadLoading();
            }
        }, true);

        document.addEventListener("pointerdown", function (event) {
            const uploadLabel = event.target.closest(
                "#submission-bin-body label[for^='upload-file-'], " +
                "#submission-bin-body label[for^='replace-'], " +
                "#submission-bin-body label[for^='resubmit-']"
            );
            if (uploadLabel) {
                activeUploadRow = uploadLabel.closest("tr[data-slot-id]");
            }
        }, true);

        window.addEventListener("focus", function () {
            if (
                activeUploadRow &&
                !activeUploadRow.querySelector('input[type="file"]')?.files?.length
            ) {
                activeUploadRow = null;
            }
        });

        if (selectAll) {
            selectAll.addEventListener("change", function () {
                getCheckboxes().forEach(function (checkbox) {
                    checkbox.checked = selectAll.checked;
                });
                selectAll.indeterminate = false;
                updateSubmitButton();
            });
        }

        document.addEventListener("submission-bin-update", function () {
            refreshSubmissionBin().then(scheduleStatusPolling);
        });

        syncSelectAll();
        scheduleStatusPolling();
        scheduleDeadlineRefresh();
    });
})();
