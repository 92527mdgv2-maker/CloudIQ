"use strict";

// CLOUDIQ v1.1
// Intelligent Cloud Cost Optimization
// Desktop and Mobile Dashboard

const $ = id => document.getElementById(id);

const money = n => Number(n).toLocaleString("en-US", {
    style: "currency",
    currency: "USD"
});

const number = n => Number(n).toLocaleString("en-US");

const percent = n => Number(n).toFixed(2) + "%";

const signedPercent = n => (n > 0 ? "+" : "") + percent(n);

const put = (id, value) => {
    $(id).textContent = value;
};

const BLUE = "#6c98ff";
const GREEN = "#2fd38b";
const PURPLE = "#9d83ff";
const AMBER = "#ffb347";
const RED = "#ff6b7a";

const COLORS = [
    BLUE,
    PURPLE,
    GREEN,
    AMBER,
    "#38bdf8",
    RED,
    "#c084fc",
    "#94a3b8"
];

let data = null;
let filtered = null;
let generationOptions = null;
let page = "overview";
let busy = false;

const titles = {
    overview: "Executive Overview",
    analytics: "Cost Analytics",
    forecasting: "AI Forecasting",
    anomalies: "Anomaly Detection",
    optimization: "Cost Optimization",
    simulator: "Savings Simulator",
    performance: "ML Performance"
};


// ==========================================
// API CONNECTION
// ==========================================

async function getJSON(url) {
    const response = await fetch(url, {
        cache: "no-store"
    });

    if (!response.ok) {
        throw new Error(
            "Request failed: " + url +
            " (" + response.status + ")"
        );
    }

    return response.json();
}

async function postJSON(url, body) {
    let response;
    try {
        response = await fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(body),
            cache: "no-store"
        });
    } catch (error) {
        if (error instanceof TypeError) {
            throw new Error(
                "Cannot reach CloudIQ. Check that the app is running and try again."
            );
        }
        throw error;
    }

    const result = await response.json();
    if (!response.ok) {
        throw new Error(result.error || "Request failed: " + response.status);
    }

    return result;
}

function showError(error) {
    console.error(error);

    put("error-message", "CloudIQ: " + error.message);

    $("error-message").hidden = false;
}

function clearError() {
    $("error-message").hidden = true;
}

function setStatus(text, online) {
    put("system-status", text);

    const dot = document.querySelector(".status-dot");

    dot.style.background = online ? GREEN : AMBER;
}


// ==========================================
// CHART CONFIGURATION
// ==========================================

function chart(id, traces, extra = {}) {

    const layout = {
        paper_bgcolor: "rgba(0,0,0,0)",
        plot_bgcolor: "rgba(0,0,0,0)",

        font: {
            color: "#aab4d0",
            family: "Arial, sans-serif",
            size: 12
        },

        margin: {
            l: 65,
            r: 20,
            t: 20,
            b: 65
        },

        autosize: true,
        hovermode: "closest",

        legend: {
            orientation: "h",
            x: 0,
            y: -0.25
        },

        xaxis: {
            gridcolor: "rgba(255,255,255,0.07)",
            automargin: true
        },

        yaxis: {
            gridcolor: "rgba(255,255,255,0.07)",
            automargin: true,
            tickprefix: "$"
        },

        ...extra
    };

    const config = {
        responsive: true,
        displaylogo: false,
        scrollZoom: false
    };

    if (
        !traces.length ||
        traces.every(t =>
            (t.x || t.values || t.z || []).length === 0
        )
    ) {
        layout.annotations = [{
            text: "No matching data",
            showarrow: false,
            xref: "paper",
            yref: "paper",
            x: 0.5,
            y: 0.5
        }];
    }

    return Plotly.react(
        id,
        traces,
        layout,
        config
    ).catch(showError);
}


function line(name, x, y, color, dashed = false) {
    return {
        type: "scatter",
        mode: "lines",
        name,
        x,
        y,

        line: {
            color,
            width: 2.5,
            dash: dashed ? "dash" : "solid"
        },

        hovertemplate:
            "%{x}<br>$%{y:,.2f}<extra>%{fullData.name}</extra>"
    };
}


function bars(name, x, y, color = BLUE) {
    return {
        type: "bar",
        name,
        x,
        y,

        marker: {
            color
        },

        hovertemplate:
            "%{x}<br>$%{y:,.2f}<extra>%{fullData.name}</extra>"
    };
}


