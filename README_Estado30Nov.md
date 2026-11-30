# Observatorio de Brecha de Cuidados - CDMX

## Estado del Proyecto
**Última actualización:** 30 de noviembre de 2026  
**Fase actual:** Fase 1 completada - Calibración y Proyección  
**Siguiente fase:** Fase 2 - Modelo OLS y proyección a nivel AGEB

## Descripción
Proyecto de análisis de la brecha de cuidados en la Ciudad de México, utilizando datos del Censo de Población y Vivienda 2020 (CNPV), Encuesta Nacional sobre Uso del Tiempo (ENUT 2024) y Encuesta Nacional sobre Cuidados (ENASIC 2022).

## Estructura del Proyecto


## Fases Completadas

### ✅ Fase 1: Calibración y Proyección (Completada)
- **B10**: Diccionario maestro de factores de expansión ENUT/ENASIC
- **B11**: Proyección de población CNPV 2020 → 2025 (CONAPO)
- **B12**: Raking IPF para calibrar ENUT 2024 contra CNPV 2025

**Resultados clave:**
- 2,433 AGEBs urbanas procesadas
- Proyección CONAPO: +0.32% crecimiento poblacional (2020-2025)
- Calibración IPF: error < 0.01% en totales de hogares
- Tendencia: feminización de jefaturas +0.84pp (2020-2024)

### ⏳ Fase 2: Modelo OLS y Proyección AGEB (Pendiente)
- Modelo de regresión: `Horas_Cuid ~ Vivienda + Demografía + Alcaldía`
- Proyección a 2,433 AGEBs con intervalos de confianza
- Cálculo de brecha monetaria por AGEB

### ⏳ Fase 3: Focalización Territorial (Pendiente)
- Identificación de "desiertos de cuidados"
- Priorización de AGEBs para intervención
- Estimación de población potencial para profesionalización

## Archivos Clave en `data/processed/`

| Archivo | Descripción |
|---------|-------------|
| `CNPV_CDMX_AGEBS.csv` | Censo 2020 procesado (2,433 AGEBs) |
| `CNPV_CDMX_AGEBS_2025.csv` | Proyección CONAPO 2025 |
| `10_Caract_Econ_Hogar_ENUT_Proc.csv` | ENUT 2024 procesada (863 hogares) |
| `15_FAC_HOG_CALIBRADO_2025.csv` | Factores calibrados IPF |
| `13_Diccionario_Factores_ENUT.csv` | Diccionario maestro de factores |
| `Tendencia_Jefaturas_CDMX_2020_2024.csv` | Diagnóstico de tendencia |
| `Entregable_CDMX_Cuidados.xlsx` | Entregable consolidado (8 hojas) |

## Metodología

### Calibración por Raking (Deville-Särndal)
- **Marginales:** Jefatura Femenina + Jefatura Masculina (ortogonales)
- **Base:** ENUT 2024 calibrada contra CNPV proyectado 2025
- **Validación:** Error < 0.01% en totales

### Proyección CONAPO 2025
- **Fuente:** CONAPO, Proyecciones de Población 2020-2070
- **Supuesto:** Crecimiento homogéneo intra-alcaldía
- **Ajuste:** Factor 1.015 para crecimiento de hogares (reducción tamaño de hogar)

## Próximos Pasos
1. Construir modelo OLS con dummies de alcaldía
2. Proyectar horas de cuidado a nivel AGEB
3. Calcular brecha monetaria por AGEB
4. Identificar AGEBs prioritarias para intervención

## Referencias
- INEGI: CNPV 2020, ENUT 2024, ENASIC 2022
- CONAPO: Proyecciones de Población 2020-2070
- CSTNRHM 2024: Costo por hora de cuidado ($53.40 MXN)

## Contacto
Proyecto académico - Observatorio de Brecha de Cuidados CDMX