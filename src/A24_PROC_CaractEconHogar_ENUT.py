import pandas as pd
import numpy as np
from pathlib import Path
import warnings
warnings.simplefilter(action='ignore', category=pd.errors.PerformanceWarning)

# ==========================================
# 1. CONFIGURACIÓN Y RUTAS
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
ARCHIVO_THOGAR = PROYECTO_ROOT / 'data' / 'raw' / 'enut_thogar.csv'
ARCHIVO_TSDEM = PROYECTO_ROOT / 'data' / 'raw' / 'enut_tsdem.csv'
ARCHIVO_SALIDA = PROYECTO_ROOT / 'data' / 'processed' / '10_Caract_Econ_Hogar_ENUT_Proc.csv'

APLICAR_EXPANSION = True

print("🔄 Iniciando extracción ENUT 2024: Caract_Econ_Hogar (Patrón Dorado)...")
print(f"📂 Entrada THOGAR: {ARCHIVO_THOGAR}")

if not ARCHIVO_THOGAR.exists():
    raise FileNotFoundError(f"❌ No se encuentra: {ARCHIVO_THOGAR}")

# ==========================================
# 2. CARGA DE TABLAS
# ==========================================
print("\n📂 Cargando tabla THOGAR...")

cols_thogar = [
    'LLAVEVIV', 'LLAVEHOG', 'CVE_ENT', 'FAC_HOG',
    'P3_14_1', 'P3_14_2', 'P3_14_3',
    'P3_16_1', 'P3_16_2', 'P3_16_3',
    'P3_17_1', 'P3_17_2', 'P3_17_3'
]

df_thogar = pd.read_csv(ARCHIVO_THOGAR, low_memory=False, dtype=str, usecols=cols_thogar)
print(f"✅ THOGAR cargado: {len(df_thogar):,} registros, {len(df_thogar.columns)} columnas")

# Cargar tsdem para sexo del jefe
print("\n📂 Cargando tabla sociodemográfica...")
cols_tsdem = ['LLAVEVIV', 'LLAVEHOG', 'LLAVESDE', 'PAREN', 'SEXO']
df_tsdem = pd.read_csv(ARCHIVO_TSDEM, low_memory=False, dtype=str, usecols=cols_tsdem)
print(f"✅ tsdem cargado: {len(df_tsdem):,} registros")

# ==========================================
# 3. FILTRO CDMX
# ==========================================
print("\n🏙️ Filtrando CDMX (CVE_ENT = '09')...")
df_thogar = df_thogar[df_thogar['CVE_ENT'] == '09'].copy()
print(f"✅ THOGAR CDMX: {len(df_thogar):,} registros")

# ==========================================
# 4. IDENTIFICAR SEXO DEL JEFE DEL HOGAR
# ==========================================
print("\n🔍 Identificando sexo del jefe del hogar...")

jefes = df_tsdem[df_tsdem['PAREN'] == '1'].copy()
jefes_por_hogar = jefes.groupby(['LLAVEVIV', 'LLAVEHOG']).agg({'SEXO': 'first'}).reset_index()
jefes_por_hogar.columns = ['LLAVEVIV', 'LLAVEHOG', 'SEXO_JEFE']

df = df_thogar.merge(jefes_por_hogar, on=['LLAVEVIV', 'LLAVEHOG'], how='left')

sin_jefe = df['SEXO_JEFE'].isna().sum()
if sin_jefe > 0:
    print(f"⚠️  {sin_jefe} hogares sin jefe identificado ({sin_jefe/len(df)*100:.1f}%)")

print(f"✅ Sexo del jefe identificado para {len(df) - sin_jefe:,} hogares")

