/* Dashboard / report charts. Data comes from a <script type="application/json" id="chart-data">
   block rendered by Flask from Oracle query results - nothing is hard-coded here. */
(function () {
  "use strict";
  const dataEl = document.getElementById("chart-data");
  if (!dataEl || typeof Chart === "undefined") return;
  const data = JSON.parse(dataEl.textContent);

  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.font.size = 12;
  Chart.defaults.color = "#6b7280";
  Chart.defaults.plugins.legend.labels.boxWidth = 10;
  Chart.defaults.plugins.legend.labels.boxHeight = 10;
  Chart.defaults.plugins.tooltip.padding = 10;
  Chart.defaults.plugins.tooltip.backgroundColor = "#0d1424";

  const money = (v) => "$" + Number(v).toLocaleString(undefined, { maximumFractionDigits: 0 });
  const grid = { color: "#eef1f6", drawTicks: false };

  const STATUS_COLORS = {
    NEW: "#2f5bea", ASSIGNED: "#7559e6", SCHEDULED: "#0b8fd6", IN_PROGRESS: "#f0a020",
    ON_HOLD: "#e8742c", COMPLETED: "#22a06b", CANCELLED: "#c9ced8",
  };
  const label = (s) => s.replace("_", " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase());

  const revenueEl = document.getElementById("revenueChart");
  if (revenueEl && data.revenue) {
    new Chart(revenueEl, {
      type: "bar",
      data: {
        labels: data.revenue.labels,
        datasets: [{
          label: "Revenue", data: data.revenue.values, backgroundColor: "#2f5bea",
          hoverBackgroundColor: "#2449c9", borderRadius: 6, maxBarThickness: 38, yAxisID: "y",
        }, {
          type: "line", label: "Jobs completed", data: data.revenue.jobs, borderColor: "#22a06b",
          backgroundColor: "#22a06b", tension: .35, pointRadius: 3, yAxisID: "y1",
        }],
      },
      options: {
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "bottom" },
          tooltip: { callbacks: { label: (c) => c.dataset.yAxisID === "y" ? ` Revenue: ${money(c.raw)}` : ` Jobs: ${c.raw}` } },
        },
        scales: {
          x: { grid: { display: false } },
          y: { grid, border: { display: false }, ticks: { callback: money, padding: 8 } },
          y1: { position: "right", grid: { display: false }, border: { display: false }, ticks: { precision: 0, padding: 8 } },
        },
      },
    });
  }

  const statusEl = document.getElementById("statusChart");
  if (statusEl && data.status) {
    new Chart(statusEl, {
      type: "doughnut",
      data: {
        labels: data.status.labels.map(label),
        datasets: [{
          data: data.status.values, borderWidth: 2, borderColor: "#fff",
          backgroundColor: data.status.labels.map((s) => STATUS_COLORS[s] || "#9aa3b2"),
        }],
      },
      options: { maintainAspectRatio: false, cutout: "68%", plugins: { legend: { position: "right" } } },
    });
  }

  const workloadEl = document.getElementById("workloadChart");
  if (workloadEl && data.workload) {
    new Chart(workloadEl, {
      type: "bar",
      data: {
        labels: data.workload.labels,
        datasets: [
          { label: "Open jobs", data: data.workload.open, backgroundColor: "#f0a020", borderRadius: 4, maxBarThickness: 18 },
          { label: "Completed", data: data.workload.completed, backgroundColor: "#22a06b", borderRadius: 4, maxBarThickness: 18 },
        ],
      },
      options: {
        indexAxis: "y", maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
        scales: {
          x: { stacked: true, grid, border: { display: false }, ticks: { precision: 0 } },
          y: { stacked: true, grid: { display: false } },
        },
      },
    });
  }
})();
