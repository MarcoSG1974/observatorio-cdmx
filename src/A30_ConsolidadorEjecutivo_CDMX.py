import pandas as pd
import numpy as np
from pathlib import Path
import warnings
warnings.simplefilter(action='ignore', category=pd.errors.PerformanceWarning)

# ==========================================
# 1. CONFIGURACIÓN
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'
ARCHIVO_SALIDA = DIR_PROCESSED / 'Entregable_CDMX_Cuidados.xlsx'

print("🔄 Iniciando Consolidación CDMX (v4 - 3 cambios puntuales)...")

# Archivos Serie 2
archivos = {
    'A21': DIR_PROCESSED / '7_Caract_Cuid_Parentesco_ENUT_Proc.csv',
    'A22': DIR_PROCESSED / '8_Demanda_Receptores_Cuidado_ENASIC_Proc.csv',
    'A23_ENUT': DIR_PROCESSED / '9_Oferta_Cuid_ENUT_Proc.csv',
    'A23_ENASIC': DIR_PROCESSED / '9_Oferta_Cuid_ENASIC_Proc.csv',
    'A24': DIR_PROCESSED / '10_Caract_Econ_Hogar_ENUT_Proc.csv',
    'A26': DIR_PROCESSED / '12_Vivienda_ENUT_Proc.csv',
    'CNPV25': DIR_PROCESSED / '14_CNPV_CDMX_AGEBS_2025.csv',  # ← NUEVO para Tabla 8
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
# 3. TABLA 1: PERFIL SOCIODEMOGRÁFICO (SIN CAMBIOS)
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
# 4. TABLA 2: OFERTA CONTRATADA (SIN CAMBIOS)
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
# 5. TABLA 3: OFERTA NO REMUNERADA (SIN CAMBIOS)
# ==========================================
print("\n📊 Tabla 3: Oferta No Remunerada (Desglosada)...")
tabla3_data = []
tipos_pob = ['PEA_F', 'PEA_M', 'NPEA_F', 'NPEA_M']

tipos_cuidado_desglosado = [
    ('INT', 'DISC_ENF'), ('INT', '0A5'), ('INT', '6A14'), ('INT', '60MAS'),
    ('EXT', 'DISC_ENF'), ('EXT', 'OTROS_HOG')
]

total_horas_enut = 0
for pob in tipos_pob:
    for amb, tipo in tipos_cuidado_desglosado:
        if amb == 'EXT':
            col_pob = f'OFERTA_CUID_EXT_{pob}_{tipo}'
            col_hrs = f'OFERTA_HRSCUID_EXT_{pob}_{tipo}'
        else:
            col_pob = f'OFERTA_CUID_{amb}_{pob}_{tipo}'
            col_hrs = f'OFERTA_HRSCUID_{amb}_{pob}_{tipo}'
            
        poblacion = dfs['A23_ENUT'][col_pob].sum() if col_pob in dfs['A23_ENUT'].columns else 0
        horas = dfs['A23_ENUT'][col_hrs].sum() if col_hrs in dfs['A23_ENUT'].columns else 0
        total_horas_enut += horas
        
        tabla3_data.append({
            'Grupo': pob, 'Ambito': amb, 'Tipo': tipo,
            'Poblacion': f"{poblacion:,.0f}",
            'Horas_Sem': f"{horas:,.0f}"
        })

tabla3_data.append({'Grupo': 'TOTAL', 'Ambito': '', 'Tipo': '', 'Poblacion': '', 'Horas_Sem': f"{total_horas_enut:,.0f}"})
tabla3 = pd.DataFrame(tabla3_data)

# ==========================================
# 5.1 COSTO POR HORA CSTNRHM 2024 (CDMX)
# ==========================================
print("\n💰 Calculando costo por hora con CSTNRHM 2024 CDMX...")
horas_semanales_cuidado = 28_197_767.5
valor_economico_cuidado_millones = 78_294
horas_semanales_ayuda = 10_990_267
valor_economico_ayuda_millones = 30_042

costo_hora_cuidado = (valor_economico_cuidado_millones * 1_000_000) / (horas_semanales_cuidado * 52)
costo_hora_ayuda = (valor_economico_ayuda_millones * 1_000_000) / (horas_semanales_ayuda * 52)

print(f"   💵 Costo hora 'Cuidados y apoyo': ${costo_hora_cuidado:,.2f}")
print(f"   💵 Costo hora 'Ayuda otros hogares': ${costo_hora_ayuda:,.2f}")

valor_monetario_oferta_total = total_horas_enut * costo_hora_cuidado

# ==========================================
# 6. TABLA 4: DEMANDA (SIN CAMBIOS)
# ==========================================
print("\n📊 Tabla 4: Demanda (ENASIC nacional)...")

tabla4_data = []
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
# 7. TABLA 5: PERFIL CUIDADORES (SIN CAMBIOS)
# ==========================================
print("\n📊 Tabla 5: Perfil Cuidadores (desglosado por tipo)...")

df_cui = dfs['A23_ENASIC']
GRUPOS_CUI = ['PEA_F', 'PEA_M', 'PE_INAC_F', 'PE_INAC_M']
TIPOS_EXT  = ['DISC_ENF', '0A17', '60+']
COSTO_HORA = costo_hora_cuidado
SEMANAS_ANIO = 52

def _col_personas(suf, tipo):
    c = f'OFERTA_CUID_EXT_{suf}_{tipo}'
    return c if c in df_cui.columns else None

def _col_horas(suf, tipo):
    candidatas = [
        f'OFERTA_HRSCUID_EXT_{suf}_{tipo}',
        f'OFERTA_HRS_EXT_{suf}_{tipo}',
        f'OFERTA_HRSCUID_{suf}_{tipo}',
        f'OFERTA_HRS_{suf}_{tipo}',
    ]
    for c in candidatas:
        if c in df_cui.columns:
            return c
    for c in df_cui.columns:
        cu = c.upper()
        if suf in cu and tipo in cu and ('HRS' in cu or 'HORA' in cu):
            return c
    return None

def _sum(col):
    return float(df_cui[col].sum()) if col else 0.0

tabla5_data   = []
tabla5b_data  = []
qc_data       = []

for suf in GRUPOS_CUI:
    col_univ = f'OFERTA_CUID_EXT_{suf}'
    universo = _sum(col_univ)

    cols_tipo = [_col_personas(suf, t) for t in TIPOS_EXT]
    cols_tipo = [c for c in cols_tipo if c]
    if cols_tipo:
        mask_esp = (df_cui[cols_tipo] > 0).any(axis=1)
        personas_esp = float(df_cui.loc[mask_esp, col_univ].sum()) if col_univ in df_cui.columns else 0.0
    else:
        mask_esp = pd.Series(False, index=df_cui.index)
        personas_esp = 0.0

    disp_prof = _sum(f'OFERTA_DISP_PROF_{suf}')
    disp_cap  = _sum(f'OFERTA_DISP_CAP_{suf}')

    fila = {
        'Grupo': suf,
        'Universo_Cuidan_Ext': f"{universo:,.0f}",
        'Con_Tipo_Especificado': f"{personas_esp:,.0f}",
        'Sin_Tipo_Especificado': f"{max(universo - personas_esp, 0):,.0f}",
    }

    horas_tot_grupo = 0.0
    for tipo in TIPOS_EXT:
        cp = _col_personas(suf, tipo)
        ch = _col_horas(suf, tipo)
        personas = _sum(cp)
        horas_sem = _sum(ch)
        horas_tot_grupo += horas_sem
        valor_anual = horas_sem * SEMANAS_ANIO * COSTO_HORA

        fila[f'Cuidan_{tipo}']    = f"{personas:,.0f}"
        fila[f'Horas_{tipo}_Sem'] = f"{horas_sem:,.0f}"

        tabla5b_data.append({
            'Grupo': suf,
            'Tipo_Cuidado': tipo,
            'Personas': round(personas),
            'Horas_Semana': round(horas_sem),
            'Horas_Anio': round(horas_sem * SEMANAS_ANIO),
            'Costo_Hora': round(COSTO_HORA, 2),
            'Valor_Anual_MXN': round(valor_anual, 2),
            'Pct_del_Universo': round(100 * personas / universo, 1) if universo else 0.0,
            'Col_Personas_Origen': cp or 'NO_ENCONTRADA',
            'Col_Horas_Origen': ch or 'NO_ENCONTRADA',
        })

    fila['Horas_Total_Sem'] = f"{horas_tot_grupo:,.0f}"
    fila['Valor_Anual_MXN'] = f"${horas_tot_grupo * SEMANAS_ANIO * COSTO_HORA:,.0f}"
    fila['Dispuestos_Prof'] = f"{disp_prof:,.0f}"
    fila['Dispuestos_Cap']  = f"{disp_cap:,.0f}"
    fila['Tasa_Prof_%']     = f"{(100 * disp_prof / universo) if universo else 0:.1f}%"
    tabla5_data.append(fila)

    qc_data.append({
        'Grupo': suf,
        'Universo_FILTRO6_9': round(universo),
        'Unicos_con_Tipo': round(personas_esp),
        'Brecha_Identificacion': round(max(universo - personas_esp, 0)),
        'Cobertura_Tipo_%': round(100 * personas_esp / universo, 1) if universo else 0.0,
    })

tabla5  = pd.DataFrame(tabla5_data)
tabla5b = pd.DataFrame(tabla5b_data)
tabla5_qc = pd.DataFrame(qc_data)

total_row = {'Grupo': 'TOTAL'}
for c in tabla5.columns:
    if c == 'Grupo' or c == 'Tasa_Prof_%':
        continue
    vals = (tabla5[c].astype(str)
            .str.replace(r'[$,%]', '', regex=True)
            .str.replace(',', '', regex=False))
    total_row[c] = f"{pd.to_numeric(vals, errors='coerce').sum():,.0f}"
tabla5 = pd.concat([tabla5, pd.DataFrame([total_row])], ignore_index=True)

print(tabla5.to_string(index=False))
print("\n🔍 QC — Universo general vs. tipos identificados:")
print(tabla5_qc.to_string(index=False))

nota5 = pd.DataFrame([
    {'Campo': 'Universo_Cuidan_Ext',
     'Definicion': 'Personas que respondieron afirmativamente al filtro general de cuidado a otros hogares (FILTRO6_9). Es el universo de referencia para política pública.'},
    {'Campo': 'Con_Tipo_Especificado',
     'Definicion': 'Personas únicas que especificaron al menos un tipo de cuidado en P6_32_1/2/3 (unión lógica OR a nivel registro). Base operable para focalización territorial.'},
    {'Campo': 'Cuidan_DISC_ENF / 0A17 / 60+',
     'Definicion': 'Personas por tipo de cuidado (P6_32_x). MULTIRRESPUESTA: las columnas NO son sumables entre sí; una persona puede aparecer en dos o tres tipos.'},
    {'Campo': 'Horas_*_Sem',
     'Definicion': 'Horas semanales de cuidado a otros hogares (P6_33_x), expandidas con FAC_CUI.'},
    {'Campo': 'Valor_Anual_MXN',
     'Definicion': f'Horas semanales x {SEMANAS_ANIO} semanas x ${COSTO_HORA:,.2f}/hora (costo implícito CSTNRHM 2024 CDMX, "Proporcionar cuidados y apoyo"). Valoración por costo de reemplazo, no ingreso observado.'},
    {'Campo': 'Dispuestos_Prof / Tasa_Prof_%',
     'Definicion': 'P6_47 == 1 condicionado al universo general. La tasa se calcula contra Universo_Cuidan_Ext, NO contra la suma de tipos.'},
    {'Campo': 'Advertencia',
     'Definicion': 'Brecha_Identificacion (QC) = personas que afirman cuidar pero no especifican tipo. Se conservan en el universo, se excluyen de la focalización por tipo.'},
])

# ==========================================
# 8. TABLA 6: VIVIENDA (SIN CAMBIOS)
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
# 9. TABLA 7: BRECHA DUAL (CAMBIO c: RENOMBRAR + NOTA)
# ==========================================
print("\n📊 Tabla 7: Brecha de Cuidados (dual)...")

oferta_horas = total_horas_enut
demanda_pob = sum(dfs['A22'][b].sum() for _,b,_ in grupos if b in dfs['A22'].columns)

oferta_personas_eq = oferta_horas / 40
brecha_conservador = max(demanda_pob - oferta_personas_eq, 0)
tasa_cobertura_conservador = (oferta_personas_eq / max(demanda_pob, 1)) * 100

HORAS_SUPUESTO = 20
demanda_horas_supuesto = demanda_pob * HORAS_SUPUESTO
brecha_horas_supuesto = max(demanda_horas_supuesto - oferta_horas, 0)
brecha_personas_tc_supuesto = brecha_horas_supuesto / 40
tasa_cobertura_supuesto = (oferta_horas / max(demanda_horas_supuesto, 1)) * 100

tabla7_data = [
    {'Concepto': '═══ MÉTODO A: CONSERVADOR (personas) ═══', 'Valor': ''},
    {'Concepto': 'Oferta Total (horas/sem, ENUT CDMX)', 'Valor': f"{oferta_horas:,.0f}"},
    {'Concepto': 'Oferta equivalente (personas TC @40h)', 'Valor': f"{oferta_personas_eq:,.0f}"},
    {'Concepto': 'Demanda (personas vulnerables, ENASIC)', 'Valor': f"{demanda_pob:,.0f}"},
    {'Concepto': 'Brecha (personas)', 'Valor': f"{brecha_conservador:,.0f}"},
    {'Concepto': 'Tasa de Cobertura', 'Valor': f"{tasa_cobertura_conservador:.1f}%"},
    {'Concepto': '', 'Valor': ''},
    {'Concepto': f'═══ MÉTODO B: SUPUESTO {HORAS_SUPUESTO}h/persona ═══', 'Valor': ''},
    {'Concepto': 'Oferta Total (horas/sem)', 'Valor': f"{oferta_horas:,.0f}"},
    {'Concepto': f'Demanda convertida ({HORAS_SUPUESTO}h × personas)', 'Valor': f"{demanda_horas_supuesto:,.0f}"},
    {'Concepto': 'Brecha (horas/sem)', 'Valor': f"{brecha_horas_supuesto:,.0f}"},
    {'Concepto': 'Brecha equivalente (personas TC @40h)', 'Valor': f"{brecha_personas_tc_supuesto:,.0f}"},
    {'Concepto': 'Tasa de Cobertura', 'Valor': f"{tasa_cobertura_supuesto:.1f}%"},
    {'Concepto': '', 'Valor': ''},
    {'Concepto': '⚠️ Nota metodológica:', 'Valor': 'ENASIC es nacional (proxy); ENUT es CDMX'},
    {'Concepto': '⚠️ Supuesto Método B:', 'Valor': f'{HORAS_SUPUESTO}h/sem por persona vulnerable (basado en grupo 60+)'},
    # ← CAMBIO c: NOTA DE REFERENCIA
    {'Concepto': '📌 Estado:', 'Valor': 'Método de referencia. Ver Tabla 8 para cálculo refinado por grupo.'},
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
# 9.1 TABLA 8: CUANTIFICACIÓN MONETARIA POR GRUPO
# (CAMBIO a: versión por grupo + columna Tipo_cobertura_actual)
# ==========================================
print("\n📊 Tabla 8: Brecha Monetizada por Grupo (Refinada)...")

# Parámetros
INTENSIDAD = {'DISC': 32.5, '0A5': 45.6, '6A17': 20.4, '60MAS': 11.1}
COB_ATENDIBLE = {'DISC': 0.233, '0A5': 0.023, '6A17': 0.000, '60MAS': 0.000}
# ← CAMBIO a: Nueva columna
TIPO_COBERTURA = {
    'DISC': 'Mixta (formal + institucional)',
    '0A5': 'Mixta (formal + estancias/actividades)',
    '6A17': 'Institucional (escuelas/clubes/extracurricular)',
    '60MAS': 'Institucional (clubes/residencias día y permanentes)'
}
TASA_NEC = {'DISC': 1.00, '0A5': 1.00, '6A17': 0.60, '60MAS': 0.45}

# Población receptora CDMX 2025
if 'CNPV25' in dfs:
    cnpv25 = dfs['CNPV25']
    POB_CDMX_GRUPO = {
        'DISC': cnpv25['PCON_DISC'].sum() if 'PCON_DISC' in cnpv25.columns else 0,
        '0A5': (cnpv25['POB0_14_F'].sum() + cnpv25['POB0_14_M'].sum()) * 0.35 if 'POB0_14_F' in cnpv25.columns else 0,
        '6A17': ((cnpv25['POB0_14_F'].sum() + cnpv25['POB0_14_M'].sum()) * 0.65 + 
                 cnpv25['P_15A17'].sum()) if 'POB0_14_F' in cnpv25.columns else 0,
        '60MAS': cnpv25['P_60YMAS_2025'].sum() if 'P_60YMAS_2025' in cnpv25.columns else 0,
    }
else:
    print("   ⚠️  CNPV25 no cargado; usando valores de respaldo")
    POB_CDMX_GRUPO = {'DISC': 490564, '0A5': 572534, '6A17': 1440454, '60MAS': 1229213}

# Cálculo por grupo
tabla8_rows = []
brecha_total_h = 0
brecha_total_mxn = 0

for g in ['DISC', '0A5', '6A17', '60MAS']:
    pob = POB_CDMX_GRUPO[g]
    int_h = INTENSIDAD[g]
    cob_at = COB_ATENDIBLE[g]
    tipo_cob = TIPO_COBERTURA[g]
    tasa_nec = TASA_NEC[g]
    
    nec = pob * tasa_nec
    brecha_pers = nec * (1 - cob_at)
    brecha_h = brecha_pers * int_h
    brecha_mxn = brecha_h * 52 * costo_hora_cuidado
    
    brecha_total_h += brecha_h
    brecha_total_mxn += brecha_mxn
    
    tabla8_rows.append({
        'Grupo': g,
        'Pobl_receptora_CDMX': f"{pob:,.0f}",
        'Intensidad_h_rec': f"{int_h:.1f}",
        'Cob_atendible_%': f"{100*cob_at:.1f}%",
        'Tipo_cobertura_actual': tipo_cob,  # ← CAMBIO a
        'Tasa_necesidad_%': f"{100*tasa_nec:.0f}%",
        'Brecha_personas': f"{brecha_pers:,.0f}",
        'Brecha_h/sem': f"{brecha_h:,.0f}",
        'Brecha_MXN_anual': f"${brecha_mxn:,.0f}"
    })

tabla8_rows.append({'Grupo': 'TOTAL', 'Brecha_h/sem': f"{brecha_total_h:,.0f}",
                    'Brecha_MXN_anual': f"${brecha_total_mxn:,.0f}"})
tabla8 = pd.DataFrame(tabla8_rows)

print(f"   💰 Brecha monetaria TOTAL (por grupo): ${brecha_total_mxn:,.0f} anual")

# ==========================================
# 9.2 TABLA 9: DISPOSICIÓN A CAPACITARSE
# (CAMBIO b: NUEVA TABLA)
# ==========================================
print("\n📊 Tabla 9: Disposición a profesionalizarse/capacitarse...")

tabla9_data = []
for suf in ['PEA_F', 'PEA_M', 'PE_INAC_F', 'PE_INAC_M']:
    cuidan = _sum(f'OFERTA_CUID_EXT_{suf}')
    disp_prof = _sum(f'OFERTA_DISP_PROF_{suf}')
    disp_cap = _sum(f'OFERTA_DISP_CAP_{suf}')
    tasa_prof = (100 * disp_prof / max(cuidan, 1))
    tasa_cap = (100 * disp_cap / max(cuidan, 1))
    
    tabla9_data.append({
        'Grupo': suf,
        'Cuidan_Ext_Total': f"{cuidan:,.0f}",
        'Dispuestos_Prof': f"{disp_prof:,.0f}",
        'Dispuestos_Cap': f"{disp_cap:,.0f}",
        'Tasa_Prof_%': f"{tasa_prof:.1f}%",
        'Tasa_Cap_%': f"{tasa_cap:.1f}%"
    })

# Fila TOTAL
total_cuidan = sum(float(r['Cuidan_Ext_Total'].replace(',','')) for r in tabla9_data)
total_prof = sum(float(r['Dispuestos_Prof'].replace(',','')) for r in tabla9_data)
total_cap = sum(float(r['Dispuestos_Cap'].replace(',','')) for r in tabla9_data)
tabla9_data.append({
    'Grupo': 'TOTAL',
    'Cuidan_Ext_Total': f"{total_cuidan:,.0f}",
    'Dispuestos_Prof': f"{total_prof:,.0f}",
    'Dispuestos_Cap': f"{total_cap:,.0f}",
    'Tasa_Prof_%': f"{100*total_prof/max(total_cuidan,1):.1f}%",
    'Tasa_Cap_%': f"{100*total_cap/max(total_cuidan,1):.1f}%"
})
tabla9 = pd.DataFrame(tabla9_data)

print(tabla9.to_string(index=False))

# ==========================================
# 10. GUARDADO EN EXCEL (9 HOJAS)
# ==========================================
print("\n💾 Guardando entregable...")
with pd.ExcelWriter(ARCHIVO_SALIDA, engine='openpyxl') as writer:
    tabla1.to_excel(writer, sheet_name='1_Perfil_Hogar', index=False)
    tabla2.to_excel(writer, sheet_name='2_Oferta_Contratada', index=False)
    tabla3.to_excel(writer, sheet_name='3_Oferta_No_Remunerada', index=False)
    tabla4.to_excel(writer, sheet_name='4_Demanda_ENASIC', index=False)
    tabla5.to_excel(writer,    sheet_name='5_Perfil_Cuidadores',   index=False)
    tabla5b.to_excel(writer,   sheet_name='5b_Perfil_xTipo',       index=False)
    tabla5_qc.to_excel(writer, sheet_name='5c_QC_Universo',        index=False)
    nota5.to_excel(writer,     sheet_name='5d_Nota_Metodologica',  index=False)
    tabla6.to_excel(writer, sheet_name='6_Vivienda', index=False)
    tabla7.to_excel(writer, sheet_name='7_Brecha_Metodo_Anterior', index=False)  # ← CAMBIO c
    tabla8.to_excel(writer, sheet_name='8_Brecha_Monetizada_Grupo', index=False)  # ← CAMBIO a
    tabla9.to_excel(writer, sheet_name='9_Disposicion_Capacitarse', index=False)  # ← CAMBIO b

print(f"\n✅ Entregable guardado: {ARCHIVO_SALIDA}")
print(f"📊 12 hojas generadas")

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
print(f"💰 Brecha monetaria TOTAL (por grupo): ${brecha_total_mxn:,.0f} anual")
print(f"🎓 Total dispuestos a capacitarse: {total_cap:,.0f}")
print(f"\n📋 Brecha Método A (conservador): {brecha_conservador:,.0f} personas")
print(f"📋 Brecha Método B ({HORAS_SUPUESTO}h): {brecha_personas_tc_supuesto:,.0f} personas TC")
print("="*60)

print("\n✅ A30 v4 completado. 3 cambios aplicados:")
print("   a) Tabla 8: versión por grupo con columna 'Tipo_cobertura_actual'")
print("   b) Tabla 9: nueva tabla de disposición a capacitarse")
print("   c) Tabla 7: renombrada a '7_Brecha_Metodo_Anterior' con nota")