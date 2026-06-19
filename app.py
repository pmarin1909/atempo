from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory, jsonify
from models import db, Banda, Usuario, Evento, Asistencia, Mensaje, Partitura, Proyecto
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
from datetime import datetime, timedelta
import os
import math
from google.oauth2 import service_account
from googleapiclient.discovery import build
import unicodedata
from zoneinfo import ZoneInfo

app = Flask(__name__)

basedir = os.path.abspath(os.path.dirname(__file__))

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'unionmusical.db')

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

SECRET_KEY = os.environ.get('SECRET_KEY')

if not SECRET_KEY:
    raise RuntimeError('Falta definir la variable de entorno SECRET_KEY.')

app.config['SECRET_KEY'] = SECRET_KEY

# --- CONFIGURACIÓN DE GOOGLE DRIVE ---

SCOPES = ['https://www.googleapis.com/auth/drive.readonly']
SERVICE_ACCOUNT_FILE = os.environ.get(
    'GOOGLE_APPLICATION_CREDENTIALS',
    os.path.join(basedir, 'credentials.json')
)

CARPETA_PARTITURAS_ID = os.environ.get('CARPETA_PARTITURAS_ID')
CARPETA_DOCUMENTOS_ID = os.environ.get('CARPETA_DOCUMENTOS_ID')

if not CARPETA_PARTITURAS_ID or not CARPETA_DOCUMENTOS_ID:
    raise RuntimeError(
        'Faltan definir las variables de entorno CARPETA_PARTITURAS_ID y/o CARPETA_DOCUMENTOS_ID.'
    )

