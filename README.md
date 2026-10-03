# demo-conectividad
Práctica de conectividad con base de datos ORACLE 

Práctica — Benchmark y Fuga de Conexiones
1. Descripción
Esta práctica reproduce y documenta un ejercicio de conectividad entre una aplicación Python y una base de datos Oracle.

El objetivo fue comprender experimentalmente dos conceptos fundamentales de la conectividad de aplicaciones:

Connection Pooling: comparar el costo de establecer conexiones individuales frente a reutilizar conexiones mediante un pool.

Connection Leak: demostrar cómo una aplicación que adquiere conexiones y no las devuelve puede agotar el pool e impedir que nuevas solicitudes obtengan una conexión disponible.

La práctica fue desarrollada utilizando:

Python 3.12

python-oracledb 26.0.1

Modo Thin

Ubuntu mediante WSL

Docker

Oracle Database Free

Servicio FREEPDB1

SQL*Plus

Oracle SQL Developer

Git/GitHub para documentar y conservar la evidencia del trabajo

El programa utilizado fue demo_conectividad.py, desarrollado como réplica/adaptación del ejercicio presentado durante la clase.

2. Arquitectura del entorno
La práctica se ejecutó con la siguiente estructura:

text
Windows
   │
   ├── WSL / Ubuntu
   │      │
   │      ├── Python 3.12
   │      ├── Virtual Environment (venv)
   │      └── demo_conectividad.py
   │
   └── Docker
          │
          └── Oracle Database Free
                 │
                 └── FREEPDB1
La aplicación Python utiliza python-oracledb en modo Thin, por lo que no requiere instalar Oracle Client para establecer la conexión.

La cadena de conexión utilizada sigue el formato EZCONNECT:

text
localhost:1521/FREEPDB1
3. Preparación del entorno Python
Para aislar las dependencias del proyecto se creó un entorno virtual:

bash
python3 -m venv venv
source venv/bin/activate
Se verificó que Python utilizara el intérprete del entorno virtual:

bash
which python
Resultado:

text
/mnt/d/demo-conectividad/venv/bin/python
También se verificó la versión del controlador:

bash
python -c "import oracledb; print(oracledb.__version__)"
Resultado:

text
26.0.1
Y se comprobó la ubicación del paquete:

text
/mnt/d/demo-conectividad/venv/lib/python3.12/site-packages/oracledb/__init__.py
Esto permitió ejecutar la práctica dentro de un entorno reproducible y separado de la instalación global de Python.

4. Paso 1 — Benchmark: Sin Pool vs. Con Pool
Objetivo
Comparar dos estrategias de conexión:

Sin Connection Pool
Cada consulta establece una conexión individual:

text
Aplicación
    ↓
Crear conexión
    ↓
Ejecutar consulta
    ↓
Cerrar conexión
    ↓
Repetir
Esto implica repetir el costo de establecimiento de conexión.

Con Connection Pool
Las conexiones se mantienen administradas por un pool:

text
Aplicación
    ↓
Connection Pool
   ↙ ↓ ↘
Conn Conn Conn
   ↘ ↓ ↙
  Oracle
La aplicación solicita una conexión disponible, ejecuta la operación y luego la devuelve al pool.

Ejecución
La versión inicial del script proporcionada en la práctica no aceptaba el parámetro --iteraciones.

Se inspeccionó el código mediante:

bash
grep -n "add_argument" demo_conectividad.py
y se comprobó que el argumento no estaba definido.

El programa fue entonces adaptado para aceptar:

text
--iteraciones
con un valor predeterminado de 30.

La ejecución utilizada fue:

bash
python3 demo_conectividad.py --benchmark --iteraciones 30
Resultado obtenido
Los valores obtenidos localmente fueron:

Métrica	Sin Pool	Con Pool
Tiempo total	6490,92 ms	463,13 ms
Latencia promedio	213,85 ms	15,14 ms
Conexiones creadas/destruidas	30	0 durante la ejecución
Factor de aceleración	—	14,0x
Ahorro medido:

