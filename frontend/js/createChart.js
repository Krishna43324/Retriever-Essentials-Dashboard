//functions for CreateChart html: return to the main dashboard page, read input

function returnToDashboard() {
    window.location.href = '/frontend/Student Data Dashboard.html';
}

// Store the available numerical columns from the selected dataset
let availableNumericColumns = [];

// Keep track of whether a dataset has been loaded
let datasetLoaded = false;

// Keep track of additional numerical dropdowns
let numericDropdownCounter = 0;

// Keep track of dataset loading requests
let datasetRequestId = 0;

// Store the current chart so it can be replaced when generating a new chart
let chartInstance = null;

// Track whether a chart generation request is currently running
let chartGenerating = false;

// Initialize the Create Chart page
document.addEventListener("DOMContentLoaded", function () {

    // Load the available datasets
    loadDatasets();

    // Generate a chart when the user clicks the Generate Chart button
    document.getElementById("generateChartButton")
        .addEventListener("click", generateChart);

    // Reset chart options when the selected dataset changes
    document.getElementById("datasetName")
        .addEventListener("change", resetChartOptions);

    // Update the displayed fields when the aggregation changes
    document.getElementById("aggregation")
        .addEventListener("change", updateAggregationFields);

    // Check whether a chart name has been entered
    document.getElementById("chartName")
        .addEventListener("input", updateGenerateButton);

    // Check the selected grouping column
    document.getElementById("columnDropdown")
        .addEventListener("change", updateGenerateButton);

    // Check for changes in any numerical column dropdown
    document.getElementById("numericColumnsContainer")
        .addEventListener("change", function () {

            // Update the available numerical column options
            refreshNumericDropdowns();

            // Check whether the chart configuration is complete
            updateGenerateButton();
        });

    // Allow the user to add another numerical column
    document.getElementById("addNumericColumnButton")
        .addEventListener("click", addNumericColumn);

    // Check the selected chart type
    document.getElementById("chartType")
        .addEventListener("change", updateGenerateButton);
});

function loadDatasets() {
    const dropdown = document.getElementById("datasetName");
    const status = document.getElementById("datasetStatus");

    fetch("/datasets")
        .then(async response => {
            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(data.message || "Could not load datasets.");
            }

            return data;
        })
        .then(data => {
            dropdown.replaceChildren(new Option("Choose a dataset", ""));

            data.datasets.forEach(dataset => {
                dropdown.add(
                    new Option(dataset.dataset_name, dataset.dataset_name)
                );
            });

            status.textContent = data.datasets.length
                ? ""
                : "No datasets have been uploaded yet.";
        })
        .catch(error => {
            dropdown.replaceChildren(new Option("Datasets unavailable", ""));
            status.textContent = error.message;
        });
}

// Retrieve the columns from the selected dataset
function retrieveData() {

    // Get the selected dataset name
    const datasetName = document.getElementById("datasetName").value.trim();

    // Get the dataset status message
    const status = document.getElementById("datasetStatus");

    // Check whether a dataset has been selected
    if (!datasetName) {
        alert("Choose a dataset first.");
        return;
    }

    // Reset the previous chart configuration
    resetChartOptions();

    // Identify the current dataset request
    const requestId = ++datasetRequestId;

    // Display the loading message
    status.textContent = "Loading dataset columns...";

    // Send a request to the Flask backend
    fetch("/create-chart", {

        method: "POST",

        headers: {
            "Content-Type": "application/json"
        },

        // Request the columns from the selected dataset
        body: JSON.stringify({
            datasetName: datasetName,
            action: "get_columns"
        })
    })

        .then(async response => {

            // Convert the response into JSON
            const data = await response.json();

            // Check whether the request was successful
            if (!response.ok || !data.success) {
                throw new Error(
                    data.message || "Could not load columns."
                );
            }

            return data;
        })

        .then(data => {

            // Ignore outdated dataset requests
            if (requestId !== datasetRequestId) {
                return;
            }

            // Populate the available column dropdowns
            populateColumns(data.columns, data.numeric_columns);

            // Record that the dataset has been loaded
            datasetLoaded = true;

            // Display the chart configuration fields
            document.getElementById("chartNameField").hidden = false;
            document.getElementById("aggregationField").hidden = false;
            document.getElementById("categoryField").hidden = false;
            document.getElementById("chartTypeField").hidden = false;

            // Update the numerical column field
            updateAggregationFields();

            // Display the success message
            status.textContent = "Dataset loaded successfully.";
        })

        .catch(error => {

            // Ignore errors from outdated requests
            if (requestId !== datasetRequestId) {
                return;
            }

            // Display the error message
            status.textContent = error.message;
        });
}

