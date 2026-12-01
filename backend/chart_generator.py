import csv
import math
import re

class ChartGenerator:

    # Retrieve all column names from the selected CSV file
    def get_columns(self, file_path):

        # Open the selected CSV file
        with open(file_path, "r", encoding="utf-8-sig", newline="") as csv_file:

            # Create a CSV reader
            reader = csv.reader(csv_file)

            # Retrieve the first row containing the column names
            columns = next(reader, [])

        # Return all column names
        return columns

    # Convert numerical and formatted currency values into numbers
    def parse_numeric_value(self, value):

        # Check whether the value is missing
        if value is None:
            return None

        # Convert the value into a string and remove extra spaces
        value = str(value).strip()

        # Return no result if the value is empty
        if not value:
            return None

        # Remove the dollar sign from formatted currency values
        if value.startswith("$"):
            value = value[1:].strip()

        # Check whether the value contains comma separators
        if "," in value:

            # Validate the placement of comma separators
            if not re.fullmatch(
                r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?", value
            ):
                raise ValueError(
                    "The selected column contains nonnumerical data."
                )

            # Remove valid comma separators
            value = value.replace(",", "")

        try:

            # Convert the cleaned value into a numerical value
            number = float(value)

        except (ValueError, TypeError):

            # Reject values that cannot be converted into numbers
            raise ValueError(
                "The selected column contains nonnumerical data."
            )

        # Reject invalid numerical values such as NaN and infinity
        if not math.isfinite(number):
            raise ValueError(
                "The selected column contains invalid numerical data."
            )

        # Return the converted numerical value
        return number
    
    # Identify columns that contain numerical data
    def get_numeric_columns(self, file_path):

        # Open the selected CSV file
        with open(file_path, "r", encoding="utf-8-sig", newline="") as csv_file:

            # Read each row as a dictionary
            reader = csv.DictReader(csv_file)

            # Retrieve all column names
            columns = reader.fieldnames or []

            # Initially assume every column could contain numerical data
            numeric_columns = set(columns)

            # Keep track of columns containing numerical values
            columns_with_values = set()

            # Go through every row in the dataset
            for row in reader:

                # Check each potential numerical column
                for column in list(numeric_columns):

                    # Retrieve the value from the selected column
                    value = row.get(column)

                    try:

                        # Convert the value using the numerical parsing function
                        number = self.parse_numeric_value(value)

                        # Record the column if it contains a numerical value
                        if number is not None:
                            columns_with_values.add(column)

                    except ValueError:

                        # Remove columns containing invalid or nonnumerical data
                        numeric_columns.discard(column)

        # Return numerical columns in their original CSV order
        return [
            column for column in columns
            if column in numeric_columns
            and column in columns_with_values
        ]

    # Perform the aggregation selected by the user
    def aggregate_data(self, values, aggregation):

        # Check whether the selected aggregation method is supported
        if aggregation not in ["sum", "average", "count", "min", "max"]:
            raise ValueError("Invalid aggregation method.")

        # Count the number of records without converting values
        if aggregation == "count":
            return len(values)

        # Store the converted numerical values
        numeric_values = []

        # Go through each value in the selected column
        for value in values:

            # Convert the value using the numerical parsing function
            number = self.parse_numeric_value(value)

            # Skip missing or empty values
            if number is None:
                continue

            # Add the converted number to the list
            numeric_values.append(number)

        # Return no result if the column has no numerical values
        if not numeric_values:
            return None

        # Calculate the sum of all numerical values
        if aggregation == "sum":
            result = sum(numeric_values)

        # Calculate the average of all numerical values
        elif aggregation == "average":
            result = sum(numeric_values) / len(numeric_values)

        # Retrieve the smallest numerical value
        elif aggregation == "min":
            result = min(numeric_values)

        # Retrieve the largest numerical value
        elif aggregation == "max":
            result = max(numeric_values)

        # Check whether the calculated result is valid
        if not math.isfinite(result):
            raise ValueError("The calculated result is too large.")

        # Return the calculated result
        return result

    # Group records based on the column selected by the user
    def group_data(self, file_path, group_column=None):

        # Create a dictionary to store the grouped records
        grouped_data = {}

        # Open the selected CSV file
        with open(file_path, "r", encoding="utf-8-sig", newline="") as csv_file:

            # Read each row as a dictionary
            reader = csv.DictReader(csv_file)

            # Retrieve the available column names
            columns = reader.fieldnames or []

            # Check whether the selected grouping column exists
            if group_column and group_column not in columns:
                raise ValueError("The selected grouping column does not exist.")

            # Go through every record in the dataset
            for row in reader:

                # Check whether the user selected a grouping column
                if group_column:

                    # Retrieve the value from the selected column
                    group_value = row.get(group_column)

                    # Group missing values under a separate category
                    if group_value is None or not group_value.strip():
                        group_value = "(Missing)"

                    else:

                        # Remove unnecessary whitespace
                        group_value = group_value.strip()

                else:

                    # Combine all records when no grouping is selected
                    group_value = "All records"

                # Create a new group if it does not already exist
                if group_value not in grouped_data:
                    grouped_data[group_value] = []

                # Add the entire record to the corresponding group
                grouped_data[group_value].append(row)

        # Return all grouped records
        return grouped_data

    # Generate chart data based on the user's selected configuration
    def generate_chart_data(
        self,
        file_path,
        group_column=None,
        numeric_columns=None,
        aggregation="count"
    ):

        # Check whether the selected aggregation method is supported
        if aggregation not in ["sum", "average", "count", "min", "max"]:
            raise ValueError("Invalid aggregation method.")

        # Retrieve all available columns from the selected dataset
        columns = self.get_columns(file_path)

        # Check whether the selected grouping column exists
        if group_column and group_column not in columns:
            raise ValueError("The selected grouping column does not exist.")

        # Validate numerical columns for mathematical operations
        if aggregation != "count":

            # Check whether numerical columns were selected
            if not isinstance(numeric_columns, list) or not numeric_columns:
                raise ValueError("Select at least one numerical column.")

            # Retrieve all valid numerical columns
            available_numeric_columns = self.get_numeric_columns(file_path)

            # Check each selected numerical column
            for column in numeric_columns:

                # Reject columns that do not contain valid numerical data
                if column not in available_numeric_columns:
                    raise ValueError(
                        f"'{column}' is not a valid numerical column."
                    )

            # Prevent the same numerical column from being selected twice
            if len(numeric_columns) != len(set(numeric_columns)):
                raise ValueError("Duplicate numerical columns are not allowed.")

        # Group the records based on the selected grouping column
        grouped_data = self.group_data(file_path, group_column)

        # Retrieve the category names for the chart labels
        labels = list(grouped_data.keys())

        # Create a list to store the generated chart datasets
        datasets = []

        # Handle the count aggregation separately
        if aggregation == "count":

            # Store the number of records in each category
            results = []

            # Go through each group of records
            for records in grouped_data.values():

                # Count the number of records in the current group
                result = self.aggregate_data(records, "count")

                # Add the calculated result
                results.append(result)

            # Create the dataset for the count operation
            datasets.append({
                "label": "Record Count",
                "data": results
            })

        else:

            # Generate a separate dataset for each numerical column
            for column in numeric_columns:

                # Store the calculated results for the selected column
                results = []

                # Go through each group of records
                for records in grouped_data.values():

                    # Retrieve values from the selected numerical column
                    values = [row.get(column) for row in records]

                    # Perform the selected aggregation
                    result = self.aggregate_data(values, aggregation)

                    # Add the calculated result
                    results.append(result)

                # Create a dataset for the selected numerical column
                datasets.append({
                    "label": column,
                    "data": results
                })

        # Return the structured chart data
        return {
            "labels": labels,
            "datasets": datasets
        }