#!/usr/bin/env python3
"""
DEMOSTRACIÓN PRÁCTICA DE CONECTIVIDAD EN ORACLE DATABASE
Módulo 5 - Clases 42 y 43: Conectividad JDBC/ODBC, Connection Pooling y Seguridad

Práctica desarrollada a partir de la consigna del curso y adaptada
para realizar las pruebas de forma local con Python y Oracle Database.

El script permite demostrar desde la consola:

1. BENCHMARK DE RENDIMIENTO
   Comparación entre conexiones sin Connection Pool y conexiones reutilizadas
   mediante un Connection Pool.

2. FUGA DE CONEXIONES (CONNECTION LEAK)
   Simulación de conexiones retenidas intencionalmente hasta provocar el
   agotamiento del pool y la excepción DPY-4005.

3. DIAGNÓSTICO DE LA BASE DE DATOS
   Consulta de sesiones y procesos Oracle mediante vistas dinámicas como
   V$SESSION y V$PROCESS.

4. SEGURIDAD DE CREDENCIALES
   Demostración del uso de variables de entorno para evitar almacenar
   credenciales directamente en el código fuente.

5. CONECTIVIDAD ORACLE DESDE PYTHON
   Uso de python-oracledb en modo Thin para establecer conexiones con
   Oracle Database mediante Oracle Net / EZCONNECT.

USO:

    python3 demo_conectividad.py --diagnostico

    python3 demo_conectividad.py --benchmark
    python3 demo_conectividad.py --benchmark --iteraciones 30

    python3 demo_conectividad.py --fuga
    python3 demo_conectividad.py --leak

    python3 demo_conectividad.py --seguridad

    python3 demo_conectividad.py --menu

NOTA:
Los resultados del benchmark dependen del entorno de ejecución, la
configuración de Oracle Database, la red y los recursos disponibles.
Por este motivo, los valores obtenidos localmente deben interpretarse
como mediciones experimentales y no como valores universales.
"""

import sys
import os
import time
import argparse
from dotenv import load_dotenv

try:
    import oracledb
except ImportError:
    print("Error: El paquete 'oracledb' no esta instalado. Instalar con: pip install oracledb")
    sys.exit(1)

load_dotenv()

# ============================================================================
# MI CONFIGURACION DE CONEXION (Variables de entorno con fallback a defaults locales)
# ===========================================================================

DB_HOST = os.environ.get("ORACLE_HOST", "localhost")
DB_PORT = int(os.environ.get("ORACLE_PORT", "1521"))
DB_SERVICE = os.environ.get("ORACLE_SERVICE", "FREEPDB1")
DB_USER = os.environ.get("ORACLE_USER")
DB_PASSWORD = os.environ.get("ORACLE_PASSWORD")

DSN = f"{DB_HOST}:{DB_PORT}/{DB_SERVICE}"

# =============================================================================
# COLORES ANSI PARA SALIDA EN CONSOLA
# =============================================================================
C_RESET = "\033[0m"
C_BOLD = "\033[1m"
C_BLUE = "\033[34m"
C_GREEN = "\033[32m"
C_YELLOW = "\033[33m"
C_RED = "\033[31m"
C_CYAN = "\033[36m"


def print_banner(title):
    print(f"\n{C_BOLD}{C_BLUE}{'=' * 80}{C_RESET}")
    print(f"{C_BOLD}{C_CYAN}{title}{C_RESET}")
    print(f"{C_BOLD}{C_BLUE}{'=' * 80}{C_RESET}\n")


def test_connection():
    """Verifica que el conector de Oracle este encendido y respondiendo."""
    try:
        conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DSN)
        cur = conn.cursor()
        cur.execute(
            "SELECT name, open_mode FROM v$pdbs WHERE name = :1",
            (DB_SERVICE.upper(),)
        )
        row = cur.fetchone()
        cur.close()
        conn.close()
        if row:
            return True, f"Conexion exitosa a PDB '{row[0]}' en modo '{row[1]}'"
        return False, "No se encontro la PDB especificada"
    except Exception as e:
        return False, str(e)