// Populate the available dataset columns
function populateColumns(columns, numericColumns) {

    // Get the grouping column dropdown
    const categoryDropdown = document.getElementById("columnDropdown");

    // Reset the grouping dropdown
    categoryDropdown.replaceChildren(
        new Option("No grouping - overall result", "")
    );

    // Add all available columns as grouping options
    columns.forEach(column => {

        categoryDropdown.add(
            new Option(column, column)
        );
    });

    // Store the numerical columns returned by the backend
    // Temporarily use all columns until numerical detection is connected
    availableNumericColumns = numericColumns ?? columns;

    // Remove duplicate column names
    availableNumericColumns = [...new Set(availableNumericColumns)];

    // Populate the numerical dropdowns
    refreshNumericDropdowns();
}

// Retrieve all selected numerical columns
function getSelectedNumericColumns() {

    // Retrieve every numerical column dropdown
    const dropdowns = document.querySelectorAll(".numeric-column");

    // Store the selected column names
    const selectedColumns = [];

    // Go through each dropdown
    dropdowns.forEach(dropdown => {

        // Only include selected columns
        if (dropdown.value !== "") {
            selectedColumns.push(dropdown.value);
        }
    });

    // Return the selected numerical columns
    return selectedColumns;
}

// Refresh the available options in every numerical dropdown
function refreshNumericDropdowns() {

    // Retrieve all numerical dropdowns
    const dropdowns = document.querySelectorAll(".numeric-column");

    // Retrieve the currently selected numerical columns
    const selectedColumns = getSelectedNumericColumns();

    // Update each numerical dropdown
    dropdowns.forEach(dropdown => {

        // Remember the current selection
        const currentValue = dropdown.value;

        // Reset the available options
        dropdown.replaceChildren(
            new Option("Choose a numerical column", "")
        );

        // Go through the available numerical columns
        availableNumericColumns.forEach(column => {

            // Prevent users from selecting the same column twice
            if (column === currentValue ||
                !selectedColumns.includes(column)) {

                dropdown.add(new Option(column, column));
            }
        });

        // Restore the previous selection
        dropdown.value = availableNumericColumns.includes(currentValue)
            ? currentValue
            : "";
    });

    // Disable the add button when no additional dropdowns are needed
    document.getElementById("addNumericColumnButton").disabled =
        dropdowns.length >= availableNumericColumns.length;
}

// Create an additional numerical column dropdown
function addNumericColumn() {

    // Get the numerical columns container
    const container = document.getElementById("numericColumnsContainer");

    // Retrieve the existing dropdowns
    const dropdowns = container.querySelectorAll(".numeric-column");

    // Prevent adding more dropdowns than available columns
    if (dropdowns.length >= availableNumericColumns.length) {
        return;
    }

    // Create a container for the new dropdown
    const field = document.createElement("div");

    field.style.marginTop = "10px";

    // Create a new numerical dropdown
    const dropdown = document.createElement("select");

    // Assign a unique ID
    numericDropdownCounter++;

    dropdown.id = "numericDropdown_" + numericDropdownCounter;

    dropdown.name = "numeric_columns";

    dropdown.className = "numeric-column";

    // Provide an accessible name for the dropdown
    dropdown.setAttribute("aria-label", "Additional numerical column");

    // Create a button to remove the dropdown
    const removeButton = document.createElement("button");

    removeButton.type = "button";

    removeButton.className = "btn btn-ghost";

    removeButton.textContent = "Remove";

    // Remove the corresponding dropdown when clicked
    removeButton.addEventListener("click", function () {

        removeNumericColumn(field);
    });

    // Add the dropdown and remove button to the field
    field.appendChild(dropdown);

    field.appendChild(removeButton);

    // Add the new field to the page
    container.appendChild(field);

    // Refresh all available column options
    refreshNumericDropdowns();

    // Check the chart configuration
    updateGenerateButton();
}

// Remove an additional numerical column
function removeNumericColumn(field) {

    // Remove the selected dropdown and its button
    field.remove();

    // Make the removed column available again
    refreshNumericDropdowns();

    // Check the chart configuration
    updateGenerateButton();
}

// Update the displayed fields based on the aggregation method
function updateAggregationFields() {

    // Retrieve the selected aggregation method
    const aggregation = document.getElementById("aggregation").value;

    // Retrieve the numerical column field
    const numericField = document.getElementById("numericField");

    // Count records does not require numerical columns
    if (aggregation === "count" || aggregation === "") {

        numericField.hidden = true;
    }

    // Other aggregation methods require numerical columns
    else {

        numericField.hidden = false;
    }

    // Check whether the chart configuration is complete
    updateGenerateButton();
}

