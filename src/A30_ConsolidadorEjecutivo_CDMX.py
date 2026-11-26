import pandas as pd
import numpy as np
from pathlib import Path

# ==========================================
# 1. CONFIGURACIÓN
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'
ARCHIVO_SALIDA = DIR_PROCESSED / 'Entregable_CDMX_Cuidados.xlsx'

print("🔄 Iniciando Consolidación para Entregable CDMX...")

# ==========================================
# 2. CARGA DE DATOS EXPANDIDOS
# ==========================================
archivos = {
    'A21': DIR_PROCESSED / '1_Caract_Cuid_Parentesco_ENUT_Proc.csv',
    'A22': DIR_PROCESSED / '2_Demanda_Receptores_Cuidado_ENASIC_Proc.csv',
    'A23_ENUT': DIR_PROCESSED / '3_Oferta_Cuid_ENUT_Proc.csv',
    'A23_ENASIC': DIR_PROCESSED / '3_Oferta_Cuid_ENASIC_Proc.csv',
    'A24': DIR_PROCESSED / '4_Caract_Econ_Hogar_ENUT_Proc.csv',
    'A26': DIR_PROCESSED / '6_Vivienda_ENUT_Proc.csv'
}

dfs = {}
for key, path in archivos.items():
    if path.exists():
        dfs[key] = pd.read_csv(path, low_memory=False)
        print(f"✅ {key}: {len(dfs[key]):,} registros cargados")
    else:
        print(f"⚠️ {key}: No encontrado")

# ==========================================
# 3. TABLA 1: PERFIL SOCIODEMOGRÁFICO (A21)
# ==========================================
print("\n📊 Generando Tabla 1: Perfil Sociodemográfico...")

# Calcular totales expandidos
total_pob = dfs['A21']['POBHOG'].sum()
jef_f = dfs['A21']['PHOGJEF_F'].sum()
jef_m = dfs['A21']['PHOGJEF_M'].sum()
total_hogares = jef_f + jef_m

tabla1_data = [
    {'Indicador': 'Población Total CDMX (Estimada)', 'Valor': f"{total_pob:,.0f}"},
    {'Indicador': 'Total Hogares CDMX (Estimado)', 'Valor': f"{total_hogares:,.0f}"},
    {'Indicador': '% Jefatura Femenina', 'Valor': f"{(jef_f/total_hogares)*100:.1f}%"},
    {'Indicador': '% Jefatura Masculina', 'Valor': f"{(jef_m/total_hogares)*100:.1f}%"},
]

# Discapacidad por rol (usando sumas de columnas expandidas)
roles_disc = ['PAR_JEFE_F_DISC', 'PAR_JEFE_M_DISC', 'PAR_HIJA_O_DISC', 'PAR_MADRE_PADRE_DISC']
for rol in roles_disc:
    if rol in dfs['A21'].columns:
        val = dfs['A21'][rol].sum()
        tabla1_data.append({'Indicador': f'Personas con Discapacidad ({rol})', 'Valor': f"{val:,.0f}"})

tabla1 = pd.DataFrame(tabla1_data)

# ==========================================
# 4. TABLA 2: OFERTA CONTRATADA (A24)
# ==========================================
print("\n📊 Generando Tabla 2: Oferta Contratada...")

tabla2_data = []
for jef, pref in [('Femenina', 'F'), ('Masculina', 'M')]:
    for tipo in ['DOM_ES', 'ENF_MAYDISC', 'ENF_BEBNIN']:
        col_cnt = f'HOG_{pref}_CNT_{tipo}'
        col_hrs = f'HOG_{pref}_HRS_{tipo}'
        col_pago = f'HOG_{pref}_PAGO_{tipo}'
        
        hogares = dfs['A24'][col_cnt].sum() if col_cnt in dfs['A24'].columns else 0
        horas = dfs['A24'][col_hrs].sum() if col_hrs in dfs['A24'].columns else 0
        pago_total = dfs['A24'][col_pago].sum() if col_pago in dfs['A24'].columns else 0
        pago_prom = pago_total / max(hogares, 1)
        
        tabla2_data.append({
            'Jefatura': jef, 'Tipo': tipo, 
            'Hogares': f"{hogares:,.0f}", 
            'Horas/Semana': f"{horas:,.0f}",
            'Pago Promedio': f"${pago_prom:,.2f}"
        })

tabla2 = pd.DataFrame(tabla2_data)

# ==========================================
# 5. TABLA 3: OFERTA NO REMUNERADA (A23 ENUT)
# ==========================================
print("\n📊 Generando Tabla 3: Oferta No Remunerada...")

tabla3_data = []
tipos_pob = ['PEA_F', 'PEA_M', 'NPEA_F', 'NPEA_M']
total_horas_enut = 0

for pob in tipos_pob:
    for amb, tipo in [('INT', 'DISC_ENF'), ('INT', '0A5'), ('INT', '6A14'), ('INT', '60MAS'), ('EXT', 'DISC_ENF'), ('EXT', 'OTROS_HOG')]:
        col = f'OFERTA_HRSCUID_{amb}_{pob}_{tipo}'
        hrs = dfs['A23_ENUT'][col].sum() if col in dfs['A23_ENUT'].columns else 0
        total_horas_enut += hrs
        tabla3_data.append({'Grupo': pob, 'Ambito': amb, 'Tipo': tipo, 'Horas/Semana': f"{hrs:,.0f}"})

tabla3 = pd.DataFrame(tabla3_data)

