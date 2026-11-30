import pandas as pd
import numpy as np
from pathlib import Path

# ==========================================
# 1. CONFIGURACIÓN
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
ARCHIVO_ENTRADA = PROYECTO_ROOT / 'data' / 'raw' / 'conjunto_de_datos_ageb_urbana_09_cpv2020.csv'
ARCHIVO_SALIDA = PROYECTO_ROOT / 'data' / 'processed' / '0_CNPV_CDMX_AGEBS.csv'
ARCHIVO_AUDITORIA = PROYECTO_ROOT / 'data' / 'processed' / 'Auditoria_CNPV_CDMX.csv'  # ← CORREGIDO

print("🔄 Iniciando pipeline CNPV 2020 (V4 - Desglose por Sexo y Validación)...")

# ==========================================
# 2. SELECCIÓN DE VARIABLES
# ==========================================
columnas_geograficas = ['ENTIDAD', 'NOM_ENT', 'MUN', 'NOM_MUN', 'LOC', 'NOM_LOC', 'AGEB', 'MZA']

columnas_hogares = [
    'TOTHOG', 'HOGJEF_F', 'HOGJEF_M', 'VIVTOT', 'TVIVHAB',
    'PROM_OCUP', 'PRO_OCUP_C', 'PROM_HNV', 'REL_H_M'
]

# Grupos detallados para construir nuestros agregados por sexo
columnas_edad_detalle = [
    'P_0A2', 'P_0A2_F', 'P_0A2_M',
    'P_3A5', 'P_3A5_F', 'P_3A5_M',
    'P_6A11', 'P_6A11_F', 'P_6A11_M',
    'P_12A14', 'P_12A14_F', 'P_12A14_M',
    'P_15A17', 'P_15A17_F', 'P_15A17_M',
    'P_15YMAS', 'P_15YMAS_F', 'P_15YMAS_M',
    'P_60YMAS', 'P_60YMAS_F', 'P_60YMAS_M'
]

# Totales nativos del INEGI (Solo para validación cruzada QC)
columnas_nativas_qc = ['POB0_14', 'POB15_64', 'POB65_MAS']

# ← CORRECCIÓN CRÍTICA: Agregar POBTOT y POBFEM para la imputación por ratio
columnas_totales_pob = ['POBTOT', 'POBFEM', 'POBMAS']

columnas_discapacidad = [
    'PCON_DISC', 'PCDISC_MOT', 'PCDISC_VIS', 'PCDISC_LENG',
    'PCDISC_AUD', 'PCDISC_MOT2', 'PCDISC_MEN'
]

columnas_actividad_economica = [
    'PEA', 'PEA_F', 'PEA_M',
    'PE_INAC', 'PE_INAC_F', 'PE_INAC_M',
    'POCUPADA', 'POCUPADA_F', 'POCUPADA_M',
    'PDESOCUP', 'PDESOCUP_F', 'PDESOCUP_M'
]

columnas_vivienda = [
    'VPH_PISODT', 'VPH_PISOTI', 'VPH_1DOR', 'VPH_2YMASD',
    'VPH_1CUART', 'VPH_2CUART', 'VPH_3YMASC',
    'VPH_C_ELEC', 'VPH_S_ELEC',
    'VPH_AGUADV', 'VPH_AEASP', 'VPH_AGUAFV', 'VPH_TINACO', 'VPH_CISTER',
    'VPH_EXCSA', 'VPH_LETR', 'VPH_DRENAJ', 'VPH_NODREN', 'VPH_NDACMM',
    'VPH_REFRI', 'VPH_LAVAD', 'VPH_HMICRO', 'VPH_AUTOM', 'VPH_MOTO',
    'VPH_TV', 'VPH_PC', 'VPH_CEL', 'VPH_INTER', 'VPH_SINCINT'
]

# Combinar todas las columnas necesarias
columnas_clave = (columnas_geograficas + columnas_hogares + columnas_edad_detalle + 
                  columnas_nativas_qc + columnas_totales_pob +  # ← AGREGADO
                  columnas_discapacidad + 
                  columnas_actividad_economica + columnas_vivienda)

# Cargar datos
try:
    df = pd.read_csv(ARCHIVO_ENTRADA, usecols=columnas_clave, low_memory=False, dtype=str)
    print(f"✅ Carga inicial completada. Registros totales: {len(df):,}")
except FileNotFoundError:
    print(f"❌ Error: No se encontró '{ARCHIVO_ENTRADA}'.")
    exit()
except ValueError as e:
    print(f"⚠️  Advertencia de columnas: {e}")
    df = pd.read_csv(ARCHIVO_ENTRADA, low_memory=False, dtype=str)
    columnas_disponibles = [c for c in columnas_clave if c in df.columns]
    df = df[columnas_disponibles].copy()

# ==========================================
# 3. FILTRADO ESTRICTO: SOLO CDMX Y SOLO AGEBs
# ==========================================
print("\n🔎 Filtrando exclusivamente CDMX y nivel AGEB...")
df = df[df['ENTIDAD'] == '09'].copy()

