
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
// HELPER: SHOW MESSAGE
// ==================================

function showMessage(text, color) {

    message.textContent = text;
    message.style.color = color;

}


// ==================================
// HELPER: LOAD RECENT ANALYSES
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

            container.textContent =
                "No recent analyses yet. Analyze your first code!";

            return;

        }

        container.innerHTML = "";

        data.analyses.forEach(item => {

            const card = document.createElement("a");

            card.className = "recent-analysis-card";
            card.href = `/history/${item.id}`;

            // Card structure
            card.innerHTML = `
                <div class="recent-card-top">
                    <span class="analysis-id"></span>
                    <span class="recent-score"></span>
                </div>

                <div class="recent-card-quality"></div>

                <div class="recent-card-details">
                    <span class="recent-issues"></span>
                    <span class="recent-time"></span>
                </div>

                <div class="recent-card-space"></div>

                <div class="recent-card-date"></div>
            `;

            // Insert database values safely
            card.querySelector(".analysis-id").textContent =
                item.analysis_id || "N/A";

            card.querySelector(".recent-score").textContent =
                `${item.quality_score ?? 0}/100`;

            card.querySelector(".recent-card-quality").textContent =
                item.quality || "Not Available";

            card.querySelector(".recent-issues").textContent =
                `${item.total_issues ?? 0} Issues`;

            card.querySelector(".recent-time").textContent =
                `Time: ${item.time_complexity || "Unknown"}`;

            card.querySelector(".recent-card-space").textContent =
                `Space: ${item.space_complexity || "Unknown"}`;

            card.querySelector(".recent-card-date").textContent =
                formatAnalysisDate(item.created_at);

            container.appendChild(card);

        });

    }

    catch (error) {

        console.error("Recent Analysis Error:", error);

        container.textContent =
            "Unable to load recent analyses.";

    }

}


// ==================================
// HELPER: FORMAT ANALYSIS DATE
// ==================================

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
// HELPER: ANIMATE QUALITY SCORE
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
// HELPER: UPDATE COMPLEXITY CARDS
// ==================================

function updateComplexity(data) {

    const timeElement =
        document.getElementById("timeComplexity");

    const spaceElement =
        document.getElementById("spaceComplexity");

    timeElement.textContent =
        data.complexity?.time || "Unknown";

    spaceElement.textContent =
        data.complexity?.space || "Unknown";

}


// ==================================
// HELPER: CREATE ISSUE SEVERITY CHART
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
// HELPER: CREATE CODE STRUCTURE CHART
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
                        font: {
                            size: 10
                        }
                    },

                    grid: {
                        display: false
                    },

                    border: {
                        display: false
                    }

                },

                y: {

                    beginAtZero: true,

                    ticks: {
                        color: "#94A3B8",
                        precision: 0,
                        stepSize: 1,
                        font: {
                            size: 10
                        }
                    },

                    grid: {
                        color: "rgba(148, 163, 184, 0.10)"
                    },

                    border: {
                        display: false
                    }

                }

            },

            plugins: {

                legend: {
                    display: false
                },

                tooltip: {
                    enabled: true
                }

            }

        }

    });

}


// ==================================
// HELPER: GENERATE ANALYSIS REPORT
// ==================================

