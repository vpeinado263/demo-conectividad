/* Lógica de interactividad para el dashboard demo-conectividad */

document.addEventListener('DOMContentLoaded', () => {
  cargarMetricas();
  inicializarNavegacion();
  inicializarBenchmark();
  inicializarFuga();
  inicializarPestanasSQL();
});

let graficoBenchmark = null;
let graficoLatencia = null;

/* ------------------------------------------------------------
   1. Cargar métricas desde metrics.json
   ------------------------------------------------------------ */
async function cargarMetricas() {
  try {
    const respuesta = await fetch('./assets/data/metrics.json');
    const metricas = await respuesta.json();

    window.metricas = metricas;

    // Renderizar benchmark inicial (30 iteraciones)
    renderizarBenchmark('30_iteraciones');
  } catch (error) {
    console.error('Error cargando métricas:', error);
  }
}

/* ------------------------------------------------------------
   2. Navegación entre secciones
   ------------------------------------------------------------ */
function inicializarNavegacion() {
  const enlaces = document.querySelectorAll('.nav-link');
  enlaces.forEach(enlace => {
    enlace.addEventListener('click', (e) => {
      e.preventDefault();
      const targetId = enlace.getAttribute('href').substring(1);
      const seccion = document.getElementById(targetId);
      if (seccion) {
        seccion.scrollIntoView({ behavior: 'smooth' });
      }

      // Marcar enlace activo
      enlaces.forEach(el => el.classList.remove('text-blue-600', 'font-semibold'));
      enlaces.forEach(el => el.classList.add('text-gray-600'));
      enlace.classList.remove('text-gray-600');
      enlace.classList.add('text-blue-600', 'font-semibold');
    });
  });
}

/* ------------------------------------------------------------
   3. Simulador Benchmark
   ------------------------------------------------------------ */
function inicializarBenchmark() {
  const selector = document.getElementById('iteraciones-selector');
  if (!selector) return;

  selector.addEventListener('change', (e) => {
    const iteraciones = e.target.value;
    renderizarBenchmark(iteraciones + '_iteraciones');
  });
}

function renderizarBenchmark(clave) {
  const m = window.metricas;
  if (!m || !m.benchmark || !m.benchmark[clave]) return;

  const d = m.benchmark[clave];

  // Actualizar tarjetas métricas
  const elTiempoSinPool = document.getElementById('tiempo-sin-pool');
  const elTiempoConPool = document.getElementById('tiempo-con-pool');
  const elAceleracion = document.getElementById('aceleracion');
  const elAhorro = document.getElementById('ahorro');

  if (elTiempoSinPool) elTiempoSinPool.textContent = d.sin_pool.tiempo_total_ms.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' ms';
  if (elTiempoConPool) elTiempoConPool.textContent = d.con_pool.tiempo_total_ms.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' ms';
  if (elAceleracion) elAceleracion.textContent = d.aceleracion.toFixed(1) + 'x';
  if (elAhorro && d.ahorro_ms) elAhorro.textContent = d.ahorro_ms.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' ms';

  // Actualizar o crear gráficos
  const datosGrafico = {
    tiempoSinPool: d.sin_pool.tiempo_total_ms,
    tiempoConPool: d.con_pool.tiempo_total_ms,
    latenciaSinPool: d.sin_pool.latencia_promedio_ms,
    latenciaConPool: d.con_pool.latencia_promedio_ms
  };

  if (graficoBenchmark) {
    graficoBenchmark.destroy();
  }
  if (graficoLatencia) {
    graficoLatencia.destroy();
  }

  graficoBenchmark = crearGraficoBenchmark('grafico-benchmark', datosGrafico);
  graficoLatencia = crearGraficoLatencia('grafico-latencia', datosGrafico);
}

/* ------------------------------------------------------------
   4. Simulador Fuga de Conexiones (DPY-4005)
   ------------------------------------------------------------ */
