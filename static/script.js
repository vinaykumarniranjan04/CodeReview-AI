let editor = null;

const analyzeBtn = document.getElementById("analyzeBtn");
const message = document.getElementById("message");
const resultBox = document.getElementById("resultBox");

let severityChart = null;
let structureChart = null;


// ==================================
// INITIALIZE MONACO EDITOR
// ==================================

require.config({
    paths: {
        vs: "https://cdn.jsdelivr.net/npm/monaco-editor@0.52.2/min/vs"
    }
});

analyzeBtn.disabled = true;

require(["vs/editor/editor.main"], function () {

    editor = monaco.editor.create(
        document.getElementById("codeEditor"),
        {
            value: [
                "# Welcome to CodeReview AI",
                "# Write or paste your Python code here.",
                "",
                "def calculate_sum(a, b):",
                "    result = a + b",
                "    return result",
                "",
                "print(calculate_sum(10, 20))"
            ].join("\n"),

            language: "python",
            theme: "vs-dark",
            automaticLayout: true,
            fontSize: 13,
            fontFamily: "Consolas, monospace",
            lineNumbers: "on",

            minimap: {
                enabled: false
            },

            tabSize: 4,
            insertSpaces: true,
            autoIndent: "full",
            wordWrap: "on",
            scrollBeyondLastLine: false,
            suggestOnTriggerCharacters: true,
            quickSuggestions: true,
            formatOnPaste: true,
            formatOnType: true,

            bracketPairColorization: {
                enabled: true
            },

            guides: {
                indentation: true,
                bracketPairs: true
            },

            padding: {
                top: 10,
                bottom: 10
            },

            scrollbar: {
                verticalScrollbarSize: 8,
                horizontalScrollbarSize: 8
            }
        }
    );

    analyzeBtn.disabled = false;
});


// ==================================
// HELPER FUNCTIONS
// ==================================

function showMessage(text, color) {
    message.textContent = text;
    message.style.color = color;
}


function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => {
        const entities = {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        };

        return entities[character];
    });
}


function formatAnalysisDate(dateValue) {

    if (!dateValue) return "Date unavailable";

    const date = new Date(
        dateValue.replace(" ", "T") + "Z"
    );

    if (isNaN(date.getTime())) {
        return dateValue;
    }

    return date.toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit"
    });
}


// ==================================
// RECENT ANALYSIS CARDS
// ==================================

async function loadRecentAnalyses() {

    const container =
        document.getElementById("recentAnalysisList");

    if (!container) return;

    try {

        const response = await fetch("/recent-analyses");

        if (!response.ok) {
            throw new Error("Unable to fetch recent analyses.");
        }

        const data = await response.json();

        if (
            data.status !== "success" ||
            !Array.isArray(data.analyses) ||
            data.analyses.length === 0
        ) {

            container.innerHTML = `
                <div class="recent-empty-state">
                    <span class="recent-empty-icon">⌁</span>
                    <strong>No analyses yet</strong>
                    <p>Analyze your first Python program to see it here.</p>
                </div>
            `;

            return;
        }

        container.innerHTML = "";

        data.analyses.forEach(item => {

            const card = document.createElement("a");

            card.className = "recent-analysis-card";
            card.href = `/history/${encodeURIComponent(item.id)}`;

            const score = Number(
                item.overall_quality_score ??
                item.static_quality_score ??
                item.quality_score
            ) || 0;

            const qualityLabel =
                item.overall_quality ||
                item.quality ||
                "Not Available";
            const issueCount = Number(item.total_issues) || 0;

            card.innerHTML = `
                <div class="recent-card-top">
                    <span class="analysis-id">
                        ${escapeHTML(item.analysis_id || "N/A")}
                    </span>

                    <span class="recent-score">
                        ${score}/100
                    </span>
                </div>

                <div class="recent-card-quality">
                   ${escapeHTML(qualityLabel)}
                </div>

                <div class="recent-card-details">
                    <span class="recent-issues">
                        ◈ ${issueCount} Issues
                    </span>

                    <span class="recent-time">
                        Time: ${escapeHTML(item.time_complexity || "Unknown")}
                    </span>
                </div>

                <div class="recent-card-space">
                    Space: ${escapeHTML(item.space_complexity || "Unknown")}
                </div>

                <div class="recent-card-date">
                    ${escapeHTML(formatAnalysisDate(item.created_at))}
                </div>
            `;

            container.appendChild(card);
        });

    } catch (error) {

        console.error("Recent Analysis Error:", error);

        container.innerHTML = `
            <div class="recent-empty-state">
                Unable to load recent analyses.
            </div>
        `;
    }
}