# ==========================================
# 5. DICCIONARIO DE CÓDIGOS ESPECIALES (ENUT)
# ==========================================
DICCIONARIO_CODIGOS_ENUT_A14 = {
    # Contratación (1=Sí, 2=No, 9=No sabe, b=Blanco)
    'P3_14_1': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_14_2': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_14_3': {'top_code': None, 'na_codes': ['9', 'b', '']},
    
    # Horas trabajadas (top-code: 97 para P3_16_1 y P3_16_2, sin top para P3_16_3)
    'P3_16_1': {'top_code': 97, 'na_codes': ['99', 'b', ''], 'min_valido': 0, 'max_valido': 96},
    'P3_16_2': {'top_code': 97, 'na_codes': ['99', 'b', ''], 'min_valido': 0, 'max_valido': 96},
    'P3_16_3': {'top_code': None, 'na_codes': ['99', 'b', ''], 'min_valido': 0, 'max_valido': 72},
    
    # Pagos (top-code: 98000)
    'P3_17_1': {'top_code': 98000, 'na_codes': ['99999', 'b', ''], 'min_valido': 20, 'max_valido': 25000},
    'P3_17_2': {'top_code': 98000, 'na_codes': ['99999', 'b', ''], 'min_valido': 60, 'max_valido': 13000},
    'P3_17_3': {'top_code': 98000, 'na_codes': ['99999', 'b', ''], 'min_valido': 150, 'max_valido': 7500},
}

# ==========================================
# 6. FUNCIÓN MAESTRA DE PROCESAMIENTO CON FLAGS
# ==========================================
def procesar_con_flag(df, col, top_code=None, na_codes=None, min_valido=None, max_valido=None):
    """
    Convierte columna a numérico generando:
    - {col}_NUM: valor numérico limpio (NaN para NA, top-code preservado)
    - {col}_TOP: bandera 1 si es top-code, 0 en otro caso
    - {col}_NA:  bandera 1 si es código NA (9, 99, b, etc.), 0 en otro caso
    """
    if na_codes is None:
        na_codes = ['b', '']
    
    # Convertir a numérico
    val = pd.to_numeric(df[col], errors='coerce')
    
    # Crear banderas ANTES de nulificar
    flag_top = f"{col}_TOP"
    flag_na = f"{col}_NA"
    
    if top_code is not None:
        df[flag_top] = (val == top_code).astype(int)
    else:
        df[flag_top] = 0
    
    # Detectar códigos NA
    df[flag_na] = 0
    for codigo in na_codes:
        if codigo == '':
            es_na = df[col].astype(str).str.strip() == ''
        else:
            es_na = df[col].astype(str) == str(codigo)
        df.loc[es_na, flag_na] = 1
        val = val.where(~es_na, np.nan)
        df.loc[es_na, flag_top] = 0
    
    # Validar rango
    if min_valido is not None and max_valido is not None:
        fuera_rango = (val < min_valido) | (val > max_valido)
        fuera_rango = fuera_rango & (val != top_code) if top_code else fuera_rango
        val = val.where(~fuera_rango, 0)
    
    # Asignar columna numérica
    df[f"{col}_NUM"] = val
    
    return df

# ==========================================
# 7. APLICAR PROCESAMIENTO CON FLAGS
# ==========================================
print("\n🔧 Procesando variables con flags...")

for col, config in DICCIONARIO_CODIGOS_ENUT_A14.items():
    df = procesar_con_flag(df, col, **config)

# Factor de expansión
df['FAC_HOG_NUM'] = pd.to_numeric(df['FAC_HOG'], errors='coerce').fillna(1)

print("✅ Procesamiento con flags completado")

# ==========================================
# 8. CREAR BANDERAS DE JEFE Y CONTRATACIÓN
# ==========================================
print("\n🏗️ Construyendo banderas de jefatura y contratación...")

# Bandera de jefatura femenina/masculina
df['HOG_JEF_F'] = np.where(df['SEXO_JEFE'] == '2', 1, 0)
df['HOG_JEF_M'] = np.where(df['SEXO_JEFE'] == '1', 1, 0)