function spendingBar(id, rows, key) {

    const sorted = [...rows].sort(
        (a, b) => b.cost_usd - a.cost_usd
    );

    return chart(id, [
        bars(
            "Spending",
            sorted.map(r => r[key]),
            sorted.map(r => r.cost_usd)
        )
    ], {
        showlegend: false,

        margin: {
            l: 60,
            r: 15,
            t: 15,
            b: 110
        }
    });
}


function donut(id, rows, key) {

    return chart(id, [{
        type: "pie",

        labels: rows.map(r => r[key]),

        values: rows.map(r => r.cost_usd),

        hole: 0.65,

        marker: {
            colors: COLORS
        },

        textinfo: "percent",

        hovertemplate:
            "%{label}<br>$%{value:,.2f}<br>%{percent}<extra></extra>"

    }], {

        margin: {
            l: 10,
            r: 10,
            t: 10,
            b: 70
        },

        legend: {
            orientation: "h",
            x: 0,
            y: -0.1
        }

    });
}


// ==========================================
// DASHBOARD FILTERS
// ==========================================

function fillFilters() {

    const groups = [
        [
            "service-filter",
            data.filters.services,
            "All Services"
        ],
        [
            "account-filter",
            data.filters.accounts,
            "All Accounts"
        ],
        [
            "region-filter",
            data.filters.regions,
            "All Regions"
        ]
    ];

    groups.forEach(([id, values, label]) => {

        const select = $(id);

        const previous = select.value;

        select.replaceChildren(
            new Option(label, "All")
        );

        values.forEach(value => {
            select.add(new Option(value, value));
        });

        if (values.includes(previous)) {
            select.value = previous;
        }

    });
}


function filterQuery() {

    return new URLSearchParams({
        service: $("service-filter").value,
        account: $("account-filter").value,
        region: $("region-filter").value
    });
}

function updateGenerationTotal() {
    if (!generationOptions) return;

    const inputs = document.querySelectorAll(".resource-count-input");
    const total = [...inputs].reduce(
        (sum, input) => sum + (input.value === "" ? 0 : Number(input.value)),
        0
    );
    const valid = [...inputs].every(input => input.validity.valid);
    const limit = generationOptions.max_total_resources;

    put(
        "generation-total",
        number(total) + " / " + number(limit) + " resources selected"
    );

    $("generate-data-submit").disabled =
        busy || !valid || total < 1 || total > limit;
}


function renderGenerationControls(options) {
    generationOptions = options;
    const controls = $("generation-controls");
    controls.replaceChildren();

    options.services.forEach((service, index) => {
        const row = document.createElement("div");
        row.className = "generation-control";

        const label = document.createElement("label");
        const input = document.createElement("input");
        input.id = "resource-count-" + index;
        input.className = "resource-count-input";
        input.type = "number";
        input.min = "0";
        input.max = String(options.max_total_resources);
        input.step = "1";
        input.required = true;
        input.disabled = busy;
        input.value = String(service.default_count);
        input.dataset.service = service.name;
        input.setAttribute(
            "aria-label",
            service.name + " resource count"
        );
        label.htmlFor = input.id;
        label.textContent = service.name;
        input.addEventListener("input", updateGenerationTotal);

        row.append(label, input);
        controls.append(row);
    });

    $("generate-data-open").disabled = busy;
    updateGenerationTotal();
}


function setRequestBusy(value) {
    busy = value;

    [
        "refresh-button",
        "apply-filters",
        "reset-filters",
        "generate-data-open",
        "cancel-generation"
    ].forEach(id => {
        $(id).disabled = value || (
            id === "generate-data-open" && !generationOptions
        );
    });

    document.querySelectorAll(".resource-count-input").forEach(input => {
        input.disabled = value;
    });

    updateGenerationTotal();
}


async function loadDashboardData() {
    const health = await getJSON("/api/health");

    if (!generationOptions) {
        renderGenerationControls(
            await getJSON("/api/generation-options")
        );
    }

    data = await getJSON("/api/dashboard");
    fillFilters();

    const query = filterQuery();
    filtered = [...query.values()].every(v => v === "All")
        ? data
        : await getJSON("/api/dashboard?" + query);

    setStatus(
        health.status === "healthy" ? "System Online" : "Check System",
        health.status === "healthy"
    );
    renderPage();
}


