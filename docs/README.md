# Process Mining Dashboard

## Formal Methods Academic Project

An advanced, academic-grade Process Mining dashboard with integrated ChatGPT assistance for analyzing event logs and discovering process models.

---

## 📋 Abstract

This project implements a comprehensive **Process Mining** solution that combines traditional process discovery algorithms with modern **Large Language Model (LLM)** technology. The dashboard enables users to:

- Upload and preprocess event logs (CSV/XES)
- Discover process models using Alpha, Heuristics, and Inductive Miner algorithms
- Evaluate model quality through conformance checking metrics
- Verify Linear Temporal Logic (LTL) properties
- Detect process anomalies automatically
- Predict next activities using Markov chain analysis
- Interact with an AI assistant (ChatGPT) for explanations and insights

---

## 🏗️ System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    FRONTEND (HTML/CSS/JS)                       │
│  ┌──────────┬──────────┬──────────┬──────────┬──────────┐      │
│  │  Upload  │ Discovery│Conformance│   LTL   │ AI Chat  │      │
│  │  Panel   │  Panel   │  Panel   │  Panel  │  Panel   │      │
│  └──────────┴──────────┴──────────┴──────────┴──────────┘      │
└───────────────────────────┬─────────────────────────────────────┘
                            │ REST API
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                    FLASK BACKEND (Python)                       │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                      app.py                               │  │
│  └──────────────────────────────────────────────────────────┘  │
│      │            │            │            │                   │
│      ▼            ▼            ▼            ▼                   │
│  ┌────────┐  ┌─────────┐  ┌─────────┐  ┌──────────┐            │
│  │Process │  │  LTL    │  │ Anomaly │  │ OpenAI   │            │
│  │Mining  │  │Verifier │  │Detector │  │ Client   │            │
│  └────────┘  └─────────┘  └─────────┘  └──────────┘            │
│      │                         │            │                   │
│      ▼                         ▼            ▼                   │
│  ┌──────────────────────┐  ┌────────┐  ┌──────────────┐        │
│  │    PM4Py Library     │  │ Markov │  │ ChatGPT API  │        │
│  └──────────────────────┘  │ Chain  │  └──────────────┘        │
│                            └────────┘                           │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Features

### 1. Data Upload & Preprocessing
- CSV and XES file support
- Automatic column detection
- Activity filtering and cleaning
- Synthetic case generation

### 2. Process Discovery (3 Algorithms)
- **Alpha Miner**: Classic algorithm for workflow mining
- **Heuristics Miner**: Robust to noise, frequency-based
- **Inductive Miner**: Guarantees sound process models

### 3. Conformance Checking
- **Fitness**: How well traces fit the model
- **Precision**: How precise the model is
- **Generalization**: Ability to generalize
- **Simplicity**: Structural simplicity

### 4. LTL Verification
- Response patterns: G(A → F(B))
- Precedence patterns: (¬B U A) ∨ G(¬B)
- Existence patterns: F(A)
- Absence patterns: G(¬A)

### 5. Anomaly Detection
- Unusual trace length detection
- Rare activity identification
- Unusual sequence detection
- Time gap anomalies

### 6. Activity Prediction
- Markov chain-based next activity prediction
- Activity sequence forecasting
- Transition probability visualization

### 7. AI Assistant (ChatGPT)
- Natural language explanations
- Process mining concept clarification
- Result interpretation
- Real-time streaming responses

---

## 📦 Installation

### Prerequisites
- Python 3.9 or higher
- Graphviz (for Petri net visualization)

### Steps

```bash
# 1. Navigate to project directory
cd ProcessMiningDashboard

# 2. Create virtual environment (recommended)
python -m venv venv
venv\Scripts\activate  # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure OpenAI API key
# Edit .env file with your API key

# 5. Run the application
python app.py
```

### Access
Open your browser and navigate to: **http://localhost:5000**

---

## 📚 Academic References

1. Van der Aalst, W. M. (2016). *Process Mining: Data Science in Action*. Springer.
2. Berti, A., et al. (2019). Process Mining and Python: PM4Py. *ICPM Demo*.
3. Pnueli, A. (1977). The Temporal Logic of Programs. *FOCS*.
4. Van der Aalst, W. M. (2004). Workflow Mining. *IEEE TKDE*.

---

## 📄 License

This project is developed for academic purposes as part of a Formal Methods course.

---

## 👥 Author

Formal Methods Project - Process Mining with LLM Integration
