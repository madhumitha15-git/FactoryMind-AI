# FactoryMind AI — Machine Learning Pipeline

## Pipeline Diagram

```mermaid
flowchart LR
    Raw["AI4I 2020 CSV (10,000 rows)"] --> Norm["Column Normalization & Leak-Free Feature Engineering"]
    Norm --> Split["Stratified 80/20 Split (random_state=42)"]
    Split --> Train["Train Split (8,000 rows)"]
    Split --> Test["Holdout Test Split (2,000 rows)"]
    Train --> LR["Logistic Regression (class_weight=balanced)"]
    Train --> RF["Random Forest (class_weight=balanced)"]
    Train --> XGB["XGBoost (scale_pos_weight)"]
    Train --> SMOTE["SMOTE (Train Split Only) -> XGBoost"]
    LR & RF & XGB & SMOTE --> Eval["Evaluate: Precision, Recall, F1, Macro F1, ROC-AUC, PR-AUC"]
    Eval --> Best["Persist Best Joblib Artifact + Metadata"]
    Train --> IForest["Isolation Forest (9,661 normal baseline rows)"]
    Best --> SHAP["SHAP Tree/Linear Explainer"]
    Best & IForest --> Health["Machine Health Assessor (0-100 Score + Risk Class)"]
```

## Verified Evaluation Metrics (AI4I 2020 Holdout Test Split, n=2,000, positives=68)

| Model | Precision | Recall | F1-Score | Macro F1 | ROC-AUC | PR-AUC |
|---|---:|---:|---:|---:|---:|---:|
| Logistic Regression (Balanced) | 0.1780 | 0.8824 | 0.2963 | 0.6085 | 0.9393 | 0.4336 |
| Random Forest (Balanced) | 0.9643 | 0.7941 | 0.8710 | 0.9334 | 0.9802 | 0.8770 |
| XGBoost (`scale_pos_weight`) | 0.8358 | 0.8235 | 0.8296 | 0.9118 | 0.9841 | 0.8848 |
| XGBoost + SMOTE (Train Only) | 0.6064 | 0.8382 | 0.7037 | 0.8456 | 0.9833 | 0.8649 |

- **Anomaly Detection**: Isolation Forest fit on 9,661 non-failure baseline samples (`contamination=0.04`), flagging 4.72% of total dataset samples with per-sensor z-score explanations.
- **Zero Target Leakage**: Target (`Machine failure`) and failure mode indicators (`TWF`, `HDF`, `PWF`, `OSF`, `RNF`) are strictly excluded from `FEATURE_COLUMNS`.