function inicializarFuga() {
  const btnOcupar = document.getElementById('btn-ocupar-slot');
  const btnRecuperar = document.getElementById('btn-recuperar-pool');

  if (!btnOcupar || !btnRecuperar) return;

  let slotsOcupados = 0;
  const MAX_SLOTS = 3;

  btnOcupar.addEventListener('click', () => {
    if (slotsOcupados >= MAX_SLOTS) return;

    slotsOcupados++;
    actualizarSlotsFuga(slotsOcupados);

    const estado = document.getElementById('estado-fuga');
    const tiempo = document.getElementById('tiempo-fuga');

    if (slotsOcupados === 1) {
      estado.textContent = 'HTTP 1 → Conexión 1 adquirida y retenida';
      tiempo.textContent = '';
    } else if (slotsOcupados === 2) {
      estado.textContent = 'HTTP 2 → Conexión 2 adquirida y retenida';
    } else if (slotsOcupados === 3) {
      estado.textContent = 'HTTP 3 → Conexión 3 adquirida y retenida. Pool agotado (busy=3, free=0)';
    }

    btnOcupar.disabled = slotsOcupados >= MAX_SLOTS;
  });

  btnRecuperar.addEventListener('click', () => {
    slotsOcupados = 0;
    actualizarSlotsFuga(0);
    btnOcupar.disabled = false;

    document.getElementById('estado-fuga').textContent = 'Pool recuperado. Todas las conexiones liberadas.';
    document.getElementById('tiempo-fuga').textContent = '';
    document.getElementById('error-dpy4005').classList.add('hidden');
  });
}

function actualizarSlotsFuga(cantidad) {
  for (let i = 1; i <= 3; i++) {
    const slot = document.getElementById(`slot-${i}`);
    if (!slot) continue;

    slot.className = 'slot p-4 rounded-lg text-center min-h-[60px] flex flex-col items-center justify-center';
    if (i <= cantidad) {
      slot.classList.add('occupied');
      slot.innerHTML = `<div class="text-red-600 font-bold text-lg">Ocupado</div><div class="text-xs text-red-700">Conexión ${i}</div>`;
    } else {
      slot.classList.add('free');
      slot.innerHTML = `<div class="text-green-600 font-bold text-lg">Libre</div><div class="text-xs text-green-700">Disponible</div>`;
    }
  }

  // Si se llenan los 3 slots, disparar DPY-4005 tras 2001.2 ms
  if (cantidad === 3) {
    setTimeout(() => {
      const estado = document.getElementById('estado-fuga');
      const tiempo = document.getElementById('tiempo-fuga');
      const error = document.getElementById('error-dpy4005');

      estado.textContent = 'HTTP 4 → pool.acquire() esperando...';
      tiempo.textContent = 'Esperando 2000 ms...';

      setTimeout(() => {
        error.classList.remove('hidden');
        estado.textContent = 'DPY-4005: Pool agotado tras 2001.2 ms';
        tiempo.textContent = '2001.2 ms';
        btnOcupar.disabled = true;
      }, 2001);
    }, 100);
  }
}

/* ------------------------------------------------------------
   5. Pestañas de Consultas SQL Forenses
   ------------------------------------------------------------ */
function inicializarPestanasSQL() {
  const pestanas = document.querySelectorAll('[data-tab]');
  const paneles = document.querySelectorAll('[data-panel]');

  pestanas.forEach(pestana => {
    pestana.addEventListener('click', () => {
      // Activar pestaña
      pestanas.forEach(p => {
        p.classList.remove('tab-btn', 'active');
        p.classList.add('tab-btn');
      });
      pestana.classList.add('active');

      // Mostrar panel correspondiente
      const target = pestana.getAttribute('data-tab');
      paneles.forEach(panel => {
        panel.classList.add('hidden');
        if (panel.getAttribute('data-panel') === target) {
          panel.classList.remove('hidden');
        }
      });
    });
  });
}