// ==================================
// QUALITY SCORE
// ==================================

function updateQualityScore(score, quality) {

    const scoreCircle =
        document.getElementById("scoreCircle");

    const scoreValue =
        document.getElementById("scoreValue");

    const scoreLabel =
        document.getElementById("scoreLabel");

    let scoreColor;

    if (score >= 85) {
        scoreColor = "#22C55E";
        scoreLabel.textContent = "Excellent";
    }
    else if (score >= 70) {
        scoreColor = "#38BDF8";
        scoreLabel.textContent = "Good";
    }
    else if (score >= 50) {
        scoreColor = "#F59E0B";
        scoreLabel.textContent = "Needs Improvement";
    }
    else {
        scoreColor = "#EF4444";
        scoreLabel.textContent = "Poor";
    }

    if (quality) {
        scoreLabel.textContent = quality;
    }

    const targetScore = Math.max(
        0,
        Math.min(100, Number(score) || 0)
    );

    scoreValue.textContent = targetScore;

    scoreCircle.style.background =
        `conic-gradient(${scoreColor} 0deg, #29354B 0deg)`;

    requestAnimationFrame(() => {

        scoreCircle.style.background =
            `conic-gradient(
                ${scoreColor} ${targetScore * 3.6}deg,
                #29354B ${targetScore * 3.6}deg
            )`;

    });
}


// ==================================
// COMPLEXITY CARDS
// ==================================

function updateComplexity(data) {

    document.getElementById("timeComplexity").textContent =
        data.complexity?.time || "Unknown";

    document.getElementById("spaceComplexity").textContent =
        data.complexity?.space || "Unknown";
}


// ==================================
// ISSUE SEVERITY CHART
// ==================================

function updateSeverityChart(high, medium, low) {

    const canvas =
        document.getElementById("severityChart");

    if (severityChart) {
        severityChart.destroy();
    }

    severityChart = new Chart(canvas, {

        type: "doughnut",

        data: {
            labels: ["High", "Medium", "Low"],

            datasets: [{
                data: [high, medium, low],

                backgroundColor: [
                    "#EF4444",
                    "#F59E0B",
                    "#22C55E"
                ],

                borderColor: "#151E32",
                borderWidth: 3,
                hoverOffset: 8
            }]
        },

        options: {

            responsive: true,
            maintainAspectRatio: false,
            cutout: "68%",

            animation: {
                animateRotate: true,
                animateScale: true,
                duration: 900,
                easing: "easeOutQuart"
            },

            plugins: {

                legend: {
                    position: "bottom",

                    labels: {
                        color: "#CBD5E1",
                        padding: 15,
                        usePointStyle: true,
                        pointStyle: "circle",

                        font: {
                            size: 11
                        }
                    }
                },

                tooltip: {
                    enabled: true
                }
            }
        }
    });
}


// ==================================
// CODE STRUCTURE CHART
// ==================================

