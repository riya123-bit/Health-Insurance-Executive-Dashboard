# Health Insurance Executive Dashboard

1. Copy your claim file (.xlsb, .xlsx or .csv) into the `data` folder. Keep one claim file there.
2. `pip install -r requirements.txt`
3. `streamlit run app.py`

## How figures are calculated
- A claim is one `CCN`. Pre/post-hospitalisation and additional-payment rows are added into it.
- Total Claims Amount: sum of `Paid/liability` (paid plus outstanding).
- Average Claim Amount: the above per claim, excluding rejected/closed claims.
- Status: Pending if any row is outstanding, else Approved if any row is paid, else Rejected / Closed.
- Diseases are grouped by the first three characters of the ICD code.
- Trends compare calendar months by `LodgeDate`, from April 2025 onwards.
- ICR: incurred claims / earned premium x 100. Needs premium data uploaded from the sidebar.

## Screening rules (flags are not proof of fraud)
- Claimed over 4x the diagnosis median and over Rs 1 lakh
- Same member, admission date and claimed amount on different claims
- Member with 4 or more admissions (dialysis, cancer and similar excluded)
- Admission outside the policy period
- Fraud/discrepancy already noted in the source file, or hospital red-flagged
