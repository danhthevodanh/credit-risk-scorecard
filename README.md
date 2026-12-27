# Credit card portfolio: scorecard, bad debt and provisions

Personal project on 30,000 real credit card accounts. It asks three questions a credit risk team deals with:

1. How is the quality of the portfolio changing?
2. Which clients are likely to miss next month's payment?
3. How much should the bank set aside, and do the Vietnamese rule and an expected-loss approach agree?

**Tools:** SQL (SQLite), Python (pandas, scikit-learn, optbinning), pytest.

## Findings

| Question | Result |
|---|---|
| Portfolio quality | Bad debt (NPL, groups 3 to 5) rose from 0.31% to 0.77% of balances between April and September 2005. Groups 2 to 5 rose from 13.1% to 19.4%. |
| Scorecard | Gini 0.52, AUC 0.76, KS 0.41 on 8,990 clients the model had not seen. |
| Using the score | The 20% of clients with the lowest scores made 50% of the missed payments. |
| Provisions | The Vietnamese rule gives 1.9% of balances. 12-month expected loss gives 4.1% in the base case and 2.0% when all four assumptions I tested are set low together. |

**What I would recommend:** start collection calls with the lowest-scoring 20%. Act before a client is two months late, because the chance of another missed payment jumps from 34% at one month to 69% at two. Do not read the low NPL ratio as low risk: in the base case, about half of the expected loss sits on accounts that are still on time.

### Two months late is where risk jumps

![Missed payment rate by months late](reports/figures/1_missed_by_lateness.png)

### How accounts move from month to month

![Roll rates](reports/figures/2_roll_rates.png)

### The scorecard predicts the right level of risk

![Actual and predicted missed payment rate by score band](reports/figures/3_score_bands.png)

### Rule-based provision against expected loss

![Provision comparison](reports/figures/4_provision.png)

## Method

**Portfolio quality (SQL).** Months late are mapped to the five Vietnamese debt groups. SQL then gives NPL by month, roll rates and missed-payment rates by segment.

**Scorecard.** Each variable is split into bins, replaced by its weight of evidence (WOE) and used in a logistic regression. The result is scaled to points: 600 points means four good clients for each bad one, and every 50 points doubles those odds. The five variables are months late now, number of late months before that, credit limit, payments as a share of the limit, and months with no payment. The full table is in [`reports/scorecard_points.csv`](reports/scorecard_points.csv).

Two choices I tested:

- **No sex, age, education or marital status.** Adding all four moved Gini only from 0.52 to 0.53, too little to justify lending decisions based on personal traits.
- **Simple model over a complex one.** Gradient boosting on the same variables reached 0.53. A points table is easier to explain and check.

**Provision.** The Vietnamese rule applies 0, 5, 20, 50 and 100% to groups 1 to 5, plus a general 0.75% on groups 1 to 4, with no collateral. Expected loss is PD × LGD × EAD. PD here is the chance of reaching 4+ months late within 12 months, taken from the roll rates. It is not the scorecard's PD, which predicts a single missed payment that many clients recover from.

## How sensitive is the expected loss?

| Case | Expected loss, % of balances |
|---|---|
| Base: LGD 75%, 10% of the unused limit drawn before default | 4.1% |
| LGD 55% / 95% | 3.0% / 5.2% |
| No drawing of unused limits | 3.5% |
| September movements left out | 3.7% |
| On-time PD scaled to what was observed | 3.4% |
| Low case: LGD 55% and the three adjustments above together | 2.0% |
| Stress: 50% more accounts move to a worse bucket each month | 9.7% |

The Vietnamese rule gives 1.9%. That is well below the base case but almost level with the low case, so the size of the gap depends on assumptions a bank would need its own recovery data to settle.

## Limits

- **Old data from another country.** These are Taiwanese cards from 2005. Applying Vietnamese rules to them shows the method. It says nothing about a Vietnamese bank.
- **LGD and unused-limit drawing are my assumptions.** The data has no recoveries.
- **Days past due are approximated** as 30 days per month late. Groups are set per account, because each client has one card. In a bank, all of a client's loans take the worst group.
- **The status codes change in September.** "1 month late" appears 3,667 times in September and at most 28 times in any earlier month. Part of the rise in late accounts, and in groups 2 to 5, may come from this coding. NPL is not affected, because it starts at four months late.
- **Chained roll rates overstate risk for on-time accounts.** From April to September they predict that 0.51% reach 4+ months late; 0.34% did. The sensitivity table shows the effect.
- **No test on a later period.** The test clients come from the same months as the training clients, so the results do not show how the score would hold up over time.
- **Much of the score's power comes from clients already late.** Among on-time clients alone, Gini is 0.28.
- **Rule rates come from secondary summaries** of Circular 31/2024 and Decree 86/2024. I have not checked them against the official texts.

## Run it

Needs Python 3.12 or newer (tested on 3.13).

```bash
pip install -r requirements.txt
python run_all.py   # rebuilds the database, results and charts
pytest              # hand-worked checks, and README figures against results
```

| Path | Content |
|---|---|
| `sql/` | Debt groups and NPL, roll rates, segment rates |
| `src/` | Five steps: prepare, portfolio, scorecard, provision, charts |
| `reports/` | Results, points table, score bands, charts |
| `tests/` | Checks |

## Data and credits

Yeh, I. (2009). *Default of Credit Card Clients*. UCI Machine Learning Repository. [doi.org/10.24432/C55S3H](https://doi.org/10.24432/C55S3H), CC BY 4.0. The file in `data/` is an unmodified copy from a [public GitHub mirror](https://github.com/robertofranceschi/default-credit-card-prediction). Cleaning happens in code: 35 duplicate rows are removed and undocumented category codes are grouped as "other".

Binning and scorecard scaling use [optbinning](https://github.com/guillermo-navas-palencia/optbinning) (Apache 2.0). Built with help from Claude Code, an AI coding assistant.