# =============================================================================
# CASO 1: BENCHMARK DE RENDIMIENTO (SIN POOL VS CON POOL)
# =============================================================================
def ejecutar_benchmark(iteraciones=30):
    print_banner(f"BENCHMARK DE RENDIMIENTO: SIN POOL VS CON POOL ({iteraciones} CONSULTAS)")
    print(f"{C_YELLOW}Cadena de Conexion (EXCONNECT):{C_RESET} {DSN}")
    print(f"{C_YELLOW}Usuario Autenticado:{C_RESET} {DB_USER}\n")

    # --- Fase 1: Sin Pool ---
    print(f"{C_BOLD}Fase 1: Sin Pool{C_RESET} (Conexion dedicada por request)...")
    t0_no_pool = time.perf_counter()
    latencias_no_pool = []

    for i in range(1, iteraciones + 1):
        t_req_start = time.perf_counter()
        conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DSN)
        cur = conn.cursor()
        cur.execute("SELECT SYSDATE FROM DUAL")
        cur.fetchall()
        cur.close()
        conn.close()
        t_req = (time.perf_counter() - t_req_start) * 1000
        latencias_no_pool.append(t_req)
        sys.stdout.write(f"\r  Progreso: [{i}/{iteraciones}] - Ultima conexion: {t_req:.1f} ms")
        sys.stdout.flush()

    tiempo_total_no_pool = (time.perf_counter() - t0_no_pool) * 1000
    avg_no_pool = sum(latencias_no_pool) / len(latencias_no_pool)
    print(f"\n{C_RED}[SIN POOL]{C_RESET} Tiempo total: {tiempo_total_no_pool:.2f} ms | Promedio: {avg_no_pool:.2f} ms\n")

    # --- Fase 2: Con Pool ---
    print(f"{C_BOLD}Fase 2: Con Pool{C_RESET} (Reutilizacion de conexiones)...")
    pool = oracledb.create_pool(
        user=DB_USER, password=DB_PASSWORD, dsn=DSN,
        min=2, max=5, increment=1
    )
    t0_pool = time.perf_counter()
    latencias_pool = []

    for i in range(1, iteraciones + 1):
        t_req_start = time.perf_counter()
        conn = pool.acquire()
        cur = conn.cursor()
        cur.execute("SELECT SYSDATE FROM DUAL")
        cur.fetchall()
        cur.close()
        pool.release(conn)
        t_req = (time.perf_counter() - t_req_start) * 1000
        latencias_pool.append(t_req)
        sys.stdout.write(f"\r  Progreso: [{i}/{iteraciones}] - Ultimo prestamo: {t_req:.2f} ms")
        sys.stdout.flush()

    tiempo_total_pool = (time.perf_counter() - t0_pool) * 1000
    avg_pool = sum(latencias_pool) / len(latencias_pool)
    pool.close()
    print(f"\n{C_GREEN}[CON POOL]{C_RESET} Tiempo total: {tiempo_total_pool:.2f} ms | Promedio: {avg_pool:.2f} ms\n")

    # --- Resumen ---
    aceleracion = tiempo_total_no_pool / tiempo_total_pool if tiempo_total_pool > 0 else 1.0
    ahorro_ms = tiempo_total_no_pool - tiempo_total_pool

    print(f"{C_BOLD}{'=' * 80}{C_RESET}")
    print(f"{C_BOLD}TABLA COMPARATIVA DE RESULTADOS{C_RESET}")
    print(f"{'Metrica':<35} {'Sin Pool (Dedicada)':<20} {'Con Pool (Reutilizada)':<20}")
    print(f"{'-' * 80}")
    print(f"{'Tiempo Total de Ejecucion':<35} {tiempo_total_no_pool:.2f} ms{'':<10} {tiempo_total_pool:.2f} ms")
    print(f"{'Latencia Promedio por Query':<35} {avg_no_pool:.2f} ms{'':<10} {avg_pool:.2f} ms")
    print(f"{'Handshakes TCP y Forks de SO':<35} {iteraciones} creados/destruidos{'':<4} 0 en ejecucion")
    print(f"{'Consumo Transitorio de PGA':<35} {iteraciones * 3} MB aprox.{'':<6} ~15 MB constante")
    print(f"{'-' * 80}")
    print(f"{C_BOLD}{C_GREEN}Factor de Aceleracion: {aceleracion:.1f}x MAS RAPIDO{C_RESET} (Ahorro neto: {ahorro_ms:.2f} ms)")
    print(f"{C_BOLD}{'=' * 80}{C_RESET}")