# ==========================================
# 6. TABLA 4: DEMANDA (A22 ENASIC - Nacional)
# ==========================================
print("\n📊 Generando Tabla 4: Demanda (Referencia Nacional)...")

tabla4_data = []
grupos = [('0A5', 'PN_C0005'), ('6A17', 'PN_C0617'), ('60', 'PN_C60MA'), ('DISC', 'PCON_DISC')]
for suf, col in grupos:
    # En datos expandidos, las banderas PN_* ya son población estimada
    nec = dfs['A22'][col].sum() if col in dfs['A22'].columns else 0
    recibe = dfs['A22'][f'DEM_{suf}_RECIBE_CUID'].sum() if f'DEM_{suf}_RECIBE_CUID' in dfs['A22'].columns else 0
    tasa = (recibe / max(nec, 1)) * 100
    tabla4_data.append({'Grupo': suf, 'Necesitan': f"{nec:,.0f}", 'Reciben': f"{recibe:,.0f}", 'Cobertura': f"{tasa:.1f}%"})

tabla4 = pd.DataFrame(tabla4_data)

# ==========================================
# 7. TABLA 5: PERFIL CUIDADORES (A23 ENASIC)
# ==========================================
print("\n📊 Generando Tabla 5: Perfil Cuidadores...")

tabla5_data = []
total_cuidadores = 0
total_prof = 0
for suf in ['PEA_F', 'PEA_M', 'PE_INAC_F', 'PE_INAC_M']:
    cuid = dfs['A23_ENASIC'][f'OFERTA_CUID_EXT_{suf}'].sum()
    prof = dfs['A23_ENASIC'][f'OFERTA_DISP_PROF_{suf}'].sum()
    total_cuidadores += cuid
    total_prof += prof
    tabla5_data.append({'Grupo': suf, 'Cuidan Otros Hogares': f"{cuid:,.0f}", 'Dispuestos Profesionalizar': f"{prof:,.0f}"})

tabla5 = pd.DataFrame(tabla5_data)

# ==========================================
# 8. TABLA 6: VIVIENDA (A26)
# ==========================================
print("\n📊 Generando Tabla 6: Vivienda...")

tabla6_data = []
indicadores = [('Piso Cemento', 'VIV_PISO_DT'), ('Agua Entubada', 'VIV_AGUA_DV'), ('Internet', 'VIV_INTER')]
total_viv = dfs['A26']['FAC_VIV_NUM'].sum() if 'FAC_VIV_NUM' in dfs['A26'].columns else dfs['A26'].shape[0]

for nombre, col in indicadores:
    if col in dfs['A26'].columns:
        val = dfs['A26'][col].sum()
        pct = (val / max(total_viv, 1)) * 100
        tabla6_data.append({'Indicador': nombre, 'Hogares': f"{val:,.0f}", '%': f"{pct:.1f}%"})

tabla6 = pd.DataFrame(tabla6_data)

# ==========================================
# 9. TABLA 7: BRECHA DE CUIDADOS CDMX
# ==========================================
print("\n📊 Generando Tabla 7: Brecha de Cuidados...")

# Oferta Total (ENUT: No remunerada + Contratada)
oferta_contratada = dfs['A24']['HOG_F_HRS_DOM_ES'].sum() + dfs['A24']['HOG_M_HRS_DOM_ES'].sum() # Simplificado
oferta_total_horas = total_horas_enut + oferta_contratada

# Demanda (Proxy: Población que necesita cuidados * horas promedio estimadas)
# Usamos la demanda de ENASIC como referencia de población vulnerable
demanda_pob = dfs['A22']['PN_C0005'].sum() + dfs['A22']['PN_C60MA'].sum() + dfs['A22']['PCON_DISC'].sum()

# Cálculo de brecha (en personas equivalentes TC = 40 hrs/sem)
brecha_tc = max(demanda_pob - (oferta_total_horas / 40), 0)

tabla7_data = [
    {'Concepto': 'Oferta Total (Horas/Semana)', 'Valor': f"{oferta_total_horas:,.0f}"},
    {'Concepto': 'Demanda Estimada (Población Vulnerable)', 'Valor': f"{demanda_pob:,.0f}"},
    {'Concepto': 'Brecha (Personas Tiempo Completo)', 'Valor': f"{brecha_tc:,.0f}"},
    {'Concepto': 'Tasa de Cobertura (Oferta/Demanda)', 'Valor': f"{(oferta_total_horas/max(demanda_pob*40,1))*100:.1f}%"}
]
tabla7 = pd.DataFrame(tabla7_data)

# ==========================================
# 10. GUARDADO EN EXCEL
# ==========================================
print("\n💾 Guardando Entregable...")
with pd.ExcelWriter(ARCHIVO_SALIDA, engine='openpyxl') as writer:
    tabla1.to_excel(writer, sheet_name='1_Perfil_Hogar', index=False)
    tabla2.to_excel(writer, sheet_name='2_Oferta_Contratada', index=False)
    tabla3.to_excel(writer, sheet_name='3_Oferta_No_Remunerada', index=False)
    tabla4.to_excel(writer, sheet_name='4_Demanda_ENASIC', index=False)
    tabla5.to_excel(writer, sheet_name='5_Perfil_Cuidadores', index=False)
    tabla6.to_excel(writer, sheet_name='6_Vivienda', index=False)
    tabla7.to_excel(writer, sheet_name='7_Brecha_CDMX', index=False)

print(f"✅ Entregable guardado en: {ARCHIVO_SALIDA}")
print("🚀 ¡Listo para el reporte ejecutivo!")