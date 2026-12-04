# CloudIQ

## Live Application

Access the publicly deployed CloudIQ platform:

https://cloudiq-wej6.onrender.com

No installation or AWS account is required.

The application is hosted on Render. Initial loading
may take longer when the free hosting instance is inactive.

### Intelligent Cloud Cost Optimization

![Python](https://img.shields.io/badge/Python-3.14-blue)
![Flask](https://img.shields.io/badge/Framework-Flask-black)
![Machine Learning](https://img.shields.io/badge/Machine%20Learning-Scikit--learn-orange)
![Tests](https://img.shields.io/badge/Tests-11%20Passed-brightgreen)
![License](https://img.shields.io/badge/License-MIT-blue)

## Project Overview

CloudIQ is an intelligent cloud financial intelligence
platform designed to help organizations understand,
predict, monitor, and optimize their AWS cloud expenditure.

The platform combines Python, machine learning,
predictive analytics, anomaly detection, and interactive
visualizations to support data-driven financial decisions.

CloudIQ was developed as a graduate-level Python final
project at Dallas Baptist University.

## Development Team


Jeroham Ortega
Ventaka Vivek


Dallas Baptist University
MSITM 6341
Professor Dean-Yuan Wang
Fall 2026

## Key Features

### Synthetic Data Generation

Regenerate synthetic billing and utilization data from the dashboard using
a new random seed each run
Select AWS service types and resource counts
Generate up to 250 resources per dataset
Refresh Data restores the original 100-resource sample; generated data is
shown until Refresh Data is used again or the page is reloaded


### Executive Overview

Annual and monthly cloud spending metrics
Infrastructure overview
Interactive financial visualizations
Cloud spending forecasts
Estimated savings opportunities


### Cost Analytics

Spending analysis by AWS service
Account-level financial analysis
Regional spending analysis
Interactive filtering
CPU and memory utilization analysis


### Intelligent Cost Forecasting

Seasonal Linear Regression
Chronological training and testing split
30-day cloud spending predictions
Baseline model comparison
MAE, RMSE, and R-squared evaluation


### Billing Anomaly Detection

Isolation Forest machine learning algorithm
Resource-level anomaly scoring
Estimated excess spending
Searchable billing investigation interface
Precision, recall, and F1 evaluation
Rule-based baseline comparison


### Cost Optimization

EC2 rightsizing recommendations
RDS rightsizing recommendations
Unattached EBS volume identification
Estimated monthly and annual savings
Financial impact prioritization


### Interactive Savings Simulator

Recommendation adoption scenarios
Projected spending growth
Additional hypothetical cost reductions
Interactive financial projections


### Machine Learning Performance

Model evaluation dashboard
Baseline comparisons
Confusion matrix
Evaluation findings and limitations


## Dataset

CloudIQ uses synthetic AWS billing and resource utilization data generated
using Python. Command-line pipeline runs default to seed 42; dashboard
generation selects a new random seed for each run.

| Dataset Attribute | Value |
|---|---:|
| Historical period | 12 months |
| Billing records | 36,500 |
| Utilization records | 36,500 |
| Known synthetic anomalies | 282 |
| Default cloud resources | 100 |
| Maximum selectable cloud resources | 250 |
| AWS services | 8 |
| AWS accounts | 4 |
| AWS regions | 5 |
| Default pipeline seed | 42 |

Historical period:
November 1, 2025 through October 31, 2026.

The dataset simulates cloud spending trends, seasonality,
resource utilization, billing anomalies, and potential
optimization opportunities.

No confidential AWS customer information is used.

## Machine Learning Results

### Cost Forecasting

| Metric | Linear Regression | Baseline |
|---|---:|---:|
| MAE | $26.93 | $71.16 |
| RMSE | $30.62 | $87.36 |

The forecasting model reduced mean absolute error
by approximately 62.2% compared with the baseline.

### Anomaly Detection

| Metric | Isolation Forest | Rule-Based Baseline |
|---|---:|---:|
| Precision | 33.93% | 70.37% |
| Recall | 100% | 100% |
| F1 Score | 0.5067 | 0.8261 |

Although Isolation Forest identified all known anomalies
in the held-out testing period, the rule-based baseline
achieved better precision and F1 performance.

This demonstrates the importance of evaluating machine
learning algorithms against simpler alternatives.

## Financial Insights

The optimization engine identified a potential savings
opportunity involving an unattached Amazon EBS volume.

| Financial Metric | Result |
|---|---:|
| Estimated monthly baseline | $45,285.30 |
| Potential monthly savings | $250.80 |
| Potential annual savings | $3,009.60 |
| Estimated optimized monthly cost | $45,034.50 |
| Estimated savings percentage | 0.55% |

These results represent simulated financial scenarios.

## Technology Stack


Python 3.14
Flask
Pandas
NumPy
Scikit-learn
Plotly
HTML5
CSS3
JavaScript
Gunicorn
Pytest
Git and GitHub


## System Architecture

```mermaid
flowchart TD
    A[Synthetic AWS Data Generator]
    B[Data Preprocessing Engine]
    C[Cost Forecasting]
    D[Anomaly Detection]
    E[Cost Optimization]
    F[Flask REST API]
    G[Interactive CloudIQ Dashboard]

    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    D --> F
    E --> F
    F --> G
```

## Project Structure

```text
CloudIQ/
├── app.py
├── requirements.txt
├── README.md
├── LICENSE
├── .python-version
├── data/
├── models/
│   ├── forecasting.py
│   ├── anomaly_detection.py
│   └── optimization.py
├── scripts/
│   ├── run_pipeline.py
│   ├── generate_data.py
│   └── preprocess.py
├── templates/
│   └── index.html
├── static/
│   ├── css/style.css
│   └── js/dashboard.js
└── tests/
    └── test_app.py
```

## Installation and Setup

### 1. Clone the repository

Copy the repository URL from GitHub.

```bash
git clone REPOSITORY_URL
cd CloudIQ
```

### 2. Create a virtual environment

Python 3.14 is recommended.

```bash
python3.14 -m venv .venv
```

Activate on macOS or Linux:

```bash
source .venv/bin/activate
```

Activate on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Launch CloudIQ

```bash
python app.py
```

On startup, CloudIQ generates and processes the datasets, runs
forecasting, anomaly detection, and optimization, then starts Flask.
Generated files replace the existing files in `data/` only after all
pipeline steps succeed.

The dashboard's **Generate Fresh Data** button lets you set the resource
count for each AWS service. Set a service count to zero to omit it.

To regenerate the data without launching the web server, run:

```bash
python scripts/run_pipeline.py
```

Open your browser and navigate to:

http://127.0.0.1:5050

## REST API Endpoints

| Endpoint | Description |
|---|---|
| / | Main dashboard |
| /api/health | System health check |
| /api/generation-options | Available services and resource limit |
| /api/reset-data | Restore the original sample dataset |
| /api/generate | Regenerate data for selected service counts |
| /api/dashboard | Complete dashboard analytics |
| /api/forecast | Cost forecasting results |
| /api/anomalies | Billing anomaly results |
| /api/optimization | Optimization recommendations |

## Automated Testing

Run the application test suite:

```bash
python -m pytest tests/ -v
```

Verified local testing results:


11 tests passed
0 failures


Tests cover application routes, API responses,
data filtering, forecasting outputs, optimization
calculations, and frontend asset availability.

## Limitations

CloudIQ is an educational simulation.


All billing information is synthetic.
Simulated costs do not represent official AWS pricing.
Machine learning results may differ on real-world data.
Savings estimates are hypothetical.
Recommendations require human validation.
The application does not modify AWS resources.
No live AWS account connection is required.
The public sample data-generation endpoint has no login and uses a
250-resource cap with an in-process 60-second cooldown. It is not intended
as a production control plane.
Forecasting and optimization results cover the
  complete simulated cloud environment.

## Future Enhancements


AWS Cost and Usage Report integration
AWS Cost Explorer API integration
Live CloudWatch utilization metrics
Automated financial reporting
Authentication and role-based access
Multi-cloud support
Advanced forecasting algorithms
Real-time billing anomaly notifications

## Version History

### v1.2 - Progressive Web App

Installable home screen application
Custom CloudIQ application icons
Standalone application experience
Web application manifest
Service worker integration
Offline connection screen


### v1.1 - Mobile Optimization

Responsive mobile interface
Adaptive dashboard layouts
Mobile navigation menu
Touch-friendly controls
Responsive financial charts
Support for different screen sizes


### v1.0 - Initial Release

Synthetic AWS datasets
Machine learning cost forecasting
Intelligent anomaly detection
Cost optimization recommendations
Interactive savings simulator
Seven dashboard sections
Flask REST API
Public cloud deployment


## Mobile Application

CloudIQ can be installed directly from Safari
on supported iPhones and iPads.


Open the live CloudIQ website.
Tap the Share button.
Select Add to Home Screen.
Enable Open as Web App if available.
Launch CloudIQ from your home screen.


No App Store installation is required.
Internet access is required for financial analytics.


## References


AWS Cost Management:
  https://aws.amazon.com/aws-cost-management/


AWS Well-Architected Framework:
  https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html


Scikit-learn:
  https://scikit-learn.org/


Flask:
  https://flask.palletsprojects.com/


Pandas:
  https://pandas.pydata.org/


Plotly:
  https://plotly.com/python/

## License

This project is distributed under the MIT License.

## Disclaimer

CloudIQ is an independent academic project and is not
affiliated with or endorsed by Amazon Web Services.

Developed for final project Dallas Baptist University.

Copyright 2026 CloudIQ Development Team.
