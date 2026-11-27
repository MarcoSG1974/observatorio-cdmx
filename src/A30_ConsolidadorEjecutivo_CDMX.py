import pandas as pd
import numpy as np
from pathlib import Path
import warnings
warnings.simplefilter(action='ignore', category=pd.errors.PerformanceWarning)

# ==========================================
# 1. CONFIGURACIÓN (NUEVOS NOMBRES SERIE 2)
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'
ARCHIVO_SALIDA = DIR_PROCESSED / 'Entregable_CDMX_Cuidados.xlsx'

print("🔄 Iniciando Consolidación CDMX (v3 - Tabla 7 Dual)...")

# ⚠️ Nombres según Serie 2 (A23 ENUT y A23 ENASIC ambos empiezan con 9_)
archivos = {
    'A21': DIR_PROCESSED / '7_Caract_Cuid_Parentesco_ENUT_Proc.csv',
    'A22': DIR_PROCESSED / '8_Demanda_Receptores_Cuidado_ENASIC_Proc.csv',
    'A23_ENUT': DIR_PROCESSED / '9_Oferta_Cuid_ENUT_Proc.csv',
    'A23_ENASIC': DIR_PROCESSED / '9_Oferta_Cuid_ENASIC_Proc.csv',
    'A24': DIR_PROCESSED / '10_Caract_Econ_Hogar_ENUT_Proc.csv',
    'A26': DIR_PROCESSED / '12_Vivienda_ENUT_Proc.csv',
}

dfs = {}
for key, path in archivos.items():
    if path.exists():
        dfs[key] = pd.read_csv(path, low_memory=False)
        print(f"   ✅ {key}: {len(dfs[key]):,} registros")
    else:
        print(f"   ❌ {key}: NO ENCONTRADO → {path.name}")

# ==========================================
# 2. FUNCIÓN AUXILIAR: PROMEDIO SIN TOP-CODED
# ==========================================
def promedio_ponderado_sin_top(df, col_valor, col_top, col_factor):
    """Calcula promedio ponderado EXCLUYENDO top-coded."""
    try:
        if col_valor not in df.columns:
            return np.nan
        valor = pd.to_numeric(df[col_valor], errors='coerce').fillna(0)
        if col_top in df.columns:
            top = pd.to_numeric(df[col_top], errors='coerce').fillna(0)
            mask_no_top = top == 0
        else:
            mask_no_top = pd.Series(True, index=df.index)
        if col_factor in df.columns:
            fac = pd.to_numeric(df[col_factor], errors='coerce').fillna(0)
        else:
            fac = pd.Series(1, index=df.index)
        mask_valid = mask_no_top & (valor > 0)
        if mask_valid.sum() == 0:
            return np.nan
        return (valor[mask_valid]).sum() / fac[mask_valid].sum() if fac[mask_valid].sum() > 0 else np.nan
    except Exception:
        return np.nan

# ==========================================
# 3. TABLA 1: PERFIL SOCIODEMOGRÁFICO (10 ROLES)
# ==========================================
print("\n📊 Tabla 1: Perfil Sociodemográfico...")

total_pob = dfs['A21']['POBHOG'].sum()
jef_f = dfs['A21']['PHOGJEF_F'].sum()
jef_m = dfs['A21']['PHOGJEF_M'].sum()
total_hogares = jef_f + jef_m

tabla1_data = [
    {'Indicador': 'Población Total CDMX (Estimada)', 'Valor': f"{total_pob:,.0f}"},
    {'Indicador': 'Total Hogares CDMX (Estimado)', 'Valor': f"{total_hogares:,.0f}"},
    {'Indicador': '% Jefatura Femenina', 'Valor': f"{(jef_f/max(total_hogares,1))*100:.1f}%"},
    {'Indicador': '% Jefatura Masculina', 'Valor': f"{(jef_m/max(total_hogares,1))*100:.1f}%"},
]

# ✅ FIX: Los 10 roles completos
roles_completos = ['JEFE_F', 'JEFE_M', 'ESPOSA', 'HIJA_O', 'NIETA_O',
                   'NUERA_YERNO', 'MADRE_PADRE_SUEGRA', 'OTRO_PARENTESCO', 'SIN_PARENTESCO']
