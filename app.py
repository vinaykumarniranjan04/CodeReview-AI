
import json

from flask import Flask, render_template, request, jsonify, redirect, url_for

from analyzer import analyze_code
from ai_analyzer import analyze_with_ai
from db import create_table, get_connection, generate_analysis_id


app = Flask(__name__)

# Maximum incoming request size: 100 KB
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024

@app.errorhandler(413)
def request_too_large(error):
    return jsonify({
        "status": "error",
        "message": "Code size is too large. Please submit code smaller than 100 KB."
    }), 413

# Initialize database and migrations
create_table()


# ==================================
# HELPER FUNCTIONS
# ==================================

def get_quality_label(score):

    if score >= 85:
        return "Excellent"

    elif score >= 70:
        return "Good"

    elif score >= 50:
        return "Needs Improvement"

    return "Poor"


def calculate_ai_score(quality):

    readability = quality.get("readability", 0)
    maintainability = quality.get("maintainability", 0)
    python_practices = quality.get("python_practices", 0)

    score = (
        readability * 0.35
        + maintainability * 0.35
        + python_practices * 0.30
    )

    return round(score, 1)


def parse_json_field(value, default=None):

    if default is None:
        default = {}

    if not value:
        return default

    try:
        return json.loads(value)

    except (TypeError, json.JSONDecodeError):
        return default


# ==================================
# HOME
# ==================================

@app.route("/")
def home():
    return render_template("index.html")


# ==================================
# ANALYZE CODE
# ==================================

@app.route("/analyze", methods=["POST"])
def analyze():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "status": "error",
            "message": "Invalid request. Please send code as a JSON object."
        }), 400

    code = data.get("code", "")

    if not isinstance(code, str) or not code.strip():

        return jsonify({
            "status": "error",
            "message": "Please enter Python code."
        }), 400

    # STEP 1: STATIC ANALYSIS

    result = analyze_code(code)

    if result["status"] != "success":
        return jsonify(result)

    static_score = result["quality_score"]

    # STEP 2: AI ANALYSIS
    # Pass static findings to Gemini to avoid duplicate findings.

    ai_result = analyze_with_ai(code, result)

    if ai_result["success"]:

        ai_review = ai_result["review"]
        ai_status = "success"

        # STEP 3: CALCULATE AI QUALITY SCORE

        ai_score = calculate_ai_score(
            ai_review["quality"]
        )

        # STEP 4: CALCULATE OVERALL SCORE

        overall_score = round(
            (static_score * 0.75) + (ai_score * 0.25),
            1
        )

        overall_quality = get_quality_label(overall_score)

        score_mode = "combined"

    else:

        ai_review = None
        ai_status = "failed"

        # Keep static score available.
        # Do not present it as a combined score.

        ai_score = None
        overall_score = None
        overall_quality = "AI Review Unavailable"

        score_mode = "static_only"

    # STEP 5: SAVE RESULTS IN SQLITE

    conn = get_connection()

    try:

        analysis_id = generate_analysis_id(conn)

        ai_review_json = (
            json.dumps(ai_review)
            if ai_review is not None
            else None
        )

        conn.execute("""
            INSERT INTO analysis_history
            (
                analysis_id,
                code,

                quality_score,
                quality,

                static_quality_score,
                ai_quality_score,
                overall_quality_score,
                overall_quality,
                score_mode,

                total_issues,
                time_complexity,
                space_complexity,

                issues,
                ai_review,
                ai_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            analysis_id,
            code,

            static_score,
            result["quality"],

            static_score,
            ai_score,
            overall_score,
            overall_quality,
            score_mode,

            len(result["issues"]),
            result["complexity"]["time"],
            result["complexity"]["space"],

            json.dumps(result["issues"]),
            ai_review_json,
            ai_status
        ))

        conn.commit()

        result["analysis_id"] = analysis_id

    finally:
        conn.close()

    # STEP 6: RETURN COMPLETE ANALYSIS

    result["ai_review"] = ai_review
    result["ai_status"] = ai_status

    result["static_quality_score"] = static_score
    result["ai_quality_score"] = ai_score

    result["overall_quality_score"] = overall_score
    result["overall_quality"] = overall_quality

    result["score_mode"] = score_mode

    result["ai_issue_count"] = (
        len(ai_review.get("additional_issues", []))
        if ai_review else 0
    )

    result["combined_issue_count"] = (
        len(result["issues"]) + result["ai_issue_count"]
    )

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

            static_quality_score,
            ai_quality_score,
            overall_quality_score,
            overall_quality,
            score_mode,

            total_issues,
            time_complexity,
            space_complexity,
            ai_status,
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

        record["issues"] = parse_json_field(
            record.get("issues"),
            []
        )

        if not isinstance(record["issues"], list):
            record["issues"] = []

        record["ai_review"] = parse_json_field(
            record.get("ai_review"),
            None
        )

        if not isinstance(record["ai_review"], dict):
            record["ai_review"] = None

        # Count static findings

        record["high_count"] = sum(
            1 for issue in record["issues"]
            if isinstance(issue, dict)
            and issue.get("severity") == "High"
        )

        record["medium_count"] = sum(
            1 for issue in record["issues"]
            if isinstance(issue, dict)
            and issue.get("severity") == "Medium"
        )

        record["low_count"] = sum(
            1 for issue in record["issues"]
            if isinstance(issue, dict)
            and issue.get("severity") == "Low"
        )

        # Use combined score when available.
        # Older records and AI-failed records use static score.

        display_score = record.get("overall_quality_score")

        if display_score is None:
            display_score = record.get("static_quality_score")

        if display_score is None:
            display_score = record.get("quality_score")

        record["display_quality_score"] = display_score

        if display_score is not None:
            score_sum += display_score

        total_issues += record.get("total_issues") or 0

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

    record["issues"] = parse_json_field(
        record.get("issues"),
        []
    )

    if not isinstance(record["issues"], list):
        record["issues"] = []

    record["ai_review"] = parse_json_field(
        record.get("ai_review"),
        None
    )

    if not isinstance(record["ai_review"], dict):
        record["ai_review"] = None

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
    app.run(debug=False)