function updateStructureChart(metrics) {

    const canvas =
        document.getElementById("structureChart");

    if (structureChart) {
        structureChart.destroy();
    }

    structureChart = new Chart(canvas, {

        type: "bar",

        data: {

            labels: [
                "Functions",
                "Classes",
                "Loops",
                "Conditions"
            ],

            datasets: [{

                label: "Code Structure",

                data: [
                    metrics.functions || 0,
                    metrics.classes || 0,
                    metrics.loops || 0,
                    metrics.conditions || 0
                ],

                backgroundColor: [
                    "#38BDF8",
                    "#A78BFA",
                    "#2DD4BF",
                    "#F59E0B"
                ],

                borderRadius: 6,
                borderSkipped: false,
                maxBarThickness: 38
            }]
        },

        options: {

            responsive: true,
            maintainAspectRatio: false,

            animation: {
                duration: 900,
                easing: "easeOutQuart"
            },

            scales: {

                x: {
                    ticks: {
                        color: "#94A3B8",
                        font: { size: 10 }
                    },

                    grid: { display: false },
                    border: { display: false }
                },

                y: {
                    beginAtZero: true,

                    ticks: {
                        color: "#94A3B8",
                        precision: 0,
                        stepSize: 1,
                        font: { size: 10 }
                    },

                    grid: {
                        color: "rgba(148, 163, 184, 0.10)"
                    },

                    border: { display: false }
                }
            },

            plugins: {
                legend: { display: false },
                tooltip: { enabled: true }
            }
        }
    });
}


// ==================================
// GET ORIGINAL CODE AROUND ISSUE LINE
// ==================================

function getOriginalCode(issue) {

    if (!editor || !issue.line) return "";

    const lines = editor.getValue().split("\n");
    const lineNumber = Number(issue.line);

    if (
        !Number.isInteger(lineNumber) ||
        lineNumber < 1 ||
        lineNumber > lines.length
    ) {
        return "";
    }

    const start = Math.max(0, lineNumber - 2);
    const end = Math.min(lines.length, lineNumber + 1);

    return lines
        .slice(start, end)
        .map((line, index) => {
            return `${start + index + 1} | ${line}`;
        })
        .join("\n");
}


// ==================================
// SUGGESTED IMPROVEMENTS
// ==================================