# Bandera de contratación (usando _NUM: 1=Sí, 2=No, NaN=NA)
# Para banderas binarias, consideramos 1=Sí, todo lo demás=0
df['P3_14_1_BIN'] = np.where(df['P3_14_1_NUM'] == 1, 1, 0)
df['P3_14_2_BIN'] = np.where(df['P3_14_2_NUM'] == 1, 1, 0)
df['P3_14_3_BIN'] = np.where(df['P3_14_3_NUM'] == 1, 1, 0)

# Bandera de contratación por sexo del jefe
df['HOG_JEF_F_CUID'] = np.where(
    (df['HOG_JEF_F'] == 1) & (
        (df['P3_14_1_BIN'] == 1) | (df['P3_14_2_BIN'] == 1) | (df['P3_14_3_BIN'] == 1)
    ), 1, 0
)

df['HOG_JEF_M_CUID'] = np.where(
    (df['HOG_JEF_M'] == 1) & (
        (df['P3_14_1_BIN'] == 1) | (df['P3_14_2_BIN'] == 1) | (df['P3_14_3_BIN'] == 1)
    ), 1, 0
)

# Bandera de inconsistencia
df['HOG_INCONSISTENCIA'] = np.where(
    ((df['P3_14_1_BIN'] == 1) & (df['P3_16_1_NUM'].isna())) |
    ((df['P3_14_2_BIN'] == 1) & (df['P3_16_2_NUM'].isna())) |
    ((df['P3_14_3_BIN'] == 1) & (df['P3_16_3_NUM'].isna())),
    1, 0
)

print(f"   📊 Hogares con jefatura femenina: {df['HOG_JEF_F'].sum():,} ({df['HOG_JEF_F'].mean()*100:.1f}%)")
print(f"   📊 Hogares con jefatura masculina: {df['HOG_JEF_M'].sum():,} ({df['HOG_JEF_M'].mean()*100:.1f}%)")
print(f"   📊 Hogares F que contratan: {df['HOG_JEF_F_CUID'].sum():,}")
print(f"   📊 Hogares M que contratan: {df['HOG_JEF_M_CUID'].sum():,}")

# ==========================================
# 9. EXTRAER VARIABLES POR TIPO DE JEFE
# ==========================================
print("\n📊 Extrayendo variables de contratación...")

mask_f = df['HOG_JEF_F'] == 1
mask_m = df['HOG_JEF_M'] == 1

# JEFE FEMENINO
df['HOG_F_CNT_DOM_ES'] = np.where(mask_f, df['P3_14_1_BIN'], 0)
df['HOG_F_HRS_DOM_ES'] = np.where(mask_f & (df['P3_14_1_BIN'] == 1), df['P3_16_1_NUM'].fillna(0), 0)
df['HOG_F_PAGO_DOM_ES'] = np.where(mask_f & (df['P3_14_1_BIN'] == 1), df['P3_17_1_NUM'].fillna(0), 0)

df['HOG_F_CNT_ENF_MAYDISC'] = np.where(mask_f, df['P3_14_2_BIN'], 0)
df['HOG_F_HRS_ENF_MAYDISC'] = np.where(mask_f & (df['P3_14_2_BIN'] == 1), df['P3_16_2_NUM'].fillna(0), 0)
df['HOG_F_PAGO_ENF_MAYDISC'] = np.where(mask_f & (df['P3_14_2_BIN'] == 1), df['P3_17_2_NUM'].fillna(0), 0)

df['HOG_F_CNT_ENF_BEBNIN'] = np.where(mask_f, df['P3_14_3_BIN'], 0)
df['HOG_F_HRS_ENF_BEBNIN'] = np.where(mask_f & (df['P3_14_3_BIN'] == 1), df['P3_16_3_NUM'].fillna(0), 0)
df['HOG_F_PAGO_ENF_BEBNIN'] = np.where(mask_f & (df['P3_14_3_BIN'] == 1), df['P3_17_3_NUM'].fillna(0), 0)

