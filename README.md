# 🩺 Multi-Model AI Agent for Automated Health Diagnostics

## 📌 Overview
This project implements a modular AI agent that analyzes blood test reports from PDF/JSON inputs and classifies parameters as LOW, NORMAL, or HIGH based on clinical reference ranges.

## 🚀 Features
- PDF & JSON Input Parsing
- OCR fallback for scanned PDFs
- Data Extraction Engine (Regex-based)
- Data Validation & Standardization
- Parameter Interpretation Model

## 🏗 Architecture
Input → Extraction → Validation → Interpretation → Output

## 🛠 Tech Stack
- Python
- pdfplumber
- pdf2image

## ▶️ How to Run

```bash
pip install -r requirements.txt
python main.py
