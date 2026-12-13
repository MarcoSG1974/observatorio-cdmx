# 📘 Guías de Desarrollo: Observatorio de Cuidados CDMX

Este documento contiene las instrucciones paso a paso para clonar, configurar, ejecutar y versionar el proyecto. Está diseñado para funcionar en entornos **Windows con WSL2 (Ubuntu)** o **Linux Nativo**, utilizando **Docker** y **VS Code**.

---

## GUÍA 1: Cómo clonar el proyecto desde GitHub

Sigue estos pasos para obtener una copia local del repositorio:

bash
1. Navega a la carpeta donde quieras guardar el proyecto (ej. Documentos)
cd ~/Documents  
2. Clona el repositorio
git clone https://github.com/MarcoSG1974/observatorio-cdmx.git
3. Entra a la carpeta del proyecto
cd observatorio-cdmx
4. Verifica que la estructura básica esté presente
ls -lh


---

## 📖 GUÍA 2: Navegación de Carpetas y Manejo del Entorno (VS Code + Docker)

### 1. Estructura del Proyecto
Esta es la arquitectura estándar del repositorio `observatorio-cdmx`:

```text
observatorio-cdmx/
├── data/
│   ├── raw/               # Archivos fuente originales (ENUT, ENASIC, CNPV, SINGE)
│   └── processed/         # CSVs procesados y limpios (A10-A30, B13-B16)
├── docs/                  # Entregables, diccionarios y referencias metodológicas 
│   ├── Graficas/          # Visualizaciones territoriales exportadas (PNG 300 DPI)
│   ├── Reportes/          # Entregables finales (Word, Excel, PDF)
│   └── README_Estado*.md  # Bitácora de avance del proyecto
├── src/                   # Scripts de procesamiento en Python
│   ├── A21_..._ENUT.py               # Características del hogar (Nivel persona/hogar)
│   ├── A22_..._ENASIC.py             # Demanda de cuidados (Nacional)
│   ├── A23_..._ENUT.py               # Oferta no remunerada (Nivel persona)
│   ├── A23_..._ENASIC.py             # Oferta de cuidadores (Nacional)
│   ├── A24_..._ENUT.py               # Oferta contratada (Nivel hogar)
│   ├── A26_..._ENUT.py               # Características de vivienda
│   ├── A30_ConsolidadorEjecutivo...  # Generador del Excel ejecutivo consolidado
│   ├── B13_Modelo_Det_AjusteMov.py   # Proyección territorial de la brecha a nivel AGEB con     ajuste por movilidad (α=0.30)
│   ├── B14_Graficas.py               # Generación de visualizaciones territoriales (histogramas, heatmaps, boxplots)
│   ├── B15_Impacto_SEBIEN.py         # Cálculo del impacto económico y ROI del piloto de profesionalización (3 escenarios)
│   └── B16_Validacion.py             # Script de validación end-to-end (hashes, coherencia numérica, sensibilidad)
├── docker/
│   ├── Dockerfile                    # Define la imagen base (Python 3.10), instala dependencias y configura Jupyter
│   ├── docker-compose.yml            # Orquesta el contenedor, mapea volúmenes (carpetas locales a /app) y expone puertos
│   └── requirements.txt              # Lista exacta de librerías de Python (pandas, numpy, statsmodels, etc.) para reproducibilidad
├── .gitignore                         # Excluye archivos de sistema, cachés y datos crudos pesados del control de versiones
└── README.md                          # Manual principal, estructura y objetivos del proyecto
```

2. Comandos de uso del contenedor
2.1 Gestión básica del contenedor
```bash
# Construir y levantar el contenedor en segundo plano
docker-compose up -d

# Acceder a la terminal interna del contenedor
docker exec -it observatorio-jupyter bash

# Ejecutar todo el pipeline de una vez (desde dentro del contenedor)
cd /app/src && python A30_ConsolidadorEjecutivo_CDMX.py && python B13_Modelo_Det_AjusteMov.py

# Ver los logs en tiempo real (útil para debugging)
docker-compose logs -f
```

3. Flujo de Trabajo Paso a Paso (WSL2 + VS Code)
FASE 1: Abrir el Entorno de Trabajo
    1. Iniciar WSL: Abre la terminal de Ubuntu desde el Menú Inicio de Windows.
    2. Navegar al proyecto:
```bash
cd ~/observatorio-cdmx
```

    3. Levantar el contenedor:
```bash
docker-compose up -d
docker ps  # Verifica que "observatorio-jupyter" aparezca como "Up"
```

    4. Abrir VS Code conectado:
```bash
code .
```
(Nota: La primera vez, VS Code te pedirá instalar la extensión "WSL". Acepta. Esto permite editar archivos de Linux desde Windows sin salir del editor).

FASE 2: Ejecutar y Validar
    1. En VS Code, abre la terminal integrada (Ctrl + ñ).
    2. Adjuntar VS Code al contenedor: 
        Ve a la extensión de Docker (icono de la ballena a la izquierda).
        Expande "Containers", haz clic derecho en observatorio-jupyter y selecciona "Attach Visual Studio Code".
        Se abrirá una nueva ventana de VS Code.
    3. Verificar conexión: Abre una terminal en esta nueva ventana (Ctrl + ñ). Deberías ver un prompt que inicia con root@...:/app#.
    4. Ejecutar tu script:
```bash
cd /app/src
python B13_Modelo_Det_AjusteMov.py
```
    5. Verificar outputs: Revisa que los archivos se hayan generado en /app/data/processed/ o /app/docs/Graficas/.

