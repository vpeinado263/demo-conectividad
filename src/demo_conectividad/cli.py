"""
Interfaz de línea de comandos (CLI) para demo_conectividad.

Replica exactamente el comportamiento del script original:
- 5 modos: --benchmark, --fuga/--leak, --diagnostico, --seguridad, --menu
- Banners con colores ANSI
- argparse con mismos argumentos y ayuda
- Validación temprana de credenciales
- Test de conexión antes de ejecutar (excepto --seguridad)
"""

import sys
import argparse
from typing import Optional

from .config import obtener_config, obtener_config_sin_validar, Config
from .cases import (
    BenchmarkCase,
    LeakCase,
    SecurityCase,
    DiagnosticoCase,
    ResultadoBenchmark,
    ResultadoLeak,
    ResultadoSeguridad,
    ResultadoDiagnostico
)
from .exceptions import ConfigError, TransientError, PoolExhaustionError


# =============================================================================
# COLORES ANSI Y BANNERS (IDÉNTICOS AL ORIGINAL)
# =============================================================================
C_RESET = "\033[0m"
C_BOLD = "\033[1m"
C_BLUE = "\033[34m"
C_GREEN = "\033[32m"
C_YELLOW = "\033[33m"
C_RED = "\033[31m"
C_CYAN = "\033[36m"


def print_banner(title: str) -> None:
    """Imprime un banner decorativo con el título dado."""
    print(f"\n{C_BOLD}{C_BLUE}{'=' * 80}{C_RESET}")
    print(f"{C_BOLD}{C_CYAN}{title}{C_RESET}")
    print(f"{C_BOLD}{C_BLUE}{'=' * 80}{C_RESET}\n")


def imprimir_resultado_benchmark(r: ResultadoBenchmark, config: Config, iteraciones: int) -> None:
    """Imprime resultados del benchmark en formato idéntico al original."""
    print_banner(f"BENCHMARK DE RENDIMIENTO: SIN POOL VS CON POOL ({iteraciones} CONSULTAS)")
    print(f"{C_YELLOW}Cadena de Conexion (EZCONNECT):{C_RESET} {config.dsn}")
    print(f"{C_YELLOW}Usuario Autenticado:{C_RESET} {config.user}\n")
    
    print(f"{C_BOLD}Fase 1: Sin Pool{C_RESET} (Conexion dedicada por request)...")
    print(f"{C_RED}[SIN POOL]{C_RESET} Tiempo total: {r.tiempo_total_no_pool_ms:.2f} ms | Promedio: {r.latencia_promedio_no_pool_ms:.2f} ms\n")
    
    print(f"{C_BOLD}Fase 2: Con Pool{C_RESET} (Reutilizacion de conexiones)...")
    print(f"{C_GREEN}[CON POOL]{C_RESET} Tiempo total: {r.tiempo_total_pool_ms:.2f} ms | Promedio: {r.latencia_promedio_pool_ms:.2f} ms\n")
    
    # Resumen comparativo
    print(f"{C_BOLD}{'=' * 80}{C_RESET}")
    print(f"{C_BOLD}TABLA COMPARATIVA DE RESULTADOS{C_RESET}")
    print(f"{'Metrica':<35} {'Sin Pool (Dedicada)':<20} {'Con Pool (Reutilizada)':<20}")
    print(f"{'-' * 80}")
    print(f"{'Tiempo Total de Ejecucion':<35} {r.tiempo_total_no_pool_ms:.2f} ms{'':<10} {r.tiempo_total_pool_ms:.2f} ms")
    print(f"{'Latencia Promedio por Query':<35} {r.latencia_promedio_no_pool_ms:.2f} ms{'':<10} {r.latencia_promedio_pool_ms:.2f} ms")
    print(f"{'Handshakes TCP y Forks de SO':<35} {iteraciones} creados/destruidos{'':<4} 0 en ejecucion")
    print(f"{'Consumo Transitorio de PGA':<35} {iteraciones * 3} MB aprox.{'':<6} ~15 MB constante")
    print(f"{'-' * 80}")
    print(f"{C_BOLD}{C_GREEN}Factor de Aceleracion: {r.aceleracion:.1f}x MAS RAPIDO{C_RESET} (Ahorro neto: {r.ahorro_ms:.2f} ms)")
    print(f"{C_BOLD}{'=' * 80}{C_RESET}")


