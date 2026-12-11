
import json

from flask import Flask, render_template, request, jsonify, redirect, url_for

from analyzer import analyze_code
from db import create_table, get_connection, generate_analysis_id


app = Flask(__name__)

# Initialize database and migrate older records
create_table()


@app.route("/")
def home():
    return render_template("index.html")


# ==================================
# ANALYZE CODE
# ==================================

@app.route("/analyze", methods=["POST"])
def analyze():

    data = request.get_json(silent=True) or {}
    code = data.get("code", "")

    result = analyze_code(code)

    # Save only successful analyses
    if result["status"] == "success":

        conn = get_connection()

        analysis_id = generate_analysis_id(conn)

        conn.execute("""
            INSERT INTO analysis_history
            (
                analysis_id,
                code,
                quality_score,
                quality,
                total_issues,
                time_complexity,
                space_complexity,
                issues
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            analysis_id,
            code,
            result["quality_score"],
            result["quality"],
            len(result["issues"]),
            result["complexity"]["time"],
            result["complexity"]["space"],
            json.dumps(result["issues"])
        ))

        conn.commit()
        conn.close()

        result["analysis_id"] = analysis_id

    return jsonify(result)


# ==================================
# RECENT ANALYSES API
# ==================================

@app.route("/recent-analyses")
def recent_analyses():

    conn = get_connection()

    records = conn.execute("""
        SELECT
            id,
            analysis_id,
            quality_score,
            quality,
            total_issues,
            time_complexity,
            space_complexity,
            created_at
        FROM analysis_history
        ORDER BY id DESC
        LIMIT 5
    """).fetchall()

    conn.close()

    analyses = [dict(record) for record in records]

    return jsonify({
        "status": "success",
        "analyses": analyses
    })


# ==================================
# ANALYSIS HISTORY
# ==================================

@app.route("/history")
def history():

    conn = get_connection()

    rows = conn.execute("""
        SELECT *
        FROM analysis_history
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    records = []
    total_issues = 0
    score_sum = 0

    for row in rows:

        record = dict(row)

        # Convert saved JSON issues into Python objects
        try:
            issues = json.loads(record.get("issues") or "[]")
        except (TypeError, json.JSONDecodeError):
            issues = []

        if not isinstance(issues, list):
            issues = []

        record["issues"] = issues

        # Count issue severity
        record["high_count"] = sum(
            1 for issue in issues
            if issue.get("severity") == "High"
        )

        record["medium_count"] = sum(
            1 for issue in issues
            if issue.get("severity") == "Medium"
        )

        record["low_count"] = sum(
            1 for issue in issues
            if issue.get("severity") == "Low"
        )

        total_issues += record.get("total_issues") or 0
        score_sum += record.get("quality_score") or 0

        records.append(record)

    total_analyses = len(records)

    average_score = (
        round(score_sum / total_analyses)
        if total_analyses else 0
    )

    return render_template(
        "history.html",
        records=records,
        total_analyses=total_analyses,
        average_score=average_score,
        total_issues=total_issues
    )


# ==================================
# HISTORY DETAIL
# ==================================

@app.route("/history/<int:analysis_id>")
def history_detail(analysis_id):

    conn = get_connection()

    row = conn.execute("""
        SELECT *
        FROM analysis_history
        WHERE id = ?
    """, (analysis_id,)).fetchone()

    conn.close()

    if row is None:
        return "Analysis not found", 404

    record = dict(row)

    try:
        record["issues"] = json.loads(record.get("issues") or "[]")
    except (TypeError, json.JSONDecodeError):
        record["issues"] = []

    if not isinstance(record["issues"], list):
        record["issues"] = []

    # Split code into lines for the line-number display
    code_lines = record.get("code", "").splitlines()

    return render_template(
        "history_detail.html",
        record=record,
        code_lines=code_lines
    )


# ==================================
# DELETE SINGLE HISTORY
# ==================================

@app.route("/delete-history/<int:analysis_id>", methods=["POST"])
def delete_history(analysis_id):

    conn = get_connection()

    conn.execute("""
        DELETE FROM analysis_history
        WHERE id = ?
    """, (analysis_id,))

    conn.commit()
    conn.close()

    return redirect(url_for("history"), code=303)


# ==================================
# CLEAR ALL HISTORY
# ==================================

@app.route("/clear-history", methods=["POST"])
def clear_history():

    conn = get_connection()

    conn.execute("""
        DELETE FROM analysis_history
    """)

    conn.commit()
    conn.close()

    return redirect(url_for("history"), code=303)


if __name__ == "__main__":
    app.run(debug=True)
