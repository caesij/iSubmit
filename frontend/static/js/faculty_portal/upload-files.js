/* Keep the upload list in sync while asynchronous extraction/NLP checks run. */
(() => {
    const dataUrl = document.currentScript?.dataset.submissionBinDataUrl;

    document.addEventListener("DOMContentLoaded", () => {
        const tableBody = document.getElementById("submission-bin-body");
        const uploadLoading = document.getElementById("upload-loading");
        if (!tableBody || !dataUrl) return;

        let refreshController = null;
        let pollTimer = null;
        let deadlineTimer = null;
        let activeUploadRow = null;

        const showUploadLoading = () => {
            if (uploadLoading) uploadLoading.hidden = false;
        };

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

        document.addEventListener("change", (event) => {
            const input = event.target;
            if (!input.matches("#submission-bin-body input[type='file'][data-auto-upload]")) return;
            activeUploadRow = input.closest("tr[data-slot-id]");
            showUploadLoading();
        }, true);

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

        scheduleStatusPolling();
        scheduleDeadlineRefresh();
    });
})();