function getSuggestion(issue) {

    const title = String(issue.issue || "").toLowerCase();
    const description = String(issue.description || "").toLowerCase();

    const combined = title + " " + description;

    // Mutable default argument
    if (
        combined.includes("mutable") &&
        (combined.includes("default") || combined.includes("argument"))
    ) {
        return {
            title: "Use None as the default value",

            explanation:
                "Mutable default objects such as lists and dictionaries are created once when the function is defined. Multiple calls can unintentionally share the same object.",

            code:
                `def add_item(item, items=None):
    if items is None:
        items = []

    items.append(item)
    return items`,

            reason:
                "Using None and creating a new list inside the function avoids sharing the same default list between calls."
        };
    }


    // eval / exec
    if (
        combined.includes("eval") ||
        combined.includes("exec")
    ) {
        return {
            title: "Avoid dynamic code execution",

            explanation:
                "eval() and exec() can execute dynamically supplied Python code. Using them with untrusted input can create serious security risks.",

            code:
                `# Instead of eval(user_input)
# Validate input and use explicit operations.

allowed_operations = {
    "add": lambda a, b: a + b,
    "subtract": lambda a, b: a - b
}`,

            reason:
                "Explicit operations restrict what the program can do and make the code easier to validate."
        };
    }


    // Bare except
    if (
        combined.includes("bare except") ||
        combined.includes("except clause") ||
        combined.includes("except:")
    ) {
        return {
            title: "Catch a specific exception",

            explanation:
                "A bare except clause can catch unexpected exceptions, including errors that should not be silently handled.",

            code:
                `try:
    result = 10 / 2

except ZeroDivisionError:
    print("Cannot divide by zero")`,

            reason:
                "Handling a specific exception makes error handling more predictable and easier to debug."
        };
    }


    // is comparison
    if (
        combined.includes(" is ") ||
        combined.includes("is not") ||
        combined.includes("identity comparison")
    ) {
        return {
            title: "Use equality comparison for values",

            explanation:
                "The is operator checks whether two references point to the same object. It should not normally be used to compare ordinary values.",

            code:
                `# Value comparison
if value == 10:
    print("Value matched")

# Identity comparison with None
if value is None:
    print("No value")`,

            reason:
                "Use == for value equality and is None for checking whether a variable is None."
        };
    }


    // Division by zero
    if (
        combined.includes("division by zero") ||
        combined.includes("zero division") ||
        combined.includes("modulo by zero")
    ) {
        return {
            title: "Validate the divisor",

            explanation:
                "A zero divisor causes a runtime ZeroDivisionError for division, floor division, and modulo operations.",

            code:
                `if divisor != 0:
    result = number / divisor
else:
    print("Divisor cannot be zero")`,

            reason:
                "Checking the divisor before the operation prevents this common runtime error."
        };
    }


    // Too many parameters
    if (
        combined.includes("parameter") ||
        combined.includes("argument")
    ) {
        return {
            title: "Simplify the function parameters",

            explanation:
                "Functions with too many parameters can become harder to understand, call, and maintain.",

            code:
                `def create_user(name, email, age):
    return {
        "name": name,
        "email": email,
        "age": age
    }`,

            reason:
                "For larger groups of related values, consider passing a structured object or dictionary instead of many separate arguments."
        };
    }


    // Empty function
    if (
        combined.includes("empty function") ||
        combined.includes("empty body")
    ) {
        return {
            title: "Implement the function or mark it intentionally",

            explanation:
                "An empty function may indicate unfinished implementation or missing logic.",

            code:
                `def calculate_total(values):
    total = sum(values)
    return total`,

            reason:
                "Implement the intended behavior. If the function is intentionally a placeholder, document that clearly."
        };
    }


    // Unreachable code
    if (
        combined.includes("unreachable") ||
        combined.includes("after return")
    ) {
        return {
            title: "Move logic before the return statement",

            explanation:
                "Statements after an unconditional return or raise in the same block cannot be reached during normal execution.",

            code:
                `def calculate(value):
    result = value * 2
    print(result)
    return result`,

            reason:
                "Place required operations before the return statement so they can execute."
        };
    }


    // Unused variable
    if (combined.includes("unused variable")) {
        return {
            title: "Remove or use the variable",

            explanation:
                "A variable that is assigned but never read can make code harder to understand and may indicate incomplete logic.",

            code:
                `def calculate(value):
    result = value * 2
    return result`,

            reason:
                "Remove unnecessary variables or use them where they are required. Check the surrounding scope before deleting anything."
        };
    }


    // Long line
    if (
        combined.includes("long line") ||
        combined.includes("line exceeds")
    ) {
        return {
            title: "Break the statement into readable lines",

            explanation:
                "Very long lines can make code difficult to read and review.",

            code:
                `total = (
    first_value
    + second_value
    + third_value
)`,

            reason:
                "Breaking complex expressions into multiple lines can improve readability."
        };
    }


    // Long function
    if (
        combined.includes("long function") ||
        combined.includes("function length")
    ) {
        return {
            title: "Split the function into smaller functions",

            explanation:
                "Large functions often combine multiple responsibilities, making testing and maintenance more difficult.",

            code:
                `def validate_user(user):
    return user is not None

def save_user(user):
    # Save validated user
    pass

def process_user(user):
    if validate_user(user):
        save_user(user)`,

            reason:
                "Smaller functions with clear responsibilities are easier to test and maintain. Adapt the example to your actual program."
        };
    }


    // Print statement
    if (combined.includes("print statement")) {
        return {
            title: "Use logging where appropriate",

            explanation:
                "Print statements are useful for simple output and debugging, but application code often benefits from structured logging.",

            code:
                `import logging

logging.basicConfig(level=logging.INFO)

logging.info("Process completed")`,

            reason:
                "Logging supports severity levels and can be configured for different environments."
        };
    }


    // Duplicate code
    if (combined.includes("duplicate")) {
        return {
            title: "Extract repeated logic into a function",

            explanation:
                "Repeated code can make future changes harder because the same logic may need to be updated in multiple places.",

            code:
                `def calculate_tax(amount, rate):
    return amount * rate

tax_one = calculate_tax(1000, 0.1)
tax_two = calculate_tax(2000, 0.1)`,

            reason:
                "Reusable functions reduce repetition. Review the repeated sections before refactoring."
        };
    }


    // Generic fallback
    return {
        title: "Review and simplify this section",

        explanation:
            "The analyzer detected a potential code quality issue. The exact correction depends on the surrounding program logic.",

        code: "",

        reason:
            "Read the issue description, inspect the highlighted line, and choose a correction that preserves the intended behavior."
    };
}