# JEFE MASCULINO
df['HOG_M_CNT_DOM_ES'] = np.where(mask_m, df['P3_14_1_BIN'], 0)
df['HOG_M_HRS_DOM_ES'] = np.where(mask_m & (df['P3_14_1_BIN'] == 1), df['P3_16_1_NUM'].fillna(0), 0)
df['HOG_M_PAGO_DOM_ES'] = np.where(mask_m & (df['P3_14_1_BIN'] == 1), df['P3_17_1_NUM'].fillna(0), 0)

df['HOG_M_CNT_ENF_MAYDISC'] = np.where(mask_m, df['P3_14_2_BIN'], 0)
df['HOG_M_HRS_ENF_MAYDISC'] = np.where(mask_m & (df['P3_14_2_BIN'] == 1), df['P3_16_2_NUM'].fillna(0), 0)
df['HOG_M_PAGO_ENF_MAYDISC'] = np.where(mask_m & (df['P3_14_2_BIN'] == 1), df['P3_17_2_NUM'].fillna(0), 0)

df['HOG_M_CNT_ENF_BEBNIN'] = np.where(mask_m, df['P3_14_3_BIN'], 0)
df['HOG_M_HRS_ENF_BEBNIN'] = np.where(mask_m & (df['P3_14_3_BIN'] == 1), df['P3_16_3_NUM'].fillna(0), 0)
df['HOG_M_PAGO_ENF_BEBNIN'] = np.where(mask_m & (df['P3_14_3_BIN'] == 1), df['P3_17_3_NUM'].fillna(0), 0)

print("✅ Extracción completada")

# ==========================================
# 10. BLOQUE UNIVERSAL DE EXPANSIÓN (CORREGIDO)
# ==========================================
if APLICAR_EXPANSION:
    print("\n⚙️ [MODO PRODUCCIÓN] Aplicando factor de expansión...")
    
    factor_col = 'FAC_HOG_NUM'
    if factor_col not in df.columns:
        raise ValueError("❌ Error: No se encontró FAC_HOG_NUM.")
    
    df[factor_col] = pd.to_numeric(df[factor_col], errors='coerce').fillna(1)
    
    llaves_y_factores = ['LLAVEVIV', 'LLAVEHOG', 'LLAVESDE', 'LLAVEMOD', 'CVE_ENT', factor_col]
    cols_a_expandir = [col for col in df.columns if col not in llaves_y_factores]
    
    for col in cols_a_expandir:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0) * df[factor_col]
    
    print(f"   ✅ Expansión aplicada usando '{factor_col}'")
    print(f"   📊 Total estimado (Hogares): {df[factor_col].sum():,.0f}")
else:
    print("\n⚠️ [MODO VALIDACIÓN] Datos sin ponderar.")

# ==========================================
# 11. REORDENAMIENTO DE COLUMNAS (PATRÓN DORADO)
# ==========================================
print("\n💾 Reordenando columnas finales...")

orden_columnas = [
    'LLAVEVIV', 'LLAVEHOG', 'FAC_HOG_NUM',
    'HOG_JEF_F', 'HOG_JEF_M',
    'HOG_INCONSISTENCIA',
    'HOG_JEF_F_CUID',
    'HOG_F_CNT_DOM_ES', 'HOG_F_HRS_DOM_ES', 'HOG_F_PAGO_DOM_ES',
    'HOG_F_CNT_ENF_MAYDISC', 'HOG_F_HRS_ENF_MAYDISC', 'HOG_F_PAGO_ENF_MAYDISC',
    'HOG_F_CNT_ENF_BEBNIN', 'HOG_F_HRS_ENF_BEBNIN', 'HOG_F_PAGO_ENF_BEBNIN',
    'HOG_JEF_M_CUID',
    'HOG_M_CNT_DOM_ES', 'HOG_M_HRS_DOM_ES', 'HOG_M_PAGO_DOM_ES',
    'HOG_M_CNT_ENF_MAYDISC', 'HOG_M_HRS_ENF_MAYDISC', 'HOG_M_PAGO_ENF_MAYDISC',
    'HOG_M_CNT_ENF_BEBNIN', 'HOG_M_HRS_ENF_BEBNIN', 'HOG_M_PAGO_ENF_BEBNIN',
]