conteo_manzanas = (
    df[df['MZA'] != '000']
    .groupby(['ENTIDAD', 'MUN', 'LOC', 'AGEB'])['MZA']
    .nunique()
    .reset_index()
    .rename(columns={'MZA': 'NUM_MZA'})
)

df = df[(df['MZA'] == '000') & (df['AGEB'] != '0000')].copy()
df = df.merge(conteo_manzanas, on=['ENTIDAD', 'MUN', 'LOC', 'AGEB'], how='left')
df['NUM_MZA'] = df['NUM_MZA'].fillna(0).astype(int)

print(f"📊 Registros filtrados (AGEBs urbanas de CDMX): {len(df):,}")

# ==========================================
# 4. CONVERSIÓN CON BANDERA DE SUPRESIÓN
# ==========================================
print("\n🔢 Convirtiendo variables (conservando bandera de supresión '*')...")
cols_numericas = columnas_hogares + columnas_edad_detalle + columnas_nativas_qc + \
                 columnas_totales_pob + columnas_discapacidad + \
                 columnas_actividad_economica + columnas_vivienda

n_suprimidos = 0
for col in cols_numericas:
    if col in df.columns:
        s = df[col].astype(str).str.strip()
        mask_sup = (s == '*')
        if mask_sup.any():
            df[f'{col}_SUP'] = mask_sup.astype(int)
            n_suprimidos += int(mask_sup.sum())
        df[col] = pd.to_numeric(df[col].replace('*', np.nan), errors='coerce')
print(f"   📌 Celdas suprimidas por confidencialidad marcadas: {n_suprimidos:,}")

# ==========================================
# 5. CONSTRUCCIÓN DE AGREGADOS POR SEXO
# ==========================================
print("\n🧬 Construyendo agregados de población desglosados por sexo...")

df['POB0_14_F'] = df[['P_0A2_F', 'P_3A5_F', 'P_6A11_F', 'P_12A14_F']].sum(axis=1)
df['POB0_14_M'] = df[['P_0A2_M', 'P_3A5_M', 'P_6A11_M', 'P_12A14_M']].sum(axis=1)

df['POB15_59_F'] = (df['P_15YMAS_F'] - df['P_60YMAS_F']).clip(lower=0)
df['POB15_59_M'] = (df['P_15YMAS_M'] - df['P_60YMAS_M']).clip(lower=0)

df['POB60MAS_F'] = df['P_60YMAS_F']
df['POB60MAS_M'] = df['P_60YMAS_M']

print("✅ Agregados por sexo construidos.")

# ==========================================
# 6. CONTROL DE CALIDAD (QC) vs INEGI NATIVO
# ==========================================
print("\n🔍 Ejecutando Control de Calidad (Cruce contra totales nativos INEGI)...")
if 'POB0_14' in df.columns:
    df['POB0_14_CALC'] = df['POB0_14_F'] + df['POB0_14_M']
    diff_pob0_14 = (df['POB0_14'] - df['POB0_14_CALC']).abs().sum()
    print(f"   📌 Diferencia absoluta en POB0_14 (Nativo vs Calculado): {diff_pob0_14:,.0f} personas")
    if diff_pob0_14 == 0:
        print("   ✅ ¡Coincidencia perfecta con el INEGI!")
    elif diff_pob0_14 < 1000:
        print("   ✅ Diferencia mínima (aceptable por redondeo/asteriscos)")

# ==========================================
# 7. IMPUTACIÓN ARITMÉTICA Y ESTADÍSTICA
# ==========================================
print("\n🧮 Aplicando imputación de datos faltantes...")

grupos_trio = [
    ('P_0A2', 'P_0A2_F', 'P_0A2_M'), ('P_3A5', 'P_3A5_F', 'P_3A5_M'),
    ('P_6A11', 'P_6A11_F', 'P_6A11_M'), ('P_12A14', 'P_12A14_F', 'P_12A14_M'),
    ('P_15A17', 'P_15A17_F', 'P_15A17_M'), ('P_60YMAS', 'P_60YMAS_F', 'P_60YMAS_M'),
    ('P_15YMAS', 'P_15YMAS_F', 'P_15YMAS_M'),
    ('PEA', 'PEA_F', 'PEA_M'), ('PE_INAC', 'PE_INAC_F', 'PE_INAC_M'),
    ('POCUPADA', 'POCUPADA_F', 'POCUPADA_M'), ('PDESOCUP', 'PDESOCUP_F', 'PDESOCUP_M'),
    ('TOTHOG', 'HOGJEF_F', 'HOGJEF_M')
]

# Imputación aritmética (despeje simple)
for total, fem, masc in grupos_trio:
    if all(c in df.columns for c in [total, fem, masc]):
        df.loc[df[fem].isna() & df[total].notna() & df[masc].notna(), fem] = df[total] - df[masc]
        df.loc[df[masc].isna() & df[total].notna() & df[fem].notna(), masc] = df[total] - df[fem]