# =============================================================================
# CASO 2: SIMULACION DE FUGA DE CONEXIONES (CONNECTION LEAKS)
# =============================================================================
def simular_fuga(duracion_espera_segundos=15):
    print_banner("SIMULACION DE FUGA DE CONEXIONES (CONNECTION LEAKS)")
    print(f"{C_YELLOW}Escenario:{C_RESET} Un microservicio web tiene un bug: adquiere conexiones")
    print("del pool pero ante un error NO ejecuta connection.close() / release().\n")

    max_conexiones = 3

    print(
        f"Configurando Connection Pool con limite estricto de "
        f"{C_BOLD}MAX={max_conexiones}{C_RESET} conexiones."
    )
    print(
        f"Modo de espera: {C_BOLD}POOL_GETMODE_TIMEDWAIT{C_RESET} "
        f"con timeout de 2000 ms.\n"
    )

    pool = oracledb.create_pool(
        user=DB_USER,
        password=DB_PASSWORD,
        dsn=DSN,
        min=max_conexiones,
        max=max_conexiones,

        getmode=oracledb.POOL_GETMODE_TIMEDWAIT,
        wait_timeout=2000
    )

    conexiones_fugadas = []

    try:

        # ---------------------------------------------------------
        # PETICIONES 1, 2 y 3
        # Cada una adquiere una conexión y deliberadamente
        # NO la devuelve al pool.
        # ---------------------------------------------------------
        for i in range(1, max_conexiones + 1):

            print(
                f"-> Peticion HTTP {i}: "
                f"Adquiriendo conexion del pool..."
            )

            conn = pool.acquire()

            cur = conn.cursor()
            cur.execute(f"SELECT 'Sesion Fugada #{i}' FROM DUAL")
            cur.fetchone()
            cur.close()

            # =====================================================
            # ESTA ES LA FUGA
            # =====================================================
            # Normalmente deberíamos hacer:
            #
            #     pool.release(conn)
            #
            # Pero NO lo hacemos.
            #
            # La conexión queda retenida por este programa.
            # =====================================================

            conexiones_fugadas.append(conn)

            print(
                f"  {C_RED}[FUGA PROVOCADA]{C_RESET} "
                f"Conexion #{i} quedo retenida."
            ) 

            print(
                f"  Estado del pool: "
                f"busy={pool.busy} / max={pool.max} "
                f"→ libres={pool.max - pool.busy}"
            )

            conexiones_libres = max_conexiones - len(conexiones_fugadas)

            print(
                f"  {C_RED}[FUGA PROVOCADA]{C_RESET} "
                f"Conexion #{i} quedo retenida. "
                f"Conexiones libres en pool: {conexiones_libres}"
            )

            time.sleep(0.5)

        # ---------------------------------------------------------
        # PETICION 4
        # Las 3 conexiones están retenidas.
        # El pool está completamente ocupado.
        # ---------------------------------------------------------

        print(
            f"\n{C_BOLD}"
            f"Intentando atender Peticion HTTP {max_conexiones + 1} "
            f"(Todas las conexiones agotadas)..."
            f"{C_RESET}"
        )

        print(
            f"  El pool no tiene conexiones libres."
        )
        print(
            f"  Se esperará como máximo {C_BOLD}2000 ms{C_RESET} "
            f"antes de lanzar la excepción."
        )

        t_start = time.perf_counter()

        try:

            # Esta llamada queda esperando porque:
            #
            # MAX = 3
            # OCUPADAS = 3
            # LIBRES = 0
            #
            # Después de 2000 ms debe fallar.

            conn_extra = pool.acquire()

            print(
                f"{C_YELLOW}"
                "Inesperado: Se adquirio conexion extra."
                f"{C_RESET}"
            )

            pool.release(conn_extra)

        except Exception as e:

            t_fail = (time.perf_counter() - t_start) * 1000

            print(
                f"\n{C_BOLD}{C_RED}"
                f"FALLO CRITICO CAPTURADO TRAS {t_fail:.1f} ms:"
                f"{C_RESET}"
            )

            print(
                f"  Tipo de Excepcion: "
                f"{C_BOLD}{type(e).__name__}{C_RESET}"
            )

            print(
                f"  Mensaje de Error: "
                f"{C_RED}{e}{C_RESET}"
            )

            print(
                f"  Diagnostico: "
                f"{C_YELLOW}"
                "Pool Exhaustion (Agotamiento total)."
                f"{C_RESET}"
            )

        # ---------------------------------------------------------
        # MANTENER LA FUGA DURANTE 15 SEGUNDOS
        # ---------------------------------------------------------

        print(
            f"\n{C_CYAN}"
            f"Manteniendo las {max_conexiones} conexiones "
            f"huerfanas abiertas {duracion_espera_segundos} seg..."
            f"{C_RESET}"
        )

        print(
            f"  Consulta en otra pestana: "
            f"{C_BOLD}"
            "SELECT sid, serial#, username, status, last_call_et "
            "FROM v$session WHERE type='USER'"
            f"{C_RESET}\n"
        )

        for s in range(duracion_espera_segundos, 0, -1):

            sys.stdout.write(
                f"\r  Tiempo restante: {s:02d} segundos... "
            )

            sys.stdout.flush()

            time.sleep(1)

    finally:

        # ---------------------------------------------------------
        # LIMPIEZA
        # Ahora SI devolvemos las conexiones al pool.
        # ---------------------------------------------------------

        print(
            f"\n\n{C_GREEN}"
            "Liberando conexiones fugadas..."
            f"{C_RESET}"
        )

        for conn in conexiones_fugadas:

            try:
                pool.release(conn)
            except Exception as e:
                print(
                    f"{C_YELLOW}"
                    f"Advertencia al liberar conexion: {e}"
                    f"{C_RESET}"
                )

        pool.close()

        print(
            f"{C_GREEN}"
            "Pool cerrado correctamente."
            f"{C_RESET}"
        )