# --- CONFIGURACIÓN DE FOTO DE PERFIL ---
UPLOAD_FOLDER = os.path.join(basedir, 'static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

# ==========================================
# ------------ INICIALIZACIÓN --------------
# ==========================================

db.init_app(app)

def inicializar_base_de_datos():
    with app.app_context():
        db.create_all()

        banda = Banda.query.filter_by(nombre="Unión Musical de Cieza").first()
        if not banda:
            banda = Banda(
                nombre="Unión Musical de Cieza",
                logo="logo-umc.svg",
                descripcion="La banda del pueblo"
            )
            db.session.add(banda)
            db.session.commit()
            print("✅ Banda principal creada.")

        master = Usuario.query.filter_by(mail="master@atempo.com").first()
        if not master:
            nuevo_master = Usuario(
                nombre="Master",
                apellidos="Atempo",
                mail="master@atempo.com",

                password=generate_password_hash("MasterSecureKey2026!"), 
                instrumento="Soporte Técnico",
                rol="admin",
                genero="0",
                banda_id=banda.id
            )
            db.session.add(nuevo_master)
            db.session.commit()
            print("🔐 Usuario Maestro de seguridad creado correctamente.")

# ==========================================
# -------------- DECORADORES ---------------
# ==========================================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):

        if 'usuario_nombre' not in session:

            flash('Debe iniciar sesión en su cuenta', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):

        if session.get('rol') != 'admin':
            flash('Acceso denegado. Esta sección es solo para la dirección de la banda.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def director_o_admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):

        if session.get('rol') not in ['admin', 'director']:
            flash('Acceso denegado. Se requieren permisos de edición.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# ==========================================
# ------------- CARGA INICIAL --------------
# ==========================================

@app.route('/')
def index():

    if 'usuario_nombre' in session:
        return redirect(url_for('dashboard'))

    return redirect(url_for('login'))

@app.route('/sw.js')
def sw():

    return send_from_directory('static', 'sw.js')


# ==========================================
# ----------------- LOGIN ------------------
# ==========================================
def check_password_change(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):

        if session.get('debe_cambiar_password') and request.endpoint != 'perfil':
            flash('Debes establecer una nueva contraseña personal para usar la aplicación.', 'error')
            return redirect(url_for('perfil'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        email_form = request.form.get('email')
        password_form = request.form.get('password')

        user = Usuario.query.filter_by(mail=email_form).first()

        if user and check_password_hash(user.password, password_form):   

            session['usuario_id'] = user.id
            session['usuario_nombre'] = user.nombre
            session['usuario_genero'] = user.genero
            session['banda_nombre'] = user.banda.nombre 
            session['banda_logo'] = user.banda.logo if user.banda.logo else 'logo-default.svg'
            session['banda_id'] = user.banda_id
            session['rol'] = user.rol

            # --- DETECCIÓN DE CONTRASEÑA TEMPORAL ---

            if password_form == 'Atempo2026':
                session['debe_cambiar_password'] = True
                flash('Por seguridad, debes cambiar tu contraseña temporal antes de continuar.', 'warning')
                return redirect(url_for('perfil'))
            else:

                session.pop('debe_cambiar_password', None)
                return redirect(url_for('dashboard'))
        else:

            flash('Correo electrónico o contraseña incorrectos', 'error')
            return redirect(url_for('login'))

    return render_template('login.html')

# ==========================================
# -------------- DASHBOARD -----------------
# ==========================================

@app.route('/dashboard')
@login_required
@check_password_change
def dashboard():
    usuario_id = session.get('usuario_id')
    banda_id = session.get('banda_id')

    ahora = datetime.now(ZoneInfo("Europe/Madrid")).replace(tzinfo=None)
    inicio_hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    eventos_futuros = Evento.query.filter(
        Evento.banda_id == banda_id,
        Evento.fecha_inicio >= inicio_hoy
    ).order_by(Evento.fecha_inicio.asc()).limit(3).all()

    meses_es = ['ENE', 'FEB', 'MAR', 'ABR', 'MAY', 'JUN', 'JUL', 'AGO', 'SEP', 'OCT', 'NOV', 'DIC']

    proximos_eventos = []
    for ev in eventos_futuros:
        proximos_eventos.append({
            'dia': ev.fecha_inicio.strftime('%d'),
            'mes': meses_es[ev.fecha_inicio.month - 1],
            'titulo': ev.titulo,

            'hora': f"{ev.fecha_inicio.strftime('%H:%M')} - {ev.fecha_fin.strftime('%H:%M')}", 
            'lugar': ev.lugar if ev.lugar else 'Lugar por definir'
        })

    eventos_hasta_ahora = Evento.query.filter(
        Evento.banda_id == banda_id,
        Evento.fecha_inicio <= ahora
    ).all()

    ids_hasta_ahora = [e.id for e in eventos_hasta_ahora]
    asistencias_bd = Asistencia.query.filter(
        Asistencia.usuario_id == usuario_id,
        Asistencia.evento_id.in_(ids_hasta_ahora),
        Asistencia.estado.ilike('presente')
    ).all()

    total_evaluables = len(eventos_hasta_ahora)
    asistidos = len(asistencias_bd)

    if total_evaluables > 0:
        porcentaje = int((asistidos / total_evaluables) * 100)

        if porcentaje >= 80:
            clase_color = 'success' 
            mensaje = f'¡Genial! Has asistido al <strong>{porcentaje}%</strong> de los eventos.<br>Sigue así para el próximo concierto.'
        elif porcentaje >= 50:
            clase_color = 'warning' 
            mensaje = f'Has asistido al <strong>{porcentaje}%</strong> de los eventos.<br>Recuerda el mínimo del 50%.'
        else:
            clase_color = 'danger' 
            mensaje = f'Peligro: Asistencia del <strong>{porcentaje}%</strong>.<br>Necesitas mejorar.'
    else:
        porcentaje = 0 
        clase_color = 'success' 
        mensaje = 'Aún no hay eventos evaluables.<br>¡Tu contador está listo!'

    asistencia_bd = {'porcentaje': porcentaje, 'clase_color': clase_color, 'mensaje': mensaje}

    ultimos_anuncios = Mensaje.query.filter_by(
        receptor_id=usuario_id,
        banda_id=banda_id
    ).order_by(Mensaje.fecha.desc()).limit(3).all()

    return render_template('dashboard.html', 
                           proximos_eventos=proximos_eventos, 
                           asistencia=asistencia_bd,
                           anuncios=ultimos_anuncios)

# ==========================================
# --------------- ASISTENCIA ---------------
# ==========================================

# --- FÓRMULA DE HAVERSINE PARA MEDIR DISTANCIAS ---
def calcular_distancia(lat1, lon1, lat2, lon2):

    R = 6371000 

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = math.sin(delta_phi/2.0)**2 + \
        math.cos(phi1) * math.cos(phi2) * \
        math.sin(delta_lambda/2.0)**2

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

    distancia = R * c
    return distancia

def evaluar_estado_evento(evento, mis_asistencias, ahora):
    """
    Escanea un evento y devuelve su estado exacto en la línea temporal.
    """

    estado_bd = mis_asistencias.get(evento.id, '').lower()
    if estado_bd == 'presente':
        return 'PRESENTE'

    limite_gracia = evento.fecha_fin + timedelta(hours=1)

    if ahora < evento.fecha_inicio:
        return 'FUTURO'
    elif evento.fecha_inicio <= ahora <= limite_gracia:
        return 'ABIERTO'
    else:
        return 'FALTA'

@app.route('/api/fichar', methods=['POST'])
@login_required
@check_password_change
def api_fichar():
    datos = request.get_json()

    if not datos or not all(k in datos for k in ('evento_id', 'lat', 'lng')):
        return jsonify({"success": False, "mensaje": "Datos incompletos."}), 400

    usuario_id = session.get('usuario_id')
    evento = Evento.query.get(datos['evento_id'])

    if not evento:
        return jsonify({"success": False, "mensaje": "El evento no existe."}), 404

    # ==========================================

    # ==========================================
    ahora = datetime.now(ZoneInfo("Europe/Madrid")).replace(tzinfo=None)
    limite_gracia = evento.fecha_fin + timedelta(hours=1)

    if ahora < evento.fecha_inicio:
        return jsonify({"success": False, "mensaje": "Trampa detectada: El ensayo aún no ha comenzado."}), 400
    if ahora > limite_gracia:
        return jsonify({"success": False, "mensaje": "El periodo de fichaje para este ensayo ha caducado."}),

    LAT_LOCAL = 38.237134818212354  
    LNG_LOCAL = -1.427441710771879


    # ==========================================

    # ==========================================
    lat_musico = datos.get('lat')
    lng_musico = datos.get('lng')
    print(f"📍 NAVEGADOR DICE: {lat_musico}, {lng_musico}")
    print(f"🏠 PYTHON ESPERA: {LAT_LOCAL}, {LNG_LOCAL}")

    distancia_metros = calcular_distancia(float(datos['lat']), float(datos['lng']), LAT_LOCAL, LNG_LOCAL)

    if distancia_metros > 50:
        return jsonify({
            "success": False, 
            "mensaje": f"Estás a {round(distancia_metros, 1)}m del local. Acércate más.",
            "distancia": round(distancia_metros, 1)
        })

    asistencia = Asistencia.query.filter_by(usuario_id=usuario_id, evento_id=evento.id).first()

    if asistencia:
        if asistencia.estado.lower() == 'presente':
            return jsonify({"success": True, "mensaje": "Ya habías fichado.", "distancia": round(distancia_metros, 1)})

        asistencia.estado = 'Presente'
    else:

        nueva_asistencia = Asistencia(usuario_id=usuario_id, evento_id=evento.id, estado='Presente')
        db.session.add(nueva_asistencia)

    try:
        db.session.commit()
        return jsonify({"success": True, "mensaje": "¡Asistencia confirmada con éxito!", "distancia": round(distancia_metros, 1)})
    except Exception as e:
        db.session.rollback()
        print(f"Error al guardar asistencia: {e}")
        return jsonify({"success": False, "mensaje": "Error interno del servidor."}), 500

@app.route('/api/aviso_asistencia', methods=['POST'])
@login_required
@check_password_change
def api_aviso_asistencia():
    datos = request.get_json()

    if not datos or 'evento_id' not in datos or 'intencion' not in datos:
        return jsonify({"success": False, "mensaje": "Datos incompletos."}), 400

    usuario_id = session.get('usuario_id')
    evento_id = datos['evento_id']
    nueva_intencion = datos['intencion']

    evento = Evento.query.get(evento_id)
    if not evento:
        return jsonify({"success": False, "mensaje": "El evento no existe."}), 404

    ahora = datetime.now(ZoneInfo("Europe/Madrid")).replace(tzinfo=None)
    if ahora >= evento.fecha_inicio:
        return jsonify({"success": False, "mensaje": "El evento ya ha comenzado. Ya no puedes cambiar tu aviso previo."}), 400

    asistencia = Asistencia.query.filter_by(usuario_id=usuario_id, evento_id=evento.id).first()

    if asistencia:

        asistencia.intencion = nueva_intencion
    else:

        nueva_asistencia = Asistencia(
            usuario_id=usuario_id, 
            evento_id=evento.id, 
            intencion=nueva_intencion, 
            estado='Pendiente'
        )
        db.session.add(nueva_asistencia)

    try:
        db.session.commit()
        return jsonify({"success": True, "mensaje": f"Has avisado que: {nueva_intencion}"})
    except Exception as e:
        db.session.rollback()
        print(f"Error al guardar intención: {e}")
        return jsonify({"success": False, "mensaje": "Error interno del servidor."}), 500

@app.route('/api/evento_detalles/<int:evento_id>')
@login_required
@check_password_change
def api_evento_detalles(evento_id):
    evento = Evento.query.get(evento_id)
    if not evento:
        return jsonify({"success": False, "mensaje": "Evento no encontrado."}), 404

    ahora = datetime.now(ZoneInfo("Europe/Madrid")).replace(tzinfo=None)
    ha_comenzado = ahora >= evento.fecha_inicio
    ha_terminado = ahora > evento.fecha_fin
    es_admin = session.get('rol') in ['admin', 'director']

    asistencia_proyecto_media = 0
    if evento.proyectos:
        proyecto_principal = evento.proyectos[0]
        ensayos = proyecto_principal.ensayos_asociados
        if ensayos:
            total_porcentajes = 0

            total_musicos_censo = Usuario.query.filter_by(banda_id=evento.banda_id).count() or 1

            for ens in ensayos:
                presentes = len([a for a in ens.asistencias if a.estado == 'Presente'])
                total_porcentajes += (presentes / total_musicos_censo) * 100

            asistencia_proyecto_media = round(total_porcentajes / len(ensayos), 1)

    datos_evento = {
        "id": evento.id,
        "titulo": evento.titulo,
        "tipo": evento.tipo,
        "lugar": evento.lugar,
        "fecha_str": evento.fecha_inicio.strftime('%d/%m/%Y'),
        "hora_inicio": evento.fecha_inicio.strftime('%H:%M'),
        "hora_fin": evento.fecha_fin.strftime('%H:%M'),
        "ha_comenzado": ha_comenzado,
        "ha_terminado": ha_terminado,
        "es_admin": es_admin,
        "proyectos_info": [{"nombre": p.nombre, "color": p.color} for p in evento.proyectos],
        "asistencia_proyecto_media": asistencia_proyecto_media
    }

    if es_admin:
        banda_id = session.get('banda_id')
        musicos = Usuario.query.filter_by(banda_id=banda_id).all()
        asistencias_bd = Asistencia.query.filter_by(evento_id=evento.id).all()

        dict_intenciones = {a.usuario_id: a.intencion for a in asistencias_bd}
        dict_real = {a.usuario_id: a.estado for a in asistencias_bd}

        stats_intencion = {'Voy': [], 'No voy': [], 'Pendiente': []}
        stats_real = {'Presente': [], 'Falta': [], 'Pendiente': []}

        for m in musicos:
            info_musico = {'nombre': f"{m.nombre} {m.apellidos}", 'instrumento': m.instrumento}

            intencion = dict_intenciones.get(m.id, 'Pendiente')
            if intencion in stats_intencion:
                stats_intencion[intencion].append(info_musico)

            estado_real = dict_real.get(m.id, 'Pendiente')
            if estado_real in stats_real:
                stats_real[estado_real].append(info_musico)

        datos_evento['estadisticas'] = {
            "intencion": stats_intencion,
            "real": stats_real
        }

    return jsonify({"success": True, "evento": datos_evento})

@app.route('/api/delete_evento/<int:id>', methods=['POST'])
@login_required
@director_o_admin_required
@check_password_change
def delete_evento(id):
    evento = Evento.query.get_or_404(id)
    try:

        Asistencia.query.filter_by(evento_id=id).delete()

        db.session.delete(evento)

        db.session.commit()
        return jsonify({"success": True, "mensaje": "Evento eliminado correctamente"})
    except Exception as e:
        db.session.rollback()
        print(f"Error al eliminar: {e}")
        return jsonify({"success": False, "mensaje": "Error interno al eliminar el evento."}), 500

@app.route('/api/update_evento/<int:id>', methods=['POST'])
@login_required
@director_o_admin_required
@check_password_change
def update_evento(id):
    evento = Evento.query.get_or_404(id)
    try:
        evento.titulo = request.form.get('titulo')
        evento.tipo = request.form.get('tipo')
        evento.lugar = request.form.get('lugar')

        fecha_str = request.form.get('fecha')
        h_ini = request.form.get('hora_inicio')
        h_fin = request.form.get('hora_fin')

        evento.fecha_inicio = datetime.strptime(f"{fecha_str} {h_ini}", "%Y-%m-%d %H:%M")
        evento.fecha_fin = datetime.strptime(f"{fecha_str} {h_fin}", "%Y-%m-%d %H:%M")

        db.session.commit()
        flash("Evento actualizado correctamente", "success")
        return redirect(url_for('calendario'))
    except Exception as e:
        db.session.rollback()
        flash("Error al actualizar", "error")
        return redirect(url_for('calendario'))

@app.route('/asistencia')
@login_required
@check_password_change
def asistencia():
    usuario_actual = Usuario.query.get(session['usuario_id'])
    banda_id = session.get('banda_id')
    ahora = datetime.now(ZoneInfo("Europe/Madrid")).replace(tzinfo=None)
    inicio_hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    filtro = request.args.get('filtro', 'mes')

    todos_eventos = Evento.query.filter_by(banda_id=banda_id).order_by(Evento.fecha_inicio.asc()).all()
    mis_asistencias = {a.evento_id: a.estado for a in usuario_actual.asistencias}
    mis_intenciones = {a.evento_id: a.intencion for a in usuario_actual.asistencias}

    eventos_abiertos = []
    eventos_proximos = []
    eventos_historial = []
    eventos_evaluables = [] 

    for ev in todos_eventos:
        estado = evaluar_estado_evento(ev, mis_asistencias, ahora)

        dentro_del_filtro = True
        if filtro == 'mes':
            dentro_del_filtro = ev.fecha_inicio >= (ahora - timedelta(days=30))
        elif filtro == 'ano':
            dentro_del_filtro = ev.fecha_inicio >= datetime(ahora.year, 1, 1)

        if estado == 'FUTURO':
            eventos_proximos.append(ev)

        elif estado == 'ABIERTO':
            eventos_abiertos.append(ev)
            eventos_proximos.append(ev)
            if dentro_del_filtro: eventos_evaluables.append((ev, estado)) 

        elif estado in ['PRESENTE', 'FALTA']:
            eventos_historial.append((ev, estado))
            if dentro_del_filtro: eventos_evaluables.append((ev, estado))

    eventos_historial.sort(key=lambda x: x[0].fecha_inicio, reverse=True)

    proximo_evento = eventos_abiertos[0] if eventos_abiertos else None

    eventos_evaluables_desc = sorted(eventos_evaluables, key=lambda x: x[0].fecha_inicio, reverse=True)

    racha_actual = 0
    for ev, estado in eventos_evaluables_desc:
        if estado == 'PRESENTE':
            racha_actual += 1
        elif estado == 'ABIERTO':
            continue
        elif estado == 'FALTA':
            break

    total_evaluables = len(eventos_evaluables)
    asistidos = sum(1 for ev, estado in eventos_evaluables if estado == 'PRESENTE')
    porcentaje = int((asistidos / total_evaluables) * 100) if total_evaluables > 0 else 0

    return render_template(
        'asistencia.html', 
        racha=racha_actual,
        porcentaje=porcentaje,
        proximo_evento=proximo_evento,
        eventos_proximos=eventos_proximos,
        mis_asistencias=mis_asistencias,
        mis_intenciones=mis_intenciones,
        ahora=ahora,
        filtro_actual=filtro,
        eventos_historial=eventos_historial
    )

# ==========================================
# -------------- CALENDARIO ----------------
# ==========================================

@app.route('/calendario')
@login_required
@check_password_change
def calendario():
    banda_id = session.get('banda_id')
    eventos_bd = Evento.query.filter_by(banda_id=banda_id).all()
    eventos_dict = {}

    for evento in eventos_bd:
        fecha_str = evento.fecha_inicio.strftime('%Y-%m-%d')

        hora_str = f"{evento.fecha_inicio.strftime('%H:%M')} - {evento.fecha_fin.strftime('%H:%M')}"

        tipo_css = evento.tipo.lower().replace(' ', '-')

        detalle = {
            'id': evento.id,
            'titulo': evento.titulo,
            'hora': hora_str,
            'lugar': evento.lugar,
            'tipo': tipo_css,
            'proyectos_info': [{'nombre': p.nombre, 'color': p.color} for p in evento.proyectos]
        }
        if fecha_str not in eventos_dict:
            eventos_dict[fecha_str] = []
        eventos_dict[fecha_str].append(detalle)

    inicio_hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    proyectos_activos = Proyecto.query.filter(
        Proyecto.banda_id == banda_id,
        Proyecto.fecha >= inicio_hoy,
        Proyecto.activo == True
    ).order_by(Proyecto.fecha.asc()).all()

    return render_template('calendario.html', eventos_dict=eventos_dict, proyectos_activos=proyectos_activos)

@app.route('/api/add_evento', methods=['POST'])
@login_required
@director_o_admin_required
@check_password_change
def add_evento():
    banda_id = session.get('banda_id')
    titulo = request.form.get('titulo')
    tipo = request.form.get('tipo')
    fecha_str = request.form.get('fecha')

    hora_inicio_str = request.form.get('hora_inicio') 
    hora_fin_str = request.form.get('hora_fin')
    lugar = request.form.get('lugar')

    try:

        fecha_inicio = datetime.strptime(f"{fecha_str} {hora_inicio_str}", "%Y-%m-%d %H:%M")
        fecha_fin = datetime.strptime(f"{fecha_str} {hora_fin_str}", "%Y-%m-%d %H:%M")
    except ValueError:
        flash('Error en el formato de la fecha u hora', 'error')
        return redirect(url_for('calendario'))

    proyecto_ids = request.form.getlist('proyectos') 

    nuevo_evento = Evento(banda_id=banda_id, titulo=titulo, tipo=tipo, 
                          fecha_inicio=fecha_inicio, fecha_fin=fecha_fin, lugar=lugar)

    if proyecto_ids:
        for p_id in proyecto_ids:
            proj = Proyecto.query.get(p_id)
            if proj:
                nuevo_evento.proyectos.append(proj)

    db.session.add(nuevo_evento)
    db.session.commit()
    flash('Evento añadido al calendario correctamente', 'success')
    return redirect(url_for('calendario'))

@app.route('/api/add_proyecto', methods=['POST'])
@login_required
@director_o_admin_required
@check_password_change
def add_proyecto():
    banda_id = session.get('banda_id')
    nombre = request.form.get('nombre')

    tipo_evento_auto = request.form.get('tipo_evento_auto', 'Concierto') 
    fecha_str = request.form.get('fecha')
    hora_inicio_str = request.form.get('hora_inicio')
    hora_fin_str = request.form.get('hora_fin')
    lugar = request.form.get('lugar')
    color = request.form.get('color', '#009688')

    crear_evento_auto = request.form.get('crear_evento_auto') == 'on'

    try:
        evento_final_id = None

        if crear_evento_auto:

            fecha_inicio = datetime.strptime(f"{fecha_str} {hora_inicio_str}", "%Y-%m-%d %H:%M")
            fecha_fin = datetime.strptime(f"{fecha_str} {hora_fin_str}", "%Y-%m-%d %H:%M")

            evento_actuacion = Evento(
                banda_id=banda_id, 
                titulo=nombre, 
                tipo=tipo_evento_auto,
                fecha_inicio=fecha_inicio, 
                fecha_fin=fecha_fin, 
                lugar=lugar

            )
            db.session.add(evento_actuacion)
            db.session.flush()
            evento_final_id = evento_actuacion.id


        fecha_obj = datetime.strptime(fecha_str, "%Y-%m-%d").date()

        nuevo_proyecto = Proyecto(
            banda_id=banda_id, 
            nombre=nombre, 
            evento_final_id=evento_final_id,
            fecha=fecha_obj,
            color=color
        )
        db.session.add(nuevo_proyecto)
        db.session.commit() 

        return jsonify({
            "success": True, 
            "proyecto_id": nuevo_proyecto.id,
            "mensaje": f'Proyecto "{nombre}" creado correctamente'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "mensaje": str(e)})

@app.route('/api/proyectos_validos')
@login_required
def api_proyectos_validos():
    fecha_str = request.args.get('fecha')
    banda_id = session.get('banda_id')

    if not fecha_str:
        return jsonify([])

    try:

        fecha_limite = datetime.strptime(fecha_str, "%Y-%m-%d").replace(hour=0, minute=0, second=0, microsecond=0)

        proyectos = Proyecto.query.filter(
            Proyecto.banda_id == banda_id,
            Proyecto.fecha >= fecha_limite,
            Proyecto.activo == True
        ).order_by(Proyecto.fecha.asc()).all()

        return jsonify([
            {"id": p.id, "nombre": p.nombre, "color": p.color} for p in proyectos
        ])
    except Exception as e:
        print(f"Error en api_proyectos_validos: {e}")
        return jsonify({"error": str(e)}), 500

# ==========================================
# --------------- ANUNCIOS -----------------
# ==========================================
@app.route('/anuncios')
@login_required
@check_password_change
def anuncios():
    banda_id = session.get('banda_id')
    usuario_id = session.get('usuario_id')

    lista_mensajes = Mensaje.query.filter_by(
        banda_id=banda_id,
        receptor_id=usuario_id
    ).order_by(Mensaje.fecha.desc()).all()

    mensajes_no_leidos = sum(1 for m in lista_mensajes if not m.leido)

    return render_template('anuncios.html', mensajes=lista_mensajes, no_leidos=mensajes_no_leidos)

@app.route('/api/add_anuncio', methods=['POST'])
@login_required
@director_o_admin_required
@check_password_change
def add_anuncio():
    banda_id = session.get('banda_id')
    emisor_id = session.get('usuario_id')

    asunto = request.form.get('titulo') 
    prioridad = request.form.get('prioridad')
    contenido = request.form.get('contenido') 

    usuarios_banda = Usuario.query.filter_by(banda_id=banda_id).all()

    try:

        for usuario in usuarios_banda:
            nuevo_anuncio = Mensaje(
                banda_id=banda_id,
                emisor_real_id=emisor_id,
                receptor_id=usuario.id,
                tipo=prioridad,
                asunto=asunto,
                contenido=contenido

            )
            db.session.add(nuevo_anuncio)

        db.session.commit()
        flash(f'Anuncio publicado y enviado a {len(usuarios_banda)} miembros.', 'success')

    except Exception as e:
        db.session.rollback()
        flash('Hubo un error al publicar el anuncio.', 'error')
        print(f"Error al guardar el anuncio: {e}")

    return redirect(url_for('anuncios'))

@app.route('/api/update_anuncio/<int:id>', methods=['POST'])
@login_required
@director_o_admin_required
@check_password_change
def update_anuncio(id):

    mensaje_referencia = Mensaje.query.get_or_404(id)

    if mensaje_referencia.banda_id != session.get('banda_id'):
        return jsonify({"success": False, "mensaje": "No autorizado"}), 403

    nuevo_asunto = request.form.get('titulo')
    nueva_prioridad = request.form.get('prioridad')
    nuevo_contenido = request.form.get('contenido')

    try:

        mensajes_grupo = Mensaje.query.filter_by(
            emisor_real_id=mensaje_referencia.emisor_real_id,
            fecha=mensaje_referencia.fecha
        ).all()

        for msg in mensajes_grupo:
            msg.asunto = nuevo_asunto
            msg.tipo = nueva_prioridad
            msg.contenido = nuevo_contenido


        db.session.commit()
        flash('Anuncio actualizado para toda la banda.', 'success')
        return redirect(url_for('anuncios'))

    except Exception as e:
        db.session.rollback()
        print(f"Error al actualizar anuncio: {e}")
        flash('Error al actualizar el anuncio.', 'error')
        return redirect(url_for('anuncios'))

@app.route('/api/mensajes/bulk_action', methods=['POST'])
@login_required
@check_password_change
def bulk_action_mensajes():
    usuario_id = session.get('usuario_id')

    data = request.get_json()

    if not data or 'action' not in data or 'ids' not in data:
        return jsonify({'success': False, 'error': 'Datos inválidos'}), 400

    action = data['action']
    mensaje_ids = data['ids']

    if not mensaje_ids:
        return jsonify({'success': False, 'error': 'Ningún mensaje seleccionado'}), 400

    mensajes = Mensaje.query.filter(Mensaje.id.in_(mensaje_ids), Mensaje.receptor_id == usuario_id).all()

    try:

        for msg in mensajes:
            if action == 'read':
                msg.leido = True
            elif action == 'unread':
                msg.leido = False
            elif action == 'delete':
                db.session.delete(msg)

        db.session.commit()
        return jsonify({'success': True})

    except Exception as e:
        db.session.rollback()
        print(f"Error en acción masiva: {e}")
        return jsonify({'success': False, 'error': 'Error en la base de datos'}), 500

# ==========================================
# -------------- PARTITURAS ----------------
# ==========================================

def get_drive_service():
    """Autentica y devuelve el servicio de Google Drive."""
    creds = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE, scopes=SCOPES)
    return build('drive', 'v3', credentials=creds)

def listar_archivos_drive(folder_id):
    try:
        service = get_drive_service()

        q_carpetas = "(mimeType='application/vnd.google-apps.folder' or mimeType='application/vnd.google-apps.shortcut') and trashed=false"

        carpetas_result = service.files().list(
            q=q_carpetas,
            fields="files(id, name, parents, mimeType, shortcutDetails)",
            pageSize=1000
        ).execute()

        q_archivos = "(mimeType='application/pdf' or mimeType='application/vnd.google-apps.shortcut') and trashed=false"

        archivos_result = service.files().list(
            q=q_archivos, 
            fields="files(id, name, webViewLink, webContentLink, size, parents, mimeType, shortcutDetails)", 
            pageSize=1000
        ).execute()

        todas_las_carpetas = carpetas_result.get('files', [])

        ids_permitidos = [folder_id]

        encontrado_nuevo = True
        while encontrado_nuevo:
            encontrado_nuevo = False
            for c in todas_las_carpetas:
                padre_id = c.get('parents', [None])[0]

                if padre_id in ids_permitidos:
                    es_shortcut = c.get('mimeType') == 'application/vnd.google-apps.shortcut'
                    real_id = c.get('shortcutDetails', {}).get('targetId') if es_shortcut else c['id']

                    if real_id and real_id not in ids_permitidos:
                        ids_permitidos.append(real_id)
                        encontrado_nuevo = True

        datos = {
            "root_id": folder_id,
            "carpetas": [],
            "archivos": []
        }

        for c in todas_las_carpetas:
            padre_id = c.get('parents', [None])[0]
            if padre_id not in ids_permitidos:
                continue

            es_shortcut = c.get('mimeType') == 'application/vnd.google-apps.shortcut'
            real_id = c['id']

            if es_shortcut:
                detalles = c.get('shortcutDetails', {})
                if detalles.get('targetMimeType') != 'application/vnd.google-apps.folder':
                    continue
                real_id = detalles.get('targetId')

            datos["carpetas"].append({
                "id": real_id,
                "nombre": c['name'],
                "padre": padre_id
            })

        for a in archivos_result.get('files', []):
            padre_id = a.get('parents', [None])[0]

            if padre_id not in ids_permitidos:
                continue

            es_shortcut = a.get('mimeType') == 'application/vnd.google-apps.shortcut'

            real_id = a['id']
            if es_shortcut:
                detalles = a.get('shortcutDetails', {})
                if detalles.get('targetMimeType') != 'application/pdf':
                    continue
                real_id = detalles.get('targetId')

            tamano_mb = round(int(a.get('size', 0)) / (1024 * 1024), 2) if 'size' in a else 0
            texto_tamano = f"{tamano_mb} MB" if tamano_mb > 0 else "Acceso"

            datos["archivos"].append({
                "id": a['id'],
                "nombre": a['name'].replace('.pdf', ''),
                "padre": padre_id,

                "link_ver": f"https://drive.google.com/file/d/{real_id}/preview",
                "link_descargar": f"https://drive.google.com/uc?export=download&id={real_id}",
                "tamano": texto_tamano
            })

        return datos
    except Exception as e:
        print(f"Error en listar_archivos_drive: {e}")
        return {"root_id": folder_id, "carpetas": [], "archivos": []}

@app.route('/partituras')
@login_required
@check_password_change
def partituras():

    datos_drive = listar_archivos_drive(CARPETA_PARTITURAS_ID)

    return render_template('partituras.html', drive=datos_drive)

# ==========================================
# -------------- UTILIDADES ----------------
# ==========================================
@app.route('/utilidades')
@login_required
@check_password_change
def utilidades():
    return render_template('utilidades.html')

# ==========================================
# --------------- DOCUMENTOS ---------------
# ==========================================
@app.route('/documentos')
@login_required
@check_password_change
def documentos():
    datos_drive = listar_archivos_drive(CARPETA_DOCUMENTOS_ID)
    return render_template('documentos.html', drive=datos_drive)

# ==========================================
# ------------- GESTIÓN USERS --------------
# ==========================================
@app.route('/api/update_musician/<int:id>', methods=['POST'])
@login_required
@admin_required
@check_password_change
def update_musician(id):
    musico = Usuario.query.get_or_404(id)

    if musico.banda_id != session.get('banda_id'):
        return jsonify({"success": False, "mensaje": "No autorizado"}), 403

    try:

        musico.nombre = request.form.get('nombre')
        musico.apellidos = request.form.get('apellidos')
        musico.mail = request.form.get('mail')
        musico.instrumento = request.form.get('instrumento')
        musico.rol = request.form.get('rol')

        if request.form.get('borrar_foto') == '1':

            musico.foto = None
        else:

            foto = request.files.get('foto_perfil')
            if foto and foto.filename != '':
                filename = secure_filename(f"user_{musico.id}_{foto.filename}")
                foto.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                musico.foto = filename

        db.session.commit()
        flash(f"Datos de {musico.nombre} actualizados con éxito", "success")
        return redirect(url_for('gestion_usuarios'))

    except Exception as e:
        db.session.rollback()
        print(f"Error al actualizar músico: {e}")
        flash("Error al actualizar los datos", "error")
        return redirect(url_for('gestion_usuarios'))

@app.route('/api/add_musician', methods=['POST'])
@login_required
@admin_required
@check_password_change
def add_musician():

    nombre = request.form.get('nombre')
    apellidos = request.form.get('apellidos')
    mail = request.form.get('mail')
    instrumento = request.form.get('instrumento')
    rol = request.form.get('rol')
    genero = request.form.get('genero', '0')

    banda_id_actual = session.get('banda_id') 

    password_temporal = generate_password_hash('Atempo2026')


    nuevo_musico = Usuario(
        banda_id=banda_id_actual,
        nombre=nombre,
        apellidos=apellidos,
        instrumento=instrumento,
        password=password_temporal,
        mail=mail,
        rol=rol,    
        genero=genero
    )

    try:
        db.session.add(nuevo_musico)
        db.session.commit()
        flash(f'Músico {nombre} {apellidos} añadido correctamente.', 'success')

    except Exception as e:
        db.session.rollback()

        flash('Error al añadir el músico. Es posible que el correo ya esté registrado.', 'error')
        print(f"Error de base de datos: {e}")

    return redirect(url_for('gestion_usuarios'))

@app.route('/api/delete_musician/<int:id>', methods=['POST'])
@login_required
@admin_required
@check_password_change
def delete_musician(id):

    musico = Usuario.query.get_or_404(id)

    if musico.banda_id != session.get('banda_id'):
        flash('No tienes permiso para eliminar a este músico.', 'error')
        return redirect(url_for('gestion_usuarios'))

    try:
        nombre_borrado = f"{musico.nombre} {musico.apellidos}"
        db.session.delete(musico)
        db.session.commit()
        flash(f'Músico {nombre_borrado} eliminado correctamente.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Error al intentar eliminar al músico.', 'error')
        print(f"Error al borrar: {e}")

    return redirect(url_for('gestion_usuarios'))

@app.route('/api/reset_password/<int:id>', methods=['POST'])
@login_required
@admin_required
@check_password_change
def reset_password(id):
    musico = Usuario.query.get_or_404(id)

    if musico.banda_id != session.get('banda_id'):
        return jsonify({"success": False, "mensaje": "No autorizado"}), 403

    try:

        musico.password = generate_password_hash('Atempo2026')
        db.session.commit()
        flash(f"La contraseña de {musico.nombre} se ha restablecido a: Atempo2026", "success")
        return redirect(url_for('gestion_usuarios'))
    except Exception as e:
        db.session.rollback()
        flash("Error al restablecer la contraseña", "error")
        return redirect(url_for('gestion_usuarios'))

@app.route('/gestion_usuarios')
@login_required
@admin_required
@check_password_change
def gestion_usuarios():
    banda_id_admin = session.get('banda_id')

    musicos_bd = Usuario.query.filter(
        Usuario.banda_id == banda_id_admin,
        Usuario.mail != 'master@atempo.com'
    ).all()

    def normalizar_para_ordenar(texto):
        if not texto: return ""

        return ''.join(c for c in unicodedata.normalize('NFKD', texto)
                      if unicodedata.category(c) != 'Mn').lower()

    musicos_bd.sort(key=lambda x: (normalizar_para_ordenar(x.nombre), x.nombre))

    # ------------------------------

    hoy = datetime.now()
    hace_30_dias = hoy - timedelta(days=30)

    for musico in musicos_bd:
        historial = []
        ultima_asistencia = None

        asistencias_ordenadas = sorted(musico.asistencias, key=lambda a: a.evento.fecha_inicio)

        for asis in asistencias_ordenadas:
            fecha_evento = asis.evento.fecha_inicio

            if hace_30_dias <= fecha_evento <= hoy:

                if asis.estado.lower() == 'presente':
                    clase_css = 'attended'
                    ultima_asistencia = fecha_evento
                else:

                    clase_css = 'missed' 

                historial.append({
                    'clase': clase_css,
                    'fecha_str': fecha_evento.strftime('%d %b'),
                    'titulo': asis.evento.titulo
                })

        if ultima_asistencia:
            dias_inactivo = (hoy - ultima_asistencia).days
        else:
            dias_inactivo = "Más de 30"

        musico.historial_reciente = historial
        musico.dias_inactividad = dias_inactivo

    return render_template('gestion_usuarios.html', lista_musicos=musicos_bd)

# ==========================================
# ----------- GESTIÓN PROYECTOS ------------
# ==========================================

@app.route('/proyectos')
@login_required
@director_o_admin_required
@check_password_change
def gestion_proyectos():
    banda_id = session.get('banda_id')
    ahora = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    todos = Proyecto.query.filter_by(banda_id=banda_id).order_by(Proyecto.fecha.desc()).all()

    proyectos_activos = []
    proyectos_historial = []

    for p in todos:

        evento = Evento.query.get(p.evento_final_id) if p.evento_final_id else None

        p.hora_inicio_str = evento.fecha_inicio.strftime('%H:%M') if evento else "20:00"
        p.hora_fin_str = evento.fecha_fin.strftime('%H:%M') if evento else "22:00"
        p.lugar_str = evento.lugar if evento else ""

        if p.fecha >= ahora:
            proyectos_activos.append(p)
        else:
            proyectos_historial.append(p)

    return render_template('proyectos.html', activos=proyectos_activos, historial=proyectos_historial)

@app.route('/api/update_proyecto/<int:id>', methods=['POST'])
@login_required
@director_o_admin_required
def update_proyecto(id):
    proyecto = Proyecto.query.get_or_404(id)
    try:
        proyecto.nombre = request.form.get('nombre')
        proyecto.color = request.form.get('color')

        fecha_str = request.form.get('fecha')
        h_ini = request.form.get('hora_inicio')
        h_fin = request.form.get('hora_fin')
        lugar = request.form.get('lugar')

        proyecto.fecha = datetime.strptime(f"{fecha_str} 00:00", '%Y-%m-%d %H:%M')

        if proyecto.evento_final_id:
            evento = Evento.query.get(proyecto.evento_final_id)
            if evento:
                evento.titulo = proyecto.nombre
                evento.lugar = lugar
                evento.fecha_inicio = datetime.strptime(f"{fecha_str} {h_ini}", "%Y-%m-%d %H:%M")
                evento.fecha_fin = datetime.strptime(f"{fecha_str} {h_fin}", "%Y-%m-%d %H:%M")

        db.session.commit()
        flash(f"Proyecto '{proyecto.nombre}' actualizado correctamente", "success")
    except Exception as e:
        db.session.rollback()
        flash("Error al actualizar el proyecto", "error")

    return redirect(url_for('gestion_proyectos'))

@app.route('/api/delete_proyecto/<int:id>', methods=['POST'])
@login_required
@admin_required
def delete_proyecto(id):
    proyecto = Proyecto.query.get_or_404(id)
    try:
        nombre = proyecto.nombre
        db.session.delete(proyecto)
        db.session.commit()
        flash(f"Proyecto '{nombre}' eliminado permanentemente", "success")
    except Exception as e:
        db.session.rollback()
        flash("No se puede eliminar: el proyecto tiene ensayos asociados", "error")

    return redirect(url_for('gestion_proyectos'))

# ==========================================
# ---------------- PERFIL ------------------
# ==========================================
@app.route('/perfil', methods=['GET', 'POST'])
@login_required
def perfil():
    usuario = Usuario.query.get(session['usuario_id'])

    if request.method == 'POST':
        nuevo_mail = request.form.get('mail')
        nuevo_instrumento = request.form.get('instrumento')
        nueva_password = request.form.get('nueva_clave_secreta')

        foto = request.files.get('foto_perfil')
        if foto and foto.filename != '':
            filename = secure_filename(f"user_{usuario.id}_{foto.filename}")
            foto.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            usuario.foto = filename 

        if nuevo_mail: 
            usuario.mail = nuevo_mail

        if nuevo_instrumento: 
            usuario.instrumento = nuevo_instrumento

        if nueva_password and nueva_password.strip() != "": 

            usuario.password = generate_password_hash(nueva_password)

            # --- LA CLAVE DEL ÉXITO ---

            if hasattr(usuario, 'debe_cambiar_password'):
                usuario.debe_cambiar_password = False 

            session.pop('debe_cambiar_password', None)

            db.session.commit()
            flash('¡Contraseña actualizada con éxito!', 'success')
            return redirect(url_for('dashboard'))

        db.session.commit()
        flash('Perfil actualizado con éxito', 'success')
        return redirect(url_for('perfil'))

    return render_template('perfil.html', usuario=usuario)

@app.route('/logout')
def logout():

    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':

    inicializar_base_de_datos()
    app.run(debug=True)