// ==================================
// CREATE CODE BLOCK HTML
// ==================================

function createCodeBlock(label, code, suggested = false) {

    if (!code) return "";

    const encodedCode = encodeURIComponent(code);

    return `
        <div class="finding-code-block ${suggested ? "suggested" : ""}">

            <div class="finding-code-label">
                <span>${escapeHTML(label)}</span>

                <button
                    type="button"
                    class="copy-code-btn"
                    data-copy="${escapeHTML(encodedCode)}">
                    Copy code
                </button>
            </div>

            <pre><code>${escapeHTML(code)}</code></pre>

        </div>
    `;
}


// ==================================
// CREATE INDIVIDUAL FINDING CARD
// ==================================

function createFindingCard(issue, index) {

    const severity = ["High", "Medium", "Low"].includes(issue.severity)
        ? issue.severity
        : "Low";

    const severityClass = severity.toLowerCase();

    const title = issue.issue || "Code quality issue";
    const description = issue.description || "No additional description available.";
    const line = issue.line || "Not specified";

    const originalCode = getOriginalCode(issue);
    const suggestion = getSuggestion(issue);

    const originalCodeHTML = originalCode
        ? createCodeBlock("Original code · Nearby lines", originalCode)
        : "";

    const suggestedCodeHTML = suggestion.code
        ? createCodeBlock("Suggested code · Example", suggestion.code, true)
        : "";

    return `
        <article class="finding-card" data-severity="${severity}">

            <div class="finding-card-header">

                <div class="finding-card-main">

                    <div class="finding-card-title">
                        ${escapeHTML(title)}
                    </div>

                    <div class="finding-card-meta">
                        <span class="severity-badge ${severityClass}">
                            ${severity} Severity
                        </span>

                        <span class="finding-line">
                            Line ${escapeHTML(line)}
                        </span>
                    </div>

                </div>

            </div>

            <p class="finding-description">
                ${escapeHTML(description)}
            </p>

            <details class="finding-details">

                <summary>
                    View explanation and suggested improvement
                </summary>

                <div class="finding-detail-content">

                    <div>
                        <h4>Why this matters</h4>
                        <p>${escapeHTML(description)}</p>
                    </div>

                    ${originalCodeHTML}

                    <div class="improvement-note">
                        <h4>Suggested improvement</h4>
                        <p>${escapeHTML(suggestion.title)}</p>
                        <p>${escapeHTML(suggestion.explanation)}</p>
                    </div>

                    ${suggestedCodeHTML}

                    <div>
                        <h4>Why this is better</h4>
                        <p>${escapeHTML(suggestion.reason)}</p>
                    </div>

                </div>

            </details>

        </article>
    `;
}


