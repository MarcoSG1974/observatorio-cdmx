import pandas as pd
import numpy as np
import statsmodels.api as sm
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# ==========================================
# B13: OLS CALIBRADO + PROYECCIÓN AGEB
# Versión corregida con nombres reales de columnas
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'

print("🔄 B13: OLS Calibrado + Proyección AGEB (versión corregida)...")

# ==========================================
# BLOQUE 1: CARGA Y MERGE
# ==========================================
print("\n📂 BLOQUE 1: Carga y merge de datos ENUT...")

enut_econ = pd.read_csv(DIR_PROCESSED / '10_Caract_Econ_Hogar_ENUT_Proc.csv', low_memory=False)
enut_viv  = pd.read_csv(DIR_PROCESSED / '12_Vivienda_ENUT_Proc.csv', low_memory=False)
enut_cuid = pd.read_csv(DIR_PROCESSED / '9_Oferta_Cuid_ENUT_Proc.csv', low_memory=False)
factores  = pd.read_csv(DIR_PROCESSED / '15_FAC_HOG_CALIBRADO_2025.csv', low_memory=False)
cnpv_2025 = pd.read_csv(DIR_PROCESSED / '14_CNPV_CDMX_AGEBS_2025.csv', low_memory=False)

print(f"   ✅ ENUT Econ: {len(enut_econ):,} hogares")
print(f"   ✅ ENUT Vivienda: {len(enut_viv):,} viviendas")
print(f"   ✅ ENUT Cuidado: {len(enut_cuid):,} registros")
print(f"   ✅ Factores calibrados: {len(factores):,} hogares")
print(f"   ✅ CNPV 2025: {len(cnpv_2025):,} AGEBs")

# Agregar horas de cuidado a nivel hogar
cols_horas = [col for col in enut_cuid.columns if 'HRS' in col.upper() and 'CUID' in col.upper()]
horas_hogar = enut_cuid.groupby(['LLAVEVIV', 'LLAVEHOG'])[cols_horas].sum().reset_index()
horas_hogar['HORAS_CUID_HOGAR'] = horas_hogar[cols_horas].sum(axis=1)
print(f"   📊 Total horas ENUT: {horas_hogar['HORAS_CUID_HOGAR'].sum():,.0f} h/sem")

# Merge unificado
df = enut_econ.merge(enut_viv, on='LLAVEVIV', how='left', suffixes=('_econ', '_viv'))
df = df.merge(horas_hogar[['LLAVEVIV', 'LLAVEHOG', 'HORAS_CUID_HOGAR']], 
              on=['LLAVEVIV', 'LLAVEHOG'], how='left')
df = df.merge(factores[['LLAVEVIV', 'LLAVEHOG', 'FAC_HOG_CAL']], 
              on=['LLAVEVIV', 'LLAVEHOG'], how='left')

df['HORAS_CUID_HOGAR'] = df['HORAS_CUID_HOGAR'].fillna(0)
if df['FAC_HOG_CAL'].isna().sum() > 0:
    df['FAC_HOG_CAL'] = df['FAC_HOG_CAL'].fillna(df['FAC_HOG_CAL'].median())

print(f"   ✅ Dataset unificado: {len(df):,} registros")

# ==========================================
# BLOQUE 2: CONSTRUCCIÓN DE PREDICTORES
# ==========================================
print("\n🎯 BLOQUE 2: Construcción de predictores (movilidad + lavadora)...")

# Denominador: total de hogares
if 'FAC_HOG_NUM' in df.columns:
    total_hog = df['FAC_HOG_NUM'].fillna(1).replace(0, 1)
elif 'TOTHOG' in df.columns:
    total_hog = df['TOTHOG'].fillna(1).replace(0, 1)
else:
    total_hog = pd.Series(len(df), index=df.index)

# ✅ CORRECCIÓN: usar VIV_* (ENUT), no VPH_* (CNPV)
cols_viv_enut = {
    'PROP_AUTOM':         'VIV_AUTOM',
    'PROP_MOTO':          'VIV_MOTO',
    'PROP_SIN_AUTO_MOTO': 'VIV_SIN_AUTO_MOTO',  # ← Variable oficial INEGI
    'PROP_LAVAD':         'VIV_LAVAD',
}