# =============================================================================
# CASO 3: DIAGNOSTICO FORENSE EN EL DICCIONARIO ORACLE
# =============================================================================
def ejecutar_diagnostico():
    print_banner("DIAGNOSTICO FORENSE EN V$SESSION Y V$PROCESS (ORACLE 23AI)")
    try:
        conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DSN)
        cur = conn.cursor()

        # --- 1. Sesiones de usuario y memoria PGA ---
        sql_sesiones = """
            SELECT s.sid,
                   s.serial#,
                   s.username,
                   s.status,
                   s.last_call_et,
                   ROUND(p.pga_used_mem / 1024 / 1024, 2) AS pga_used_mb,
                   ROUND(p.pga_alloc_mem / 1024 / 1024, 2) AS pga_alloc_mb,
                   s.program
            FROM v$session s
            JOIN v$process p ON s.paddr = p.addr
            WHERE s.username IS NOT NULL
            ORDER BY s.last_call_et DESC
        """
        cur.execute(sql_sesiones)
        rows = cur.fetchall()

        print(f"{C_BOLD}SESIONES DE USUARIO Y CONSUMO DE MEMORIA PGA:{C_RESET}")
        print(f"{'SID':<7}{'SERIAL#':<10}{'USUARIO':<10}{'ESTADO':<10}"
              f"{'IDLE (s)':<10}{'PGA USED':<12}{'PGA ALLOC':<12}PROGRAMA")
        print(f"{'-' * 110}")

        for r in rows:
            sid, serial, user, status, idle, pga_u, pga_a, prog = r
            c_st = C_GREEN if status == "ACTIVE" else C_YELLOW
            print(f"{sid:<7}{serial:<10}{user:<10}{c_st}{status:<10}{C_RESET}"
                  f"{idle:<10}{pga_u} MB{'':<5}{pga_a} MB{'':<5}{prog}")

        print(f"{'-' * 110}\n")

        # --- 2. Informacion de transporte y cifrado ---
        cur.execute("""
            SELECT sid, network_service_banner
            FROM v$session_connect_info
            WHERE sid = SYS_CONTEXT('USERENV', 'SID')
        """)
        banners = cur.fetchall()

        print(f"{C_BOLD}INFORMACION DE TRANSPORTE Y CIFRADO DE LA SESION ACTUAL:{C_RESET}")
        for b in banners:
            print(f"  [SID {b[0]}] {C_CYAN}{b[1]}{C_RESET}")

        cur.close()
        conn.close()

    except Exception as e:
        print(f"{C_RED}Error al consultar el diccionario de datos: {e}{C_RESET}")


