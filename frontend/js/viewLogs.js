function returnToDashboard() {
    window.location.href = '/frontend/Student Data Dashboard.html';
}

function loadLogs() {
    const body = document.getElementById('logBody');
    const status = document.getElementById('logStatus');

    const params = new URLSearchParams({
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

document.getElementById('logRefresh').addEventListener('click', loadLogs);
document.getElementById('logLevel').addEventListener('change', loadLogs);
document.getElementById('logLimit').addEventListener('change', loadLogs);
document.getElementById('logSearch').addEventListener('keydown', function (event) {
    if (event.key === 'Enter') loadLogs();
});

loadLogs();