async function refreshData() {

    if (busy) return;

    setRequestBusy(true);

    clearError();

    put("loading-message", "Restoring the original sample dataset...");
    $("loading-message").hidden = false;

    try {
        await postJSON("/api/reset-data", {});
        generationOptions = null;
        await loadDashboardData();

    } catch (error) {

        setStatus("Connection Error", false);

        showError(error);

    } finally {

        setRequestBusy(false);

        $("loading-message").hidden = true;

    }
}


async function generateFreshData() {
    if (busy || !generationOptions) return;

    const inputs = [...document.querySelectorAll(".resource-count-input")];
    if (inputs.some(input => !input.validity.valid)) {
        showError(new Error("Enter a whole number for each service."));
        return;
    }

    const resourceCounts = Object.fromEntries(
        inputs.map(input => [
            input.dataset.service,
            Number(input.value)
        ])
    );
    const total = Object.values(resourceCounts).reduce(
        (sum, count) => sum + count,
        0
    );

    if (total < 1 || total > generationOptions.max_total_resources) {
        showError(new Error(
            "Select between 1 and "
            + generationOptions.max_total_resources
            + " total resources."
        ));
        return;
    }

    setRequestBusy(true);
    clearError();
    $("generation-error").hidden = true;
    $("generation-error").textContent = "";
    put("loading-message", "Generating synthetic data and analytics...");
    $("loading-message").hidden = false;

    try {
        const result = await postJSON("/api/generate", {
            resource_counts: resourceCounts
        });

        $("generate-data-dialog").close();
        [
            "service-filter",
            "account-filter",
            "region-filter"
        ].forEach(id => {
            $(id).value = "All";
        });

        await loadDashboardData();
        setStatus("Fresh Data Ready (seed " + result.seed + ")", true);

    } catch (error) {
        setStatus("Generation Error", false);
        if ($("generate-data-dialog").open) {
            put("generation-error", "CloudIQ: " + error.message);
            $("generation-error").hidden = false;
        } else {
            showError(error);
        }

    } finally {
        setRequestBusy(false);
        $("loading-message").hidden = true;
    }
}


async function applyFilters() {

    if (busy || !data) return;

    setRequestBusy(true);

    clearError();

    try {

        filtered = await getJSON(
            "/api/dashboard?" + filterQuery()
        );

        renderPage();

    } catch (error) {

        showError(error);

    } finally {

        setRequestBusy(false);

    }
}


function resetFilters() {

    [
        "service-filter",
        "account-filter",
        "region-filter"
    ].forEach(id => {

        $(id).value = "All";

    });

    applyFilters();
}


// ==========================================
// PAGE NAVIGATION
// ==========================================

function showPage(next) {

    page = next;

    document.querySelectorAll(".page").forEach(section => {

        section.classList.toggle(
            "active",
            section.id === page
        );

    });

    document.querySelectorAll(".nav-link").forEach(button => {

        const active = button.dataset.page === page;

        button.classList.toggle("active", active);

        button.setAttribute(
            "aria-current",
            active ? "page" : "false"
        );

    });

    put("page-title", titles[page]);

    window.scrollTo(0, 0);

    requestAnimationFrame(renderPage);
}


// ==========================================
// EXECUTIVE OVERVIEW
// ==========================================

function renderOverview() {

    const s = data.summary;
    const f = data.forecast_metrics;
    const o = data.optimization_metrics;

    put(
        "annual-spend",
        money(s.total_spend_usd)
    );

    put(
        "monthly-spend",
        money(s.monthly_spend_usd)
    );

    put(
        "forecast-spend",
        money(f.forecast_total_usd)
    );

    put(
        "forecast-change",
        signedPercent(f.forecast_change_percent)
        + " vs previous 30 days"
    );

    put(
        "annual-savings",
        money(o.estimated_annual_savings_usd)
    );

    put("resource-count", number(s.total_resources));

    put("service-count", number(s.total_services));

    put("account-count", number(s.total_accounts));

    put("region-count", number(s.total_regions));

    put("record-count", number(s.total_records));

    put(
        "anomaly-count",
        number(data.anomaly_metrics.detected_anomalies)
    );

    const history = data.daily_spending.slice(-90);

    const last = history[history.length - 1];

    chart("overview-forecast-chart", [

        line(
            "Historical",
            history.map(r => r.date),
            history.map(r => r.cost_usd),
            BLUE
        ),

        line(
            "30-day forecast",
            [
                last.date,
                ...data.forecast.map(r => r.date)
            ],
            [
                last.cost_usd,
                ...data.forecast.map(r => r.predicted_cost_usd)
            ],
            GREEN,
            true
        )

    ]);

    donut(
        "overview-service-chart",
        data.spending_by_service,
        "service"
    );
}