FASE 3: Cierre Limpio del Entorno
Al terminar tu sesión de trabajo, ejecuta esto en tu terminal de Ubuntu (no en la del contenedor):
```bash
# 1. Detener y eliminar el contenedor (libera memoria RAM)
cd ~/observatorio-cdmx
docker-compose down

# 2. Verificar que no quede nada corriendo
docker ps  # Debe mostrar solo los encabezados, lista vacía
```
4. Navegación y Equivalencia de Rutas (¡Crucial!)
Docker "mapea" tu carpeta local de Linux dentro del contenedor en la ruta /app. 

En WSL (Ubuntu)                     En el Contenedor Docker     Descripción
~/observatorio-cdmx/                /app/                       Raíz del proyecto
~/observatorio-cdmx/src/            /app/src/                   Scripts Python
~/observatorio-cdmx/data/raw/       /app/data/raw/              Datos crudos
~/observatorio-cdmx/data/processed/ /app/data/processed/        Datos limpios/procesados
~/observatorio-cdmx/docs/           /app/docs/                  Documentación y gráficas

Regla de Oro: Si editas o guardas un archivo en VS Code, el cambio se refleja instantáneamente en ambos lados (WSL y Contenedor), porque Docker monta la carpeta como un volumen compartido.

Acceso Rápido desde el Explorador de Windows
Si necesitas abrir un CSV con Excel o ver una gráfica:

    1. Abre el Explorador de Archivos de Windows.
    2. En la barra de direcciones superior, pega exactamente esta ruta y presiona Enter:
    \\wsl$\Ubuntu\home\marco\observatorio-cdmx
    (Ajusta "marco" si tu usuario de Ubuntu tiene otro nombre).
---

## GUÍA 3: Manejo de Git (Versionado y Colaboración)
1. ¿Por qué Git en este proyecto?
    Reproducibilidad: Guarda "fotos" (commits) del estado exacto del código en cada fase.
    Seguridad: Permite volver atrás si un cambio rompe un script.
    Profesionalismo: Documenta la evolución del proyecto con mensajes claros.

2. Configuración Inicial (Solo la primera vez)
```bash
cd ~/observatorio-cdmx

# Configura tu identidad
git config --global user.name "Tu Nombre"
git config --global user.email "tu_correo@ejemplo.com"
```

3. El archivo .gitignore (CRÍTICO)
Asegúrate de que tu archivo .gitignore en la raíz del proyecto contenga esto para evitar subir archivos basura o datos crudos masivos:

```text
# Archivos temporales y de sistema
*.pyc
__pycache__/
.ipynb_checkpoints/
.DS_Store
Thumbs.db

# Variables de entorno y credenciales
.env
*.key
*.pem

# Logs
*.log

# NOTA: En este proyecto específico, SÍ se versionan ciertos archivos 
# de data/processed/ (como 16_...csv, 18_...csv) para garantizar la 
# reproducibilidad del demo. NO ignores toda la carpeta processed/.
# Sin embargo, ignora archivos temporales o de respaldo:
*~
*.bak
```

4. Flujo de Trabajo Diario (Add → Commit → Push)
```bash
# 1. Ver qué archivos cambiaron
git status

# 2. Agregar archivos específicos al staging (Recomendado sobre 'git add .')
git add src/B13_Modelo_Det_AjusteMov.py
git add docs/Graficas/01_Histograma.png

# 3. Hacer commit con un mensaje descriptivo
git commit -m "feat: agrega ajuste de movilidad α=0.30 en B13"

# 4. Subir los cambios a GitHub
git push origin main
```

5. Convención de Mensajes de Commit
Usa prefijos para que el historial sea legible:

Prefijo     Significado                             Ejemplo
feat:       Nueva funcionalidad o script            feat: agrega script B16 de validación
fix:        Corrección de un error (bug)            fix: corrige nombre de columna en A30
docs:       Cambios en documentación                docs: actualiza GUÍAS_DESARROLLO.md
refactor:   Mejora de código sin cambiar lógica     refactor: optimiza lectura de CSV en B14
data:       Actualización de archivos de datos      data: agrega CSV procesado 18_Impacto_SEBIEN

6. Situaciones Comunes y Soluciones
Caso A: "Olvidé agregar un archivo al último commit"
```bash
git add src/archivo_olvidado.py
git commit --amend --no-edit  # Actualiza el último commit sin cambiar el mensaje
```

Caso B: "Quiero deshacer el último commit, pero conservar mis cambios en los archivos"
```bash
git reset --soft HEAD~1
# Los archivos vuelven al staging, listos para ser modificados o re-commiteados
```

Caso C: "Subí un archivo pesado por error (ej. un CSV de 500MB)"
```bash
# 1. Agregar la extensión al .gitignore
echo "*.csv" >> .gitignore  # (Ajusta según el archivo específico)

# 2. Eliminar del historial de Git (pero conservar en tu disco local)
git rm --cached data/raw/archivo_pesado.csv

# 3. Commit y push para limpiar el repositorio remoto
git commit -m "chore: elimina archivo pesado del control de versiones"
git push origin main
```

7. Checklist Diario de Cierre
Antes de apagar la computadora, verifica:
    ¿Guardé los cambios importantes con git commit?
    ¿El mensaje del commit describe claramente qué hice?
    ¿Subí los cambios con git push?
    ¿Detuve el contenedor con docker-compose down?
    ¿Cerré VS Code?

Documento generado para el Proyecto Observatorio de Cuidados CDMX | Diciembre 2026