// Check whether the chart configuration is complete
function updateGenerateButton() {

    // Retrieve the chart name
    const chartName = document.getElementById("chartName").value.trim();

    // Retrieve the aggregation method
    const aggregation = document.getElementById("aggregation").value;

    // Retrieve the selected chart type
    const chartType = document.getElementById("chartType");

    // Retrieve the numerical dropdowns
    const dropdowns = document.querySelectorAll(".numeric-column");

    // Retrieve the selected numerical columns
    const selectedColumns = getSelectedNumericColumns();

    // Retrieve the status message
    const status = document.getElementById("chartStatus");

    // Retrieve the Generate Chart button
    const button = document.getElementById("generateChartButton");

    // Check whether the chart contains multiple numerical series
    const multipleSeries =
        aggregation !== "count" && dropdowns.length > 1;

    // Prevent pie charts from displaying multiple numerical series
    chartType.querySelector('option[value="pie"]').disabled =
        multipleSeries;

    // Switch to a bar chart if the current selection is incompatible
    if (multipleSeries && chartType.value === "pie") {

        chartType.value = "bar";
    }

    // Check whether the basic chart configuration is complete
    let validSelection =
        datasetLoaded &&
        chartName !== "" &&
        aggregation !== "";

    // Check the numerical column requirements
    if (aggregation !== "count") {

        validSelection =
            validSelection &&
            selectedColumns.length > 0 &&
            selectedColumns.length === dropdowns.length &&
            new Set(selectedColumns).size === selectedColumns.length;
    }

    // Enable the button when the chart configuration is valid
    button.disabled = !validSelection || chartGenerating;

    // Display a message when the user is ready to generate a chart
    status.textContent = validSelection
        ? "Chart configuration complete. Ready to generate chart."
        : "";
}

// Reset the chart configuration
function resetChartOptions() {

    // Invalidate previous dataset loading requests
    datasetRequestId++;

    // Reset the dataset loading status
    datasetLoaded = false;

    // Clear the available numerical columns
    availableNumericColumns = [];

    // Reset the chart name
    document.getElementById("chartName").value = "";

    // Reset the aggregation method
    document.getElementById("aggregation").value = "";

    // Reset the grouping dropdown
    document.getElementById("columnDropdown").replaceChildren(
        new Option("No grouping - overall result", "")
    );

    // Retrieve the numerical columns container
    const container = document.getElementById("numericColumnsContainer");

    // Retrieve the original numerical dropdown
    const firstDropdown = document.getElementById("numericDropdown");

    // Remove all additional numerical dropdowns
    container.replaceChildren(firstDropdown);

    // Reset the original numerical dropdown
    firstDropdown.replaceChildren(
        new Option("Choose a numerical column", "")
    );

    // Reset the chart type
    document.getElementById("chartType").value = "bar";

    // Enable the pie chart option again
    document.getElementById("chartType")
        .querySelector('option[value="pie"]').disabled = false;

    // Hide the chart configuration fields
    document.getElementById("chartNameField").hidden = true;
    document.getElementById("aggregationField").hidden = true;
    document.getElementById("categoryField").hidden = true;
    document.getElementById("numericField").hidden = true;
    document.getElementById("chartTypeField").hidden = true;

    // Disable the Generate Chart button
    document.getElementById("generateChartButton").disabled = true;

    // Hide the previous chart results
    document.getElementById("sumResult").hidden = true;
    document.getElementById("chartContainer").hidden = true;

    // Hide and disable the save button
    document.getElementById("saveChartButton").hidden = true;
    document.getElementById("saveChartButton").disabled = true;

    // Clear the previous status messages
    document.getElementById("datasetStatus").textContent = "";
    document.getElementById("chartStatus").textContent = "";
    document.getElementById("saveChartStatus").textContent = "";

    // Destroy the previous chart when the selected dataset changes
    if (chartInstance !== null) {
        chartInstance.destroy();
        chartInstance = null;
    }
}

