/* Extracted without changing parser execution order. */
(() => {
    let approvalForm;
    let approveSelectedButton;
    let selectAllSubmissions;
    let submissionCheckboxes;

    function updateApprovalSelection() {
        if (!approvalForm || !approveSelectedButton) {
            return;
        }

        approvalForm.querySelectorAll("input[name='submission_ids']").forEach(function (input) {
            input.remove();
        });

        const selectedSubmissions = submissionCheckboxes.filter(function (checkbox) {
            return checkbox.checked;
        });

        selectedSubmissions.forEach(function (checkbox) {
            const input = document.createElement("input");
            input.type = "hidden";
            input.name = "submission_ids";
            input.value = checkbox.value;
            approvalForm.appendChild(input);
        });

        approveSelectedButton.disabled = selectedSubmissions.length === 0;
        approveSelectedButton.textContent = 'Approve (' + selectedSubmissions.length + ')';
        if (selectAllSubmissions) {
            selectAllSubmissions.checked = (
                submissionCheckboxes.length > 0
                && selectedSubmissions.length === submissionCheckboxes.length
            );
            selectAllSubmissions.indeterminate = (
                selectedSubmissions.length > 0
                && selectedSubmissions.length < submissionCheckboxes.length
            );
        }
    }

    function bindApprovalSelection() {
        approvalForm = document.getElementById("approval-form");
        approveSelectedButton = document.getElementById("approve-selected-button");
        selectAllSubmissions = document.getElementById("select-all-submissions");
        submissionCheckboxes = Array.from(
            document.querySelectorAll(".submission-checkbox:not(:disabled)")
        );
        if (selectAllSubmissions) {
            selectAllSubmissions.onchange = function () {
                submissionCheckboxes.forEach(function (checkbox) {
                    checkbox.checked = selectAllSubmissions.checked;
                });
                updateApprovalSelection();
            };
        }
        submissionCheckboxes.forEach(function (checkbox) {
            checkbox.onchange = updateApprovalSelection;
        });
        updateApprovalSelection();
    }

    bindApprovalSelection();
    document.addEventListener("submissions-refreshed", bindApprovalSelection);
})();
