from app import app, db
from models import Usuario, Banda
from werkzeug.security import generate_password_hash

# Aquí puedes añadir, quitar o modificar todos los músicos que quieras.
# He puesto una buena variedad de instrumentos para que tus listas se vean completas.
musicos_prueba = [
    {"nombre": "Paula", "apellidos": "Marín Turpín", "instrumento": "Flauta", "mail": "pmarin1909@gmail.com", "rol": "admin", "genero": "F"},
    {"nombre": "Rosario", "apellidos": "Rodríguez Salmerón", "instrumento": "Clarinete", "mail": "yosoycharo21@gmail.com", "rol": "musico", "genero": "F"},
    {"nombre": "Ángel", "apellidos": "Abellán Pérez", "instrumento": "Clarinete", "mail": "angelabellanperez@gmail.com", "rol": "admin", "genero": "M"},
    {"nombre": "Beatriz", "apellidos": "Sebastián Vicente ", "instrumento": "Clarinete", "mail": "beatriz.sebastian@gmail.com", "rol": "musico", "genero": "F"},
    {"nombre": "Antonio", "apellidos": "Camacho García", "instrumento": "Percusión", "mail": "toniocamachog@gmail.com", "rol": "musico", "genero": "M"},
    {"nombre": "Daniel", "apellidos": "Buitrago González", "instrumento": "Clarinete", "mail": "danielbuitragogonzalez@gmail.com", "rol": "musico", "genero": "M"},
    {"nombre": "Irene", "apellidos": "Caballero López ", "instrumento": "Saxofón", "mail": "ireneclopez7@gmail.com", "rol": "musico", "genero": "F"},
    {"nombre": "Javier", "apellidos": "Hernández Marín ", "instrumento": "Oboe", "mail": "Javierhm1102@gmail.com ", "rol": "musico", "genero": "M"},
    {"nombre": "Lourdes", "apellidos": "Ramos Lucas", "instrumento": "Flauta", "mail": "ramoslucaslourdes@gmail.com ", "rol": "admin", "genero": "F"},
    {"nombre": "Jorge", "apellidos": "Martos García", "instrumento": "Dirección", "mail": "jorge.martos.garcia@gmail.com", "rol": "director", "genero": "M"},
    {"nombre": "María Virginia", "apellidos": "Lucas López", "instrumento": "Clarinete", "mail": "mariavirginiamusica@gmail.com", "rol": "admin", "genero": "F"},
    {"nombre": "Juan", "apellidos": "López Salar", "instrumento": "Fagot", "mail": "ju.lopsalar@gmail.com", "rol": "musico", "genero": "M"},
    {"nombre": "M José", "apellidos": "Candel", "instrumento": "Flauta", "mail": "mariajose.candel.admin@um.es", "rol": "admin", "genero": "F"},
    {"nombre": "M José", "apellidos": "Candel", "instrumento": "Flauta", "mail": "mariajose.candel.musico@um.es", "rol": "musico", "genero": "F"}
]

# Usamos el contexto de tu aplicación Flask para poder hablar con la base de datos
with app.app_context():
    print("Iniciando la siembra de datos (Seeding)...")

    # 1. Necesitamos asegurarnos de que la banda principal ya existe
    banda = Banda.query.filter_by(nombre="Unión Musical de Cieza").first()
    
    if not banda:
        print("❌ Error: No se encontró la banda 'Unión Musical de Cieza'.")
        print("Asegúrate de ejecutar 'python3 app.py' al menos una vez para que se cree la banda y la administradora antes de ejecutar este script.")
        exit()

    print(f"🎵 Añadiendo músicos a la banda: {banda.nombre}...")
    
    añadidos = 0
    password_por_defecto = generate_password_hash("Atempo2026")

    # 2. Recorremos la lista y los metemos en la Base de Datos
    for datos in musicos_prueba:
        # Comprobamos si el correo ya existe para no duplicarlos si ejecutas el script dos veces
        existe = Usuario.query.filter_by(mail=datos["mail"]).first()
        
        if not existe:
            nuevo_musico = Usuario(
                banda_id=banda.id,
                nombre=datos["nombre"],
                apellidos=datos["apellidos"],
                instrumento=datos["instrumento"],
                mail=datos["mail"],
                rol=datos["rol"],
                genero=datos["genero"],
                password=password_por_defecto
            )
            db.session.add(nuevo_musico)
            añadidos += 1
        else:
            print(f"⚠️ El músico {datos['nombre']} ({datos['mail']}) ya existe. Saltando...")

    # 3. Guardamos los cambios definitivamente
    db.session.commit()
    print(f"✅ ¡Éxito! Se han añadido {añadidos} músicos nuevos de prueba.")