for rol in roles_completos:
    col_par = f'PAR_{rol}'
    col_disc = f'PAR_{rol}_DISC'
    if col_par in dfs['A21'].columns:
        total = dfs['A21'][col_par].sum()
        disc = dfs['A21'][col_disc].sum() if col_disc in dfs['A21'].columns else 0
        tabla1_data.append({
            'Indicador': f'Personas ({rol})',
            'Valor': f"{total:,.0f} (disc: {disc:,.0f} = {(disc/max(total,1))*100:.1f}%)"
        })

tabla1 = pd.DataFrame(tabla1_data)

# ==========================================
# 4. TABLA 2: OFERTA CONTRATADA (SIN TOP-CODED)
# ==========================================
print("\n📊 Tabla 2: Oferta Contratada (promedios sin top-coded)...")

tabla2_data = []
for jef, pref in [('Femenina', 'F'), ('Masculina', 'M')]:
    for tipo in ['DOM_ES', 'ENF_MAYDISC', 'ENF_BEBNIN']:
        col_cnt = f'HOG_{pref}_CNT_{tipo}'
        col_hrs = f'HOG_{pref}_HRS_{tipo}'
        col_pago = f'HOG_{pref}_PAGO_{tipo}'
        top_pago_map = {'DOM_ES': 'P3_17_1_TOP', 'ENF_MAYDISC': 'P3_17_2_TOP', 'ENF_BEBNIN': 'P3_17_3_TOP'}

        hogares = dfs['A24'][col_cnt].sum() if col_cnt in dfs['A24'].columns else 0
        horas = dfs['A24'][col_hrs].sum() if col_hrs in dfs['A24'].columns else 0
        pago_prom = promedio_ponderado_sin_top(
            dfs['A24'], col_pago, top_pago_map[tipo], 'FAC_HOG_NUM'
        ) if col_pago in dfs['A24'].columns else np.nan

        tabla2_data.append({
            'Jefatura': jef, 'Tipo': tipo,
            'Hogares': f"{hogares:,.0f}",
            'Horas_Semana': f"{horas:,.0f}",
            'Pago_Promedio_Sem': f"${pago_prom:,.2f}" if not np.isnan(pago_prom) else "N/A"
        })

tabla2 = pd.DataFrame(tabla2_data)

# ==========================================
# 5. TABLA 3: OFERTA NO REMUNERADA
# ==========================================
print("\n📊 Tabla 3: Oferta No Remunerada...")

tabla3_data = []
tipos_pob = ['PEA_F', 'PEA_M', 'NPEA_F', 'NPEA_M']
tipos_cuidado = [('INT','DISC_ENF'),('INT','0A5'),('INT','6A14'),('INT','60MAS'),
                 ('EXT','DISC_ENF'),('EXT','OTROS_HOG')]
total_horas_enut = 0
for pob in tipos_pob:
    for amb, tipo in tipos_cuidado:
        col = f'OFERTA_HRSCUID_{amb}_{pob}_{tipo}'
        hrs = dfs['A23_ENUT'][col].sum() if col in dfs['A23_ENUT'].columns else 0
        total_horas_enut += hrs
        tabla3_data.append({'Grupo': pob, 'Ambito': amb, 'Tipo': tipo, 'Horas_Sem': f"{hrs:,.0f}"})

# Fila de total
tabla3_data.append({'Grupo': 'TOTAL', 'Ambito': '', 'Tipo': '', 'Horas_Sem': f"{total_horas_enut:,.0f}"})
tabla3 = pd.DataFrame(tabla3_data)

# ==========================================
# 6. TABLA 4: DEMANDA (FIX DISC)
# ==========================================
print("\n📊 Tabla 4: Demanda (ENASIC nacional)...")

tabla4_data = []
# ✅ FIX: mapear DISC -> PN_CDISC para las columnas DEM_*
grupos = [('0A5','PN_C0005','0A5'), ('6A17','PN_C0617','6A17'),
          ('60','PN_C60MA','60'), ('DISC','PCON_DISC','PN_CDISC')]
for suf_dem, col_bandera, suf_col in grupos:
    nec = dfs['A22'][col_bandera].sum() if col_bandera in dfs['A22'].columns else 0
    col_recibe = f'DEM_{suf_col}_RECIBE_CUID'
    recibe = dfs['A22'][col_recibe].sum() if col_recibe in dfs['A22'].columns else 0
    tasa = (recibe / max(nec, 1)) * 100
    tabla4_data.append({'Grupo': suf_dem, 'Necesitan': f"{nec:,.0f}",
                        'Reciben': f"{recibe:,.0f}", 'Cobertura': f"{tasa:.1f}%"})
