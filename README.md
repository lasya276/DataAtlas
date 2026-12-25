# ModelMind 🧠
### Universal Data Intelligence & ML Experimentation Platform

**From raw data to intelligent decisions.**

ModelMind is a data intelligence and machine learning experimentation platform that transforms raw CSV datasets into meaningful insights and ML-ready data.

It brings dataset profiling, data quality assessment, intelligent preprocessing, exploratory data analysis, anomaly detection, and machine learning experimentation together in one unified workspace.

Instead of manually inspecting datasets and performing repetitive preprocessing tasks, users can understand data issues, review recommended transformations, customize cleaning operations, and experiment with machine learning algorithms through an intuitive interface.

## ✨ Key Features

- **Dataset Profiling:** Automatically analyzes datasets, including dimensions, data types, statistical summaries, and column-level information.
- **Data Quality Audit:** Detects missing values, duplicate records, inconsistent data, and other potential quality issues.
- **Intelligent Cleaning:** Recommends suitable data-cleaning operations based on detected dataset issues.
- **Customizable Transformations:** Allows users to review, modify, and approve cleaning recommendations before applying them.
- **Data Preservation:** Keeps the original dataset intact while generating a separate cleaned dataset.
- **Exploratory Data Analysis (EDA):** Provides visual and statistical insights into data distributions, relationships, and patterns.
- **Anomaly Detection:** Identifies unusual observations using machine learning techniques, including Isolation Forest.
- **Classification:** Supports supervised classification experimentation using Scikit-learn.
- **Regression:** Enables regression-based experimentation for predicting numerical outcomes.
- **Clustering:** Supports unsupervised learning experiments to discover patterns and group similar observations.
- **Reports & Results:** Presents dataset analysis and experimentation results in an organized workspace.
- **CSV Upload & Storage:** Supports CSV uploads up to 50 MiB, with private Vercel Blob storage in the deployed architecture.

## Application Screenshots

### Home Page
<img width="959" height="495" alt="image" src="https://github.com/user-attachments/assets/8b64923e-0c09-48b3-be04-e6852f61d3f3" />

### Upload Page
<img width="959" height="494" alt="image" src="https://github.com/user-attachments/assets/cb1de03e-26dd-4dc9-9216-49fcc7f05626" />

### Dataset Page
<img width="959" height="494" alt="image" src="https://github.com/user-attachments/assets/c8ccd818-0789-4481-b635-e5ecca6620f8" />

### Analysis page
<img width="1280" height="716" alt="WhatsApp Image 2026-11-26 at 1 11 26 AM" src="https://github.com/user-attachments/assets/619dbd25-43e4-4f99-91f4-af8e20b8bdef" />

### Experiments page
<img width="959" height="499" alt="image" src="https://github.com/user-attachments/assets/3aecd136-36ba-4f9a-ad77-71e22c27577f" />

### Reports Page
<img width="959" height="500" alt="image" src="https://github.com/user-attachments/assets/aee2fb51-6026-43ae-a6e0-8c40497bc879" />

## ⚙️ How It Works

1. **Upload:** Import a CSV dataset into the platform.
2. **Analyze:** Generate dataset profiles and data quality reports.
3. **Review:** Understand detected issues and recommended cleaning operations.
4. **Customize:** Select or modify the suggested transformations.
5. **Approve:** Review and approve the cleaning plan.
6. **Transform:** Generate a cleaned dataset while preserving the original.
7. **Experiment:** Perform EDA, anomaly detection, classification, regression, and clustering.
8. **Explore Results:** Review insights and experimentation outputs.

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React, Vite, Tailwind CSS, JavaScript |
| Backend | Python, FastAPI |
| Data Processing | Pandas, NumPy |
| Machine Learning | Scikit-learn |
| Storage | Vercel Blob |
| Upload Service | Node.js, Vercel Blob SDK |
| Testing | Pytest, Node.js Test Runner |
| Version Control | Git, GitHub |
| Deployment | Vercel |

## 🏗️ Project Architecture

ModelMind follows a modular architecture that separates frontend interactions, backend data processing, machine learning operations, and direct file uploads.

```text
ModelMind/
│
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── vite.config.js
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── routes/
│   │   └── data_engine/
│   ├── tests/
│   └── requirements.txt
│
├── blob-upload-service/
│   ├── api/
│   └── package.json
│
├── vercel.json
├── DEPLOYMENT.md
└── README.md
```

### Architecture Overview

- **Frontend:** Provides the interactive interface for uploading, analyzing, cleaning, and experimenting with datasets.
- **Backend:** Handles API requests, dataset processing, profiling, quality assessment, cleaning, EDA, and machine learning operations.
- **Upload Service:** Handles direct CSV uploads to private Vercel Blob storage.
- **Storage:** Stores uploaded datasets and associated metadata. The deployed application is configured for 48-hour dataset retention, with scheduled cleanup.

## 🚀 Getting Started

### Prerequisites

- Python 3.10+
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/lasya276/ModelMind.git
cd ModelMind
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the virtual environment.

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the backend server:

```bash
python -m uvicorn app.main:app --reload --port 8000
```

The backend will be available at:

`http://localhost:8000`

### 3. Frontend Setup

Open another terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

Open the local URL displayed in your terminal (typically `http://localhost:5173`).

### 4. Storage and Deployment Configuration

The production architecture uses a separate Node.js upload service and a private Vercel Blob store.

For deployment configuration, environment variables, storage setup, and scheduled cleanup, refer to [DEPLOYMENT.md](DEPLOYMENT.md).

**Note:** The Vite development proxy supports local frontend-to-backend communication. Production routing and Blob upload configuration must be set up separately.

## 🔐 Data Handling

- Original datasets are preserved during cleaning operations.
- Cleaned datasets are generated separately.
- The production architecture uses private Blob storage.
- Registered datasets have a 48-hour retention period.
- Unfinalized uploads are eligible for cleanup after a one-hour grace period.
- Physical deletion is performed through scheduled cleanup and may be delayed.

## 🔮 Future Scope

- Expanded machine learning algorithms and experimentation options.
- More advanced model evaluation metrics and comparisons.
- Experiment history and model tracking.
- Automated feature engineering.
- Additional visualization and reporting capabilities.
- Support for more dataset formats.

## 🎯 Project Vision

ModelMind aims to simplify data understanding and machine learning experimentation by bringing data preparation, automated insights, and ML workflows into a single platform.

Its goal is to make the process of moving from raw datasets to meaningful analytical and predictive outcomes more accessible, structured, and efficient.

## 👩‍💻 Author

**Vemula Sri Lasya**  
B.Tech – Computer Science and Engineering

[GitHub Profile](https://github.com/lasya276)

---

⭐ If you find ModelMind interesting, consider giving this repository a star!