def imprimir_resultado_leak(r: ResultadoLeak, duracion_espera: int) -> None:
    """Imprime resultados de la fuga en formato idéntico al original."""
    print_banner("SIMULACION DE FUGA DE CONEXIONES (CONNECTION LEAKS)")
    print(f"{C_YELLOW}Escenario:{C_RESET} Un microservicio web tiene un bug: adquiere conexiones")
    print("del pool pero ante un error NO ejecuta connection.close() / release().\n")
    
    max_conexiones = r.max_conexiones
    print(
        f"Configurando Connection Pool con limite estricto de "
        f"{C_BOLD}MAX={max_conexiones}{C_RESET} conexiones."
    )
    print(
        f"Modo de espera: {C_BOLD}POOL_GETMODE_TIMEDWAIT{C_RESET} "
        f"con timeout de 2000 ms.\n"
    )
    
    # Reproducir el flujo de peticiones
    for p in r.peticiones:
        if p["estado"] == "fugada":
            i = p["peticion"]
            print(f"-> Peticion HTTP {i}: Adquiriendo conexion del pool...")
            print(f"  {C_RED}[FUGA PROVOCADA]{C_RESET} Conexion #{i} quedo retenida.")
            print(
                f"  Estado del pool: "
                f"busy={p['busy']} / max={p['max']} "
                f"libres={p['libres']}"
            )
            print(
                f"  {C_RED}[FUGA PROVOCADA]{C_RESET} "
                f"Conexion #{i} quedo retenida. "
                f"Conexiones libres en pool: {p['libres']}"
            )
        elif p["estado"] == "fallo_pool_exhaustion":
            i = p["peticion"]
            exc = p["excepcion"]
            print(
                f"\n{C_BOLD}"
                f"Intentando atender Peticion HTTP {i} "
                f"(Todas las conexiones agotadas)..."
                f"{C_RESET}"
            )
            print(f"  El pool no tiene conexiones libres.")
            print(
                f"  Se esperará como máximo {C_BOLD}2000 ms{C_RESET} "
                f"antes de lanzar la excepción."
            )
            print(
                f"\n{C_BOLD}{C_RED}"
                f"FALLO CRITICO CAPTURADO TRAS {p['tiempo_fallo_ms']:.1f} ms:"
                f"{C_RESET}"
            )
            print(f"  Tipo de Excepcion: {C_BOLD}{exc['tipo']}{C_RESET}")
            print(f"  Mensaje de Error: {C_RED}{exc['mensaje']}{C_RESET}")
            print(f"  Diagnostico: {C_YELLOW}{exc['diagnostico']}{C_RESET}")
        elif p["estado"] == "fallo_inesperado":
            i = p["peticion"]
            exc = p["excepcion"]
            print(
                f"\n{C_BOLD}"
                f"Intentando atender Peticion HTTP {i} "
                f"(Todas las conexiones agotadas)..."
                f"{C_RESET}"
            )
            print(
                f"\n{C_BOLD}{C_RED}"
                f"FALLO CRITICO CAPTURADO TRAS {p['tiempo_fallo_ms']:.1f} ms:"
                f"{C_RESET}"
            )
            print(f"  Tipo de Excepcion: {C_BOLD}{exc['tipo']}{C_RESET}")
            print(f"  Mensaje de Error: {C_RED}{exc['mensaje']}{C_RESET}")
            print(f"  Diagnostico: {C_YELLOW}{exc['diagnostico']}{C_RESET}")
        elif p["estado"] == "inesperado_exito":
            print(f"{C_YELLOW}Inesperado: Se adquirio conexion extra.{C_RESET}")
    
    # Mantener fuga
    print(
        f"\n{C_CYAN}"
        f"Manteniendo las {r.conexiones_retenidas} conexiones "
        f"huerfanas abiertas {duracion_espera} seg..."
        f"{C_RESET}"
    )
    print(
        f"  Consulta en otra pestana: "
        f"{C_BOLD}"
        "SELECT sid, serial#, username, status, last_call_et "
        "FROM v$session WHERE type='USER'"
        f"{C_RESET}\n"
    )
    
    # Nota: el sleep real ocurrió en la lógica, aquí solo informamos
    print(
        f"\n\n{C_GREEN}"
        "Liberando conexiones fugadas..."
        f"{C_RESET}"
    )
    print(
        f"{C_GREEN}"
        "Pool cerrado correctamente."
        f"{C_RESET}"
    )


