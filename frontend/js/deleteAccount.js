function returnToDashboard() {
    window.location.href = '/frontend/Student Data Dashboard.html';
}

let accounts = [];

document.addEventListener("DOMContentLoaded", function () {

    // Load the available datasets
    fetchAvailableAccounts();
    document.getElementById("accountName")
        .addEventListener("change", showAccountStatus);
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
            accounts = data.accounts;
            dropdown.replaceChildren(new Option("Choose an account", ""));

            accounts.forEach(account => {
                dropdown.add(new Option(account.username, account.user_id));
            });

            status.textContent = accounts.length
                ? ""
                : "No accounts have been created yet.";
        })
        .catch(error => {
            dropdown.replaceChildren(new Option("Account dataset unavailable", ""));
            status.textContent = error.message;
        });
}

function showAccountStatus() {
    const dropdown = document.getElementById("accountName");
    const roleDropdown = document.getElementById("accountRole");
    const status = document.getElementById("accountStatus");
    const account = accounts.find(
        account => String(account.user_id) === dropdown.value
    );

    if (!account) {
        roleDropdown.value = "";
        status.textContent = "";
        return;
    }

    roleDropdown.value = account.role;
    const active = Boolean(account.is_active);
    status.textContent =
        `This account is ${active ? "active" : "deactivated"} ` +
        `with the ${account.role} role.`;
}

async function modifyAccount() {
    const dropdown = document.getElementById("accountName");
    const account = accounts.find(
        account => String(account.user_id) === dropdown.value
    );
    const status = document.getElementById("accountStatus");

    if (!account) {
        alert("Choose an account first.");
        return;
    }

    const nextIsActive = !Boolean(account.is_active);

    try {
        const response = await fetch("/modifyAccount", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                user_id: account.user_id,
                is_active: nextIsActive
            })
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.message || "Could not modify account.");
        }

        account.is_active = nextIsActive;
        showAccountStatus();
    } catch (error) {
        status.textContent = error.message;
        console.error("Could not modify account:", error);
    }
}

async function modifyAccountRole() {
    const dropdown = document.getElementById("accountName");
    const roleDropdown = document.getElementById("accountRole");
    const status = document.getElementById("accountStatus");
    const account = accounts.find(
        account => String(account.user_id) === dropdown.value
    );

    if (!account) {
        status.textContent = "Choose an account first.";
        return;
    }

    if (!roleDropdown.value) {
        status.textContent = "Choose a role.";
        return;
    }

    try {
        const response = await fetch("/modifyAccountRole", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                user_id: account.user_id,
                role: roleDropdown.value
            })
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.message || "Could not update account role.");
        }

        account.role = data.role;
        showAccountStatus();
    } catch (error) {
        status.textContent = error.message;
        console.error("Could not update account role:", error);
    }
}