text
6027,79 ms
También se realizó una segunda prueba con 10 iteraciones:

Métrica	Sin Pool	Con Pool
Tiempo total	1941,46 ms	156,13 ms
Latencia promedio	193,93 ms	15,47 ms
Factor de aceleración	—	12,4x
Interpretación
El resultado demuestra que, en este entorno concreto, reutilizar conexiones mediante un pool redujo significativamente el costo total de la operación.

El valor de aceleración no debe interpretarse como una constante universal. Los resultados dependen del hardware, WSL, Docker, Oracle, controlador, carga del sistema y cantidad de iteraciones.

Por ese motivo se documentaron los resultados realmente obtenidos durante la ejecución local, en lugar de reemplazarlos por los valores de referencia proporcionados en la consigna.

5. Paso 2 — Simulación de Connection Leak
Objetivo
Simular un error típico de una aplicación web:

text
La aplicación adquiere una conexión
        ↓
utiliza la conexión
        ↓
ocurre un error
        ↓
NO devuelve la conexión al pool
Si este comportamiento se repite, las conexiones disponibles disminuyen hasta que el pool queda agotado.

Configuración
Se configuró un pool con:

text
min=3
max=3
y:

text
getmode=oracledb.POOL_GETMODE_TIMEDWAIT
wait_timeout=2000
Esto permite demostrar de forma controlada el agotamiento del pool.

La prueba se diseñó con tres conexiones disponibles.

Verificación previa
Antes de ejecutar la simulación completa se realizó una prueba aislada del pool:

text
min=3 max=3 busy=0

1 -> busy=1
2 -> busy=2
3 -> busy=3
Esto confirmó que el controlador podía adquirir correctamente las tres conexiones.

Por lo tanto:

text
HTTP 1 → conexión 1
HTTP 2 → conexión 2
HTTP 3 → conexión 3
son operaciones válidas.

6. Ejecución de la fuga
La ejecución final fue:

bash
python3 demo_conectividad.py --leak
El comportamiento obtenido fue:

text
Petición HTTP 1
busy=1 / max=3
libres=2

Petición HTTP 2
busy=2 / max=3
libres=1

Petición HTTP 3
busy=3 / max=3
libres=0
Las tres conexiones fueron deliberadamente retenidas sin ejecutar:

python
pool.release(conn)
Por lo tanto:

text
Conexiones ocupadas = 3
Conexiones máximas  = 3
Conexiones libres    = 0
7. Pool Exhaustion
Se intentó entonces atender una cuarta petición:

text
HTTP 4
Como no existían conexiones libres, el pool esperó hasta alcanzar el timeout configurado.

Resultado:

text
FALLO CRITICO CAPTURADO TRAS 2001.2 ms

Tipo de Excepcion:
DatabaseError

Mensaje:
DPY-4005: timed out waiting for the connection pool to return a connection
Diagnóstico:

text
Pool Exhaustion
La secuencia observada fue:

text
HTTP 1 → acquire → retiene conexión
HTTP 2 → acquire → retiene conexión
HTTP 3 → acquire → retiene conexión

busy = 3
free = 0

HTTP 4
   ↓
pool.acquire()
   ↓
espera 2000 ms
   ↓
DPY-4005
8. Interpretación de DPY-4005
El error:

text
DPY-4005
no significa que Oracle Database se haya detenido.

Significa que la aplicación solicitó una conexión al pool, pero:

todas las conexiones estaban ocupadas;

ninguna fue devuelta durante el período de espera;

se alcanzó el wait_timeout;

el controlador lanzó la excepción.

Esto permite distinguir entre:

text
Database Failure
y:

text
Connection Pool Exhaustion
En este caso se demostró el segundo escenario.

9. Recuperación del pool
La simulación mantuvo las conexiones retenidas durante 15 segundos para permitir observar el estado del sistema.