// ==========================================
// COST ANALYTICS
// ==========================================

function renderAnalytics() {

    const d = filtered || data;

    const s = d.summary;

    put(
        "filtered-total",
        money(s.total_spend_usd)
    );

    put(
        "filtered-monthly",
        money(s.last_30_day_spend_usd)
    );

    put(
        "filtered-resources",
        number(s.total_resources)
    );

    put(
        "filtered-records",
        number(s.total_records)
    );

    chart("monthly-chart", [

        bars(
            "Monthly spend",
            d.monthly_spending.map(r => r.year_month),
            d.monthly_spending.map(r => r.cost_usd)
        )

    ]);

    donut(
        "account-chart",
        d.spending_by_account,
        "account"
    );

    spendingBar(
        "region-chart",
        d.spending_by_region,
        "region"
    );

    spendingBar(
        "service-chart",
        d.spending_by_service,
        "service"
    );

    const u = d.utilization;

    const metric = (name, key, color) => ({

        type: "bar",

        name,

        x: u.map(r => r.service),

        y: u.map(r => r[key]),

        marker: {
            color
        },

        hovertemplate:
            "%{x}<br>%{y:.2f}%<extra>%{fullData.name}</extra>"

    });

    chart("utilization-chart", [

        metric("CPU", "cpu_percent", BLUE),

        metric("Memory", "memory_percent", PURPLE)

    ], {

        barmode: "group",

        yaxis: {
            range: [0, 100],
            ticksuffix: "%",
            gridcolor: "#29364a"
        }

    });
}


// ==========================================
// AI COST FORECASTING
// ==========================================

function renderForecast() {

    const f = data.forecast_metrics;

    put(
        "prediction-total",
        money(f.forecast_total_usd)
    );

    put(
        "previous-spend",
        money(f.previous_30_day_spend)
    );

    put(
        "prediction-change",
        signedPercent(f.forecast_change_percent)
    );

    put(
        "forecast-r2",
        f.model_metrics.r2.toFixed(4)
    );

    const future = data.forecast;

    chart("future-chart", [

        line(
            "Predicted spending",
            future.map(r => r.date),
            future.map(r => r.predicted_cost_usd),
            GREEN
        )

    ]);

    const e = data.forecast_evaluation;

    chart("evaluation-chart", [

        line(
            "Actual",
            e.map(r => r.date),
            e.map(r => r.actual_cost_usd),
            BLUE
        ),

        line(
            "ML prediction",
            e.map(r => r.date),
            e.map(r => r.predicted_cost_usd),
            GREEN
        ),

        line(
            "Baseline",
            e.map(r => r.date),
            e.map(r => r.baseline_cost_usd),
            AMBER,
            true
        )

    ]);
}


// ==========================================
// ANOMALY DETECTION TABLE
// ==========================================

function renderAnomalyTable() {

    if (!data) return;

    const search = $("anomaly-search")
        .value.trim().toLowerCase();

    const matches = data.anomalies.filter(r =>

        [
            r.resource_id,
            r.service,
            r.account,
            r.region,
            r.date
        ].join(" ").toLowerCase().includes(search)

    );

    const body = $("anomaly-table");

    body.replaceChildren();

    matches.forEach(r => {

        const row = body.insertRow();

        [
            r.date,
            r.resource_id,
            r.service,
            r.account,
            money(r.cost_usd),
            money(r.expected_cost_usd),
            money(r.excess_cost_usd),
            signedPercent(r.cost_increase_percent)

        ].forEach(value => {

            row.insertCell().textContent = value;

        });

    });

    if (!matches.length) {

        const cell = body.insertRow().insertCell();

        cell.colSpan = 8;

        cell.textContent =
            "No matching billing anomalies.";

    }
}


