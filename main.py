import os
import json
import logging
from typing import List, Dict, Any
from contextlib import contextmanager
import psycopg2
from psycopg2.extras import RealDictCursor
from fastmcp import FastMCP

# Configuración básica
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

mcp = FastMCP("mcp_rdp")

# --- Configuración DB ---
class Settings:
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", 5432))
    DB_USER = os.environ.get("DB_USER", "postgres")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "password")
    DB_DATABASE = os.environ.get("DB_DATABASE", "rdp_db")

@contextmanager
def get_db_cursor():
    conn = None
    try:
        conn = psycopg2.connect(
            host=Settings.DB_HOST, port=Settings.DB_PORT,
            user=Settings.DB_USER, password=Settings.DB_PASSWORD,
            database=Settings.DB_DATABASE, cursor_factory=RealDictCursor
        )
        yield conn.cursor()
    except Exception as e:
        logger.error(f"Error DB: {e}")
        raise e
    finally:
        if conn: 
            conn.close()

# --- RECURSO: Contexto General (Rápido) ---
@mcp.resource("rdp://historial/{gln}")
def get_process_history(gln: str) -> str:
    """Devuelve el historial general de ejecuciones (cabeceras)."""
    query = """
        SELECT lpr.id, lpr.fecha_inicial, e.descripcion as estado_global
        FROM log_proceso_rdp lpr 
        INNER JOIN estado e ON lpr.estado_id = e.id
        WHERE lpr.gln = %s 
        ORDER BY fecha_inicial DESC LIMIT 5;
    """
    with get_db_cursor() as cur:
        cur.execute(query, (gln,))
        # Default=str maneja las fechas automáticamente de forma simple
        return json.dumps([dict(row) for row in cur.fetchall()], default=str, indent=2)

# --- TOOL: Detalles Específicos (Bajo demanda) ---
@mcp.tool()
def get_last_rdp_execution_files(gln: str) -> str:
    """
    Herramienta CRÍTICA: Busca los archivos individuales del último proceso.
    Úsala SIEMPRE para confirmar que no hubo errores internos, incluso si el proceso global fue exitoso.
    """
    logger.info(f"Tool invocada para GLN: {gln}")
    query = """
        SELECT 
            lar.nombre_archivo,
            lar.observacion,
            e.descripcion as estado_archivo
        FROM log_archivo_rdp lar
        INNER JOIN estado e ON lar.estado_id = e.id
        WHERE lar.log_proceso_id = (
            SELECT lpr.id FROM log_proceso_rdp lpr 
            WHERE lpr.gln = %s 
            ORDER BY lpr.fecha_inicial DESC LIMIT 1
        );
    """
    try:
        with get_db_cursor() as cur:
            cur.execute(query, (gln,))
            rows = cur.fetchall()
            return json.dumps([dict(row) for row in rows], default=str)
    except Exception as e:
        return f"Error ejecutando tool: {str(e)}"

@mcp.prompt()
def auditar_calidad_rdp(gln: str) -> str:
    """
    Guía para realizar una auditoría completa de un cliente RDP.
    """
    return f"""
    Eres un experto en Integración de Datos. Audita el cliente con GLN {gln}.

    TU MISIÓN:
    1. Lee el recurso 'rdp://historial/{gln}' para tener contexto de las fechas.
    2. **PASO OBLIGATORIO:** Ejecuta la herramienta 'get_last_rdp_execution_files'.
       *No confíes solo en el historial general.* A veces el proceso dice "EXITOSO" pero un archivo interno falló.
    
    3. Analiza la respuesta de la herramienta:
       - Si algún archivo tiene estado diferente a 'PROCESADO' o 'EXITOSO', repórtalo como ALERTA.
       - Muestra qué archivo falló y su observación.

    4. Conclusión:
       Indica si el cliente requiere soporte técnico inmediato.
    """

if __name__ == "__main__":
    mcp.run(
        transport="sse",
        host="0.0.0.0",
        port=3000
    )