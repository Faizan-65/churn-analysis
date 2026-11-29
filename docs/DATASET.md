# Dataset

**Source:** IBM Telco Customer Churn sample dataset, originally published by IBM as part of their
sample data for Watson Analytics / Cognos, and commonly mirrored on Kaggle (e.g.
"Telco Customer Churn" by `blastchar`). Released for demonstration/educational analytics use.

**File in this repo:** `data/raw/telco_customer_churn.csv` (DVC-tracked, pulled from the DagsHub
remote — not committed directly to git).

**Licensing note:** The dataset is a synthetic/anonymized sample built for analytics tutorials and
courses, not real customer records. It contains no direct personal identifiers — `customerID` is a
synthetic key with no mapping to a real individual, and there are no names, addresses, phone
numbers, or national ID numbers in any column. Columns like `gender` and `SeniorCitizen` are
demographic attributes, not identifiers, and are called out separately in
`docs/RISK_ASSESSMENT.md` as a fairness concern rather than a privacy one. This makes the dataset
appropriate for educational/course use such as this project. If this project were ever extended
beyond coursework, the specific redistribution terms of whichever mirror it was pulled from should
be re-checked, since IBM's original sample data terms and a Kaggle re-upload's terms aren't
necessarily identical.