function renderAIReview(data) {

    if (data.ai_status !== "success" || !data.ai_review) {
        return `
            <section class="ai-review-section">

                <div class="ai-review-header">
                    <div>
                        <h3>AI Code Review</h3>
                        <p>AI-powered code explanation and suggestions</p>
                    </div>
                    <span class="ai-review-badge">Gemini AI</span>
                </div>

                <div class="ai-review-error">
                    AI review is currently unavailable.
                    Your static analysis was completed successfully.
                </div>

            </section>
        `;
    }

    const review = data.ai_review;

    const strengths = Array.isArray(review.strengths)
        ? review.strengths
        : [];

    const aiIssues = Array.isArray(review.additional_issues)
        ? review.additional_issues
        : [];

    const recommendations = Array.isArray(review.recommendations)
        ? review.recommendations
        : [];

    const bestPractices = Array.isArray(review.best_practices)
        ? review.best_practices
        : [];

    const quality = review.quality || {};

    const staticScore = data.static_quality_score ?? data.quality_score;
    const aiScore = data.ai_quality_score;
    const overallScore = data.overall_quality_score;

    function scoreCard(label, score) {

        const displayScore = score === null || score === undefined
            ? "Unavailable"
            : `${escapeHTML(score)}/100`;

        return `
            <div class="ai-score-card">
                <span>${label}</span>
                <strong>${displayScore}</strong>
            </div>
        `;
    }

    const strengthsHTML = strengths.length
        ? strengths.map(item => `
            <li>${escapeHTML(item)}</li>
        `).join("")
        : "<li>No strengths identified.</li>";

    const bestPracticesHTML = bestPractices.length
        ? bestPractices.map(item => `
            <li>${escapeHTML(item)}</li>
        `).join("")
        : "<li>No additional best practices suggested.</li>";

    const aiIssuesHTML = aiIssues.length
        ? aiIssues.map(issue => {

            const severity = ["High", "Medium", "Low"].includes(issue.severity)
                ? issue.severity
                : "Low";

            return `
                <article class="ai-issue-card">

                    <div class="ai-issue-heading">
                        <strong>${escapeHTML(issue.title || "AI finding")}</strong>

                        <span class="severity-badge ${severity.toLowerCase()}">
                            ${severity}
                        </span>
                    </div>

                    <p>${escapeHTML(issue.description || "")}</p>

                    <small>
                        Line: ${escapeHTML(issue.line ?? "Not specified")}
                    </small>

                </article>
            `;

        }).join("")
        : `
            <p class="ai-empty-message">
                No additional contextual issues identified by AI.
            </p>
        `;

    const recommendationsHTML = recommendations.length
        ? recommendations.map(item => `
            <article class="ai-recommendation-card">

                <h4>${escapeHTML(item.title || "Recommendation")}</h4>

                <div>
                    <strong>Why?</strong>
                    <p>${escapeHTML(item.why || "No explanation provided.")}</p>
                </div>

                <div>
                    <strong>How?</strong>
                    <p>${escapeHTML(item.how || "No implementation guidance provided.")}</p>
                </div>

            </article>
        `).join("")
        : `
            <p class="ai-empty-message">
                No additional recommendations available.
            </p>
        `;

    return `
        <section class="ai-review-section">

            <div class="ai-review-header">
                <div>
                    <h3>AI Code Review</h3>
                    <p>Contextual analysis powered by Gemini</p>
                </div>
                <span class="ai-review-badge">Gemini AI</span>
            </div>


            <!-- QUALITY SCORES -->

            <div class="ai-score-grid">

                ${scoreCard("Static Score", staticScore)}
                ${scoreCard("AI Quality Score", aiScore)}
                ${scoreCard("Overall Score", overallScore)}

            </div>


            <!-- CODE SUMMARY -->

            <div class="ai-review-block">

                <h4>Code Summary</h4>

                <p>
                    ${escapeHTML(review.summary || "No summary available.")}
                </p>

            </div>


            <!-- STRENGTHS -->

            <div class="ai-review-block">

                <h4>Code Strengths</h4>

                <ul class="ai-review-list">
                    ${strengthsHTML}
                </ul>

            </div>


            <!-- AI FINDINGS -->

            <div class="ai-review-block">

                <h4>Additional AI Findings (${aiIssues.length})</h4>

                <div class="ai-issues-list">
                    ${aiIssuesHTML}
                </div>

            </div>


            <!-- RECOMMENDATIONS -->

            <div class="ai-review-block">

                <h4>Recommendations</h4>

                <div class="ai-recommendations-list">
                    ${recommendationsHTML}
                </div>

            </div>


            <!-- BEST PRACTICES -->

            <div class="ai-review-block">

                <h4>Python Best Practices</h4>

                <ul class="ai-review-list">
                    ${bestPracticesHTML}
                </ul>

            </div>


            <!-- QUALITY ASSESSMENT -->

            <div class="ai-review-block">

                <h4>AI Quality Assessment</h4>

                <div class="ai-quality-grid">

                    <div>
                        <span>Readability</span>
                        <strong>${escapeHTML(quality.readability ?? "N/A")}/100</strong>
                    </div>

                    <div>
                        <span>Maintainability</span>
                        <strong>${escapeHTML(quality.maintainability ?? "N/A")}/100</strong>
                    </div>

                    <div>
                        <span>Python Practices</span>
                        <strong>${escapeHTML(quality.python_practices ?? "N/A")}/100</strong>
                    </div>

                </div>

            </div>


            <div class="ai-review-footer">
                AI-generated suggestions may require manual verification.
            </div>

        </section>
    `;
}