tabla4 = pd.DataFrame(tabla4_data)

# ==========================================
# 7. TABLA 5: PERFIL CUIDADORES
# ==========================================
print("\n📊 Tabla 5: Perfil Cuidadores...")

tabla5_data = []
for suf in ['PEA_F','PEA_M','PE_INAC_F','PE_INAC_M']:
    cuid = dfs['A23_ENASIC'][f'OFERTA_CUID_EXT_{suf}'].sum()
    prof = dfs['A23_ENASIC'][f'OFERTA_DISP_PROF_{suf}'].sum()
    tabla5_data.append({'Grupo': suf, 'Cuidan_Otros': f"{cuid:,.0f}",
                        'Dispuestos': f"{prof:,.0f}"})
tabla5 = pd.DataFrame(tabla5_data)

# ==========================================
# 8. TABLA 6: VIVIENDA
# ==========================================
print("\n📊 Tabla 6: Vivienda...")

tabla6_data = []
total_viv = dfs['A26']['FAC_VIV_NUM'].sum() if 'FAC_VIV_NUM' in dfs['A26'].columns else len(dfs['A26'])
for nombre, col in [('Piso Cemento','VIV_PISO_DT'),('Agua Entubada','VIV_AGUA_DV'),
                    ('Internet','VIV_INTER'),('Drenaje','VIV_DRENAJE'),('Excusado','VIV_EXCUSADO'),
                    ('Refrigerador','VIV_REFRI'),('Lavadora','VIV_LAVAD'),('Automóvil','VIV_AUTOM')]:
    if col in dfs['A26'].columns:
        val = dfs['A26'][col].sum()
        tabla6_data.append({'Indicador': nombre, 'Hogares': f"{val:,.0f}",
                            '%': f"{(val/max(total_viv,1))*100:.1f}%"})
tabla6 = pd.DataFrame(tabla6_data)

# ==========================================
# 9. TABLA 7: BRECHA DUAL (CONSERVADOR + SUPUESTO 20H)
# ==========================================
print("\n📊 Tabla 7: Brecha de Cuidados (dual)...")

# OFERTA en HORAS (ENUT CDMX)
oferta_horas = total_horas_enut

# DEMANDA en PERSONAS (ENASIC nacional)
demanda_pob = sum(dfs['A22'][b].sum() for _,b,_ in grupos if b in dfs['A22'].columns)

# ==========================================
# CÁLCULO A: CONSERVADOR (personas - personas)
# ==========================================
# Oferta en "personas equivalentes": horas / 40 (jornada completa)
oferta_personas_eq = oferta_horas / 40
brecha_conservador = max(demanda_pob - oferta_personas_eq, 0)
tasa_cobertura_conservador = (oferta_personas_eq / max(demanda_pob, 1)) * 100

# ==========================================
# CÁLCULO B: CON SUPUESTO 20h/persona
# ==========================================
# Usamos 20 horas/semana como proxy de intensidad de cuidado (basado en grupo 60+)
HORAS_SUPUESTO = 20
demanda_horas_supuesto = demanda_pob * HORAS_SUPUESTO
brecha_horas_supuesto = max(demanda_horas_supuesto - oferta_horas, 0)
brecha_personas_tc_supuesto = brecha_horas_supuesto / 40
tasa_cobertura_supuesto = (oferta_horas / max(demanda_horas_supuesto, 1)) * 100