# Filtrar solo columnas existentes
orden_columnas = [col for col in orden_columnas if col in df.columns]

# Agregar columnas _NUM, _TOP, _NA al final (trazabilidad)
cols_auxiliares = [col for col in df.columns 
                   if col.endswith('_NUM') or col.endswith('_TOP') or col.endswith('_NA') 
                   or col.endswith('_BIN')]
cols_auxiliares = [c for c in cols_auxiliares if c not in orden_columnas]

orden_final = orden_columnas + cols_auxiliares

df_final = df[orden_final].copy()
print(f"✅ Columnas reordenadas: {len(orden_columnas)} principales + {len(cols_auxiliares)} auxiliares")

# ==========================================
# 12. GUARDADO
# ==========================================
ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
df_final.to_csv(ARCHIVO_SALIDA, index=False, encoding='utf-8-sig')

print(f"\n✅ Script completado!")
print(f"📊 Total de hogares procesados: {len(df_final):,}")
print(f"📊 Columnas generadas: {len(df_final.columns)}")
print(f"📂 Archivo guardado: {ARCHIVO_SALIDA}")

# ==========================================
# 13. VALIDACIÓN Y REPORTE
# ==========================================
print("\n" + "="*60)
print("📊 RESUMEN DE VALIDACIÓN")
print("="*60)

print(f"\n🔍 Distribución de jefatura:")
print(f"   - Jefatura femenina: {df_final['HOG_JEF_F'].sum():,} hogares ({df_final['HOG_JEF_F'].mean()*100:.1f}%)")
print(f"   - Jefatura masculina: {df_final['HOG_JEF_M'].sum():,} hogares ({df_final['HOG_JEF_M'].mean()*100:.1f}%)")

print(f"\n🔍 Contratación por tipo (jefatura femenina):")
print(f"   - Doméstico: {df_final['HOG_F_CNT_DOM_ES'].sum():,} hogares")
print(f"   - Enfermería may/disc: {df_final['HOG_F_CNT_ENF_MAYDISC'].sum():,} hogares")
print(f"   - Enfermería beb/nin: {df_final['HOG_F_CNT_ENF_BEBNIN'].sum():,} hogares")

print(f"\n🔍 Contratación por tipo (jefatura masculina):")
print(f"   - Doméstico: {df_final['HOG_M_CNT_DOM_ES'].sum():,} hogares")
print(f"   - Enfermería may/disc: {df_final['HOG_M_CNT_ENF_MAYDISC'].sum():,} hogares")
print(f"   - Enfermería beb/nin: {df_final['HOG_M_CNT_ENF_BEBNIN'].sum():,} hogares")

print(f"\n🔍 Top-coded detectados (banderas _TOP):")
top_cols = [c for c in df_final.columns if c.endswith('_TOP') and df_final[c].sum() > 0]
for col in top_cols:
    print(f"   - {col}: {df_final[col].sum():,} registros")

print(f"\n🔍 Códigos NA detectados (banderas _NA):")
na_cols = [c for c in df_final.columns if c.endswith('_NA') and df_final[c].sum() > 0]
for col in na_cols[:10]:
    print(f"   - {col}: {df_final[col].sum():,} registros")

print(f"\n🔍 Calidad de datos:")
print(f"   - Hogares con inconsistencia: {df_final['HOG_INCONSISTENCIA'].sum():,} ({df_final['HOG_INCONSISTENCIA'].mean()*100:.2f}%)")

if 'FAC_HOG_NUM' in df_final.columns:
    fac_hog = pd.to_numeric(df_final['FAC_HOG_NUM'], errors='coerce')
    print(f"\n📋 Factor de expansión:")
    print(f"   - FAC_HOG promedio: {fac_hog.mean():.2f}")
    print(f"   - Población estimada: {fac_hog.sum():,.0f}")

print("="*60)