# =============================================================================
# CASO 4: SEGURIDAD: HARDCODING VS VARIABLES DE ENTORNO
# =============================================================================
def demostrar_seguridad():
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
    print(f"    ORACLE_USER:      {C_GREEN}{DB_USER}{C_RESET}")
    print(f"    ORACLE_PASSWORD:  {C_GREEN}{'*' * len(DB_PASSWORD)}{C_RESET} (oculta)")
    print(f"    ORACLE_DSN:       {C_GREEN}{DSN}{C_RESET}")


# =============================================================================
# MENU INTERACTIVO
# =============================================================================
def menu():
    while True:
        print_banner("MENU PRACTICO EN CONSOLA")
        print(f"  {C_BOLD}1.{C_RESET} Benchmark de Conectividad (Sin Pool vs Con Pool)")
        print(f"  {C_BOLD}2.{C_RESET} Simular Fuga de Conexiones (Connection Leak)")
        print(f"  {C_BOLD}3.{C_RESET} Diagnostico Forense en Oracle (V$SESSION, V$PROCESS, PGA)")
        print(f"  {C_BOLD}4.{C_RESET} Demostrar Seguridad (Hardcoding vs Variables de Entorno)")
        print(f"  {C_BOLD}5.{C_RESET} Salir")

        opcion = input(f"\n{C_BOLD}Seleccione una opcion [1-5]: {C_RESET}").strip()

        if opcion == "1":
            ejecutar_benchmark()
        elif opcion == "2":
            simular_fuga()
        elif opcion == "3":
            ejecutar_diagnostico()
        elif opcion == "4":
            demostrar_seguridad()
        elif opcion == "5":
            print(f"\n{C_GREEN}Saliendo...{C_RESET}")
            break
        else:
            print(f"{C_RED}Opcion invalida. Intente de nuevo.{C_RESET}")

# =============================================================================
# PUNTO DE ENTRADA PRINCIPAL (argparse)
# =============================================================================
def main():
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

    # Validacion temprana de credenciales antes de intentar conectar
    if not DB_USER or not DB_PASSWORD:
        print(f"{C_RED}Error: Faltan credenciales de Oracle.{C_RESET}")
        print("Definí ORACLE_USER y ORACLE_PASSWORD en el entorno o en un archivo .env.")
        print("Copiá .env.example a .env y completá tus valores reales (no commitear .env).")
        sys.exit(1)

    # Verificar conexion antes de ejecutar cualquier caso
    ok, msg = test_connection()
    if not ok:
        print(f"{C_RED}Error de conexion: {msg}{C_RESET}")
        sys.exit(1)

    # Ejecutar segun el argumento recibido
    if args.benchmark:
         ejecutar_benchmark(args.iteraciones)
    elif args.fuga:
        simular_fuga()
    elif args.diagnostico:
        ejecutar_diagnostico()
    elif args.seguridad:
        demostrar_seguridad()
    elif args.menu:
        menu()
    else:
        parser.print_help()
        print(f"\n{C_YELLOW}Ejemplo:{C_RESET} python3 demo_conectividad.py --diagnostico")


if __name__ == "__main__":
    main()