tabla7_data = [
    # --- MÉTODO A: CONSERVADOR ---
    {'Concepto': '═══ MÉTODO A: CONSERVADOR (personas) ═══', 'Valor': ''},
    {'Concepto': 'Oferta Total (horas/sem, ENUT CDMX)', 'Valor': f"{oferta_horas:,.0f}"},
    {'Concepto': 'Oferta equivalente (personas TC @40h)', 'Valor': f"{oferta_personas_eq:,.0f}"},
    {'Concepto': 'Demanda (personas vulnerables, ENASIC)', 'Valor': f"{demanda_pob:,.0f}"},
    {'Concepto': 'Brecha (personas)', 'Valor': f"{brecha_conservador:,.0f}"},
    {'Concepto': 'Tasa de Cobertura', 'Valor': f"{tasa_cobertura_conservador:.1f}%"},
    {'Concepto': '', 'Valor': ''},
    # --- MÉTODO B: CON SUPUESTO 20h ---
    {'Concepto': f'═══ MÉTODO B: SUPUESTO {HORAS_SUPUESTO}h/persona ═══', 'Valor': ''},
    {'Concepto': 'Oferta Total (horas/sem)', 'Valor': f"{oferta_horas:,.0f}"},
    {'Concepto': f'Demanda convertida ({HORAS_SUPUESTO}h × personas)', 'Valor': f"{demanda_horas_supuesto:,.0f}"},
    {'Concepto': 'Brecha (horas/sem)', 'Valor': f"{brecha_horas_supuesto:,.0f}"},
    {'Concepto': 'Brecha equivalente (personas TC @40h)', 'Valor': f"{brecha_personas_tc_supuesto:,.0f}"},
    {'Concepto': 'Tasa de Cobertura', 'Valor': f"{tasa_cobertura_supuesto:.1f}%"},
    {'Concepto': '', 'Valor': ''},
    # --- NOTA METODOLÓGICA ---
    {'Concepto': '⚠️ Nota metodológica:', 'Valor': 'ENASIC es nacional (proxy); ENUT es CDMX'},
    {'Concepto': '⚠️ Supuesto Método B:', 'Valor': f'{HORAS_SUPUESTO}h/sem por persona vulnerable (basado en grupo 60+)'},
]
tabla7 = pd.DataFrame(tabla7_data)

print(f"\n   MÉTODO A (Conservador):")
print(f"   - Oferta: {oferta_horas:,.0f} h/sem = {oferta_personas_eq:,.0f} personas TC")
print(f"   - Demanda: {demanda_pob:,.0f} personas")
print(f"   - Brecha: {brecha_conservador:,.0f} personas")
print(f"   - Cobertura: {tasa_cobertura_conservador:.1f}%")
print(f"\n   MÉTODO B (Supuesto {HORAS_SUPUESTO}h):")
print(f"   - Demanda: {demanda_horas_supuesto:,.0f} h/sem")
print(f"   - Brecha: {brecha_horas_supuesto:,.0f} h/sem = {brecha_personas_tc_supuesto:,.0f} personas TC")
print(f"   - Cobertura: {tasa_cobertura_supuesto:.1f}%")

# ==========================================
# 10. GUARDADO EN EXCEL
# ==========================================
print("\n💾 Guardando entregable...")
with pd.ExcelWriter(ARCHIVO_SALIDA, engine='openpyxl') as writer:
    tabla1.to_excel(writer, sheet_name='1_Perfil_Hogar', index=False)
    tabla2.to_excel(writer, sheet_name='2_Oferta_Contratada', index=False)
    tabla3.to_excel(writer, sheet_name='3_Oferta_No_Remunerada', index=False)
    tabla4.to_excel(writer, sheet_name='4_Demanda_ENASIC', index=False)
    tabla5.to_excel(writer, sheet_name='5_Perfil_Cuidadores', index=False)
    tabla6.to_excel(writer, sheet_name='6_Vivienda', index=False)
    tabla7.to_excel(writer, sheet_name='7_Brecha_CDMX', index=False)

print(f"\n✅ Entregable guardado: {ARCHIVO_SALIDA}")
print(f"📊 7 hojas generadas")

# ==========================================
# 11. RESUMEN FINAL
# ==========================================
print("\n" + "="*60)
print("📊 RESUMEN DEL ENTREGABLE CDMX")
print("="*60)
print(f"\n🔍 Hogares CDMX: {total_hogares:,.0f}")
print(f"🔍 Población CDMX: {total_pob:,.0f}")
print(f"🔍 Oferta total cuidado: {oferta_horas:,.0f} h/sem")
print(f"🔍 Demanda (personas): {demanda_pob:,.0f}")
print(f"\n📋 Brecha Método A (conservador): {brecha_conservador:,.0f} personas")
print(f"📋 Brecha Método B ({HORAS_SUPUESTO}h): {brecha_personas_tc_supuesto:,.0f} personas TC")
print("="*60)