// Send the selected chart configuration to Flask
async function generateChart() {

    // Prevent multiple chart generation requests at the same time
    if (chartGenerating) {
        return;
    }

    // Retrieve the selected dataset name
    const datasetName = document.getElementById("datasetName").value;

    // Retrieve the chart name entered by the user
    const chartName = document.getElementById("chartName").value.trim();

    // Retrieve the selected aggregation method
    const aggregation = document.getElementById("aggregation").value;

    // Retrieve the selected grouping column
    const groupColumn = document.getElementById("columnDropdown").value;

    // Retrieve the selected chart type
    const chartType = document.getElementById("chartType").value;

    // Retrieve the selected numerical columns
    const numericColumns = aggregation === "count"
        ? []
        : getSelectedNumericColumns();

    // Retrieve the elements used to display the chart status
    const status = document.getElementById("chartStatus");
    const button = document.getElementById("generateChartButton");
    const chartContainer = document.getElementById("chartContainer");

    // Remember which dataset this request belongs to
    const requestId = datasetRequestId;

    // Prevent the user from submitting another request
    chartGenerating = true;
    button.disabled = true;

    // Hide the previous chart while generating a new chart
    chartContainer.style.display = "none";

    // Keep the save button disabled until database integration is complete
    document.getElementById("saveChartButton").disabled = true;

    // Inform the user that the chart is being generated
    status.textContent = "Generating chart...";

    try {

        // Send the chart configuration to the Flask backend
        const response = await fetch("/create-chart", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                action: "generate_chart",
                datasetName: datasetName,
                chartName: chartName,
                chartType: chartType,
                aggregation: aggregation,
                groupColumn: groupColumn,
                numericColumns: numericColumns
            })
        });

        // Convert the Flask response into a JavaScript object
        const data = await response.json();

        // Ignore the response if the selected dataset has changed
        if (requestId !== datasetRequestId) {
            return;
        }

        // Check whether the backend successfully generated the chart
        if (!response.ok || !data.success) {
            throw new Error(
                data.message || "Unable to generate chart."
            );
        }

        // Display the chart using the data returned by Flask
        renderChart(data);

        // Inform the user that the chart was generated successfully
        status.textContent = "Chart generated successfully.";

    } catch (error) {

        // Ignore errors from an outdated dataset request
        if (requestId !== datasetRequestId) {
            return;
        }

        // Display an error message if chart generation fails
        status.textContent = error.message;

        // Display additional error information in the browser console
        console.error("Chart generation failed:", error);

    } finally {

        // Allow the user to generate another chart
        chartGenerating = false;

        // Recheck the current chart configuration
        const previousStatus = status.textContent;

        updateGenerateButton();

        // Preserve the result message for the current request
        if (requestId === datasetRequestId) {
            status.textContent = previousStatus;
        }
    }
}

// Display the generated chart using Chart.js
function renderChart(data) {

    // Retrieve the container used to display the chart
    const chartContainer = document.getElementById("chartContainer");

    // Retrieve the canvas where the chart will be drawn
    const canvas = document.getElementById("generatedChart");

    // Check whether the Chart.js library was loaded
    if (typeof Chart === "undefined") {
        throw new Error("Chart.js could not be loaded.");
    }

    // Destroy the previous chart before creating a new one
    if (chartInstance !== null) {
        chartInstance.destroy();
        chartInstance = null;
    }

    // Define colors for different numerical datasets
    const colors = [
        "#FFB81C",
        "#3498DB",
        "#2ECC71",
        "#E74C3C",
        "#9B59B6",
        "#1ABC9C",
        "#34495E",
        "#E67E22"
    ];

    // Prepare each dataset returned by the Flask backend
    const datasets = data.datasets.map((dataset, index) => {

        // Select a color for the current numerical dataset
        const color = colors[index % colors.length];

        // Return the dataset with additional chart styling
        return {
            label: dataset.label,
            data: dataset.data,

            // Give each pie chart category a different color
            backgroundColor: data.chart_type === "pie"
                ? data.labels.map((label, i) => colors[i % colors.length])
                : color,

            // Set the border color of the dataset
            borderColor: data.chart_type === "pie"
                ? "#FFFFFF"
                : color,

            borderWidth: 2,

            // Do not fill the area underneath line charts
            fill: false,

            // Keep missing values as gaps in line charts
            spanGaps: false
        };
    });

    // Make the chart container visible before rendering
    chartContainer.hidden = false;
    chartContainer.style.display = "block";

    // Configure the chart options
    const options = {
        responsive: true,
        maintainAspectRatio: false,

        plugins: {

            // Display the chart name above the chart
            title: {
                display: true,
                text: data.chart_name,
                font: {
                    size: 18
                }
            },

            // Display the names of the numerical datasets
            legend: {
                display: true,
                position: "bottom"
            }
        }
    };

    // Configure the axes for bar and line charts
    if (data.chart_type !== "pie") {

        options.scales = {
            x: {
                ticks: {
                    autoSkip: true
                }
            },

            y: {
                beginAtZero: true
            }
        };
    }

    // Create the chart using the data returned by Flask
    chartInstance = new Chart(canvas, {
        type: data.chart_type,

        data: {
            labels: data.labels,
            datasets: datasets
        },

        options: options
    });
}

