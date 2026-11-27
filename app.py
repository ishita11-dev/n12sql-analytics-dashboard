import os
import re
import sqlite3
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from google import genai

# Load API key from .env
load_dotenv()

st.set_page_config(page_title="NL-to-SQL Analytics Assistant", page_icon="📈", layout="wide")
st.title("📈 Natural Language to SQL & Data Analytics Assistant")
st.caption("Ask business questions in plain English — powered by SQLite, Pandas, Read-Only SQL Guardrails & Gemini")

DB_PATH = "sales_analytics.db"

# 1. Initialize Relational SQLite Database with Indian City & INR Sales Data
def init_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            city TEXT NOT NULL,
            segment TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            product_id INTEGER PRIMARY KEY,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit_price_inr REAL NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            order_date TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            total_revenue_inr REAL NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        )
    """)

    # Populate sample records only if empty
    cursor.execute("SELECT COUNT(*) FROM orders")
    if cursor.fetchone()[0] == 0:
        customers_data = [
            (1, "Aarav Mehta", "Mumbai", "Enterprise"),
            (2, "Priya Sharma", "Delhi", "SMB"),
            (3, "Rohan Kapoor", "Bengaluru", "Enterprise"),
            (4, "Ananya Iyer", "Bengaluru", "Consumer"),
            (5, "Vikram Nair", "Mumbai", "SMB"),
            (6, "Sneha Kulkarni", "Pune", "Enterprise"),
            (7, "Kabir Verma", "Delhi", "Consumer"),
            (8, "Meera Joshi", "Mumbai", "Consumer"),
        ]
        products_data = [
            (101, "CloudSync Pro License", "Software", 35000.0),
            (102, "DataVault Analytics Suite", "Software", 65000.0),
            (103, "EdgeNode Gateway X1", "Hardware", 95000.0),
            (104, "SmartSensor Hub", "Hardware", 24000.0),
            (105, "24/7 Priority SLA Plan", "Services", 48000.0),
        ]
        orders_data = [
            (1001, 1, 102, "2026-07-05", 4, 260000.0),
            (1002, 2, 101, "2026-07-14", 3, 105000.0),
            (1003, 3, 103, "2026-07-22", 2, 190000.0),
            (1004, 4, 104, "2026-08-03", 5, 120000.0),
            (1005, 1, 105, "2026-08-11", 3, 144000.0),
            (1006, 5, 101, "2026-08-19", 6, 210000.0),
            (1007, 6, 102, "2026-09-02", 5, 325000.0),
            (1008, 7, 104, "2026-09-15", 4, 96000.0),
            (1009, 3, 105, "2026-09-27", 4, 192000.0),
            (1010, 8, 101, "2026-10-08", 2, 70000.0),
            (1011, 6, 103, "2026-10-18", 3, 285000.0),
            (1012, 1, 102, "2026-10-29", 6, 390000.0),
            (1013, 2, 105, "2026-11-04", 2, 96000.0),
            (1014, 5, 103, "2026-11-12", 1, 95000.0),
            (1015, 3, 102, "2026-11-20", 4, 260000.0),
        ]
        cursor.executemany("INSERT INTO customers VALUES (?, ?, ?, ?)", customers_data)
        cursor.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", products_data)
        cursor.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)", orders_data)
        conn.commit()

    conn.close()

# 2. Extract Live Database Schema for Prompt Grounding
def get_schema_info() -> str:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name, sql FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    conn.close()
    return "\n\n".join(sql for _, sql in tables if sql)

# 3. Read-Only SQL Security Guardrail
def validate_readonly_sql(sql_query: str) -> tuple[bool, str]:
    cleaned = sql_query.strip().rstrip(";").strip()
    upper_sql = cleaned.upper()

    if not (upper_sql.startswith("SELECT") or upper_sql.startswith("WITH")):
        return False, "Blocked: Only read-only SELECT queries are permitted."

    forbidden_keywords = [
        "DROP", "DELETE", "UPDATE", "INSERT", "ALTER",
        "TRUNCATE", "REPLACE", "ATTACH", "DETACH", "PRAGMA"
    ]
    for word in forbidden_keywords:
        if re.search(rf"\b{word}\b", upper_sql):
            return False, f"Security Guardrail Triggered: Forbidden keyword '{word}' detected."

    if ";" in cleaned:
        return False, "Blocked: Multiple chained SQL statements are not allowed."

    return True, cleaned

# 4. Generate SQL from Natural Language using Gemini
def generate_sql_from_question(question: str, schema: str) -> str:
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    prompt = f"""You are an expert SQLite Data Analyst.
Translate the user's business question into a single valid SQLite SELECT query using ONLY the schema below.

