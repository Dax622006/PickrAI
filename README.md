<div align="center">

# ✨ Pickr

### Stop guessing which AI tool to use. Describe your task and get a ranked answer.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-backend-000000?logo=flask)
![scikit-learn](https://img.shields.io/badge/scikit--learn-NLP-F7931E?logo=scikitlearn&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-database-003B57?logo=sqlite)

![Pickr home page](docs/screenshots/home.png)

**If Pickr helps you, please ⭐ star the repo. It helps others find it.**

</div>

---

## 💡 Why Pickr?
There are too many AI tools and not enough time to try them all. Type what you need, such as *"analyze a CSV of sales and make charts"*, and Pickr ranks the tools in its catalog and **explains why** each one made the list.

## 🚀 Features
- 🎯 **Explainable recommendations:** match score, reasons and a full score breakdown
- 🎙️ **Voice input:** speak your task instead of typing
- 🔐 **Email verification:** 6-digit codes for sign-up and login
- ⚖️ **Side-by-side comparison** of tools
- 🔖 **Saved tools, history and feedback**
- 📊 **Analytics dashboard** and admin area
- 🌗 **Light and dark mode**

![Recommendation results](docs/screenshots/results.png)

## 🧠 How the ranking works
| Factor | Weight | What it measures |
|---|---|---|
| Text similarity | 25% | How closely your task matches the tool (TF-IDF) |
| Capabilities | 25% | Whether the tool can do what you need |
| Task fit | 15% | Known suitability for this kind of task |
| Input and output | 15% | Support for your file types and results |
| Preferences | 10% | Pricing, difficulty and platform |
| Rating | 10% | The tool's rating |

## 🗂️ Tool catalog
![Tool catalog](docs/screenshots/catalog.png)

## ⚡ Quick start
Windows:
```bash
py -m venv venv
.\venv\Scripts\python -m pip install -r requirements.txt
.\venv\Scripts\python database\seed_data.py
.\venv\Scripts\python app.py
```
macOS or Linux:
```bash
python3 -m venv venv
./venv/bin/python -m pip install -r requirements.txt
./venv/bin/python database/seed_data.py
./venv/bin/python app.py
```
Then open http://localhost:5000

## ⚙️ Configuration (optional)
Copy `.env.example` to `.env`. **Never commit `.env`.**

| Setting | Purpose |
|---|---|
| `MAIL_USERNAME`, `MAIL_PASSWORD` | Gmail address and [App Password](https://myaccount.google.com/apppasswords) for codes. Without them, verification is off. |
| `SECRET_KEY` | Keeps users logged in across restarts |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH` | Turns on admin login. Create the hash with `python -m backend.admin_auth` |

## 🧪 Tests
```bash
python -m unittest discover tests
```

## 🏗️ Project structure
| Folder | Contents |
|---|---|
| `ml/` | NLP, ranking and explanations |
| `backend/` | Flask REST API and services ([API docs](backend/README.md)) |
| `database/`, `data/` | SQLite schema, queries and datasets |
| `templates/`, `static/` | Web interface |

## 👥 Team roles
- **Data engineering and database**
- **ML / NLP recommendation engine**
- **Backend API and integration**
- **Frontend UI**

## 📝 Notes
- Voice input works in Chrome, Edge and Safari.
- Recommendation history is visible to all visitors, so don't enter private information.

---

<div align="center">

**Found it useful? ⭐ Star this repo!**

</div>