// ==========================================
// ANOMALY DETECTION DASHBOARD
// ==========================================

function renderAnomalies() {

    const a = data.anomaly_metrics;

    put(
        "detected-count",
        number(a.detected_anomalies)
    );

    put(
        "excess-cost",
        money(a.estimated_excess_cost_usd)
    );

    put(
        "anomaly-precision",
        percent(a.model_metrics.precision * 100)
    );

    put(
        "anomaly-recall",
        percent(a.model_metrics.recall * 100)
    );

    const rows = data.anomalies;

    chart("anomaly-chart", [{

        type: "scatter",

        mode: "markers",

        name: "Flagged charge",

        x: rows.map(r => r.date),

        y: rows.map(r => r.excess_cost_usd),

        text: rows.map(r =>
            r.service + " | " + r.resource_id
        ),

        marker: {
            color: RED,
            size: 8,
            opacity: 0.75
        },

        hovertemplate:
            "%{x}<br>%{text}<br>Estimated excess: $%{y:,.2f}<extra></extra>"

    }]);

    renderAnomalyTable();
}


// ==========================================
// HTML ELEMENT HELPER
// ==========================================

function element(tag, text, className = "") {

    const node = document.createElement(tag);

    node.textContent = text;

    if (className) {

        node.className = className;

    }

    return node;
}


// ==========================================
// COST OPTIMIZATION
// ==========================================

function renderOptimization() {

    const o = data.optimization_metrics;

    put(
        "optimization-monthly",
        money(o.estimated_monthly_savings_usd)
    );

    put(
        "optimization-annual",
        money(o.estimated_annual_savings_usd)
    );

    put(
        "optimization-percent",
        percent(o.savings_percent)
    );

    put(
        "recommendation-count",
        number(o.total_recommendations)
    );

    chart("optimization-chart", [

        bars(
            "Monthly cost",

            [
                "Current baseline",
                "Optimized scenario"
            ],

            [
                o.monthly_baseline_cost_usd,
                o.optimized_monthly_cost_usd
            ],

            [BLUE, GREEN]
        )

    ], {
        showlegend: false
    });

    const list = $("recommendation-list");

    list.replaceChildren();

    data.recommendations.forEach(r => {

        const card = element(
            "div",
            "",
            "recommendation-card"
        );

        card.append(
            element("h4", r.recommendation)
        );

        const meta = element(
            "div",
            "",
            "recommendation-meta"
        );

        meta.append(

            element(
                "span",
                r.priority + " priority",
                "badge " + r.priority.toLowerCase()
            ),

            element(
                "span",
                r.resource_id,
                "badge"
            ),

            element(
                "span",
                r.service,
                "badge"
            ),

            element(
                "span",
                r.account + " / " + r.region,
                "badge"
            )

        );

        card.append(

            meta,

            element("p", r.reason),

            element("p", r.recommended_action),

            element(
                "strong",
                money(r.estimated_monthly_savings_usd)
                + " / month estimated savings",
                "positive"
            )

        );

        list.append(card);

    });

    if (!data.recommendations.length) {

        list.append(
            element(
                "p",
                "No optimization opportunities identified."
            )
        );

    }
}


// ==========================================
// INTERACTIVE SAVINGS SIMULATOR
// ==========================================

function renderSimulator() {

    if (!data) return;

    const adoption =
        Number($("adoption-slider").value) / 100;

    const growth =
        Number($("growth-slider").value) / 100;

    const additional =
        Number($("additional-slider").value) / 100;

    put(
        "adoption-value",
        percent(adoption * 100)
    );

    put(
        "growth-value",
        percent(growth * 100)
    );

    put(
        "additional-value",
        percent(additional * 100)
    );

    const o = data.optimization_metrics;

    const current =
        o.monthly_baseline_cost_usd * (1 + growth);

    const recommendationSavings = Math.min(
        current,
        o.estimated_monthly_savings_usd
        * adoption
        * (1 + growth)
    );

    const remaining =
        current - recommendationSavings;

    const optimized =
        remaining * (1 - additional);

    const savings =
        current - optimized;

    put("sim-current", money(current));

    put("sim-optimized", money(optimized));

    put("sim-monthly", money(savings));

    put("sim-annual", money(savings * 12));

    put(
        "sim-percent",
        percent(
            current > 0
                ? savings / current * 100
                : 0
        )
    );

    const months = Array.from(
        { length: 12 },
        (_, i) => i + 1
    );

    chart("simulator-chart", [

        line(
            "Without optimization",
            months,
            months.map(m => m * current),
            BLUE
        ),

        line(
            "With optimization",
            months,
            months.map(m => m * optimized),
            GREEN
        )

    ], {

        xaxis: {

            title: {
                text: "Month"
            },

            dtick: 1

        },

        yaxis: {

            title: {
                text: "Cumulative spend"
            },

            tickprefix: "$",

            gridcolor: "#29364a"

        }

    });
}


