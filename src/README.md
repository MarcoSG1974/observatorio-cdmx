# Microdatos ENUT 2024 y ENASIC 2022

Por restricciones de términos de uso del INEGI, los microdatos raw 
no se incluyen en este repositorio. Para reproducir el proyecto:

1. Descargar ENUT 2024 desde: 
   https://enut.inegi.org.mx/
   Archivos necesarios: TVIVIENDA, THOGAR, TSDEM, TMODULO, TVAR_CREA

2. Descargar ENASIC 2022 desde:
   https://enasic.inegi.org.mx/
   Archivos necesarios: TCSDEMPO, TPOB_CUI

3. Renombrar según convención del proyecto:
   - ENUT TVIVIENDA → enut_tvivienda.csv
   - ENUT THOGAR → enut_thogar.csv
   - ... (lista completa)

4. Colocar en esta carpeta data/raw/

5. Ejecutar pipeline desde A21