for prop_col, orig_col in cols_viv_enut.items():
    if orig_col in df.columns:
        df[prop_col] = df[orig_col].fillna(0) / total_hog
        print(f"   ✅ {prop_col}: media={df[prop_col].mean():.3f}, std={df[prop_col].std():.3f}")
    else:
        df[prop_col] = 0.0
        print(f"   ⚠️  {orig_col} no encontrada en ENUT, usando 0")

# Jefatura femenina
if 'HOG_JEF_F' in df.columns:
    df['PROP_JEFA_F'] = df['HOG_JEF_F'].fillna(0) / total_hog
else:
    df['PROP_JEFA_F'] = 0.0

# Tamaño de hogar
if 'NMIEMBROS' in df.columns:
    df['TAM_HOGAR'] = df['NMIEMBROS'].fillna(3)
else:
    df['TAM_HOGAR'] = 3.0

# Variable dependiente
df['HORAS_CUID'] = df['HORAS_CUID_HOGAR']

# Lista final de predictores
predictores = ['PROP_AUTOM', 'PROP_MOTO', 'PROP_SIN_AUTO_MOTO', 'PROP_LAVAD', 
               'PROP_JEFA_F', 'TAM_HOGAR']

print(f"   ✅ Predictores finales: {predictores}")

# ==========================================
# BLOQUE 3: AJUSTE OLS PONDERADO
# ==========================================
print("\n📊 BLOQUE 3: Ajuste OLS ponderado...")

X = df[predictores].copy()
X = sm.add_constant(X)
y = df['HORAS_CUID']
weights = df['FAC_HOG_CAL'].fillna(1)

modelo = sm.WLS(y, X, weights=weights)
resultados = modelo.fit()

print("\n" + "="*70)
print("📊 RESULTADOS OLS PONDERADO")
print("="*70)
print(resultados.summary())

r_squared = resultados.rsquared
adj_r_squared = resultados.rsquared_adj
print(f"\n📈 R² = {r_squared:.4f} | R² ajustado = {adj_r_squared:.4f}")

# ==========================================
# BLOQUE 4: CALIBRACIÓN POST-ESTIMACIÓN
# ==========================================
print("\n⚖️  BLOQUE 4: Calibración post-estimación...")

horas_obs_enut = 90_789_200

X_enut_pred = df[predictores].copy()
X_enut_pred = sm.add_constant(X_enut_pred)
df['HORAS_PRED'] = resultados.predict(X_enut_pred).clip(lower=0)
horas_pred_enut = (df['HORAS_PRED'] * df['FAC_HOG_CAL']).sum()

factor_calibracion = horas_obs_enut / max(horas_pred_enut, 1)
print(f"   📊 Horas observadas ENUT: {horas_obs_enut:,.0f}")
print(f"   📊 Horas predichas ENUT:  {horas_pred_enut:,.0f}")
print(f"   ⚖️  Factor de calibración: {factor_calibracion:.4f}")

# ==========================================
# BLOQUE 5: PROYECCIÓN A AGEBs (fix de dimensiones)
# ==========================================
print("\n🔮 BLOQUE 5: Proyección a 2,433 AGEBs...")

cnpv = cnpv_2025.copy()
total_hog_2025 = cnpv['TOTHOG_2025'].fillna(1).replace(0, 1)

# ⚠️ CLAVE: usar las columnas EXACTAS que el modelo retuvo,
#    no la lista original de predictores
cols_modelo = [c for c in resultados.params.index if c != 'const']
print(f"   🔍 Columnas efectivas del modelo: {cols_modelo}")

# Reconstruir predictores en CNPV SOLO con esas columnas
cols_viv_cnpv = {
    'PROP_AUTOM': 'VPH_AUTOM',
    'PROP_MOTO':  'VPH_MOTO',
    'PROP_LAVAD': 'VPH_LAVAD',
}
for prop_col, orig_col in cols_viv_cnpv.items():
    if orig_col in cnpv.columns:
        cnpv[prop_col] = cnpv[orig_col].fillna(0) / total_hog_2025
    else:
        cnpv[prop_col] = 0.0

