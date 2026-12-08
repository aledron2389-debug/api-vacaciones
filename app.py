"""
API REST — Solicitud de vacaciones (práctica n8n, Parte III).

Flask + PostgreSQL (Neon, vía DATABASE_URL). Es la API en la nube que
reemplaza a los dos nodos de Postgres del flujo de n8n:

    Postgres "Obtener días libres"  -> GET  /api/dias-libres?email=...
    Postgres "Restar días de vacaciones" (Update) -> PUT /api/dias-libres/<id>/restar

La tabla es dias_libres, en la misma base neondb del proyecto Neon
solicitudes-soporte-tecnico, junto a la tabla solicitudes. Por eso la
DATABASE_URL es la misma que ya usan los nodos de Postgres de n8n:
NO se escribe ninguna contraseña en este código; se configura como
variable de entorno en el panel del hosting (Render u otro).

Respuestas planas a propósito: el GET devuelve la fila directamente
(id, email, vacation_days, sick_days) para que en n8n el $json del
nodo HTTP Request tenga vacation_days en el mismo lugar que lo tenía
el nodo de Postgres, y las expresiones del IF no cambien.

Endpoints:
    GET  /health
    GET  /api/dias-libres?email=<correo>   Una fila por correo
    GET  /api/dias-libres/<id>             Una fila por id
    PUT  /api/dias-libres/<id>/restar      Resta días (cuerpo {"dias": N})

Autor: Alejandro Sánchez Melchor — 2021330281
Materia: Programación en ambiente cliente servidor
Docente: Ing. Alex Ramírez Galindo
"""

import os

from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)


# ---------------------------------------------------------------------------
# Conexión (Neon, por variable de entorno)
# ---------------------------------------------------------------------------
def conectar():
    """Abre una conexión a Neon con DATABASE_URL. Una por operación."""
    import psycopg2
    import psycopg2.extras

    url = os.environ.get("DATABASE_URL") or os.environ.get(
        "URL_DE_LA_BASE_DE_DATOS"
    )
    if not url:
        raise RuntimeError(
            "Falta DATABASE_URL. Configúrala en el panel del hosting "
            "con el valor que entrega Neon (la misma que usa n8n)."
        )
    conn = psycopg2.connect(url)
    return conn


def fila_a_dict(cursor, fila):
    """Convierte una fila de psycopg2 a dict con los nombres de columna."""
    columnas = [d[0] for d in cursor.description]
    return dict(zip(columnas, fila))


def error(mensaje, codigo):
    """Respuesta de error uniforme en JSON."""
    return jsonify({"ok": False, "error": mensaje}), codigo


@app.errorhandler(404)
def no_encontrado(_e):
    return error("Ruta no encontrada.", 404)


@app.errorhandler(405)
def metodo_no_permitido(_e):
    return error("Método no permitido en esta ruta.", 405)


@app.errorhandler(500)
def error_interno(_e):
    return error("Error interno del servidor.", 500)


# ---------------------------------------------------------------------------
# Salud
# ---------------------------------------------------------------------------
@app.route("/health", methods=["GET"])
def health():
    """GET /health — comprobación rápida de que la API responde."""
    try:
        conn = conectar()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.fetchone()
        conn.close()
        base = "postgres (Neon)"
    except Exception as exc:  # noqa: BLE001 — el mensaje va al cliente
        return jsonify({"ok": False, "status": "error",
                        "error": str(exc)}), 500
    return jsonify({"ok": True, "status": "ok",
                    "servicio": "api-vacaciones",
                    "base_datos": base}), 200


# ---------------------------------------------------------------------------
# Días libres
# ---------------------------------------------------------------------------
@app.route("/api/dias-libres", methods=["GET"])
def obtener_por_email():
    """GET /api/dias-libres?email=aledron2389@gmail.com

    Devuelve la fila plana: id, email, vacation_days, sick_days.
    Es lo que hacía el SELECT del nodo Postgres "Obtener días libres".
    """
    email = (request.args.get("email") or "").strip()
    if not email:
        return error("Falta el parámetro ?email=.", 400)

    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, email, vacation_days, sick_days "
            "FROM dias_libres WHERE email = %s",
            (email,),
        )
        fila = cur.fetchone()
        if fila is None:
            return error("No existe un registro con el email %s." % email, 404)
        registro = fila_a_dict(cur, fila)
    finally:
        conn.close()

    registro["ok"] = True
    return jsonify(registro), 200


@app.route("/api/dias-libres/<int:registro_id>", methods=["GET"])
def obtener_por_id(registro_id):
    """GET /api/dias-libres/1 — una fila por id."""
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, email, vacation_days, sick_days "
            "FROM dias_libres WHERE id = %s",
            (registro_id,),
        )
        fila = cur.fetchone()
        if fila is None:
            return error("No existe un registro con id %s." % registro_id, 404)
        registro = fila_a_dict(cur, fila)
    finally:
        conn.close()

    registro["ok"] = True
    return jsonify(registro), 200


@app.route("/api/dias-libres/<int:registro_id>/restar", methods=["PUT"])
def restar_dias(registro_id):
    """PUT /api/dias-libres/1/restar — resta días de vacaciones.

    Cuerpo JSON: { "dias": 3 }
    La resta se hace en el servidor (vacation_days - dias), así n8n
    ya no depende de expresiones .item/.first() que fallaron el 5 de
    diciembre con NaN. Si no hay suficientes días, devuelve 400 y NO
    descuenta nada. Devuelve la fila actualizada, plana.
    """
    if not request.is_json:
        return error("El cuerpo debe ser JSON (Content-Type: application/json).", 400)
    datos = request.get_json(silent=True) or {}
    try:
        dias = int(datos.get("dias"))
    except (TypeError, ValueError):
        return error('"dias" debe ser un número entero de días a restar.', 400)
    if dias <= 0:
        return error('"dias" debe ser mayor que 0.', 400)

    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, email, vacation_days, sick_days "
            "FROM dias_libres WHERE id = %s",
            (registro_id,),
        )
        fila = cur.fetchone()
        if fila is None:
            return error("No existe un registro con id %s." % registro_id, 404)
        registro = fila_a_dict(cur, fila)

        if registro["vacation_days"] < dias:
            return jsonify({
                "ok": False,
                "error": "No tiene suficiente tiempo libre, cuenta con: %s."
                         % registro["vacation_days"],
                "vacation_days": registro["vacation_days"],
            }), 400

        cur.execute(
            "UPDATE dias_libres SET vacation_days = vacation_days - %s "
            "WHERE id = %s",
            (dias, registro_id),
        )
        conn.commit()
        cur.execute(
            "SELECT id, email, vacation_days, sick_days "
            "FROM dias_libres WHERE id = %s",
            (registro_id,),
        )
        registro = fila_a_dict(cur, cur.fetchone())
    finally:
        conn.close()

    registro["ok"] = True
    registro["mensaje"] = "Días restados."
    return jsonify(registro), 200


if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=puerto, debug=False)
