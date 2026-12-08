# Observatorio de Cuidados CDMX
**Pipeline de Inteligencia de Negocios para la Cuantificación de la Brecha de Cuidados**

> **Contexto Académico:** Proyecto Prototípico y Proyecto Final para la materia *Herramientas y Técnicas Avanzadas en Ciencia de Datos*.  
> **Autor:** Marco S.G.  
> **Fecha:** Diciembre 2026  
> **Estado:** 🟢 Fase 2 completada | 🟡 Presentación pendiente

---

## Objetivo

Desarrollar un observatorio de datos que cuantifique la oferta, demanda y brecha de cuidados no remunerados y formales en la Ciudad de México, utilizando microdatos de ENUT 2024 y ENASIC 2022, con proyección territorial a nivel AGEB (proyección CNPV 2025 basada en CONAPO).

---

## Resultados Clave

| Indicador | Valor |
|---|---|
| Brecha monetaria de cuidados CDMX | **$186,069 millones anuales** |
| Coherencia con consolidado A30 (INEGI) | **8.94% de diferencia** |
| AGEBs analizadas | **2,433** (99.1% con brecha > 0) |
| Concentración territorial | **42% en Iztapalapa + GAM** |
| Concentración generacional | **41.5% en primera infancia (0-5 años)** |
| ROI social piloto SEBIEN (escenario esperado) | **24x** |
| Beneficio neto acumulado a 4 años | **$696.6 millones** |
| Validaciones metodológicas aprobadas | **7 de 7** |

---

## Arquitectura del Pipeline

El proyecto sigue una arquitectura modular de 3 fases:

### Fase A: Ingesta, Limpieza y Consolidación
- **A11 - A26:** Extracción, transformación y carga (ETL) aplicando el **Patrón Dorado** (manejo robusto de códigos NA, top-coded e intervalos abiertos para evitar sesgos en promedios).
- **A30:** Cruce de datos expandidos (FAC_HOG, FAC_PER, FAC_VIV, FAC_CUI) para generar el entregable ejecutivo (`Entregable_CDMX_Cuidados.xlsx`, 12 tablas).

### Fase B: Proyección Territorial y Validación
- **B13 v2:** Modelo determinista con ajuste de movilidad de 3 niveles (α=0.30) para proyectar la brecha a 2,433 AGEBs.
- **B14:** Gráficas territoriales (histograma, heatmap, boxplot, scatter, top 20).
- **B15:** Impacto del piloto SEBIEN con 3 escenarios (pesimista, esperado, optimista).
- **B16:** Validación exhaustiva (7/7 PASS): coherencia interna, sensibilidad paramétrica, benchmarking SINGE, hold-out territorial y estabilidad del parámetro α.

---

## Estructura del Proyecto
observatorio-cdmx/
├── data/
│   ├── raw/                    # Archivos fuente (ENUT, ENASIC, CNPV, SINGE)
│   └── processed/              # CSVs procesados (A21-A30, B13-B16)
├── docs/
│   ├── Graficas/               # 5 visualizaciones territoriales (PNG 300 DPI)
│   ├── Reportes/               # Entregables finales (Word, Excel, PDF)
│   └── README_Estado*.md       # Bitácora de avance
├── src/
│   ├── A30_ConsolidadorEjecutivo_CDMX.py
│   ├── B13_Modelo_Det_AjusteMov.py
│   ├── B14_Graficas.py
│   ├── B15_Impacto_SEBIEN.py
│   └── B16_Validacion.py
├── docker/
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── requirements.txt
└── README.md

---

## Instalación y Reproducción

### Opción 1: Docker (recomendada)

**Requisitos:** Docker Desktop + Git

```bash
# 1. Clonar el repositorio
git clone https://github.com/MarcoSG1974/observatorio-cdmx.git
cd observatorio-cdmx

# 2. Construir y levantar el contenedor
docker-compose up -d

# 3. Acceder al contenedor
docker exec -it observatorio-jupyter bash

# 4. Ejecutar el pipeline completo
cd /app/src
python A30_ConsolidadorEjecutivo_CDMX.py
python B13_Modelo_Det_AjusteMov.py
python B14_Graficas.py
python B15_Impacto_SEBIEN.py
python B16_Validacion.py
```


### Opción 2: Entorno local
### Requisitos: Python 3.10+
```bash
# 1. Clonar el repositorio
git clone https://github.com/MarcoSG1974/observatorio-cdmx.git
cd observatorio-cdmx

# 2. Instalar dependencias
pip install -r docker/requirements.txt

# 3. Colocar archivos raw en data/raw/ y ejecutar scripts en orden
```
---

# Nota sobre el uso de Inteligencia Artificial
 
Este proyecto se desarrolló con asistencia de Qwen (IA generativa) como copiloto analítico en las siguientes tareas:

    Desarrollo y depuración de pipelines ETL (scripts A21-A30)
    Diseño de pruebas de sensibilidad y validación cruzada (B16)
    Generación de visualizaciones territoriales (B14)
    Síntesis de hallazgos y redacción de secciones del informe

Las decisiones de negocio, calibración de parámetros (α=0.30, 30h/semana, focalización territorial) e interpretación estratégica de la brecha son responsabilidad exclusiva del autor.

---