# PROP_SIN_AUTO_MOTO: usar VPH_NDACMM si existe, si no construir
if 'VPH_NDACMM' in cnpv.columns:
    cnpv['PROP_SIN_AUTO_MOTO'] = cnpv['VPH_NDACMM'].fillna(0) / total_hog_2025
else:
    cnpv['PROP_SIN_AUTO_MOTO'] = 1 - (cnpv['PROP_AUTOM'] + cnpv['PROP_MOTO'])

# PROP_JEFA_F y TAM_HOGAR
if 'HOGJEF_F_2025' in cnpv.columns:
    cnpv['PROP_JEFA_F'] = cnpv['HOGJEF_F_2025'].fillna(0) / total_hog_2025
else:
    cnpv['PROP_JEFA_F'] = 0.0

cnpv['TAM_HOGAR'] = (cnpv['POBTOT'] / total_hog_2025).fillna(3) if 'POBTOT' in cnpv.columns else 3.0

# ✅ Construir X_cnpv con las columnas del modelo, en el ORDEN de params
X_cnpv = cnpv[[c for c in cols_modelo if c in cnpv.columns]].copy()

# Solo agregar constante si el modelo la tiene
if 'const' in resultados.params.index:
    X_cnpv = sm.add_constant(X_cnpv, has_constant='add')

# Reordenar para que coincida exactamente con resultados.params.index
X_cnpv = X_cnpv[resultados.params.index]

print(f"   ✅ X_cnpv: {X_cnpv.shape[1]} columnas | params: {len(resultados.params)}")

cnpv['HORAS_PRED_CRUDA'] = resultados.predict(X_cnpv).clip(lower=0)
cnpv['HORAS_PRED_CAL'] = cnpv['HORAS_PRED_CRUDA'] * factor_calibracion
cnpv['HORAS_TOT_CAL'] = cnpv['HORAS_PRED_CAL'] * cnpv['TOTHOG_2025']

print(f"   ✅ Proyección cruda: {cnpv['HORAS_TOT_CAL'].sum():,.0f} h/sem")
print(f"   🎯 Coherencia con Tabla 3: {100*cnpv['HORAS_TOT_CAL'].sum()/horas_obs_enut:.2f}%")

# ==========================================
# BLOQUE 6: BRECHA POR GRUPO
# ==========================================
print("\n📉 BLOQUE 6: Brecha monetaria por grupo...")

INTENSIDAD = {'DISC': 32.5, '0A5': 45.6, '6A17': 20.4, '60MAS': 11.1}
COB_ATENDIBLE = {'DISC': 0.233, '0A5': 0.023, '6A17': 0.000, '60MAS': 0.000}
TASA_NEC = {'DISC': 1.00, '0A5': 1.00, '6A17': 0.60, '60MAS': 0.45}
COSTO_HORA = 53.40

# Población por grupo en cada AGEB
cnpv['POB_DISC'] = cnpv['PCON_DISC'].fillna(0).astype(int)
if 'POB0_14_F' in cnpv.columns and 'POB0_14_M' in cnpv.columns:
    pob_0_14 = (cnpv['POB0_14_F'].fillna(0) + cnpv['POB0_14_M'].fillna(0)).astype(int)
    cnpv['POB_0A5'] = (pob_0_14 * 0.35).round().astype(int)
    cnpv['POB_6A17'] = ((pob_0_14 * 0.65) + cnpv['P_15A17'].fillna(0)).round().astype(int)
else:
    cnpv['POB_0A5'] = 0
    cnpv['POB_6A17'] = 0
cnpv['POB_60MAS'] = cnpv['P_60YMAS_2025'].fillna(0).astype(int)

# Calcular demanda por grupo
cnpv['DEMANDA_HORAS'] = 0
for grupo in ['DISC', '0A5', '6A17', '60MAS']:
    col_pob = f'POB_{grupo}'
    necesidad = cnpv[col_pob] * TASA_NEC[grupo]
    demanda_pers = necesidad * (1 - COB_ATENDIBLE[grupo])
    demanda_horas = demanda_pers * INTENSIDAD[grupo]
    cnpv[f'DEMANDA_HORAS_{grupo}'] = demanda_horas
    cnpv['DEMANDA_HORAS'] += demanda_horas