function resetSimulator() {

    $("adoption-slider").value = 100;

    $("growth-slider").value = 0;

    $("additional-slider").value = 0;

    renderSimulator();
}


// ==========================================
// MACHINE LEARNING PERFORMANCE
// ==========================================

function renderPerformance() {

    const f = data.forecast_metrics;

    const a = data.anomaly_metrics;

    const fm = f.model_metrics;
    const fb = f.baseline_metrics;

    const am = a.model_metrics;
    const ab = a.baseline_metrics;

    put(
        "training-days",
        number(f.training_days)
    );

    put(
        "testing-days",
        number(f.testing_days)
    );

    put(
        "model-mae",
        money(fm.mae)
    );

    put(
        "model-rmse",
        money(fm.rmse)
    );

    put(
        "model-r2",
        fm.r2.toFixed(4)
    );

    put(
        "training-records",
        number(a.training_records)
    );

    put(
        "testing-records",
        number(a.testing_records)
    );

    put(
        "model-precision",
        percent(am.precision * 100)
    );

    put(
        "model-recall",
        percent(am.recall * 100)
    );

    put(
        "model-f1",
        am.f1_score.toFixed(4)
    );

    chart("forecast-performance-chart", [

        bars(
            "Linear regression",
            ["MAE", "RMSE"],
            [fm.mae, fm.rmse],
            GREEN
        ),

        bars(
            "Baseline",
            ["MAE", "RMSE"],
            [fb.mae, fb.rmse],
            AMBER
        )

    ], {

        barmode: "group"

    });

    const classification = (name, m, color) => ({

        type: "bar",

        name,

        x: [
            "Precision",
            "Recall",
            "F1"
        ],

        y: [
            m.precision,
            m.recall,
            m.f1_score
        ],

        marker: {
            color
        },

        hovertemplate:
            "%{x}<br>%{y:.2%}<extra>%{fullData.name}</extra>"

    });

    chart("anomaly-performance-chart", [

        classification(
            "Isolation Forest",
            am,
            BLUE
        ),

        classification(
            "Rule baseline",
            ab,
            AMBER
        )

    ], {

        barmode: "group",

        yaxis: {
            range: [0, 1.1],
            tickformat: ".0%",
            gridcolor: "#29364a"
        }

    });

    const matrix = [

        [
            am.true_negatives,
            am.false_positives
        ],

        [
            am.false_negatives,
            am.true_positives
        ]

    ];

    chart("confusion-matrix-chart", [{

        type: "heatmap",

        z: matrix,

        x: [
            "Predicted normal",
            "Predicted anomaly"
        ],

        y: [
            "Actual normal",
            "Actual anomaly"
        ],

        text: matrix.map(row => row.map(String)),

        texttemplate: "%{text}",

        colorscale: "Blues",

        hovertemplate:
            "%{y}<br>%{x}<br>Count: %{z}<extra></extra>"

    }], {

        margin: {
            l: 120,
            r: 25,
            t: 20,
            b: 60
        },

        yaxis: {
            autorange: "reversed",
            automargin: true
        }

    });

    const insights = $("model-insights");

    insights.replaceChildren();

    const messages = [

        [
            "Forecast evaluation",

            "ML MAE: " + money(fm.mae)
            + "; baseline MAE: " + money(fb.mae)
            + ". "
            + (
                fm.mae < fb.mae
                ? "The ML model had lower error."
                : "The baseline matched or outperformed ML."
            )
        ],

        [
            "Anomaly evaluation",

            "Isolation Forest F1: "
            + am.f1_score.toFixed(4)
            + "; rule baseline F1: "
            + ab.f1_score.toFixed(4)
            + ". "
            + (
                am.f1_score > ab.f1_score
                ? "Isolation Forest performed better on F1."
                : "The simpler rule matched or outperformed Isolation Forest on F1."
            )
        ],

        [
            "Responsible interpretation",

            "The results come from simulated billing data. "
            + "Flagged excess charges are not guaranteed "
            + "recoverable savings, and recommendations "
            + "require review."
        ]

    ];

    messages.forEach(([heading, text]) => {

        const card = element(
            "div",
            "",
            "insight-card"
        );

        card.append(

            element("strong", heading),

            element("p", text)

        );

        insights.append(card);

    });
}


