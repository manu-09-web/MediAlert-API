"""Crea las cuentas de médico precargadas.

Uso: python -m scripts.seed_medicos [ruta.json]   (por defecto medicos.json)
El archivo no se sube a git; copia medicos.example.json y cambia las contraseñas.
"""

import json
import sys
from pathlib import Path

import models  # noqa: F401
from core.database import Base, SessionLocal, engine
from core.security import cifrar_password
from models import Rol, Usuario
from repositories.usuario_repository import UsuarioRepository
from schemas.auth import RegistroEntrada
from schemas.contacto import ContactoEntrada


def cargar(ruta: Path) -> None:
    medicos = json.loads(ruta.read_text(encoding="utf-8-sig"))  # acepta archivos guardados con BOM
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        usuarios = UsuarioRepository(db)
        for dato in medicos:
            datos = RegistroEntrada(**dato)  # mismas validaciones que el registro
            telefono = ContactoEntrada.validar_telefono(dato.get("telefono"))
            if usuarios.buscar_por_email(datos.email):
                print(f"Ya existe: {datos.email}")
                continue
            usuarios.agregar(
                Usuario(
                    nombre=datos.nombre,
                    email=datos.email,
                    password_hash=cifrar_password(datos.password),
                    rol=Rol.MEDICO,
                    telefono=telefono,
                )
            )
            print(f"Médico creado: {datos.nombre} <{datos.email}>")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    archivo = Path(sys.argv[1] if len(sys.argv) > 1 else "medicos.json")
    if not archivo.exists():
        sys.exit(f"No existe {archivo}. Copia medicos.example.json como medicos.json y edítalo.")
    cargar(archivo)