Finalizado ese período, el programa realizó la liberación:

python
pool.release(conn)
y posteriormente:

python
pool.close()
Resultado:

text
Liberando conexiones fugadas...
Pool cerrado correctamente.
Esto demuestra que la recuperación requiere que la aplicación gestione correctamente el ciclo de vida de las conexiones.

10. Diagnóstico mediante V$SESSION
Durante la práctica se utilizó Oracle SQL*Plus y SQL Developer para consultar las sesiones:

sql
SELECT sid,
       serial#,
       username,
       status,
       last_call_et,
       program
FROM v$session
WHERE type = 'USER';
También se trabajó con el formateo de SQL*Plus:

sql
SET LINESIZE 160
PAGESIZE 50

COL USERNAME FORMAT A12
COL STATUS FORMAT A10
COL PROGRAM FORMAT A32
El objetivo fue relacionar el comportamiento de la aplicación con las sesiones que Oracle mantiene registradas.

Esto permite pasar de una observación puramente Python:

text
pool.busy = 3
a una observación desde el lado del servidor:

text
V$SESSION
11. Diagnóstico forense de sesiones
Como parte de la consigna se analizó la posibilidad de detectar sesiones inactivas mediante:

sql
SELECT sid,
       serial#,
       username,
       status,
       last_call_et AS idle_seg,
       program
FROM v$session
WHERE type = 'USER'
  AND status = 'INACTIVE'
  AND last_call_et > 10;
LAST_CALL_ET permite observar el tiempo transcurrido desde la última actividad de una sesión.

Sin embargo, una sesión INACTIVE no constituye por sí sola una prueba de fuga.

Debe analizarse el contexto de la aplicación, el tiempo de inactividad, el comportamiento esperado del pool y la relación con las sesiones del sistema.

12. Perfil de recursos
La práctica también contempla la creación de un perfil Oracle para limitar determinados recursos:

sql
CREATE PROFILE app_pool_profile LIMIT
    IDLE_TIME 30
    CONNECT_TIME 480
    SESSIONS_PER_USER 25;
Posteriormente:

sql
ALTER USER app_web_service
PROFILE app_pool_profile;
Los parámetros representan:

Parámetro	Función
IDLE_TIME 30	Limita la inactividad de una sesión a 30 minutos
CONNECT_TIME 480	Limita la duración de una sesión a 480 minutos
SESSIONS_PER_USER 25	Limita las sesiones simultáneas del usuario
El perfil constituye una capa adicional de control de recursos, pero no reemplaza la correcta gestión de conexiones en la aplicación.

13. Gestión de credenciales
Se evitó depender exclusivamente de credenciales escritas directamente en el código mediante variables de entorno:

bash
export ORACLE_USER="system"
export ORACLE_PASSWORD="TuPassword"
El programa obtiene los valores mediante:

python
DB_USER = os.environ.get("ORACLE_USER", "system")
DB_PASSWORD = os.environ.get("ORACLE_PASSWORD", "1234")
Esto permite separar la configuración del código fuente.

En un entorno productivo, las credenciales deberían gestionarse mediante mecanismos de secretos apropiados y no mediante contraseñas almacenadas en el repositorio.

14. Evidencia de servicios criptográficos
Como parte de la práctica se utilizó:

sql
SELECT s.sid,
       s.username,
       s.program,
       c.network_service_banner
FROM v$session s
JOIN v$session_connect_info c
  ON s.sid = c.sid
WHERE s.username IS NOT NULL
  AND (
       c.network_service_banner LIKE '%Encryption%'
       OR c.network_service_banner LIKE '%Crypto%'
  );
La consulta permite observar los banners de servicios de red reportados por Oracle para las sesiones.

En la práctica anterior se observaron referencias a:

text
Encryption service
Crypto-checksumming service
Esta evidencia sirve para estudiar la configuración de seguridad de la conexión.

