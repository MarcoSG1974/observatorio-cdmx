# 🏥 Observatorio de Cuidados CDMX
**Pipeline de Inteligencia de Negocios para la Cuantificación de la Brecha de Cuidados**

> **Contexto Académico:** Proyecto final para la materia *Herramientas y Técnicas Avanzadas en Ciencia de Datos*.
> **Autor:** Marco S.G.
> **Fecha:** Noviembre 2026

## 🎯 Objetivo
Desarrollar un observatorio de datos que cuantifique la oferta, demanda y brecha de cuidados no remunerados y formales en la Ciudad de México, utilizando microdatos de ENUT 2024 y ENASIC 2022, con proyección territorial a nivel AGEB (CNPV 2020).

## 🏗️ Arquitectura del Pipeline
El proyecto sigue una arquitectura modular de 3 fases:

1. **Ingesta y Limpieza (A11 - A26):** Extracción, transformación y carga (ETL) aplicando el **Patrón Dorado** (manejo robusto de códigos NA, top-coded e intervalos abiertos para evitar sesgos en promedios).
2. **Consolidación (A30):** Cruce de datos expandidos (FAC_HOG, FAC_PER, FAC_VIV, FAC_CUI) para generar el entregable ejecutivo.
3. **Proyección Territorial (Fase 2 - En desarrollo):** Imputación de tasas a nivel AGEB usando el Censo de Población y Vivienda 2020.

## 🛠️ Requisitos del Entorno
- Python 3.10+
- Dependencias: `pandas`, `numpy`, `openpyxl`, `pathlib`
- *(Opcional)* Docker y Docker Compose para entornos aislados.

### Instalación rápida
```bash
pip install pandas numpy openpyxl