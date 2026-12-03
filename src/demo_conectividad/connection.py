"""
Wrapper de conexión individual y diagnóstico para Oracle Database.

Proporciona una interfaz de alto nivel sobre oracledb.connect para
establecer conexiones, probar conectividad y ejecutar diagnósticos
forenses en V$SESSION y V$PROCESS.
"""

import oracledb
from typing import Tuple, List, Dict, Any

from .config import Config
from .exceptions import TransientError, ConfigError


class OracleConnection:
    """
    Wrapper para conexiones individuales a Oracle Database.
    
    Encapsula la lógica de conexión, prueba y diagnóstico usando
    python-oracledb en modo Thin con sintaxis EZCONNECT.
    """
    
    @staticmethod
    def conectar(config: Config) -> oracledb.Connection:
        """
        Establece una nueva conexión dedicada a Oracle Database.
        
        Args:
            config: Configuración validada con credenciales y DSN.
        
        Retorna:
            oracledb.Connection: Conexión activa lista para usar.
        
        Lanza:
            TransientError: Si falla la conexión por problemas transitorios.
            ConfigError: Si la configuración es inválida.
        """
        try:
            return oracledb.connect(**config.connect_params)
        except oracledb.DatabaseError as e:
            error_code = e.args[0].code if e.args else None
            if error_code in (1017, 12154, 12541, 12545, 12560):
                raise TransientError(f"Error de conexión transitorio: {e}") from e
            raise TransientError(f"Error de base de datos: {e}") from e
        except Exception as e:
            raise TransientError(f"Error inesperado al conectar: {e}") from e
    
    @staticmethod
    def cerrar(conn: oracledb.Connection) -> None:
        """
        Cierra una conexión de forma segura.
        
        Args:
            conn: Conexión a cerrar (puede ser None).
        """
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass  # Best effort cleanup
    
    @staticmethod
    def test_connection(config: Config) -> Tuple[bool, str]:
        """
        Verifica conectividad básica consultando v$pdbs.
        
        Args:
            config: Configuración validada con credenciales y DSN.
        
        Retorna:
            Tupla (ok: bool, mensaje: str).
        """
        conn = None
        try:
            conn = OracleConnection.conectar(config)
            cur = conn.cursor()
            cur.execute(
                "SELECT name, open_mode FROM v$pdbs WHERE name = :1",
                (config.service.upper(),)
            )
            row = cur.fetchone()
            cur.close()
            if row:
                return True, f"Conexion exitosa a PDB '{row[0]}' en modo '{row[1]}'"
            return False, "No se encontro la PDB especificada"
        except Exception as e:
            return False, str(e)
        finally:
            OracleConnection.cerrar(conn)
    
    @staticmethod
    def ejecutar_diagnostico(config: Config) -> Dict[str, Any]:
        """
        Ejecuta diagnóstico forense completo: sesiones, PGA, banners de transporte.
        
        Args:
            config: Configuración validada con credenciales y DSN.
        
        Retorna:
            Dict con claves 'sesiones' (lista de dicts) y 'banners' (lista de strings).
        
        Lanza:
            TransientError: Si falla la conexión o las consultas.
        """
        conn = None
        try:
            conn = OracleConnection.conectar(config)
            cur = conn.cursor()
            
            # 1. Sesiones de usuario y memoria PGA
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
            
            sesiones = []
            for r in rows:
                sid, serial, user, status, idle, pga_u, pga_a, prog = r
                sesiones.append({
                    "sid": sid,
                    "serial": serial,
                    "username": user,
                    "status": status,
                    "idle_seconds": idle,
                    "pga_used_mb": pga_u,
                    "pga_alloc_mb": pga_a,
                    "program": prog
                })
            
            # 2. Información de transporte y cifrado
            cur.execute("""
                SELECT sid, network_service_banner
                FROM v$session_connect_info
                WHERE sid = SYS_CONTEXT('USERENV', 'SID')
            """)
            banners = [f"[SID {b[0]}] {b[1]}" for b in cur.fetchall()]
            
            cur.close()
            return {"sesiones": sesiones, "banners": banners}
        
        except Exception as e:
            raise TransientError(f"Error al consultar el diccionario de datos: {e}") from e
        finally:
            OracleConnection.cerrar(conn)