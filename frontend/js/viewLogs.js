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
    const select = document.getElementById('logSource');

    return fetch('/auth-log-files')
    .then(response => response.json())
    .then(data => {
        if (!data.success) return;

        // Keep the first option (the live log) and rebuild the rest
        while (select.options.length > 1) select.remove(1);
        data.files.forEach(file => {
            const option = document.createElement('option');
            option.value = file.name;
            option.textContent = 'Uploaded: ' + file.name + ' (' + file.uploaded + ')';
            select.appendChild(option);
        });
        if (selectName) select.value = selectName;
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