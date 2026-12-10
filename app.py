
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

        # Generate a unique public Analysis ID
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

        # Send the ID back to the frontend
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

    records = conn.execute("""
        SELECT *
        FROM analysis_history
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "history.html",
        records=records
    )


# ==================================
# HISTORY DETAIL
# ==================================

@app.route("/history/<int:analysis_id>")
def history_detail(analysis_id):

    conn = get_connection()

    record = conn.execute("""
        SELECT *
        FROM analysis_history
        WHERE id = ?
    """, (analysis_id,)).fetchone()

    conn.close()

    if record is None:
        return "Analysis not found", 404

    record = dict(record)
    record["issues"] = json.loads(record["issues"] or "[]")

    return render_template(
        "history_detail.html",
        record=record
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

    return redirect(url_for("history"))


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

    return redirect(url_for("history"))


if __name__ == "__main__":
    app.run(debug=True)
