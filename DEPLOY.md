# Despliegue en AWS

La API corre en **EC2** con Docker. **Caddy** obtiene el certificado HTTPS automáticamente y la base de datos vive en **Amazon RDS (PostgreSQL)**.

```text
App Android ──HTTPS──▶ EC2: Caddy (443) ──▶ API FastAPI (8000) ──▶ RDS PostgreSQL (5432)
                                                  └──▶ Firebase Cloud Messaging
```

Al elegir tamaños en AWS, usa siempre las opciones marcadas como **capa gratuita** (*Free tier*).

## 1. Base de datos en RDS

1. Abre **RDS → Crear base de datos**.
2. Elige **Creación estándar → PostgreSQL** y la plantilla **Capa gratuita**.
3. Configura:
   - Identificador: `medialert-db`
   - Usuario maestro: `medialert`
   - Contraseña: genera una y guárdala
   - Clase: la que marque la capa gratuita (por ejemplo `db.t4g.micro`)
   - Almacenamiento: 20 GB
   - **Acceso público: No**
4. En **Configuración adicional → Nombre de base de datos inicial**, escribe `medialert`.
5. Crea la base y espera a que diga **Disponible**. Copia su **punto de enlace** (*endpoint*).

## 2. Servidor EC2

1. Abre **EC2 → Lanzar instancia**.
   - Nombre: `medialert-api`
   - Imagen: **Ubuntu Server 24.04 LTS**
   - Tipo: el que marque la capa gratuita
   - Par de claves: crea uno y guarda el archivo `.pem`
2. En **Configuración de red → Grupo de seguridad**, permite:
   - SSH (22) solo desde **Mi IP**
   - HTTP (80) desde cualquier lugar
   - HTTPS (443) desde cualquier lugar
3. Lanza la instancia.
4. En **EC2 → Direcciones IP elásticas**, asigna una y asóciala a la instancia, para que la IP no cambie al reiniciar.

## 3. Conectar EC2 con RDS

1. En RDS, abre `medialert-db` → **Conectividad y seguridad** → su grupo de seguridad.
2. Agrega una regla de entrada: **PostgreSQL (5432)**, con origen el **grupo de seguridad de la instancia EC2**.

Así, solo la API puede conectarse a la base de datos.

## 4. Dominio para HTTPS

Let's Encrypt necesita un nombre de dominio. Sin comprar uno, usa **sslip.io** con tu IP elástica, cambiando los puntos por guiones:

```text
IP 3.15.20.1  →  DOMINIO=3-15-20-1.sslip.io
```

Si el certificado falla por límite de solicitudes, crea un subdominio gratuito en duckdns.org que apunte a la misma IP.

## 5. Instalar y arrancar

Conéctate a la instancia:

```bash
ssh -i medialert.pem ubuntu@<ip-elastica>
```

Instala Docker:

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu && exit
```

Vuelve a conectarte y clona el repositorio. Como es privado, GitHub pedirá un **token personal** en lugar de la contraseña. Créalo en GitHub → Settings → Developer settings → Fine-grained tokens, con permiso de solo lectura sobre este repo.

```bash
git clone https://github.com/manu-09-web/MediAlert-API.git
cd MediAlert-API
cp .env.example .env
nano .env
```

Valores que debes cambiar en `.env`:

```bash
DATABASE_URL=postgresql+psycopg://medialert:<contraseña>@<endpoint-de-rds>:5432/medialert?sslmode=require
JWT_SECRET=<clave aleatoria de 48 caracteres o más>
FIREBASE_CREDENCIALES=secrets/firebase.json
DOMINIO=3-15-20-1.sslip.io
CONTACTO_EMAIL=<correo del equipo>
CONTACTO_TELEFONO=<teléfono del equipo>
CONTACTO_WHATSAPP=<WhatsApp del equipo>
```

Para generar `JWT_SECRET`:

```bash
openssl rand -base64 48
```

Crea la carpeta para la cuenta de servicio de Firebase:

```bash
mkdir -p secrets
```

Desde **tu computadora**, sube la cuenta de servicio (Firebase → Configuración del proyecto → Cuentas de servicio → Generar nueva clave privada):

```bash
scp -i medialert.pem firebase.json ubuntu@<ip-elastica>:~/MediAlert-API/secrets/firebase.json
```

De vuelta en el servidor, arranca la API:

```bash
docker compose up -d --build
docker compose logs -f api
```

Carga los médicos precargados. El archivo `medicos.json` no está en git; créalo en el servidor a partir de `medicos.example.json`. Pon una contraseña real a cada médico y su `telefono`, que la app usa para Llamar y WhatsApp en Contactar médico:

```bash
cp medicos.example.json medicos.json && nano medicos.json
docker compose run --rm -v ./medicos.json:/app/medicos.json api python -m scripts.seed_medicos
rm medicos.json
```

## 6. Comprobar

- `https://<DOMINIO>/health` responde `{"estado":"ok"}`.
- `https://<DOMINIO>/docs` muestra Swagger.
- En la app, la URL base es `https://<DOMINIO>/api/v1/`.

## Actualizar después de nuevos commits

```bash
cd ~/MediAlert-API
git pull
docker compose up -d --build
```

## Si algo falla

| Síntoma | Revisa |
| --- | --- |
| La API no arranca | `docker compose logs api`: casi siempre es `DATABASE_URL` o un `JWT_SECRET` de menos de 32 caracteres |
| No conecta a la base de datos | La regla 5432 del grupo de seguridad de RDS y que exista la base `medialert` |
| No hay certificado HTTPS | `docker compose logs caddy`, que los puertos 80 y 443 estén abiertos y que `DOMINIO` apunte a la IP elástica |
| No llegan avisos push | Que exista `secrets/firebase.json` y que el log diga "Avisos push: Firebase" |
