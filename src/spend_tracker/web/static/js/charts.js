// The Dashboard's and Reporting's charts, drawn with the vendored Chart.js (CSP-safe: no inline code
// or styles).
// Each chart sits in an element with data-chart='{...json...}' holding a <canvas>; the JSON is
// built by the server (web/charts.py), tooltip text included, so money is formatted in one place.
//   data-chart        the container: {"kind": "doughnut" | "bar", ...}
//   data-chart-ready  set on the container once the chart is drawn (the skeleton is then removed)
"use strict";

const SKELETON_CLASSES = ["animate-pulse", "bg-ui-surface-muted", "rounded-full", "rounded-md"];
const PHONE_CHART_WIDTH = 520;
const charts = new Map();

function cssColour(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function categoryColour(index) {
  return cssColour(`--chart-${index}`);
}

// An axis tick such as "$4k" or "$850": the symbol and the amount in whole units.
function compactTick(symbol, minor) {
  const units = minor / 100;
  if (units >= 1000) {
    return `${symbol}${Number((units / 1000).toFixed(1))}k`;
  }
  return `${symbol}${Math.round(units)}`;
}

function doughnutConfig(data) {
  return {
    type: "doughnut",
    data: {
      labels: data.labels,
      datasets: [
        {
          data: data.values,
          backgroundColor: data.colours.map(categoryColour),
          borderWidth: 0,
        },
      ],
    },
    options: {
      animation: false,
      responsive: true,
      maintainAspectRatio: false,
      cutout: "68%",
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (item) => `${data.labels[item.dataIndex]}: ${data.formatted[item.dataIndex]}`,
          },
        },
      },
    },
  };
}

// Where a press at this event leads: the link of the column it is in, wherever in its height (even
// where a bar is thin or empty), or null.
function columnLink(data, event, chart) {
  const [found] = chart.getElementsAtEventForMode(
    event,
    "index",
    { intersect: false, axis: "x" },
    true,
  );
  return found ? data.links[found.index] : null;
}

function barConfig(data, container) {
  const border = cssColour("--color-border");
  const muted = cssColour("--color-text-subtle");
  const empty = data.series.every((series) => series.values.every((value) => value === 0));
  return {
    type: "bar",
    data: {
      labels: data.labels,
      datasets: data.series.map((series) => ({
        label: series.label,
        data: series.values,
        backgroundColor: categoryColour(series.colour),
        borderWidth: 0,
        maxBarThickness: 44,
      })),
    },
    options: {
      animation: false,
      responsive: true,
      maintainAspectRatio: false,
      layout: { padding: { top: 6 } },
      onClick(event, _elements, chart) {
        const link = columnLink(data, event, chart);
        if (link) {
          window.location.assign(link);
        }
      },
      onHover(event, _elements, chart) {
        chart.canvas.classList.toggle("cursor-pointer", Boolean(columnLink(data, event, chart)));
      },
      scales: {
        x: {
          stacked: true,
          grid: { display: false },
          border: { color: border },
          ticks: {
            color: muted,
            maxRotation: 0,
            autoSkip: true,
            callback(value) {
              return container.clientWidth < PHONE_CHART_WIDTH
                ? data.short_labels[value]
                : this.getLabelForValue(value);
            },
          },
        },
        y: {
          stacked: true,
          beginAtZero: true,
          // With nothing spent the ticks would repeat zero: give the axis 100 units.
          suggestedMax: empty ? 10000 : undefined,
          border: { display: false },
          grid: { color: border, borderDash: [4, 4] },
          ticks: { color: muted, callback: (value) => compactTick(data.symbol, value) },
        },
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          mode: "index",
          axis: "x",
          intersect: false,
          filter: (item) => item.raw !== 0,
          callbacks: {
            label: (item) =>
              `${data.series[item.datasetIndex].label}: ${
                data.series[item.datasetIndex].formatted[item.dataIndex]
              }`,
          },
        },
      },
    },
  };
}

function drawChart(container) {
  const canvas = container.querySelector("canvas");
  if (!(canvas instanceof HTMLCanvasElement) || typeof Chart === "undefined") {
    return;
  }
  const data = JSON.parse(container.dataset.chart ?? "{}");
  charts.get(container)?.destroy();
  const config = data.kind === "bar" ? barConfig(data, container) : doughnutConfig(data);
  charts.set(container, new Chart(canvas, config));
  container.classList.remove(...SKELETON_CLASSES);
  container.setAttribute("data-chart-ready", "");
}

function drawAll() {
  document.querySelectorAll("[data-chart]").forEach(drawChart);
}

drawAll();

// The colours come from the CSS variables, which swap with the colour scheme: draw again.
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", drawAll);