Database Schema:
{schema}

Rules:
- Return ONLY raw SQLite SQL code with no markdown fences, backticks, or explanations.
- Use explicit JOINs when combining customers, products, and orders.
- Always alias aggregated columns cleanly (e.g., SUM(o.total_revenue_inr) AS total_revenue_inr).

User Question: {question}"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    raw_sql = response.text.strip()
    raw_sql = re.sub(r"^```(?:sql)?\s*", "", raw_sql, flags=re.IGNORECASE)
    raw_sql = re.sub(r"\s*```$", "", raw_sql)
    return raw_sql.strip()

# 5. Summarize Query Results into Executive Takeaway
def generate_business_insight(question: str, df: pd.DataFrame) -> str:
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    data_preview = df.head(20).to_markdown(index=False)
    prompt = f"""Based strictly on the SQL query results below, write a concise 2-to-3 sentence executive takeaway answering the user's question.
All monetary figures are in Indian Rupees (₹ / INR). Format currency values using ₹ with standard commas (e.g., ₹11,69,000).

Question: {question}

Query Results:
{data_preview}"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return response.text.strip()

# Initialize DB on startup
init_database()
schema_text = get_schema_info()

# Sidebar: Inspect Schema & Sample Questions
with st.sidebar:
    st.subheader("🗄️ Database Schema")
    st.code(schema_text, language="sql")
    st.markdown("**Try asking:**")
    st.markdown("- *What is the total revenue by city?*")
    st.markdown("- *Which product category generated the highest revenue?*")
    st.markdown("- *Show monthly revenue trends in 2026.*")
    st.markdown("- *Who are the top 3 customers by total spend?*")

# Main Query Interface
user_query = st.text_input(
    "Ask a question about your sales, customers, or products:",
    placeholder="e.g., What is the total revenue by city?"
)

if st.button("Run Analysis", type="primary"):
    if not os.getenv("GEMINI_API_KEY"):
        st.error("Missing GEMINI_API_KEY! Please save it inside your .env file.")
    elif not user_query.strip():
        st.warning("Please enter a business question first.")
    else:
        with st.spinner("Translating question to SQL and analyzing data..."):
            try:
                generated_sql = generate_sql_from_question(user_query.strip(), schema_text)
                is_safe, result_or_error = validate_readonly_sql(generated_sql)

                if not is_safe:
                    st.error(result_or_error)
                    st.code(generated_sql, language="sql")
                else:
                    conn = sqlite3.connect(DB_PATH)
                    df_results = pd.read_sql_query(result_or_error, conn)
                    conn.close()

                    st.subheader("🔍 Generated SQL Query")
                    st.code(result_or_error, language="sql")

                    if df_results.empty:
                        st.info("The query ran successfully but returned zero matching rows.")
                    else:
                        insight = generate_business_insight(user_query.strip(), df_results)
                        st.success(f"**Executive Insight:** {insight}")

                        col1, col2 = st.columns([1, 1])
                        with col1:
                            st.subheader("📋 Query Results")
                            st.dataframe(df_results, use_container_width=True)

                        with col2:
                            st.subheader("📊 Visual Breakdown")
                            numeric_cols = df_results.select_dtypes(include=["number"]).columns.tolist()
                            non_numeric_cols = [c for c in df_results.columns if c not in numeric_cols]

                            if len(numeric_cols) >= 1 and len(non_numeric_cols) >= 1 and len(df_results) > 1:
                                chart_df = df_results.set_index(non_numeric_cols[0])[numeric_cols[0]]
                                if "date" in non_numeric_cols[0].lower() or "month" in non_numeric_cols[0].lower():
                                    st.line_chart(chart_df)
                                else:
                                    st.bar_chart(chart_df)
                            else:
                                st.info("Chart renders automatically when results contain a category/date column and a numeric metric.")
            except Exception as e:
                st.error(f"Query execution error: {e}")