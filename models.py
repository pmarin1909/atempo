from flask_sqlalchemy import SQLAlchemy
from datetime import datetime


# ==========================================
# ------------ BASE DE DATOS ---------------
# ==========================================

db = SQLAlchemy()


# ==========================================
# -------------- TABLA BANDA ---------------
# ==========================================

class Banda(db.Model):
    __tablename__ = 'banda'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    logo = db.Column(db.String(200), default='logo-default.svg')
    descripcion = db.Column(db.Text)

    usuarios = db.relationship('Usuario', backref='banda', lazy=True)
    eventos = db.relationship('Evento', backref='banda', lazy=True)
    partituras = db.relationship('Partitura', backref='banda', lazy=True)


# ==========================================
# ------------- TABLA USUARIO --------------
# ==========================================

class Usuario(db.Model):
    __tablename__ = 'usuario'

    id = db.Column(db.Integer, primary_key=True)
    banda_id = db.Column(db.Integer, db.ForeignKey('banda.id'), nullable=False)

    nombre = db.Column(db.String(100), nullable=False)
    apellidos = db.Column(db.String(100), nullable=False)
    instrumento = db.Column(db.String(50), nullable=False)
    password = db.Column(db.String(256), nullable=False)
    mail = db.Column(db.String(120), unique=True, nullable=False)
    rol = db.Column(db.String(20), default='musico')
    genero = db.Column(db.String(1))
    fecha_alta = db.Column(db.DateTime, default=datetime.now)
    foto = db.Column(db.String(255), nullable=True, default=None)

    asistencias = db.relationship('Asistencia', backref='usuario', lazy=True)


# ==========================================
# ------------ TABLA PROYECTO --------------
# ==========================================

# Tabla intermedia para la relación muchos a muchos entre eventos y proyectos.
evento_proyecto = db.Table(
    'evento_proyecto',
    db.Column('evento_id', db.Integer, db.ForeignKey('evento.id'), primary_key=True),
    db.Column('proyecto_id', db.Integer, db.ForeignKey('proyecto.id'), primary_key=True)
)


class Proyecto(db.Model):
    __tablename__ = 'proyecto'

    id = db.Column(db.Integer, primary_key=True)
    banda_id = db.Column(db.Integer, db.ForeignKey('banda.id'), nullable=False)
    evento_final_id = db.Column(db.Integer, db.ForeignKey('evento.id'), nullable=True)

    nombre = db.Column(db.String(100), nullable=False)
    activo = db.Column(db.Boolean, default=True)
    fecha = db.Column(db.DateTime, nullable=False)
    color = db.Column(db.String(7), default="#e2e8f0")


# ==========================================
# -------------- TABLA EVENTO --------------
# ==========================================

class Evento(db.Model):
    __tablename__ = 'evento'

    id = db.Column(db.Integer, primary_key=True)
    banda_id = db.Column(db.Integer, db.ForeignKey('banda.id'), nullable=False)

    titulo = db.Column(db.String(100), nullable=False)
    tipo = db.Column(db.String(50), nullable=False, default="Ensayo")
    fecha_inicio = db.Column(db.DateTime, nullable=False)
    fecha_fin = db.Column(db.DateTime, nullable=False)
    lugar = db.Column(db.String(200), default="Local de ensayo")
    latitud = db.Column(db.Float, nullable=True)
    longitud = db.Column(db.Float, nullable=True)
    descripcion = db.Column(db.Text)

    asistencias = db.relationship('Asistencia', backref='evento', lazy=True)
    proyectos = db.relationship(
        'Proyecto',
        secondary=evento_proyecto,
        lazy='subquery',
        backref=db.backref('ensayos_asociados', lazy=True)
    )


# ==========================================
# ------------ TABLA ASISTENCIA ------------
# ==========================================

class Asistencia(db.Model):
    __tablename__ = 'asistencia'

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    evento_id = db.Column(db.Integer, db.ForeignKey('evento.id'), nullable=False)

    estado = db.Column(db.String(20), default='Pendiente')
    intencion = db.Column(db.String(20), default='Pendiente')
    observaciones = db.Column(db.String(200))
    fecha_registro = db.Column(db.DateTime, default=db.func.current_timestamp())


# ==========================================
# ------------- TABLA MENSAJE --------------
# ==========================================

class Mensaje(db.Model):
    __tablename__ = 'mensaje'

    id = db.Column(db.Integer, primary_key=True)
    banda_id = db.Column(db.Integer, db.ForeignKey('banda.id'), nullable=False)

    emisor_real_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    receptor_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)

    tipo = db.Column(db.String(20))
    asunto = db.Column(db.String(100))
    contenido = db.Column(db.Text, nullable=False)
    fecha = db.Column(db.DateTime, default=db.func.current_timestamp())
    nombre_mostrado = db.Column(db.String(50), default="Junta Directiva")
    leido = db.Column(db.Boolean, default=False)

    emisor = db.relationship('Usuario', foreign_keys=[emisor_real_id], backref='mensajes_enviados')
    receptor = db.relationship('Usuario', foreign_keys=[receptor_id], backref='mensajes_recibidos')


# ==========================================
# ------------ TABLA PARTITURA -------------
# ==========================================

class Partitura(db.Model):
    __tablename__ = 'partitura'

    id = db.Column(db.Integer, primary_key=True)
    banda_id = db.Column(db.Integer, db.ForeignKey('banda.id'), nullable=False)

    nombre = db.Column(db.String(100), nullable=False)
    instrumento = db.Column(db.String(50))
    drive_file_id = db.Column(db.String(200), nullable=False)
    categoria = db.Column(db.String(100))