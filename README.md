# Pluxee Merchant Directory (`pluxee-merchant-directory`)

A static, responsive merchant directory web app ready for **GitHub Pages**, powered by compact dictionary-encoded JSON (`data/directory.json` & `data/online.json`) and a standalone Python Excel-to-JSON builder (`parser/excel_to_json.py`).

## Repository Structure

```text
pluxee-merchant-directory/
├── index.html                        # Responsive web app (mobile, tablet, desktop + light/dark mode)
├── .nojekyll                         # Disables Jekyll processing on GitHub Pages
├── .gitignore                        # Ignores Python caches, raw Excel files, temp/OS artifacts
├── .github/workflows/deploy-pages.yml # GitHub Actions Pages deployment workflow
├── assets/
│   ├── app.js                        # Client-side search, cascading State->City->Pincode->Area facets, pagination
│   └── styles.css                    # Responsive bento card grid + animated collapsible filter bar
├── data/
│   ├── directory.json                # Compact packed-tuple JSON (~1.89 MB gzipped over CDN)
│   └── online.json                   # Online Pluxee merchant brands JSON
└── parser/
    ├── excel_to_json.py              # Standalone Excel (.xlsb/.xlsx) -> JSON parser
    ├── pincode_state_map.py          # Static O(1) India Post pincode-to-state normalization template
    ├── test_parser.py                # Automated parser & pincode mapping tests
    └── requirements.txt              # Python dependencies (pyxlsb, openpyxl)
```

## Updating Monthly Data from Excel

```powershell
pip install -r parser/requirements.txt
python parser/excel_to_json.py --input "..\Meal Pass Directory Nov'26.xlsb"
git add data/directory.json data/online.json
git commit -m "chore(data): refresh Pluxee directory dataset"
git push
```

## Local Preview

```powershell
python -m http.server 8090
```
Open `http://127.0.0.1:8090/`.

## Deploying to GitHub Pages

1. Push this repository (`pluxee-merchant-directory`) to GitHub on branch `main`.
2. In your GitHub repository: **Settings -> Pages**:
   - Either choose **Source: GitHub Actions** (uses `.github/workflows/deploy-pages.yml`), **or**
   - Choose **Deploy from a branch -> `main` -> `/ (root)`**.
3. Your live site will publish at `https://<your-username>.github.io/pluxee-merchant-directory/`.
