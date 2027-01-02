const labels = JSON.parse(document.getElementById("chart-labels").textContent);
const values = JSON.parse(document.getElementById("chart-values").textContent);
const canvas = document.getElementById("sales-chart");

if (canvas && window.Chart) {
  new Chart(canvas, {
    type: "bar",
    data: {
      labels,
      datasets: [{
        label: "Sales (₦)",
        data: values,
        backgroundColor: "#4f46e5",
        borderRadius: 6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        y: {
          beginAtZero: true,
          ticks: { callback: (v) => "₦" + v.toLocaleString("en-NG") },
        },
      },
    },
  });
}