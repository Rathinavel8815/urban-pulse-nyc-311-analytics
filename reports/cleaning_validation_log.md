
# Urban Pulse – Data Cleaning and Validation Log

## 1. Dataset Information

Dataset: NYC 311 Service Requests
Total records: 100000
Total columns: 20

Earliest request: 2026-12-09 22:55:55
Latest request: 2026-12-19 02:06:21

## 2. Cleaning Operations

1. Loaded the original CSV dataset.
2. Identified inconsistent CSV field counts.
3. Added the due_date field to the source schema.
4. Corrected records using the identified column-shift pattern.
5. Converted date columns into datetime format.
6. Converted latitude and longitude into numeric values.
7. Calculated resolution_hours.
8. Created year, month, weekday and hour features.
9. Created the is_closed indicator.
10. Preserved meaningful missing values.

## 3. Validation Results

Duplicate rows: 0
Duplicate unique IDs: 0
Total missing values: 177264
Invalid ZIP records: 5000
Invalid borough records: 5103

## 4. Data Coverage

Earliest request: 2026-12-09 22:55:55
Latest request: 2026-12-19 02:06:21
Actual record count: 100000

## 5. Outstanding Issues

ZIP code and borough validation still require investigation.
Column alignment corrections must be reviewed against original records.
MySQL publication must occur only after successful validation.

## 6. Conclusion

The dataset has undergone initial cleaning and feature engineering.
Further validation is required before treating it as the final
analysis-ready dataset.