// ==========================================
// PAGE RENDERING
// ==========================================

function renderPage() {

    if (!data) return;

    const renderers = {

        overview: renderOverview,

        analytics: renderAnalytics,

        forecasting: renderForecast,

        anomalies: renderAnomalies,

        optimization: renderOptimization,

        simulator: renderSimulator,

        performance: renderPerformance

    };

    try {

        renderers[page]();

    } catch (error) {

        showError(error);

    }
}


// ==========================================
// INITIALIZE MAIN APPLICATION
// ==========================================

function initialize() {

    document.querySelectorAll(".nav-link").forEach(button => {

        button.addEventListener("click", () => {

            showPage(button.dataset.page);

        });

    });

    $("refresh-button").addEventListener(
        "click",
        refreshData
    );

    $("generate-data-open").addEventListener(
        "click",
        () => {
            clearError();
            $("generation-error").hidden = true;
            $("generation-error").textContent = "";
            $("generate-data-dialog").showModal();
        }
    );

    $("cancel-generation").addEventListener(
        "click",
        () => $("generate-data-dialog").close()
    );

    $("generate-data-submit").addEventListener(
        "click",
        generateFreshData
    );

    $("apply-filters").addEventListener(
        "click",
        applyFilters
    );

    $("reset-filters").addEventListener(
        "click",
        resetFilters
    );

    $("anomaly-search").addEventListener(
        "input",
        renderAnomalyTable
    );

    [
        "adoption-slider",
        "growth-slider",
        "additional-slider"
    ].forEach(id => {

        $(id).addEventListener(
            "input",
            renderSimulator
        );

    });

    $("reset-simulator").addEventListener(
        "click",
        resetSimulator
    );

    if (typeof Plotly === "undefined") {

        showError(new Error(
            "Plotly could not load. Check the /assets/plotly.js route."
        ));

        $("loading-message").hidden = true;

        setStatus(
            "Chart Library Unavailable",
            false
        );

        return;
    }

    refreshData();
}


document.addEventListener(
    "DOMContentLoaded",
    initialize
);


// ==========================================
// CLOUDIQ v1.1 MOBILE OPTIMIZATION
// ==========================================

document.addEventListener("DOMContentLoaded", function () {

    const sidebar = document.querySelector(".sidebar");

    const navigation = document.querySelector(".navigation");

    const buttons = document.querySelectorAll(".nav-link");

    if (!sidebar || !navigation || !buttons.length) return;

    if (document.getElementById("mobile-navigation")) return;


    // Create mobile navigation menu

    const menu = document.createElement("select");

    menu.id = "mobile-navigation";

    menu.className = "mobile-navigation";

    menu.setAttribute(
        "aria-label",
        "Dashboard section"
    );


    // Add all seven dashboard sections

    buttons.forEach(function (button) {

        const section = button.dataset.page;

        menu.add(
            new Option(titles[section], section)
        );

        button.addEventListener("click", function () {

            menu.value = button.dataset.page;

        });

    });


    // Set initial mobile page

    menu.value = page;


    // Enable mobile navigation

    menu.addEventListener("change", function () {

        showPage(menu.value);

    });


    // Insert navigation into the mobile header

    navigation.before(menu);

    sidebar.classList.add("mobile-ready");


    // Handle phone rotation and screen resizing

    let lastWidth = window.innerWidth;

    let resizeTimer;


    window.addEventListener("resize", function () {

        if (window.innerWidth === lastWidth) return;

        lastWidth = window.innerWidth;

        clearTimeout(resizeTimer);

        resizeTimer = setTimeout(function () {

            menu.value = page;

            renderPage();

        }, 250);

    });

});