// ==================================
// RENDER DETAILED FINDINGS
// ==================================

function renderDetailedFindings(data, issues) {

    const high = issues.filter(item => item.severity === "High");
    const medium = issues.filter(item => item.severity === "Medium");
    const low = issues.filter(item => item.severity === "Low");

    const groups = [
        { name: "High", items: high },
        { name: "Medium", items: medium },
        { name: "Low", items: low }
    ];

    let findingsHTML = `
        <div class="findings-dashboard">

            <div class="findings-overview">

                <div>
                    <h3>Analysis Report</h3>
                    <p>
                        ${issues.length} issue(s) identified in your Python code.
                    </p>
                </div>

                <span class="findings-analysis-id">
                    ID: ${escapeHTML(data.analysis_id || "N/A")}
                </span>

            </div>


            <div class="findings-summary">

                <div class="finding-summary-card">
                    <span>Total Issues</span>
                    <strong>${issues.length}</strong>
                </div>

                <div class="finding-summary-card high">
                    <span>High Severity</span>
                    <strong>${high.length}</strong>
                </div>

                <div class="finding-summary-card medium">
                    <span>Medium Severity</span>
                    <strong>${medium.length}</strong>
                </div>

                <div class="finding-summary-card low">
                    <span>Low Severity</span>
                    <strong>${low.length}</strong>
                </div>

            </div>


            <div class="findings-filter">

                <span class="findings-filter-label">
                    Filter issues:
                </span>

                <button
                    type="button"
                    class="finding-filter-btn active"
                    data-filter="All">
                    All (${issues.length})
                </button>

                <button
                    type="button"
                    class="finding-filter-btn"
                    data-filter="High">
                    High (${high.length})
                </button>

                <button
                    type="button"
                    class="finding-filter-btn"
                    data-filter="Medium">
                    Medium (${medium.length})
                </button>

                <button
                    type="button"
                    class="finding-filter-btn"
                    data-filter="Low">
                    Low (${low.length})
                </button>

            </div>
    `;


    if (issues.length === 0) {

        findingsHTML += `
            <div class="no-findings">
                <h3>No issues detected!</h3>
                <p>Your code passed the current static analysis checks.</p>
            </div>
        `;

    } else {

        groups.forEach(group => {

            if (group.items.length === 0) return;

            findingsHTML += `
                <section
                    class="finding-group"
                    data-group="${group.name}">

                    <div class="finding-group-heading">
                        <h3>${group.name} Severity</h3>
                        <span>${group.items.length} issue(s)</span>
                    </div>
            `;

            group.items.forEach((issue, index) => {
                findingsHTML += createFindingCard(issue, index);
            });

            findingsHTML += `</section>`;
        });
    }

    findingsHTML += `</div>`;

    // Add Gemini AI review below static findings
    findingsHTML += renderAIReview(data);

    resultBox.innerHTML = findingsHTML;

    setupFindingFilters();
}


// ==================================
// FILTER FINDINGS
// ==================================

function setupFindingFilters() {

    const filterButtons =
        resultBox.querySelectorAll(".finding-filter-btn");

    filterButtons.forEach(button => {

        button.addEventListener("click", function () {

            const selectedFilter = this.dataset.filter;

            filterButtons.forEach(item => {
                item.classList.remove("active");
            });

            this.classList.add("active");

            const cards =
                resultBox.querySelectorAll(".finding-card");

            cards.forEach(card => {

                const matches =
                    selectedFilter === "All" ||
                    card.dataset.severity === selectedFilter;

                card.hidden = !matches;
            });

            const groups =
                resultBox.querySelectorAll(".finding-group");

            groups.forEach(group => {

                const visibleCards =
                    group.querySelectorAll(".finding-card:not([hidden])");

                group.hidden = visibleCards.length === 0;
            });
        });
    });
}


