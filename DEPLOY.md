# Despliegue en AWS

Todo corre en **una sola instancia EC2** con Docker: la API de FastAPI, la base de datos **PostgreSQL** y **Caddy**, que obtiene el certificado HTTPS automáticamente.

```text
App Android ──HTTPS──▶ EC2 ┬─ Caddy (443) ──▶ API FastAPI (8000) ──▶ PostgreSQL (5432, solo interno)
                           │                        └──▶ Firebase Cloud Messaging
                           └─ Volumen db_data: los datos de PostgreSQL
```

PostgreSQL no se expone a internet: solo la API puede conectarse, por la red interna de Docker.

Al elegir tamaños en AWS, usa siempre las opciones marcadas como **capa gratuita** (*Free tier*).

## 1. Crear la instancia EC2

1. En la consola de AWS, elige la región (arriba a la derecha), por ejemplo **us-east-1 (Norte de Virginia)**, y abre **EC2 → Lanzar instancia**.
   - Nombre: `medialert`
   - Imagen: **Ubuntu Server 24.04 LTS**
   - Tipo: el que marque la capa gratuita (`t2.micro` o `t3.micro`)
   - Par de claves: **Crear nuevo par de claves** → nombre `medialert`, tipo RSA, formato `.pem`. Guarda el archivo; no se puede volver a descargar.
2. En **Configuración de red → Editar**, en el grupo de seguridad permite:
   - SSH (22) con origen **Mi IP**
   - HTTP (80) con origen **Cualquier lugar**
   - HTTPS (443) con origen **Cualquier lugar**
3. En **Configurar almacenamiento**, pon **20 GiB** (gp3).
4. Lanza la instancia.
5. En **EC2 → Direcciones IP elásticas → Asignar**, y luego **Acciones → Asociar** con la instancia `medialert`. Así la IP no cambia al reiniciar.

## 2. Dominio para HTTPS

Let's Encrypt necesita un nombre de dominio. Sin comprar uno, usa **sslip.io** con tu IP elástica, cambiando los puntos por guiones:

```text
IP 3.15.20.1  →  DOMINIO=3-15-20-1.sslip.io
```

Si el certificado falla por límite de solicitudes, crea un subdominio gratuito en duckdns.org que apunte a la misma IP.

## 3. Conectarse e instalar Docker

Desde PowerShell en tu computadora, en la carpeta donde guardaste `medialert.pem`:

```bash
ssh -i medialert.pem ubuntu@<ip-elastica>
```

Si Windows dice que los permisos del `.pem` son demasiado abiertos, ejecuta primero en PowerShell:

```bash
icacls medialert.pem /inheritance:r /grant:r "$($env:USERNAME):(R)"
```

Ya en el servidor, agrega 2 GB de memoria de intercambio (la instancia gratuita tiene 1 GB y la construcción de la imagen puede quedarse sin memoria) e instala Docker:

```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu && exit
```

## 4. Descargar el proyecto y configurarlo

Vuelve a conectarte con `ssh` y clona el repositorio. Como es privado, GitHub pedirá tu usuario y un **token personal** en lugar de la contraseña. Créalo en GitHub → Settings → Developer settings → Fine-grained tokens, con acceso solo a `MediAlert-API` y permiso **Contents: Read-only**.

```bash
git clone https://github.com/manu-09-web/MediAlert-API.git
cd MediAlert-API
cp .env.example .env
mkdir -p secrets
```

Genera dos claves aleatorias y cópialas:

```bash
openssl rand -hex 24   # para POSTGRES_PASSWORD
openssl rand -hex 32   # para JWT_SECRET
```

Edita `.env` con `nano .env` y cambia estos valores:

```bash
POSTGRES_PASSWORD=<primera clave>
JWT_SECRET=<segunda clave>
DOMINIO=3-15-20-1.sslip.io
CONTACTO_EMAIL=<correo del equipo>
CONTACTO_TELEFONO=<teléfono del equipo>
CONTACTO_WHATSAPP=<WhatsApp del equipo>
```

No cambies `DATABASE_URL`: en el servidor, `docker-compose.yml` la arma con `POSTGRES_PASSWORD` para conectarse al contenedor `db`. Guarda con `Ctrl+O`, `Enter` y sal con `Ctrl+X`.

## 5. Arrancar

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f api
```

Los tres servicios (`db`, `api` y `caddy`) deben aparecer como `running`; `db` y `api` además como `healthy`. Sal de los logs con `Ctrl+C`.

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
- Pon esa URL en el README de la API y en el de la app.

## 7. Avisos push con Firebase

Mientras `FIREBASE_CREDENCIALES` esté vacío, la API funciona y los avisos solo se escriben en el log. Para enviarlos de verdad:

1. En Firebase → Configuración del proyecto → **Cuentas de servicio** → **Generar nueva clave privada**. Se descarga un JSON; renómbralo `firebase.json`.
2. Desde **tu computadora**, súbelo al servidor:

   ```bash
   scp -i medialert.pem firebase.json ubuntu@<ip-elastica>:~/MediAlert-API/secrets/firebase.json
   ```

3. En el servidor, pon `FIREBASE_CREDENCIALES=secrets/firebase.json` en `.env` y reinicia:

   ```bash
   docker compose up -d
   docker compose logs api | grep "Avisos push"
   ```

   Debe decir “Avisos push: Firebase”. Nunca subas `firebase.json` a git ni lo pongas en la app.

## Actualizar después de nuevos commits

```bash
cd ~/MediAlert-API
git pull
docker compose up -d --build
```

Los datos de PostgreSQL viven en el volumen `db_data` y no se pierden al reconstruir. **No** uses `docker compose down -v`: la opción `-v` borra la base de datos.

## Respaldo de la base de datos

```bash
docker compose exec -T db pg_dump -U medialert medialert > respaldo_$(date +%F).sql
```

Para restaurarlo en una base vacía:

```bash
docker compose exec -T db psql -U medialert medialert < respaldo_2026-12-01.sql
```

## Si algo falla

| Síntoma | Revisa |
| --- | --- |
| `docker compose` dice que falta una variable | Que `.env` tenga `POSTGRES_PASSWORD` y `DOMINIO` |
| La API no arranca | `docker compose logs api`: casi siempre es un `JWT_SECRET` de menos de 32 caracteres |
| La API no conecta a la base | `docker compose logs db`. Si cambiaste `POSTGRES_PASSWORD` después del primer arranque, la base conserva la contraseña anterior: vuelve a ponerla |
| No hay certificado HTTPS | `docker compose logs caddy`, que los puertos 80 y 443 estén abiertos y que `DOMINIO` apunte a la IP elástica |
| La construcción se detiene o el servidor se congela | Que la memoria de intercambio esté activa: `free -h` |
| No llegan avisos push | Que exista `secrets/firebase.json` y que el log diga “Avisos push: Firebase” |
