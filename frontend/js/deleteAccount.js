function returnToDashboard() {
    window.location.href = '/frontend/Student Data Dashboard.html';
}

document.addEventListener("DOMContentLoaded", function () {

    // Load the available datasets
    fetchAvailableAccounts();

});

function fetchAvailableAccounts() {
    const dropdown = document.getElementById("accountName");
    const status = document.getElementById("accountStatus");

    fetch("/fetchAccounts")
        .then(async response => {
            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(data.message || "Could not load accounts.");
            }

            return data;
        })
        .then(data => {
            dropdown.replaceChildren(new Option("Choose an account", ""));

            data.accounts.forEach(account => {
                dropdown.add(
                    new Option(account.username, account.username)
                );
            });

            status.textContent = data.accounts.length
                ? ""
                : "No accounts have been created yet.";
        })
        .catch(error => {
            dropdown.replaceChildren(new Option("Account dataset unavailable", ""));
            status.textContent = error.message;
        });
}

function modifyAccount(){
    // Get the selected dataset name
    const accountName = document.getElementById("accountName").value.trim();

    // Get the dataset status message
    const status = document.getElementById("accountStatus");

    // Check whether a dataset has been selected
    if (!accountName) {
        alert("Choose an account first.");
        return;
    }

    // Send a request to the Flask backend
    fetch("/modifyAccount", {

        method: "POST",

        headers: {
            "Content-Type": "application/json"
        },

        // Request the columns from the selected dataset
        body: JSON.stringify({
            accountName: accountName,
            activateOrDeactivate: accountStatus
        })
    })

        .then(async response => {

            // Convert the response into JSON
            const data = await response.json();

            // Check whether the request was successful
            if (!response.ok || !data.success) {
                throw new Error(
                    data.message || "Could not modify account."
                );
            }

            return data;
        })
}