No se debe interpretar únicamente la presencia de un banner como una certificación automática de cumplimiento normativo. La certificación de estándares como PCI DSS requiere evaluar el conjunto de controles y evidencias correspondiente al entorno.

15. Conceptos de conectividad integrados
La práctica permitió relacionar varios conceptos estudiados durante el módulo:

Two-Task Architecture
Separación entre:

text
User Process
      ↓
Oracle Net / TTC
      ↓
Server Process
      ↓
Oracle Database
La aplicación cliente no trabaja directamente sobre la SGA.

TTC
El Two-Task Common actúa dentro de la comunicación de Oracle Net y participa en el intercambio de información entre cliente y servidor.

JDBC / ODBC
Se analizaron las diferencias entre:

JDBC para aplicaciones Java.

ODBC como estándar de acceso utilizado por múltiples herramientas y plataformas.

Oracle Thin como modelo de conexión utilizado por aplicaciones Java y, en este caso, el controlador Python en modo Thin.

Connection Pooling
Se comprobó experimentalmente que un pool permite reutilizar conexiones en lugar de establecer una nueva conexión física para cada operación.

Resource Management
Se estudió la relación entre:

text
Usuarios
   ↓
Solicitudes
   ↓
Connection Pool
   ↓
Conexiones físicas
   ↓
Oracle
El objetivo del pool no es crear una conexión por usuario, sino administrar un conjunto controlado de conexiones reutilizables.

16. Evidencia y control de versiones
El proyecto fue organizado como código independiente y posteriormente subido a GitHub.

El repositorio funciona como evidencia del trabajo práctico realizado y permite conservar:

Código Python.

Configuración del entorno.

Evolución del script.

Adaptaciones realizadas durante la práctica.

Documentación técnica.

Resultados obtenidos.

Relación entre teoría y ejecución.

El uso de Git también permite registrar cambios y mantener una versión reproducible del ejercicio.

17. Resultados finales
La práctica permitió demostrar experimentalmente:

Connection Pooling
La reutilización de conexiones produjo una reducción significativa del tiempo total de ejecución respecto del establecimiento repetido de conexiones.

Resultado de 30 iteraciones:

text
Sin Pool → 6490,92 ms
Con Pool →  463,13 ms

Aceleración medida → 14,0x
Connection Leak
Se retuvieron deliberadamente tres conexiones:

text
busy = 3
free = 0
Una cuarta petición produjo:

text
DPY-4005
después de aproximadamente:

text
2000 ms
Diagnóstico
Se utilizaron herramientas tanto del lado de la aplicación como del lado de Oracle:

text
Python
  ↓
python-oracledb
  ↓
Connection Pool
  ↓
Oracle Database
  ↓
V$SESSION
  ↓
SQL*Plus / SQL Developer
18. Conclusión
La práctica permitió pasar de la teoría de conectividad a una demostración práctica mediante Python y Oracle.

El benchmark mostró el impacto que puede tener la reutilización de conexiones mediante Connection Pooling.

La simulación de Connection Leak permitió observar el escenario contrario: cuando las conexiones adquiridas no son devueltas, el pool puede llegar a MAX, quedar sin conexiones disponibles y provocar errores en nuevas solicitudes.

La experiencia también permitió relacionar la aplicación cliente con las sesiones administradas por Oracle, utilizando Python, SQL*Plus, SQL Developer, V$SESSION y los parámetros de configuración del pool.

El proyecto queda documentado en GitHub como evidencia del código desarrollado, las modificaciones realizadas sobre el ejercicio y los resultados obtenidos durante la ejecución local.

Idea central: una aplicación puede tener muchas solicitudes concurrentes sin necesitar una conexión física por solicitud; un Connection Pool administra y reutiliza un conjunto limitado de conexiones. Pero esa estrategia solo funciona correctamente si las conexiones son devueltas al pool después de ser utilizadas.


