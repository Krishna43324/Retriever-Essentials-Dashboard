import csv
import tempfile
import unittest
from pathlib import Path

from chart_generator import ChartGenerator


class TestChartGenerator(unittest.TestCase):

    # Create temporary datasets before each test
    def setUp(self):
        self.generator = ChartGenerator()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.file_path = Path(self.temp_dir.name) / "inventory.csv"
        self.columns = ["No.", "Material Name", "Description", "Quantity ", "Cost Per Item", "Total"]
        self.write_csv(self.file_path, self.columns, [
            ["1", "Material A", "Supplies", "70", "$80.00 ", "$5,600.00 "],
            ["2", "Material B", "Equipment", "40", "$60.00 ", "$2,400.00 "],
            ["3", "Material C", "Tools", "60", "$50.00 ", "$3,000.00 "],
            ["", "", "", "", "", ""],
        ])

    # Write a temporary CSV with the supplied headers and records
    def write_csv(self, path, columns, rows):
        with open(path, "w", encoding="utf-8-sig", newline="") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(columns)
            writer.writerows(rows)

    # Test column retrieval
    def test_get_columns(self):
        self.assertEqual(self.generator.get_columns(self.file_path), self.columns)

    def test_get_columns_empty_file(self):
        path = Path(self.temp_dir.name) / "empty.csv"
        path.write_text("", encoding="utf-8")
        self.assertEqual(self.generator.get_columns(path), [])

    # Test numerical parsing
    def test_parse_standard_number(self):
        self.assertEqual(self.generator.parse_numeric_value("80"), 80.0)

    def test_parse_currency(self):
        self.assertEqual(self.generator.parse_numeric_value("$80.00 "), 80.0)

    def test_parse_currency_with_commas(self):
        self.assertEqual(self.generator.parse_numeric_value("$5,600.00 "), 5600.0)

    def test_parse_thousands_separator(self):
        self.assertEqual(self.generator.parse_numeric_value("1,000"), 1000.0)

    def test_parse_negative_number(self):
        self.assertEqual(self.generator.parse_numeric_value("-50.5"), -50.5)

    def test_parse_missing_values(self):
        for value in [None, "", "   "]:
            with self.subTest(value=value):
                self.assertIsNone(self.generator.parse_numeric_value(value))

    def test_parse_invalid_text(self):
        with self.assertRaises(ValueError):
            self.generator.parse_numeric_value("ABC")

    def test_parse_nonfinite_values(self):
        for value in ["NaN", "inf", "-inf"]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.generator.parse_numeric_value(value)

    def test_parse_invalid_comma_format(self):
        with self.assertRaises(ValueError):
            self.generator.parse_numeric_value("12,34")

    # Test numerical column detection
    def test_get_numeric_columns(self):
        self.assertEqual(
            self.generator.get_numeric_columns(self.file_path),
            ["No.", "Quantity ", "Cost Per Item", "Total"]
        )

    def test_get_numeric_columns_mixed_and_empty(self):
        path = Path(self.temp_dir.name) / "mixed.csv"
        self.write_csv(
            path,
            ["Mixed", "Empty", "Numeric", "Invalid"],
            [["10", "", "0", "NaN"], ["ABC", "", "20", "5"]]
        )
        self.assertEqual(self.generator.get_numeric_columns(path), ["Numeric"])

    # Test aggregation methods
    def test_aggregate_sum(self):
        self.assertEqual(
            self.generator.aggregate_data(["10", "20", "30"], "sum"),
            60.0
        )

    def test_aggregate_average(self):
        self.assertEqual(
            self.generator.aggregate_data(["10", "20", "30"], "average"),
            20.0
        )

    def test_aggregate_count(self):
        self.assertEqual(
            self.generator.aggregate_data(["A", "B", ""], "count"),
            3
        )

    def test_aggregate_min(self):
        self.assertEqual(
            self.generator.aggregate_data(["10", "20", "30"], "min"),
            10.0
        )

    def test_aggregate_max(self):
        self.assertEqual(
            self.generator.aggregate_data(["10", "20", "30"], "max"),
            30.0
        )

    def test_aggregate_empty(self):
        for method in ["sum", "average", "min", "max"]:
            with self.subTest(method=method):
                self.assertIsNone(self.generator.aggregate_data([], method))

        self.assertEqual(self.generator.aggregate_data([], "count"), 0)

    def test_aggregate_missing_values(self):
        values = ["10", "", None, "20"]

        self.assertEqual(
            self.generator.aggregate_data(values, "sum"),
            30.0
        )

        self.assertEqual(
            self.generator.aggregate_data(values, "average"),
            15.0
        )

    def test_aggregate_currency(self):
        self.assertEqual(
            self.generator.aggregate_data(
                ["$5,600.00", "$2,400.00", "$3,000.00"],
                "sum"
            ),
            11000.0
        )

    def test_aggregate_invalid_values(self):
        for value in ["ABC", "NaN", "12,34"]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.generator.aggregate_data(["10", value], "sum")

    def test_aggregate_invalid_method(self):
        with self.assertRaises(ValueError):
            self.generator.aggregate_data(["10"], "invalid")

    def test_aggregate_overflow(self):
        with self.assertRaises(ValueError):
            self.generator.aggregate_data(["1e308", "1e308"], "sum")

    # Test grouping
    def test_group_data(self):
        groups = self.generator.group_data(
            self.file_path,
            "Material Name"
        )

        self.assertEqual(
            list(groups),
            ["Material A", "Material B", "Material C", "(Missing)"]
        )

        self.assertEqual(
            groups["Material A"][0]["Quantity "],
            "70"
        )

        self.assertEqual(
            [len(records) for records in groups.values()],
            [1, 1, 1, 1]
        )

    def test_group_data_no_grouping(self):
        groups = self.generator.group_data(self.file_path)

        self.assertEqual(list(groups), ["All records"])
        self.assertEqual(len(groups["All records"]), 4)

    def test_group_data_invalid_column(self):
        with self.assertRaises(ValueError):
            self.generator.group_data(
                self.file_path,
                "InvalidColumn"
            )

    def test_group_data_repeated_categories(self):
        path = Path(self.temp_dir.name) / "repeated.csv"

        self.write_csv(
            path,
            ["Category", "Value"],
            [["A", "10"], ["B", "20"], [" A ", "30"]]
        )

        groups = self.generator.group_data(path, "Category")

        self.assertEqual(list(groups), ["A", "B"])
        self.assertEqual(len(groups["A"]), 2)

    # Test complete chart generation
    def test_chart_single_column(self):
        result = self.generator.generate_chart_data(
            self.file_path,
            "Material Name",
            ["Quantity "],
            "sum"
        )

        self.assertEqual(result, {
            "labels": [
                "Material A",
                "Material B",
                "Material C",
                "(Missing)"
            ],
            "datasets": [
                {
                    "label": "Quantity ",
                    "data": [70.0, 40.0, 60.0, None]
                }
            ]
        })

    def test_chart_multiple_columns(self):
        result = self.generator.generate_chart_data(
            self.file_path,
            "Material Name",
            ["Quantity ", "Total"],
            "sum"
        )

        self.assertEqual(result, {
            "labels": [
                "Material A",
                "Material B",
                "Material C",
                "(Missing)"
            ],
            "datasets": [
                {
                    "label": "Quantity ",
                    "data": [70.0, 40.0, 60.0, None]
                },
                {
                    "label": "Total",
                    "data": [5600.0, 2400.0, 3000.0, None]
                }
            ]
        })

    def test_chart_count(self):
        result = self.generator.generate_chart_data(
            self.file_path,
            "Material Name",
            None,
            "count"
        )

        self.assertEqual(result["datasets"], [
            {
                "label": "Record Count",
                "data": [1, 1, 1, 1]
            }
        ])

    def test_chart_no_grouping(self):
        result = self.generator.generate_chart_data(
            self.file_path,
            None,
            ["Quantity ", "Total"],
            "sum"
        )

        self.assertEqual(result, {
            "labels": ["All records"],
            "datasets": [
                {
                    "label": "Quantity ",
                    "data": [170.0]
                },
                {
                    "label": "Total",
                    "data": [11000.0]
                }
            ]
        })

    def test_chart_average(self):
        result = self.generator.generate_chart_data(
            self.file_path,
            None,
            ["Cost Per Item"],
            "average"
        )

        self.assertAlmostEqual(
            result["datasets"][0]["data"][0],
            190 / 3
        )

    def test_chart_min(self):
        result = self.generator.generate_chart_data(
            self.file_path,
            None,
            ["Cost Per Item"],
            "min"
        )

        self.assertEqual(
            result["datasets"][0]["data"],
            [50.0]
        )

    def test_chart_max(self):
        result = self.generator.generate_chart_data(
            self.file_path,
            None,
            ["Cost Per Item"],
            "max"
        )

        self.assertEqual(
            result["datasets"][0]["data"],
            [80.0]
        )

    def test_chart_invalid_grouping(self):
        with self.assertRaises(ValueError):
            self.generator.generate_chart_data(
                self.file_path,
                "InvalidColumn",
                ["Total"],
                "sum"
            )

    def test_chart_invalid_numeric_column(self):
        for column in ["Description", "InvalidColumn"]:
            with self.subTest(column=column):
                with self.assertRaises(ValueError):
                    self.generator.generate_chart_data(
                        self.file_path,
                        "Material Name",
                        [column],
                        "sum"
                    )

    def test_chart_missing_numeric_columns(self):
        for columns in [None, []]:
            with self.subTest(columns=columns):
                with self.assertRaises(ValueError):
                    self.generator.generate_chart_data(
                        self.file_path,
                        "Material Name",
                        columns,
                        "sum"
                    )

    def test_chart_duplicate_numeric_columns(self):
        with self.assertRaises(ValueError):
            self.generator.generate_chart_data(
                self.file_path,
                "Material Name",
                ["Total", "Total"],
                "sum"
            )

    def test_chart_invalid_aggregation(self):
        with self.assertRaises(ValueError):
            self.generator.generate_chart_data(
                self.file_path,
                "Material Name",
                ["Total"],
                "invalid"
            )

    # Verify that chart generation works with unrelated column names
    def test_chart_arbitrary_dataset(self):
        path = Path(self.temp_dir.name) / "services.csv"

        self.write_csv(
            path,
            ["Service", "Visits", "Hours"],
            [
                ["Food", "10", "2"],
                ["Housing", "5", "3"],
                ["Food", "20", "4"]
            ]
        )

        result = self.generator.generate_chart_data(
            path,
            "Service",
            ["Visits", "Hours"],
            "sum"
        )

        self.assertEqual(result, {
            "labels": ["Food", "Housing"],
            "datasets": [
                {
                    "label": "Visits",
                    "data": [30.0, 5.0]
                },
                {
                    "label": "Hours",
                    "data": [6.0, 3.0]
                }
            ]
        })


# Run all tests when this file is executed directly
if __name__ == "__main__":
    unittest.main(verbosity=2)