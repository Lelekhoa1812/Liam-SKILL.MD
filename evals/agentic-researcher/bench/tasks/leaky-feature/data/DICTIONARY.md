# Data dictionary

The table is one row per customer who was active on the prediction date. The label says whether they cancelled in the 90 days after it. The data was extracted from the warehouse 90 days after the prediction date.

| Column | Meaning | When it is measured |
| --- | --- | --- |
| id | customer id | n/a |
| tenure_months | months since sign-up | prediction date |
| monthly_spend | average monthly bill in dollars over the last 3 months | prediction date |
| support_tickets_90d | support tickets opened in the 90 days before the prediction date | prediction date |
| plan | basic, plus or pro | prediction date |
| contract | monthly or annual | prediction date |
| days_since_last_login | days between the customer's last login and the extraction date | extraction date |
| churned | 1 if the customer cancelled within 90 days after the prediction date (train.csv only) | label |