# Imputación por ratio (POBFEM / POBTOT)
def imputar_ratio(row, total_col, f_col, m_col):
    if pd.notna(row[total_col]) and row[total_col] > 0:
        if pd.isna(row[f_col]) or pd.isna(row[m_col]):
            ratio_f = row['POBFEM'] / row['POBTOT'] if pd.notna(row['POBTOT']) and row['POBTOT'] > 0 else 0.51
            f_val = round(row[total_col] * ratio_f)
            return pd.Series([f_val, row[total_col] - f_val])
    return pd.Series([row[f_col], row[m_col]])

for total, fem, masc in grupos_trio:
    if all(c in df.columns for c in [total, fem, masc]):
        df[[fem, masc]] = df.apply(lambda r: imputar_ratio(r, total, fem, masc), axis=1)

# Recalcular agregados por sexo tras imputación
df['POB0_14_F'] = df[['P_0A2_F', 'P_3A5_F', 'P_6A11_F', 'P_12A14_F']].sum(axis=1)
df['POB0_14_M'] = df[['P_0A2_M', 'P_3A5_M', 'P_6A11_M', 'P_12A14_M']].sum(axis=1)
df['POB15_59_F'] = (df['P_15YMAS_F'] - df['P_60YMAS_F']).clip(lower=0)
df['POB15_59_M'] = (df['P_15YMAS_M'] - df['P_60YMAS_M']).clip(lower=0)

# ==========================================
# 7.5 IMPUTACIÓN POR CAPAS DE DISCAPACIDAD
# ==========================================
print("\n🧩 Imputando asteriscos de discapacidad (mínimo conservador)...")
tipos_disc = ['PCDISC_MOT', 'PCDISC_VIS', 'PCDISC_LENG',
              'PCDISC_AUD', 'PCDISC_MOT2', 'PCDISC_MEN']

if 'PCON_DISC' in df.columns:
    for col in tipos_disc:
        if col in df.columns:
            sup = df[col].isna()
            hay_disc = df['PCON_DISC'].fillna(0) > 0
            df.loc[sup & hay_disc, col] = 1
            df.loc[sup & ~hay_disc, col] = 0
    # Coherencia: si PCON_DISC está suprimido pero hay tipos >0, PCON_DISC >= max(tipo)
    tipos_existentes = [c for c in tipos_disc if c in df.columns]
    if tipos_existentes:
        max_tipo = df[tipos_existentes].max(axis=1)
        df.loc[df['PCON_DISC'].isna() & (max_tipo > 0), 'PCON_DISC'] = max_tipo

# ==========================================
# 8. LIMPIEZA FINAL (UNA SOLA VEZ)
# ==========================================
print("\n🧹 Limpieza final...")
df_final = df.copy()

cols_disc_auditable = ['PCON_DISC'] + tipos_disc
for col in cols_numericas:
    if col in df_final.columns and col not in cols_disc_auditable:
        df_final[col] = df_final[col].fillna(0).astype(int)
for col in cols_disc_auditable:
    if col in df_final.columns:
        df_final[col] = df_final[col].fillna(0).astype(int)

# Agregar columnas derivadas al conjunto final
for col in ['POB0_14_F', 'POB0_14_M', 'POB15_59_F', 'POB15_59_M', 'POB60MAS_F', 'POB60MAS_M']:
    if col in df_final.columns:
        df_final[col] = df_final[col].fillna(0).astype(int)

# ==========================================
# 8.5 RESUMEN DE IMPUTACIÓN DE DISCAPACIDAD
# ==========================================
print("\n🔍 Auditoría de imputación por supresión (discapacidad):")
for col in cols_disc_auditable:
    flag = f'{col}_SUP'
    if flag in df_final.columns:
        n = int(df_final[flag].sum())
        if n > 0:
            print(f"   • {col}: {n} AGEBs con celda suprimida -> imputada al mínimo")

# ==========================================
# 9. GUARDADO
# ==========================================
df_final.to_csv(ARCHIVO_SALIDA, index=False, encoding='utf-8-sig')
print(f"\n✅ Dataset limpio guardado como: {ARCHIVO_SALIDA}")

# ==========================================
# 10. RESUMEN EJECUTIVO
# ==========================================
print("\n" + "="*60)
print("📊 RESUMEN DEL PROCESAMIENTO CNPV 2020 (CDMX)")
print("="*60)
print(f"📍 AGEBs urbanas procesadas: {len(df_final):,}")
print(f"📐 Manzanas promedio por AGEB: {df_final['NUM_MZA'].mean():.1f}")
print(f"👥 Población Total (POBTOT): {df_final['POBTOT'].sum():,.0f}")
print(f"👶 Población 0-14 años (H+M): {df_final['POB0_14_F'].sum() + df_final['POB0_14_M'].sum():,.0f}")
print(f"💼 Población 15-59 años (H+M): {df_final['POB15_59_F'].sum() + df_final['POB15_59_M'].sum():,.0f}")
print(f"👴 Población 60+ años (H+M): {df_final['POB60MAS_F'].sum() + df_final['POB60MAS_M'].sum():,.0f}")
print(f"🏠 Total de Hogares (TOTHOG): {df_final['TOTHOG'].sum():,.0f}")
print("="*60)