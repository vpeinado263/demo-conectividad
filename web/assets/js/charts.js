/* Chart.js configuraciones para el dashboard demo-conectividad */

const CHART_COLORS = {
  sinPool: 'rgba(239, 68, 68, 0.8)',
  sinPoolBorder: '#ef4444',
  conPool: 'rgba(16, 185, 129, 0.8)',
  conPoolBorder: '#10b981'
};

function crearGraficoBenchmark(canvasId, datos) {
  const ctx = document.getElementById(canvasId).getContext('2d');

  return new Chart(ctx, {
    type: 'bar',
    data: {
      labels: ['Sin Pool', 'Con Pool'],
      datasets: [
        {
          label: 'Tiempo Total (ms)',
          data: [datos.tiempoSinPool, datos.tiempoConPool],
          backgroundColor: [CHART_COLORS.sinPool, CHART_COLORS.conPool],
          borderColor: [CHART_COLORS.sinPoolBorder, CHART_COLORS.conPoolBorder],
          borderWidth: 2,
          borderRadius: 8,
          borderSkipped: false
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => `${ctx.parsed.y.toFixed(2)} ms`
          }
        }
      },
      scales: {
        y: {
          beginAtZero: true,
          title: {
            display: true,
            text: 'Tiempo (ms)'
          },
          ticks: {
            callback: v => v.toLocaleString() + ' ms'
          }
        },
        x: {
          title: {
            display: true,
            text: 'Estrategia de Conexión'
          }
        }
      },
      animation: {
        duration: 1000,
        easing: 'easeOutQuart'
      }
    }
  });
}

function crearGraficoLatencia(canvasId, datos) {
  const ctx = document.getElementById(canvasId).getContext('2d');

  return new Chart(ctx, {
    type: 'bar',
    data: {
      labels: ['Sin Pool', 'Con Pool'],
      datasets: [
        {
          label: 'Latencia Promedio (ms)',
          data: [datos.latenciaSinPool, datos.latenciaConPool],
          backgroundColor: [CHART_COLORS.sinPool, CHART_COLORS.conPool],
          borderColor: [CHART_COLORS.sinPoolBorder, CHART_COLORS.conPoolBorder],
          borderWidth: 2,
          borderRadius: 8,
          borderSkipped: false
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => `${ctx.parsed.y.toFixed(2)} ms`
          }
        }
      },
      scales: {
        y: {
          beginAtZero: true,
          title: { display: true, text: 'Latencia (ms)' }
        },
        x: {
          title: { display: true, text: 'Estrategia de Conexión' }
        }
      },
      animation: {
        duration: 1000,
        easing: 'easeOutQuart'
      }
    }
  });
}
