function returnToDashboard() {
    window.location.href = '/frontend/Student Data Dashboard.html';
}

function loadLogs() {
    const body = document.getElementById('logBody');
    const status = document.getElementById('logStatus');

    const params = new URLSearchParams({
        source: document.getElementById('logSource').value,
        limit: document.getElementById('logLimit').value,
        level: document.getElementById('logLevel').value,
        search: document.getElementById('logSearch').value.trim()
    });

    status.textContent = 'Loading...';

    fetch('/auth-logs?' + params.toString())
    .then(response => response.json().then(data => ({ ok: response.ok, data })))
    .then(({ ok, data }) => {
        body.textContent = '';
        if (!ok || !data.success) {
            status.textContent = data.message || 'Could not load the logs.';
            return;
        }

        data.entries.forEach(entry => {
            const row = document.createElement('tr');

            const time = document.createElement('td');
            time.className = 'log-time';
            time.textContent = entry.time;

            const level = document.createElement('td');
            const levelText = document.createElement('span');
            levelText.className = 'log-level ' + entry.level;
            levelText.textContent = entry.level;
            level.appendChild(levelText);

            // textContent (not innerHTML): usernames in the log are user-supplied
            const message = document.createElement('td');
            message.className = 'log-message';
            message.textContent = entry.message;

            row.append(time, level, message);
            body.appendChild(row);
        });

        status.textContent = data.entries.length
            ? 'Showing ' + data.entries.length + ' entries.'
            : 'No log entries found.';
    })
    .catch(error => {
        console.error('Error:', error);
        status.textContent = 'Could not load the logs. Please try again.';
    });
}

// Fill the source dropdown with the files an admin uploaded earlier.

function loadSources(selectName) {

    // Retrieve the existing log source dropdown
    const select = document.getElementById('logSource');

    // Remember the currently selected log source
    const previousSource = select.value;

    // Retrieve previously uploaded log files
    return fetch('/auth-log-files')
    .then(response => response.json())
    .then(data => {

        // Stop if the request was unsuccessful
        if (!data.success) return;

        // Preserve the two built-in log options:
        // Current server log and Dataset Upload Log
        while (select.options.length > 2) {
            select.remove(2);
        }

        // Add previously uploaded log files to the dropdown
        data.files.forEach(file => {

            // Create a new dropdown option
            const option = document.createElement('option');

            // Store the uploaded log filename
            option.value = file.name;

            // Display the filename and upload date
            option.textContent =
                'Uploaded: ' + file.name +
                ' (' + file.uploaded + ')';

            // Add the option to the dropdown
            select.appendChild(option);
        });

        // Restore the selected source or select a newly uploaded log
        select.value = selectName || previousSource;

        // Return to the server log if the source no longer exists
        if (select.selectedIndex === -1) {
            select.value = 'current';
        }
    })
    .catch(error => console.error('Error:', error));
}

function uploadLog() {
    const status = document.getElementById('uploadStatus');
    const file = document.getElementById('logUpload').files[0];

    if (!file) {
        status.textContent = 'Choose a log file first.';
        return;
    }
    if (file.size > 10 * 1024 * 1024) {
        status.textContent = 'That file is larger than 10 MB.';
        return;
    }

    const formData = new FormData();
    formData.append('logUpload', file);
    status.textContent = 'Uploading...';

    fetch('/upload-log', { method: 'POST', body: formData })
    .then(response => response.json())
    .then(data => {
        status.textContent = data.message;
        if (!data.success) return;

        document.getElementById('logUpload').value = '';
        // Show the file that was just uploaded
        return loadSources(data.name).then(loadLogs);
    })
    .catch(error => {
        console.error('Error:', error);
        status.textContent = 'Could not upload the file. Please try again.';
    });
}

document.getElementById('logRefresh').addEventListener('click', loadLogs);
document.getElementById('logSource').addEventListener('change', loadLogs);
document.getElementById('logUploadBtn').addEventListener('click', uploadLog);
document.getElementById('logLevel').addEventListener('change', loadLogs);
document.getElementById('logLimit').addEventListener('change', loadLogs);
document.getElementById('logSearch').addEventListener('keydown', function (event) {
    if (event.key === 'Enter') loadLogs();
});

loadSources().then(loadLogs);