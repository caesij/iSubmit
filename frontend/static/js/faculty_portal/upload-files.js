/* Keep the upload list in sync while asynchronous extraction/NLP checks run. */
(() => {
    const dataUrl = document.currentScript?.dataset.submissionBinDataUrl;

    document.addEventListener("DOMContentLoaded", () => {
        const tableBody = document.getElementById("submission-bin-body");
        const uploadLoading = document.getElementById("upload-loading");
        if (!tableBody) return;

        let refreshController = null;
        let pollTimer = null;
        let deadlineTimer = null;
        let activeUploadRow = null;

        const showUploadLoading = () => {
            if (uploadLoading) uploadLoading.hidden = false;
        };

        const hideUploadLoading = () => {
            if (uploadLoading) uploadLoading.hidden = true;
        };

        // Keep file submission with the page-specific upload code. This avoids
        // relying on the shared template-actions script to initialize correctly.
        // Delegation also covers rows replaced by the periodic Submission Bin refresh.
        document.addEventListener("change", (event) => {
            const input = event.target;
            if (!(input instanceof HTMLInputElement) ||
                !input.matches("#submission-bin-body input[type='file'][data-auto-upload]")) {
                return;
            }

            if (!input.files || input.files.length === 0) return;

            const uploadArea = input.closest("[data-max-upload-bytes]");
            const maxBytes = Number(uploadArea?.dataset.maxUploadBytes || 0);
            if (maxBytes > 0 && Array.from(input.files).some((file) => file.size > maxBytes)) {
                const errorMessage = uploadArea?.dataset.uploadSizeErrorMessage ||
                    "The selected file exceeds the upload size limit.";
                input.value = "";
                window.showPortalMessage?.(errorMessage, "error");
                return;
            }

            const form = input.form;
            if (!form) {
                console.error("The selected upload input is not associated with a form.");
                window.showPortalMessage?.(
                    "The upload form could not be found. Please refresh the page and try again.",
                    "error"
                );
                return;
            }

            activeUploadRow = input.closest("tr[data-slot-id]");
            showUploadLoading();

            // Submit after the file-input change event has finished. This also
            // allows the upload row to be marked busy before background refreshes run.
            window.setTimeout(() => {
                if (!input.isConnected || !input.files || input.files.length === 0) {
                    activeUploadRow = null;
                    hideUploadLoading();
                    return;
                }

                try {
                    if (typeof form.requestSubmit === "function") {
                        form.requestSubmit();
                    } else {
                        // Older browser fallback; a file has already been selected
                        // and server-side validation remains authoritative.
                        HTMLFormElement.prototype.submit.call(form);
                    }
                } catch (error) {
                    console.error("Could not submit the selected document:", error);
                    activeUploadRow = null;
                    hideUploadLoading();
                    window.showPortalMessage?.(
                        "The upload could not be started. Please refresh the page and try again.",
                        "error"
                    );
                }
            }, 0);
        }, true);

        const hasInProgressChecks = () =>
            tableBody.querySelector('tr[data-processing="true"]') !== null;

        const scheduleStatusPolling = () => {
            window.clearTimeout(pollTimer);
            if (!hasInProgressChecks()) return;

            pollTimer = window.setTimeout(async () => {
                await refreshSubmissionBin();
                scheduleStatusPolling();
            }, 2500);
        };

        const scheduleDeadlineRefresh = () => {
            window.clearTimeout(deadlineTimer);

            const nextDeadline = Array.from(
                tableBody.querySelectorAll("tr[data-deadline]")
            )
                .map((row) => Date.parse(row.dataset.deadline))
                .filter((deadline) => Number.isFinite(deadline) && deadline > Date.now())
                .sort((a, b) => a - b)[0];

            if (!nextDeadline) return;
            deadlineTimer = window.setTimeout(async () => {
                await refreshSubmissionBin();
                scheduleDeadlineRefresh();
            }, Math.max(1000, nextDeadline - Date.now() + 50));
        };

        async function refreshSubmissionBin() {
            if (refreshController) refreshController.abort();
            refreshController = new AbortController();

            try {
                const response = await fetch(dataUrl, {
                    method: "GET",
                    cache: "no-store",
                    headers: { "X-Requested-With": "XMLHttpRequest" },
                    signal: refreshController.signal,
                });
                if (!response.ok) throw new Error("Unable to refresh the Submission Bin.");

                const html = await response.text();
                const parsedBody = document.createElement("tbody");
                parsedBody.innerHTML = html;

                const freshRows = new Map(
                    Array.from(parsedBody.querySelectorAll("tr[data-slot-id]"), (row) => [
                        row.dataset.slotId,
                        row,
                    ])
                );

                tableBody.querySelectorAll("tr[data-slot-id]").forEach((row) => {
                    const freshRow = freshRows.get(row.dataset.slotId);
                    const fileInputHasSelection = Array.from(
                        row.querySelectorAll('input[type="file"]')
                    ).some((input) => input.files?.length > 0);
                    const rowIsBusy =
                        fileInputHasSelection ||
                        row.contains(document.activeElement) ||
                        row === activeUploadRow ||
                        Boolean(row.querySelector("details[open]"));

                    if (freshRow) freshRows.delete(row.dataset.slotId);
                    if (rowIsBusy) return;
                    if (freshRow) {
                        row.replaceWith(freshRow.cloneNode(true));
                    } else {
                        row.remove();
                    }
                });

                freshRows.forEach((row) => tableBody.appendChild(row.cloneNode(true)));
                tableBody.querySelectorAll("tr:not([data-slot-id])").forEach((row) => row.remove());
                if (!tableBody.querySelector("tr") && html.trim()) tableBody.innerHTML = html;
            } catch (error) {
                if (error.name !== "AbortError") {
                    console.error("Submission Bin refresh failed:", error);
                }
            } finally {
                scheduleStatusPolling();
            }
        }

        document.addEventListener("submit", (event) => {
            if (event.target.matches("#submission-bin-body form") &&
                event.target.querySelector('input[type="file"]')) {
                showUploadLoading();
            }
        }, true);

        window.addEventListener("focus", () => {
            if (activeUploadRow && !activeUploadRow.querySelector('input[type="file"]')?.files?.length) {
                activeUploadRow = null;
            }
        });

        document.addEventListener("submission-bin-update", refreshSubmissionBin);

        if (!dataUrl) return;

        scheduleStatusPolling();
        scheduleDeadlineRefresh();
    });
})();
