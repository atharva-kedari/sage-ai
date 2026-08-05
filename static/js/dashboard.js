/* ==========================================================
   Sage - dashboard / reporting logic
   ========================================================== */

async function loadAnalytics() {
  const res = await fetch("/api/analytics");
  const data = await res.json();

  document.getElementById("statConversations").textContent = data.total_conversations;
  document.getElementById("statMessages").textContent = data.total_messages;
  document.getElementById("statUserMessages").textContent = data.user_messages;
  document.getElementById("statAvg").textContent = data.avg_messages_per_conversation;

  const ctx = document.getElementById("messagesChart").getContext("2d");
  const barGradient = ctx.createLinearGradient(0, 0, 0, 280);
  barGradient.addColorStop(0, "#F8D48A");
  barGradient.addColorStop(1, "#C9791E");

  const themeStyles = getComputedStyle(document.documentElement);
  const colorSlate = themeStyles.getPropertyValue("--slate").trim() || "#55635F";
  const colorMist = themeStyles.getPropertyValue("--mist").trim() || "#E3E8E5";

  new Chart(ctx, {
    type: "bar",
    data: {
      labels: data.daily_labels,
      datasets: [
        {
          label: "Messages",
          data: data.daily_counts,
          backgroundColor: barGradient,
          borderRadius: 6,
          maxBarThickness: 42,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          // Fixed colors, not theme variables - --ink-950 flips to
          // near-white in dark mode, which combined with Chart.js's
          // default white tooltip text made it unreadable.
          backgroundColor: "#16302C",
          titleColor: "#F8D48A",
          bodyColor: "#FFFFFF",
          padding: 10,
          cornerRadius: 8,
          titleFont: { family: "'Space Grotesk', sans-serif" },
          bodyFont: { family: "'Inter', sans-serif" },
        },
      },
      scales: {
        y: {
          beginAtZero: true,
          ticks: { precision: 0, color: colorSlate, font: { family: "'Inter', sans-serif" } },
          grid: { color: colorMist },
        },
        x: {
          ticks: { color: colorSlate, font: { family: "'Inter', sans-serif" } },
          grid: { display: false },
        },
      },
    },
  });
}

loadAnalytics();
