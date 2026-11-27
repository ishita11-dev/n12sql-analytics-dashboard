# 📈 Natural Language to SQL & Data Analytics Assistant

An interactive business intelligence web application that translates natural-language questions into validated read-only SQLite queries, executes relational joins via Pandas, generates visual charts, and produces executive summaries.

## 🏗️ Architecture & Workflow

    Business Question ──▶ [Gemini NL-to-SQL Translator] (Schema-Grounded)
                                   │
                                   ▼
                      [Read-Only SQL Security Guardrail] (Blocks DROP/DELETE/UPDATE)
                                   │
                                   ▼
                      [SQLite Execution + Pandas DataFrame]
                                   │
                                   ▼
               Auto Bar/Line Chart + AI Executive Insight

## 🛠️ Tech Stack
- **Language:** Python 3.11
- **Database & Analytics:** SQLite3, Pandas
- **LLM Engine:** Google Gemini (`google-genai` / `gemini-3.5-flash-lite`)
- **Frontend & Visualization:** Streamlit

## 🛡️ Key Engineering Features
- **Schema-Grounded Text-to-SQL:** Dynamically inspects live `sqlite_master` table definitions (`customers`, `products`, `orders`) to generate multi-table `JOIN` and aggregation queries.
- **Read-Only SQL Guardrail:** Validates every generated query with regex boundary checks to block mutating statements (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `PRAGMA`) and chained statements before execution.
- **Automated Visual & Narrative Reporting:** Renders dynamic bar/line charts alongside a concise executive takeaway grounded strictly in query results.

## 🚀 Run Locally
1. Install dependencies: `pip install -r requirements.txt`
2. Create a `.env` file in the root directory containing `GEMINI_API_KEY=your_key`
3. Launch the app: `streamlit run app.py`
