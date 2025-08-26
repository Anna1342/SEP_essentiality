# ETSI Standard Extraction and Matching Pipeline

This project automates the processing of **ETSI Technical Specification (TS)** PDF documents. It extracts relevant standard codes from a dataset, matches them to local PDF files, and parses the matched PDFs to extract chapter-level text for further Natural Language Processing (NLP) tasks.

The pipeline is composed of three parts:
1. A **Python script** (`etsi_documents.py`) to download and prepare the data. (and `etsi_retry_failed_dowload.py`for the failed files)
2. A **Python script** (`SEP_python_script.py`) with the extraction of relevant standard codes, cleaned and readable
2. A **Jupyter Notebook** (`Essais_notebook_SEP.ipynb`) for PDF matching, and text extraction. I am going to put it in the script when I am done and sure that it is working and without any errors

---

## Objective

The main objective of this project is to:
- Extract and normalize **standard references** from a CSV column.
- Match these standards to **downloaded PDF files**.
- Parse matched PDFs to **extract chapters** into `.txt` files, organized by document.

All these steps are for **further analysis**of the patent text and the pdf of technical standard specification such as NLP comparisons with patent content.

---

## Structure

```bash
project-root/
│
├── etsi_documents.py                 # Script used to download ETSI PDF documents (done beforehand)
├── data_sep_anna.csv                # Original dataset with a column containing unformatted standard references
├── data_sep_anna_cleaned.csv       # Cleaned version with structured standard codes
├── data_with_matched_pdfs.csv      # Final CSV with matched PDFs listed
├── etsi_downloads/                  # Folder with all downloaded ETSI PDFs (input)
├── etsi_downloads_subset/          # Subset of PDFs that matched standards in the CSV
└── etsi_txt_by_chapter/            # Final output: chapter-by-chapter .txt files, one folder per PDF
```

---

## Requirements

- Python 3.x
- Required libraries:
  ```bash
  pip install pandas fitz PyMuPDF
  ```

---

## Overview

### 1. Load and inspect the dataset

```python
df = pd.read_csv("data_sep_anna.csv")
```
We focus on the column `relevant_standard_documents` which contains unstructured references to ETSI standards.

---

### 2. Extract and normalize standard codes

A function using regex isolates valid TS/TR codes, removes formatting (spaces, periods, version numbers), and ensures uniformity.

```python
def extract_standard_codes(text):
    pattern = r'\b((?:TS|TR)\s*\d{2,3}[ .]?\d{2,3})...'
    ...
```

Result stored in a new column:
```python
df["new_relevant_standard_documents"]
```

→ Saved as `data_sep_anna_cleaned.csv`.

---

### 3. List unique codes & match with local PDFs

We extract all unique codes from the new column and attempt to match them with filenames in the `etsi_downloads/` folder.

A dictionary `code_to_pdfs` maps each standardized code to its list of matched PDFs.

Each row is enriched with a list of matched PDFs:

→ Saved as `data_with_matched_pdfs.csv`.

---

### 4. Copy matched PDFs to a subset folder

We isolate matched files into a new directory: "etsi_downloads_subset/"

Each matched PDF is copied using:

---

### 5. Extract chapters from matched PDFs

We use **PyMuPDF** (`fitz`) to extract full text from each page and split it into chapters using regular expressions.

**Regex used:**
```python
re.split(r'\n(?=\d{1,2} [A-Z][^\n]+)', full_text)
```

For each PDF:
- Create a subfolder inside `etsi_txt_by_chapter/`
- Save each chapter as a separate `.txt` file

Safe filenames are ensured by replacing forbidden characters in chapter titles:
```python
safe_title = re.sub(r'[\\/*?:"<>|]', '_', title)
```

---

## Final Outputs

- `data_with_matched_pdfs.csv`: Enriched dataset with standard codes and matched PDFs.
- `etsi_downloads_subset/`: Folder with all PDFs that matched at least one standard code.
- `etsi_txt_by_chapter/`: For each PDF, a subfolder with `.txt` files for each chapter.

## Notes and Limitations

- Chapter extraction is based on heuristic regular expressions and may need adjustment for different ETSI formats.
- Some standard codes may point to multiple PDFs (different versions); all versions are retained.

---

## Future Work

- Integrate patent text for cross-textual analysis with the standard chapters.
- Improve robustness of chapter splitting with font/style analysis.
- Link each CSV entry directly to extracted chapters for downstream NLP tasks.

---

## Usage 

This repository is designed to be easily reproducible and understandable for external evaluators. All steps are documented in code, with detailed comments and logical naming.

---

## Authors

- **Anna Szwarcbart**  
