# Web Dashboard — demo-conectividad

Esta carpeta contiene una aplicación web estática (HTML5 + Tailwind CSS vía CDN + Chart.js vía CDN + vanilla JavaScript) diseñada para desplegarse en **Vercel** como vitrina del proyecto para reclutadores.

## Estructura

```
web/
├── index.html
├── vercel.json
├── README.md
└── assets/
    ├── css/
    │   └── style.css
    ├── js/
    │   ├── app.js
    │   └── charts.js
    └── data/
        └── metrics.json
```

## Secciones

1. **Hero técnico** — Enlace al repositorio, stack utilizado (Python 3.12, python-oracledb Thin, Oracle Database Free, Docker/WSL2, Pytest) e insignia "67/67 Tests Passing".
2. **Simulador Benchmark** — Selector de iteraciones (10/30/50) con gráficos comparativos basados en métricas reales del README (6490.92 ms vs 463.13 ms, aceleración 14.0x).
3. **Simulador Fuga de Conexiones** — Visualización interactiva del agotamiento del pool (min=max=3) y disparo de DPY-4005 tras 2001.2 ms.
4. **Visor de Consultas Forenses SQL** — Pestañas con consultas reales a V$SESSION, V$PROCESS y V$SESSION_CONNECT_INFO.
5. **Diagrama src layout** — Representación visual de los módulos construidos en `src/demo_conectividad/`.

## Despliegue en Vercel

1. Instala Vercel CLI (opcional): `npm i -g vercel`
2. Desde la carpeta `web/`, ejecuta: `vercel`
3. O sube la carpeta `web/` a un repositorio y conéctalo a Vercel desde el panel web.

No requiere paso de build. Es estático y se sirve directamente.

## Métricas

Los datos del benchmark se cargan desde `assets/data/metrics.json` y son extraídos del entorno de prueba documentado en el README del proyecto principal.