def imprimir_resultado_diagnostico(r: ResultadoDiagnostico) -> None:
    """Imprime diagnóstico forense en formato idéntico al original."""
    print_banner("DIAGNOSTICO FORENSE EN V$SESSION Y V$PROCESS (ORACLE 23AI)")
    
    print(f"{C_BOLD}SESIONES DE USUARIO Y CONSUMO DE MEMORIA PGA:{C_RESET}")
    print(f"{'SID':<7}{'SERIAL#':<10}{'USUARIO':<10}{'ESTADO':<10}"
          f"{'IDLE (s)':<10}{'PGA USED':<12}{'PGA ALLOC':<12}PROGRAMA")
    print(f"{'-' * 110}")
    
    for s in r.sesiones:
        c_st = C_GREEN if s["status"] == "ACTIVE" else C_YELLOW
        print(f"{s['sid']:<7}{s['serial']:<10}{s['username']:<10}{c_st}{s['status']:<10}{C_RESET}"
              f"{s['idle_seconds']:<10}{s['pga_used_mb']} MB{'':<5}{s['pga_alloc_mb']} MB{'':<5}{s['program']}")
    
    print(f"{'-' * 110}\n")
    
    print(f"{C_BOLD}INFORMACION DE TRANSPORTE Y CIFRADO DE LA SESION ACTUAL:{C_RESET}")
    for b in r.banners:
        print(f"  {C_CYAN}{b}{C_RESET}")


def imprimir_resultado_seguridad(r: ResultadoSeguridad, config: Config) -> None:
    """Imprime demostración de seguridad en formato idéntico al original."""
    print_banner("SEGURIDAD EN LA CAPA DE CONEXION: HARDCODING VS VARIABLES DE ENTORNO")
    
    print(f"{C_BOLD}1. El Anti-Patron del Hardcoding:{C_RESET}")
    print(f"    {C_RED}user = 'system'{C_RESET}")
    print(f"    {C_RED}password = 'TuPasswordSegura123'{C_RESET}")
    print("    Peligro: Si subis este archivo a Git, la contrasena queda expuesta.")
    print("    Peligro: Cualquiera puede leer la clave con 'strings'.\n")
    
    print(f"{C_BOLD}2. Solucion Profesional con Variables de Entorno:{C_RESET}")
    print("    En la terminal antes de ejecutar:")
    print(f"      {C_GREEN}export ORACLE_USER=\"system\"{C_RESET}")
    print(f"      {C_GREEN}export ORACLE_PASSWORD=\"TuPasswordSegura123\"{C_RESET}")
    print(f"      {C_GREEN}export ORACLE_HOST=\"localhost\"{C_RESET}")
    print(f"      {C_GREEN}export ORACLE_SERVICE=\"FREEPDB1\"{C_RESET}\n")
    
    print("    En el codigo fuente:")
    print(f"      {C_BLUE}user = os.environ.get('ORACLE_USER'){C_RESET}")
    print(f"      {C_BLUE}password = os.environ.get('ORACLE_PASSWORD'){C_RESET}\n")
    
    print(f"{C_BOLD}3. Valores actuales cargados:{C_RESET}")
    print(f"    ORACLE_USER:      {C_GREEN}{r.user}{C_RESET}")
    print(f"    ORACLE_PASSWORD:  {C_GREEN}{r.password_masked}{C_RESET} (oculta)")
    print(f"    ORACLE_DSN:       {C_GREEN}{r.dsn}{C_RESET}")