function generateReport(
    data,
    metrics,
    issues,
    highIssues,
    mediumIssues,
    lowIssues
) {

    let result = "CODE QUALITY REPORT\n\n";

    // ANALYSIS ID

    result += "Analysis ID: " +
        (data.analysis_id || "Not Available") + "\n\n";

    // QUALITY OVERVIEW

    result += "QUALITY OVERVIEW\n";

    result += "Quality Score: " +
        data.quality_score + "/100\n";

    result += "Quality: " +
        data.quality + "\n\n";


    // CODE STRUCTURE

    result += "CODE STRUCTURE\n";

    result += "Functions: " +
        metrics.functions + "\n";

    result += "Classes: " +
        metrics.classes + "\n";

    result += "Loops: " +
        metrics.loops + "\n";

    result += "Conditions: " +
        metrics.conditions + "\n";

    result += "Total Lines: " +
        metrics.total_lines + "\n\n";


    // CODE QUALITY ISSUES

    result += "CODE QUALITY ISSUES\n";

    result += "Long Lines: " +
        metrics.long_lines + "\n";

    result += "Functions with Too Many Parameters: " +
        metrics.long_parameter_functions + "\n";


    // COMPLEXITY ANALYSIS

    result += "\n\nCOMPLEXITY ANALYSIS\n";

    result += "Time Complexity: " +
        data.complexity.time + "\n";

    result += data.complexity.time_reason + "\n\n";

    result += "Space Complexity: " +
        data.complexity.space + "\n";

    result += data.complexity.space_reason;


    // ISSUE SUMMARY

    result += "\n\nISSUE SUMMARY\n";

    result += "High Severity: " +
        highIssues + "\n";

    result += "Medium Severity: " +
        mediumIssues + "\n";

    result += "Low Severity: " +
        lowIssues + "\n";


    // DETECTED ISSUES

    result += "\n\nDETECTED ISSUES\n";

    if (issues.length > 0) {

        issues.forEach((issue, index) => {

            result += "\n" + (index + 1) +
                ". " + issue.issue;

            result += "\nSeverity: " +
                issue.severity;

            result += "\nLine: " +
                issue.line;

            result += "\nDescription: " +
                issue.description;

            result += "\n";

        });

    }

    else {

        result += "\nNo issues detected!";

    }

    return result;

}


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

        resultBox.textContent = "";

        return;

    }


    // LOADING STATE

    analyzeBtn.disabled = true;
    analyzeBtn.textContent = "Analyzing...";

    showMessage(
        "Analyzing your code...",
        "#A78BFA"
    );

    resultBox.textContent = "";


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


        // ==================================
        // SUCCESSFUL ANALYSIS
        // ==================================

        if (data.status === "success") {

            showMessage(
                data.message || "Analysis completed successfully.",
                "#4ADE80"
            );


            const metrics = data.metrics || {};
            const issues = data.issues || [];


            // QUALITY SCORE

            updateQualityScore(
                data.quality_score,
                data.quality
            );


            // COMPLEXITY CARDS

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


            // UPDATE CHARTS

            updateSeverityChart(
                highIssues,
                mediumIssues,
                lowIssues
            );

            updateStructureChart(metrics);


            // GENERATE DETAILED REPORT

            const result = generateReport(
                data,
                metrics,
                issues,
                highIssues,
                mediumIssues,
                lowIssues
            );


            // DISPLAY REPORT

            resultBox.textContent = result;

            // Refresh recent analyses after successful analysis
            await loadRecentAnalyses();

            // Bring findings into view
            resultBox.scrollIntoView({
                behavior: "smooth",
                block: "nearest"
            });

        }


        // ==================================
        // SYNTAX ERROR / ANALYSIS FAILURE
        // ==================================

        else {

            showMessage(
                "Syntax Error: " + data.message,
                "#EF4444"
            );

            if (data.line) {

                message.textContent +=
                    " (Line " + data.line + ")";

            }

            resultBox.textContent =
                "Please fix the syntax error and analyze again.";

        }

    }


    // ==================================
    // CONNECTION ERROR
    // ==================================

    catch (error) {

        showMessage(
            error.message || "Unable to connect to backend.",
            "#EF4444"
        );

        console.error("Analysis Error:", error);

    }


    // ==================================
    // RESTORE BUTTON
    // ==================================

    finally {

        analyzeBtn.disabled = false;
        analyzeBtn.textContent = "Analyze Python Code";

    }

});


// ==================================
// LOAD RECENT ANALYSES ON PAGE LOAD
// ==================================

loadRecentAnalyses();
