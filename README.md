# DataAtlas – Universal Data Intelligence & ML Experimentation Platform

**DataAtlas** is a full-stack data intelligence and machine learning experimentation platform that simplifies the data science workflow. It allows users to upload CSV datasets, analyze data quality, perform data cleaning, explore patterns through visualizations, detect anomalies, and experiment with machine learning models through an interactive web interface.

The platform brings essential data analysis and ML experimentation capabilities together, eliminating the need to write separate scripts for every stage of the workflow.

---

## 🌐 Live Demo

**[Launch DataAtlas](https://dataatlas-nine.vercel.app/)**

---

## 📸 Screenshots

### Dashboard
![DataAtlas Dashboard](screenshots/image.png)

### Dataset Profiling & Quality Analysis
![Dataset Profiling](screenshots/image-2.png)

### Data Cleaning
![Data Cleaning](screenshots/image-3.png)

### Exploratory Data Analysis
![EDA](screenshots/image-4.png)

### Machine Learning Experiments
![ML Experiments](screenshots/image-5.png)

### Anomaly Detection
![Anomaly Detection](screenshots/image-6.png)
---

## ✨ Key Features

### 1. Dataset Upload & Management
- Upload CSV datasets through an interactive interface.
- Supports files up to 50 MB.
- Uses private Vercel Blob storage for cloud-based dataset storage.
- Handles file uploads through a dedicated upload service.

### 2. Dataset Profiling
- Automatically analyzes dataset structure.
- Identifies numerical and categorical columns.
- Displays row and column counts.
- Generates descriptive statistical summaries.
- Identifies missing values, unique values, and duplicate records.

### 3. Data Quality Analysis
- Detects missing values and duplicate records.
- Examines column data types and dataset consistency.
- Identifies potential data-quality issues.
- Helps users understand dataset readiness before analysis.

### 4. Data Cleaning
- Handles missing values through supported cleaning operations.
- Removes duplicate records.
- Supports data transformations.
- Provides cleaning recommendations and preview functionality.
- Preserves the original dataset while applying changes to a working copy.

### 5. Exploratory Data Analysis (EDA)
- Explores numerical and categorical distributions.
- Analyzes relationships between dataset features.
- Generates statistical summaries and visualizations.
- Helps identify patterns and correlations.

### 6. Anomaly Detection
- Applies machine learning techniques to identify unusual observations.
- Helps discover abnormal data patterns and potential outliers.
- Supports further investigation of suspicious records.

### 7. Machine Learning Experiments

DataAtlas supports three major machine learning experiment categories:

**Classification**
- Predicts categorical outcomes.
- Supports model evaluation using metrics such as accuracy, precision, recall, and F1-score.

**Regression**
- Predicts continuous numerical values.
- Evaluates model performance using appropriate regression metrics.

**Clustering**
- Groups similar observations without predefined target labels.
- Helps discover hidden patterns and structures in datasets.

---

## 🛠️ Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React.js, Vite, JavaScript |
| Backend | Python, FastAPI |
| Data Processing | Pandas, NumPy |
| Machine Learning | Scikit-learn |
| Cloud Storage | Vercel Blob |
| Upload Service | Node.js, Vercel Blob SDK |
| API Communication | REST APIs |
| Testing | Pytest |
| Deployment | Vercel |
| Version Control | Git, GitHub |

---

## 🏗️ System Architecture

DataAtlas follows a multi-service architecture that separates the user interface, data-processing backend, and file-upload responsibilities.

```text
                     USER
                       |
                       v
              React + Vite Frontend
                       |
             +---------+---------+
             |                   |
             v                   v
        FastAPI Backend     Upload Service
             |                   |
             |                   v
             |              Vercel Blob
             |              Cloud Storage
             |                   |
             +<------------------+
             |
             v
        Data Processing
        Pandas + NumPy
             |
             v
       ML Experimentation
         Scikit-learn
             |
             v
     Results & Visualizations
             |
             v
           Frontend
```

---

## ⚙️ How It Works

1. **Dataset Upload:** The user uploads a CSV file through the React frontend.
2. **Cloud Storage:** The dedicated upload service handles the upload workflow and stores the file in private Vercel Blob storage.
3. **Backend Processing:** FastAPI handles application requests and retrieves the dataset for processing.
4. **Dataset Analysis:** Pandas and NumPy perform profiling, quality checks, cleaning, and statistical analysis.
5. **Visualization:** The frontend presents dataset summaries and analytical results.
6. **ML Experimentation:** Scikit-learn performs classification, regression, clustering, and anomaly detection operations.
7. **Results:** Users can explore experiment outputs and download cleaned datasets.

---

## 🔌 Backend API Modules

The FastAPI backend exposes REST endpoints for the application's major operations.

| Endpoint | Purpose |
|---|---|
| `/upload` | Dataset upload operations |
| `/profile` | Dataset profiling |
| `/quality` | Data quality analysis |
| `/intelligence` | Dataset intelligence |
| `/clean` | Data cleaning |
| `/eda` | Exploratory data analysis |
| `/anomaly` | Anomaly detection |
| `/classify` | Classification experiments |
| `/regression` | Regression experiments |
| `/cluster` | Clustering experiments |

---

## 🧪 Testing

Backend functionality is tested using **Pytest**.

The test suite covers:
- API endpoint behavior.
- Dataset profiling and validation.
- Data cleaning operations.
- Machine learning functionality.
- Error handling and edge cases.
- API prefix middleware.
- Request-scoped Blob OIDC authentication.
- Concurrent request isolation.

**Latest verified test result:** 339 tests passed.

---

## 🚀 Running Locally

### Prerequisites

- Python 3.10+
- Node.js and npm
- Git

### 1. Clone the repository

```bash
git clone https://github.com/lasya276/DataAtlas.git
cd DataAtlas
```

### 2. Set up the backend

```powershell
cd backend

python -m venv .venv

.venv\Scripts\Activate.ps1

pip install -r requirements.txt

python -m uvicorn app.main:app --reload --port 8000
```

Backend API: `http://localhost:8000`

API documentation: `http://localhost:8000/docs`

### 3. Set up the frontend

Open another terminal:

```bash
cd frontend

npm install

npm run dev
```

Open the local frontend URL displayed in the terminal.

**Note:** Cloud upload functionality requires the appropriate Vercel Blob configuration and upload-service environment variables. Configure these locally before testing cloud uploads.

---

## ☁️ Deployment

The application is deployed using Vercel with separate services for the frontend, FastAPI backend, and upload service.

- **Frontend:** React + Vite
- **Backend:** FastAPI
- **Upload Service:** Node.js
- **Storage:** Private Vercel Blob

Cloud authentication uses Vercel's request-scoped OIDC context, allowing the backend to resolve supported credentials from incoming requests.

---

## 🎯 Project Objective

The goal of DataAtlas is to make data analysis and machine learning experimentation more accessible by combining dataset understanding, preprocessing, visualization, and model experimentation into a single platform.

It demonstrates the practical integration of full-stack development, data engineering concepts, machine learning workflows, cloud storage, API development, automated testing, and cloud deployment.

---

## 👩‍💻 Author

**Vemula Sri Lasya**

- GitHub: [@lasya276](https://github.com/lasya276)

---

⭐ If you find this project interesting, consider giving the repository a star!