# Brecha = Demanda - Oferta calibrada
cnpv['BRECHA_HORAS'] = (cnpv['DEMANDA_HORAS'] - cnpv['HORAS_TOT_CAL']).clip(lower=0)
cnpv['BRECHA_MXN_ANUAL'] = cnpv['BRECHA_HORAS'] * 52 * COSTO_HORA

# Población potencial (NPEA_F dispuesta)
if 'PE_INAC_F' in cnpv.columns:
    cnpv['POB_POTENCIAL'] = (cnpv['PE_INAC_F'].fillna(0) * 0.507).round().astype(int)
else:
    cnpv['POB_POTENCIAL'] = 0

# Score de priorización
cnpv['SCORE_PRIORIDAD'] = cnpv['BRECHA_MXN_ANUAL'] * cnpv['POB_POTENCIAL']

print(f"   📊 Demanda total CDMX: {cnpv['DEMANDA_HORAS'].sum():,.0f} h/sem")
print(f"   📊 Oferta calibrada:   {cnpv['HORAS_TOT_CAL'].sum():,.0f} h/sem")
print(f"   📉 Brecha total:       {cnpv['BRECHA_HORAS'].sum():,.0f} h/sem")
print(f"   💰 Brecha monetaria:   ${cnpv['BRECHA_MXN_ANUAL'].sum():,.0f}")

# ==========================================
# BLOQUE 7: GUARDADO
# ==========================================
print("\n💾 BLOQUE 7: Guardando resultados...")

cols_salida = [
    'ENTIDAD', 'NOM_MUN', 'AGEB', 'TOTHOG_2025', 'HOGJEF_F_2025', 'HOGJEF_M_2025',
    'POB_DISC', 'POB_0A5', 'POB_6A17', 'POB_60MAS',
    'DEMANDA_HORAS_DISC', 'DEMANDA_HORAS_0A5', 'DEMANDA_HORAS_6A17', 'DEMANDA_HORAS_60MAS',
    'DEMANDA_HORAS',
    'HORAS_PRED_CAL', 'HORAS_TOT_CAL',
    'BRECHA_HORAS', 'BRECHA_MXN_ANUAL',
    'PE_INAC_F', 'POB_POTENCIAL', 'SCORE_PRIORIDAD'
]

cols_existentes = [c for c in cols_salida if c in cnpv.columns]
cnpv[cols_existentes].to_csv(DIR_PROCESSED / 'B13_OLS_Calibrado_AGEb.csv', 
                              index=False, encoding='utf-8-sig')
print(f"   ✅ Proyección AGEB: B13_OLS_Calibrado_AGEb.csv")

# Coeficientes del modelo
coef_df = pd.DataFrame({
    'Variable': resultados.params.index,
    'Coeficiente': resultados.params.values,
    'P_Valor': resultados.pvalues.values,
    'Std_Error': resultados.bse.values
})
coef_df.to_csv(DIR_PROCESSED / 'B13_Coeficientes_OLS.csv', index=False, encoding='utf-8-sig')
print(f"   ✅ Coeficientes: B13_Coeficientes_OLS.csv")

# ==========================================
# RESUMEN EJECUTIVO
# ==========================================
print("\n" + "="*70)
print("📊 RESUMEN B13: OLS CALIBRADO + PROYECCIÓN AGEB")
print("="*70)
print(f"📍 AGEBs procesadas: {len(cnpv):,}")
print(f"📈 R² del modelo: {r_squared:.4f}")
print(f"⚖️  Factor calibración: {factor_calibracion:.4f}")
print(f"💰 Brecha monetaria TOTAL CDMX: ${cnpv['BRECHA_MXN_ANUAL'].sum():,.0f}")
print(f"🎓 Población potencial TOTAL: {cnpv['POB_POTENCIAL'].sum():,.0f}")
print(f"\n🏆 Top 5 AGEBs por SCORE de prioridad:")
top5 = cnpv.nlargest(5, 'SCORE_PRIORIDAD')[['NOM_MUN', 'AGEB', 'BRECHA_MXN_ANUAL', 'POB_POTENCIAL', 'SCORE_PRIORIDAD']]
print(top5.to_string(index=False))
print("="*70)

print("\n✅ B13 completado. Listo para B14 (Impacto SEBIEN).")