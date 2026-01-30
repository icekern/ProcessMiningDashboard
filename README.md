# Process Mining Dashboard

A comprehensive Process Mining dashboard for analyzing hospital billing workflows, built with Flask and PM4Py.

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![Flask](https://img.shields.io/badge/Flask-2.0+-green.svg)
![PM4Py](https://img.shields.io/badge/PM4Py-2.7+-orange.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## Overview

This project implements a complete Process Mining solution for analyzing event logs from healthcare billing systems. It combines traditional process discovery algorithms with AI-powered analysis to identify bottlenecks, verify formal properties, and provide actionable insights.

### Key Features

- **Process Discovery**: Compare Alpha, Heuristics, and Inductive Miner algorithms
- **Conformance Checking**: Evaluate Fitness, Precision, Generalization, and Simplicity
- **Bottleneck Analysis**: Identify delays and inefficiencies in workflows
- **LTL Verification**: Formal verification of temporal logic properties
- **AI Assistant**: GPT-4 and Gemini integration for intelligent analysis
- **Interactive Dashboard**: Modern web interface with real-time visualization

## Screenshots

<p align="center">
  <img src="docs/heuristics_miner.png" alt="Petri Net" width="600">
</p>

## Installation

### Prerequisites

- Python 3.9 or higher
- Graphviz (for Petri Net visualization)

### Setup

1. Clone the repository:
```bash
git clone https://github.com/yourusername/ProcessMiningDashboard.git
cd ProcessMiningDashboard
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Configure API keys (optional, for AI features):
```bash
cp .env.example .env
# Edit .env with your OpenAI and Google API keys
```

5. Run the application:
```bash
python app.py
```

6. Open your browser at `http://localhost:5000`

## Project Structure

```
ProcessMiningDashboard/
├── app.py                  # Main Flask application
├── config.py               # Configuration settings
├── requirements.txt        # Python dependencies
├── modules/
│   ├── process_mining.py   # PM4Py wrapper and analysis
│   ├── ltl_verification.py # LTL property checking
│   ├── ai_analysis.py      # AI-powered insights
│   ├── anomaly_detection.py# Statistical anomaly detection
│   ├── preprocessing.py    # Data cleaning utilities
│   ├── openai_client.py    # OpenAI API integration
│   └── gemini_client.py    # Google Gemini integration
├── static/
│   ├── css/style.css       # Dashboard styling
│   └── js/main.js          # Frontend logic
├── templates/
│   └── index.html          # Main dashboard template
└── docs/
    ├── presentation.pdf    # Project presentation
    └── documentation.pdf   # Technical documentation
```

## Usage

### 1. Upload Event Log

Upload a CSV or XES file containing your event log. The system expects columns for:
- Case ID (e.g., `case:concept:name`)
- Activity (e.g., `concept:name`)
- Timestamp (e.g., `time:timestamp`)

### 2. Process Discovery

Select an algorithm and run discovery:
- **Alpha Miner**: Fast, simple models (best for educational purposes)
- **Heuristics Miner**: Balanced accuracy and complexity (recommended)
- **Inductive Miner**: Guaranteed sound models

### 3. Analysis

- **Conformance Checking**: Evaluate model quality with 4 metrics
- **Bottleneck Analysis**: Find where delays occur
- **LTL Verification**: Verify temporal properties

### 4. AI Insights

Use the AI assistant to get natural language explanations and recommendations.

## Algorithm Comparison

| Algorithm | Fitness | Precision | Best For |
|-----------|---------|-----------|----------|
| Alpha Miner | 0.74 | 0.39 | Education |
| Heuristics Miner | **0.93** | **0.91** | Production |
| Inductive Miner | 0.99 | 0.56 | Formal verification |

## Dataset

This project was developed using the Hospital Billing dataset from 4TU.ResearchData:
- 100,000 cases
- 451,359 events
- 18 distinct activities
- 3 years of data

## Technologies

- **Backend**: Flask, PM4Py, Pandas, NumPy
- **Frontend**: HTML5, CSS3, JavaScript, Chart.js
- **AI**: OpenAI GPT-4, Google Gemini
- **Visualization**: Graphviz, html2canvas

## Academic Context

This project was developed for the Formal Methods course at the University of Bari "Aldo Moro", demonstrating the application of:
- Petri Nets for process modeling
- Linear Temporal Logic (LTL) for property verification
- Statistical analysis for bottleneck identification

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Author

**Andrea Porcelli**  
University of Bari "Aldo Moro"  
Department of Computer Science

## Acknowledgments

- Prof.ssa Nadja De Carolis for course supervision
- PM4Py team for the excellent process mining library
- 4TU.ResearchData for the Hospital Billing dataset