// ==================================
// COPY CODE BUTTONS
// ==================================

resultBox.addEventListener("click", async function (event) {

    const button = event.target.closest(".copy-code-btn");

    if (!button) return;

    try {

        const code = decodeURIComponent(button.dataset.copy || "");

        await navigator.clipboard.writeText(code);

        button.textContent = "Copied!";

        setTimeout(() => {
            button.textContent = "Copy code";
        }, 1500);

    } catch (error) {

        console.error("Copy Error:", error);

        button.textContent = "Copy failed";
    }
});


// ==================================
// ANALYZE BUTTON
// ==================================

analyzeBtn.addEventListener("click", async function () {

    if (!editor) {

        showMessage(
            "Editor is still loading. Please wait.",
            "#F59E0B"
        );

        return;
    }

    const code = editor.getValue().trim();

    if (code === "") {

        showMessage(
            "Please enter some Python code.",
            "#EF4444"
        );

        resultBox.innerHTML = "";

        return;
    }


    // LOADING STATE

    analyzeBtn.disabled = true;
    analyzeBtn.textContent = "Analyzing...";

    showMessage(
        "Analyzing your code...",
        "#A78BFA"
    );

    resultBox.innerHTML = `
        <div class="no-findings">
            Analyzing your code. Please wait...
        </div>
    `;


    try {

        const response = await fetch("/analyze", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                code: code
            })
        });


        const data = await response.json();

        if (!response.ok) {

            throw new Error(
                data.message || "Server returned an error."
            );
        }


        // SUCCESSFUL ANALYSIS

        if (data.status === "success") {

            showMessage(
                data.message || "Analysis completed successfully.",
                "#4ADE80"
            );

            const metrics = data.metrics || {};
            const issues = Array.isArray(data.issues)
                ? data.issues
                : [];


            // QUALITY SCORE

            const displayedScore =
                data.overall_quality_score ??
                data.static_quality_score ??
                data.quality_score;

            const displayedLabel =
                data.score_mode === "combined"
                    ? data.overall_quality
                    : `Static Only · ${data.quality}`;

            updateQualityScore(
                displayedScore,
                displayedLabel
            );


            // COMPLEXITY

            updateComplexity(data);


            // ISSUE COUNTS

            const highIssues = issues.filter(
                issue => issue.severity === "High"
            ).length;

            const mediumIssues = issues.filter(
                issue => issue.severity === "Medium"
            ).length;

            const lowIssues = issues.filter(
                issue => issue.severity === "Low"
            ).length;


            // CHARTS

            updateSeverityChart(
                highIssues,
                mediumIssues,
                lowIssues
            );

            updateStructureChart(metrics);


            // DETAILED FINDINGS

            renderDetailedFindings(data, issues);


            // RECENT ANALYSES

            await loadRecentAnalyses();


            // SCROLL TO FINDINGS

            resultBox.scrollIntoView({
                behavior: "smooth",
                block: "start"
            });

        } else {

            showMessage(
                "Syntax Error: " + (data.message || "Analysis failed."),
                "#EF4444"
            );

            if (data.line) {
                message.textContent += " (Line " + data.line + ")";
            }

            resultBox.innerHTML = `
                <div class="no-findings">
                    Please fix the syntax error and analyze again.
                </div>
            `;
        }

    } catch (error) {

        showMessage(
            error.message || "Unable to connect to backend.",
            "#EF4444"
        );

        resultBox.innerHTML = `
            <div class="no-findings">
                Unable to complete the analysis. Please try again.
            </div>
        `;

        console.error("Analysis Error:", error);

    } finally {

        analyzeBtn.disabled = false;
        analyzeBtn.textContent = "Analyze Python Code";
    }
});


// ==================================
// LOAD RECENT ANALYSES ON PAGE LOAD
// ==================================

loadRecentAnalyses();