def menu_interactivo(config: Config) -> None:
    """Ejecuta el menú interactivo idéntico al original."""
    benchmark_case = BenchmarkCase(config)
    leak_case = LeakCase(config)
    diagnostico_case = DiagnosticoCase(config)
    security_case = SecurityCase(config)
    
    while True:
        print_banner("MENU PRACTICO EN CONSOLA")
        print(f"  {C_BOLD}1.{C_RESET} Benchmark de Conectividad (Sin Pool vs Con Pool)")
        print(f"  {C_BOLD}2.{C_RESET} Simular Fuga de Conexiones (Connection Leak)")
        print(f"  {C_BOLD}3.{C_RESET} Diagnostico Forense en Oracle (V$SESSION, V$PROCESS, PGA)")
        print(f"  {C_BOLD}4.{C_RESET} Demostrar Seguridad (Hardcoding vs Variables de Entorno)")
        print(f"  {C_BOLD}5.{C_RESET} Salir")
        
        opcion = input(f"\n{C_BOLD}Seleccione una opcion [1-5]: {C_RESET}").strip()
        
        try:
            if opcion == "1":
                r = benchmark_case.ejecutar()
                imprimir_resultado_benchmark(r, config, 30)
            elif opcion == "2":
                r = leak_case.ejecutar()
                imprimir_resultado_leak(r, 15)
            elif opcion == "3":
                r = diagnostico_case.ejecutar()
                imprimir_resultado_diagnostico(r)
            elif opcion == "4":
                r = security_case.ejecutar()
                imprimir_resultado_seguridad(r, config)
            elif opcion == "5":
                print(f"\n{C_GREEN}Saliendo...{C_RESET}")
                break
            else:
                print(f"{C_RED}Opcion invalida. Intente de nuevo.{C_RESET}")
        except (TransientError, PoolExhaustionError) as e:
            print(f"{C_RED}Error: {e}{C_RESET}")
        except KeyboardInterrupt:
            print(f"\n{C_YELLOW}Interrumpido por el usuario.{C_RESET}")
            break


def main() -> None:
    """Punto de entrada principal CLI - réplica exacta del original."""
    parser = argparse.ArgumentParser(
        description="Demo de Conectividad y Pooling"
    )
    parser.add_argument("--benchmark", action="store_true",
                        help="Ejecutar benchmark Sin Pool vs Con Pool")
    parser.add_argument("--iteraciones", type=int, default=30,
                        help="Cantidad de consultas para el benchmark (por defecto: 30)")
    parser.add_argument("--fuga", "--leak", action="store_true", dest="fuga",
                        help="Simula una fuga de conexiones")
    parser.add_argument("--diagnostico", action="store_true",
                        help="Ejecutar diagnostico forense en V$SESSION y V$PROCESS")
    parser.add_argument("--seguridad", action="store_true",
                        help="Demostrar seguridad: Hardcoding vs Variables de Entorno")
    parser.add_argument("--menu", action="store_true",
                        help="Mostrar menu interactivo")
    
    args = parser.parse_args()
    
    # Modo seguridad: no valida credenciales ni testea conexión
    if args.seguridad:
        config = obtener_config_sin_validar()
        security_case = SecurityCase(config)
        r = security_case.ejecutar()
        imprimir_resultado_seguridad(r, config)
        return
    
    # Otros modos: validar credenciales obligatoriamente
    try:
        config = obtener_config()
    except ConfigError as e:
        print(f"{C_RED}Error: {e}{C_RESET}")
        print("Definí ORACLE_USER y ORACLE_PASSWORD en el entorno o en un archivo .env.")
        print("Copiá .env.example a .env y completá tus valores reales (no commitear .env).")
        sys.exit(1)
    
    # Test de conexión antes de ejecutar
    from .connection import OracleConnection
    ok, msg = OracleConnection.test_connection(config)
    if not ok:
        print(f"{C_RED}Error de conexion: {msg}{C_RESET}")
        sys.exit(1)
    
    # Instanciar casos
    benchmark_case = BenchmarkCase(config)
    leak_case = LeakCase(config)
    diagnostico_case = DiagnosticoCase(config)
    
    # Ejecutar según argumento
    try:
        if args.benchmark:
            r = benchmark_case.ejecutar(args.iteraciones)
            imprimir_resultado_benchmark(r, config, args.iteraciones)
        elif args.fuga:
            r = leak_case.ejecutar()
            imprimir_resultado_leak(r, 15)
        elif args.diagnostico:
            r = diagnostico_case.ejecutar()
            imprimir_resultado_diagnostico(r)
        elif args.menu:
            menu_interactivo(config)
        else:
            parser.print_help()
            print(f"\n{C_YELLOW}Ejemplo:{C_RESET} python demo_conectividad.py --diagnostico")
    except (TransientError, PoolExhaustionError) as e:
        print(f"{C_RED}Error: {e}{C_RESET}")
        sys.exit(1)


if __name__ == "__main__":
    main()