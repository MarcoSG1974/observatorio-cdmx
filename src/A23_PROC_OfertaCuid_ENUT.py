import pandas as pd
import numpy as np
from pathlib import Path
import warnings
warnings.simplefilter(action='ignore', category=pd.errors.PerformanceWarning)

# ==========================================
# 1. CONFIGURACIÓN Y RUTAS (PATRÓN DORADO)
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
ARCHIVO_TVAR = PROYECTO_ROOT / 'data' / 'raw' / 'enut_tvar_crea.csv'
ARCHIVO_TSDEM = PROYECTO_ROOT / 'data' / 'raw' / 'enut_tsdem.csv'
ARCHIVO_SALIDA = PROYECTO_ROOT / 'data' / 'processed' / '3_Oferta_Cuid_ENUT_Proc.csv'

APLICAR_EXPANSION = True

print("🔄 Iniciando extracción ENUT 2024: Pobl_Oferta_Cuid (Patrón Dorado)...")
print(f"📂 Entrada principal: {ARCHIVO_TVAR}")

if not ARCHIVO_TVAR.exists():
    raise FileNotFoundError(f"❌ No se encuentra: {ARCHIVO_TVAR}")
if not ARCHIVO_TSDEM.exists():
    raise FileNotFoundError(f"❌ No se encuentra: {ARCHIVO_TSDEM}")

# ==========================================
# 2. CARGA DE TABLAS
# ==========================================
print("\n📂 Cargando tablas...")

cols_tvar = [
    'LLAVEMOD', 'LLAVEVIV', 'LLAVEHOG', 'SEXO', 'EDAD', 'COND_AEE',
    'CUID_ESP_INT_HOG_CON_CP', 'CUID_INT_0A5_CON_CP',
    'CUID_INT_6A14_CON_CP', 'CUID_INT_60MAS_CON_CP',
    'CUID_ESP_DISC_ENF', 'CUID_PER_OTROS_HOG',
    'FAC_PER', 'CVE_ENT'
]

df_tvar = pd.read_csv(ARCHIVO_TVAR, low_memory=False, dtype=str, usecols=cols_tvar)
print(f"✅ tvar_crea cargado: {len(df_tvar):,} registros")

cols_tsdem = ['LLAVESDE', 'EDAD']
df_tsdem = pd.read_csv(ARCHIVO_TSDEM, low_memory=False, dtype=str, usecols=cols_tsdem)
print(f"✅ tsdem cargado: {len(df_tsdem):,} registros")

# ==========================================
# 3. DICCIONARIO DE CÓDIGOS ESPECIALES (ENUT)
# ==========================================
# Nota: Las variables CUID_* son DERIVADAS (no preguntas directas),
# por lo que no tienen códigos "b" o "99". Sin embargo, pueden tener:
# - Valores nulos (NaN)
# - Valores extremos (top-coded)
# - Valores negativos (errores)

DICCIONARIO_CODIGOS_ENUT_A13 = {
    # EDAD: 12-96 válidos, 97 (97+), 98 (No sabe)
    'EDAD': {'top_code': 97, 'na_codes': ['98', 'b', ''], 'min_valido': 12, 'max_valido': 96},
    
    # Variables de cuidado (horas): sin códigos NA, pero con top-code potencial
    'CUID_ESP_INT_HOG_CON_CP': {'top_code': 419.5, 'na_codes': [], 'min_valido': 0, 'max_valido': 420},
    'CUID_INT_0A5_CON_CP': {'top_code': 280.0, 'na_codes': [], 'min_valido': 0, 'max_valido': 281},
    'CUID_INT_6A14_CON_CP': {'top_code': 152.42, 'na_codes': [], 'min_valido': 0, 'max_valido': 153},
    'CUID_INT_60MAS_CON_CP': {'top_code': 147.0, 'na_codes': [], 'min_valido': 0, 'max_valido': 148},
    'CUID_ESP_DISC_ENF': {'top_code': 123.0, 'na_codes': [], 'min_valido': 0, 'max_valido': 124},
    'CUID_PER_OTROS_HOG': {'top_code': 170.0, 'na_codes': [], 'min_valido': 0, 'max_valido': 171},
    
    # COND_AEE: 1-6 válidos, sin códigos especiales según diccionario
    'COND_AEE': {'top_code': None, 'na_codes': [], 'min_valido': 1, 'max_valido': 6},
    
    # SEXO: 1=Hombre, 2=Mujer
    'SEXO': {'top_code': None, 'na_codes': [], 'min_valido': 1, 'max_valido': 2},
    
    # FAC_PER: factor de expansión, rango 7-13155
    'FAC_PER': {'top_code': None, 'na_codes': [], 'min_valido': 7, 'max_valido': 13155},
}

# ==========================================
# 4. FUNCIÓN MAESTRA DE PROCESAMIENTO CON FLAGS
# ==========================================
def procesar_con_flag(df, col, top_code=None, na_codes=None, min_valido=None, max_valido=None):
    """
    Convierte columna a numérico generando:
    - {col}_NUM: valor numérico limpio (NaN para NA, top-code preservado)
    - {col}_TOP: bandera 1 si es top-code, 0 en otro caso
    - {col}_NA:  bandera 1 si es código NA o nulo, 0 en otro caso
    """
    if na_codes is None:
        na_codes = []
    
    # Convertir a numérico
    val = pd.to_numeric(df[col], errors='coerce')
    
    # Crear banderas
    flag_top = f"{col}_TOP"
    flag_na = f"{col}_NA"
    
    # Bandera de top-code
    if top_code is not None:
        df[flag_top] = (val >= top_code).astype(int)
    else:
        df[flag_top] = 0
    
    # Bandera de NA (nulos o códigos especiales)
    df[flag_na] = val.isna().astype(int)
    for codigo in na_codes:
        es_na = df[col].astype(str) == str(codigo)
        df.loc[es_na, flag_na] = 1
        val = val.where(~es_na, np.nan)
        df.loc[es_na, flag_top] = 0
    
    # Validar rango (valores negativos o fuera de rango)
    if min_valido is not None and max_valido is not None:
        fuera_rango = (val < min_valido) | (val > max_valido)
        fuera_rango = fuera_rango & (val < top_code) if top_code else fuera_rango
        # Marcar como NA si está fuera de rango (pero no es top-code)
        df.loc[fuera_rango & ~df[flag_top].astype(bool), flag_na] = 1
        val = val.where(~fuera_rango, np.nan)
    
    # Asignar columna numérica
    df[f"{col}_NUM"] = val
    
    return df

# ==========================================
# 5. JOIN PARA OBTENER EDAD (CORREGIDO)
# ==========================================
print("\n🔗 Realizando JOIN para obtener EDAD...")

# Validar que no haya duplicados en tsdem por LLAVESDE
duplicados_tsdem = df_tsdem['LLAVESDE'].duplicated().sum()
if duplicados_tsdem > 0:
    print(f"   ⚠️  {duplicados_tsdem} registros duplicados en tsdem, tomando el primero")
    df_tsdem = df_tsdem.drop_duplicates(subset='LLAVESDE', keep='first')

df = df_tvar.merge(df_tsdem, left_on='LLAVEMOD', right_on='LLAVESDE', how='left')

# Limpiar columna duplicada
if 'LLAVESDE' in df.columns:
    df = df.drop(columns=['LLAVESDE'])

# CORRECCIÓN: Unificar columnas EDAD_x y EDAD_y
if 'EDAD_x' in df.columns and 'EDAD_y' in df.columns:
    df['EDAD'] = df['EDAD_x'].fillna(df['EDAD_y'])
    df = df.drop(columns=['EDAD_x', 'EDAD_y'])
    print("   ✅ Columnas EDAD unificadas")
elif 'EDAD_x' in df.columns:
    df['EDAD'] = df['EDAD_x']
    df = df.drop(columns=['EDAD_x'])
elif 'EDAD_y' in df.columns:
    df['EDAD'] = df['EDAD_y']
    df = df.drop(columns=['EDAD_y'])

# Verificar que EDAD existe
if 'EDAD' not in df.columns:
    raise ValueError("❌ Error: La columna EDAD no existe después del JOIN")

print(f"✅ DataFrame resultante: {len(df):,} registros")

# ==========================================
# 6. FILTRO CDMX
# ==========================================
print("\n🏙️ Filtrando CDMX (CVE_ENT = '09')...")
df = df[df['CVE_ENT'] == '09'].copy()
print(f"✅ Registros CDMX: {len(df):,}")

# ==========================================
# 7. APLICAR PROCESAMIENTO CON FLAGS
# ==========================================
print("\n🔧 Procesando variables con flags...")

for col, config in DICCIONARIO_CODIGOS_ENUT_A13.items():
    if col in df.columns:
        df = procesar_con_flag(df, col, **config)

print("✅ Procesamiento con flags completado")

# ==========================================
# 8. IMPUTACIÓN DE FAC_PER (MEJORADA)
# ==========================================
print("\n🔧 Validando FAC_PER...")

# Reportar nulos en FAC_PER
nulos_fac = df['FAC_PER_NA'].sum()
print(f"   📊 Registros con FAC_PER nulo: {nulos_fac:,} ({nulos_fac/len(df)*100:.2f}%)")

# Para menores de 12, usar el factor del hogar (promedio de adultos)
# Esto es más robusto que asignar 1
df['FAC_PER_FINAL'] = df['FAC_PER_NUM'].copy()

# Calcular factor promedio por hogar (solo adultos con factor válido)
df['ES_ADULTO'] = (df['EDAD_NUM'] >= 12).astype(int)
df['TIENE_FAC'] = (df['FAC_PER_NA'] == 0).astype(int)

factor_hogar = df[df['TIENE_FAC'] == 1].groupby(['LLAVEVIV', 'LLAVEHOG'])['FAC_PER_NUM'].mean()
df = df.merge(factor_hogar.reset_index().rename(columns={'FAC_PER_NUM': 'FAC_HOG_PROM'}), 
              on=['LLAVEVIV', 'LLAVEHOG'], how='left')

# Imputar: si es menor de 12 y no tiene factor, usar el promedio del hogar
mask_imputar = (df['EDAD_NUM'] < 12) & (df['FAC_PER_NA'] == 1)
df.loc[mask_imputar, 'FAC_PER_FINAL'] = df.loc[mask_imputar, 'FAC_HOG_PROM']

# Fallback: si aún hay nulos, usar la mediana nacional
mediana_fac = df['FAC_PER_FINAL'].median()
df['FAC_PER_FINAL'] = df['FAC_PER_FINAL'].fillna(mediana_fac)

print(f"   ✅ Imputación completada")
print(f"   📊 FAC_PER_FINAL promedio: {df['FAC_PER_FINAL'].mean():.2f}")
print(f"   📊 FAC_PER_FINAL mediana: {df['FAC_PER_FINAL'].median():.2f}")

# Reemplazar
df['FAC_PER_NUM'] = df['FAC_PER_FINAL']

# ==========================================
# 9. BANDERAS BASE: PEA_F, PEA_M, NPEA_F, NPEA_M
# ==========================================
print("\n🏗️ Construyendo banderas base de población...")

# Validar COND_AEE
cond_invalida = df['COND_AEE_NA'].sum()
if cond_invalida > 0:
    print(f"   ⚠️  {cond_invalida} registros con COND_AEE inválida")

# PEA: 1=Ocupada, 2=Desocupada
# NPEA: 3=Jubilada, 4=Estudiante, 5=Quehaceres, 6=Otra
df['PEA_F'] = np.where((df['SEXO_NUM'] == 2) & (df['COND_AEE_NUM'].isin([1, 2])), 1, 0)
df['PEA_M'] = np.where((df['SEXO_NUM'] == 1) & (df['COND_AEE_NUM'].isin([1, 2])), 1, 0)
df['NPEA_F'] = np.where((df['SEXO_NUM'] == 2) & (df['COND_AEE_NUM'].isin([3, 4, 5, 6])), 1, 0)
df['NPEA_M'] = np.where((df['SEXO_NUM'] == 1) & (df['COND_AEE_NUM'].isin([3, 4, 5, 6])), 1, 0)

print(f"   📊 PEA_F: {df['PEA_F'].sum():,} ({df['PEA_F'].mean()*100:.1f}%)")
print(f"   📊 PEA_M: {df['PEA_M'].sum():,} ({df['PEA_M'].mean()*100:.1f}%)")
print(f"   📊 NPEA_F: {df['NPEA_F'].sum():,} ({df['NPEA_F'].mean()*100:.1f}%)")
print(f"   📊 NPEA_M: {df['NPEA_M'].sum():,} ({df['NPEA_M'].mean()*100:.1f}%)")

# ==========================================
# 10. VARIABLES DE OFERTA DE CUIDADO
# ==========================================
print("\n🏥 Construyendo variables de oferta de cuidado...")

tipos_cuidado = [
    ('INT', 'DISC_ENF', 'CUID_ESP_INT_HOG_CON_CP'),
    ('INT', '0A5', 'CUID_INT_0A5_CON_CP'),
    ('INT', '6A14', 'CUID_INT_6A14_CON_CP'),
    ('INT', '60MAS', 'CUID_INT_60MAS_CON_CP'),
    ('EXT', 'DISC_ENF', 'CUID_ESP_DISC_ENF'),
    ('EXT', 'OTROS_HOG', 'CUID_PER_OTROS_HOG')
]

tipos_poblacion = ['PEA_F', 'PEA_M', 'NPEA_F', 'NPEA_M']

for tipo_pob in tipos_poblacion:
    print(f"   📊 Procesando {tipo_pob}...")
    mask_pob = df[f'{tipo_pob}'] == 1
    
    for ambito, tipo, col_horas in tipos_cuidado:
        col_horas_num = f"{col_horas}_NUM"
        col_horas_top = f"{col_horas}_TOP"
        
        # Bandera: 1 si la persona es del tipo Y las horas > 0
        df[f'OFERTA_CUID_{ambito}_{tipo_pob}_{tipo}'] = np.where(
            mask_pob & (df[col_horas_num] > 0), 1, 0
        )
        
        # Horas: valor de la variable (con NaN → 0 para sumas)
        df[f'OFERTA_HRSCUID_{ambito}_{tipo_pob}_{tipo}'] = np.where(
            mask_pob, df[col_horas_num].fillna(0), 0
        )
        
        # Bandera de top-code en horas
        df[f'OFERTA_HRSCUID_{ambito}_{tipo_pob}_{tipo}_TOP'] = np.where(
            mask_pob, df[col_horas_top], 0
        )

print("   ✅ Variables de oferta completadas")

# ==========================================
# 11. BLOQUE UNIVERSAL DE EXPANSIÓN
# ==========================================
if APLICAR_EXPANSION:
    print("\n⚙️ [MODO PRODUCCIÓN] Aplicando factor de expansión...")
    
    factor_col = 'FAC_PER_NUM'
    df[factor_col] = pd.to_numeric(df[factor_col], errors='coerce').fillna(1)
    
    llaves_y_factores = ['LLAVEVIV', 'LLAVEHOG', 'LLAVEMOD', 'CVE_ENT', factor_col]
    cols_a_expandir = [col for col in df.columns if col not in llaves_y_factores]
    
    for col in cols_a_expandir:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0) * df[factor_col]
    
    print(f"   ✅ Expansión aplicada usando '{factor_col}'")
    print(f"   📊 Total estimado (Personas): {df[factor_col].sum():,.0f}")
else:
    print("\n⚠️ [MODO VALIDACIÓN] Datos sin ponderar.")

# ==========================================
# 12. REORDENAMIENTO DE COLUMNAS (PATRÓN DORADO)
# ==========================================
print("\n💾 Reordenando columnas finales...")

orden_columnas = [
    'LLAVEVIV', 'LLAVEHOG', 'LLAVEMOD', 'CVE_ENT', 'FAC_PER_NUM',
    'SEXO_NUM', 'EDAD_NUM', 'COND_AEE_NUM',
    'PEA_F', 'PEA_M', 'NPEA_F', 'NPEA_M',
]

# Variables de oferta (banderas y horas)
for tipo_pob in tipos_poblacion:
    for ambito, tipo, _ in tipos_cuidado:
        orden_columnas.extend([
            f'OFERTA_CUID_{ambito}_{tipo_pob}_{tipo}',
            f'OFERTA_HRSCUID_{ambito}_{tipo_pob}_{tipo}',
        ])

# Filtrar solo columnas existentes
orden_columnas = [col for col in orden_columnas if col in df.columns]

# Agregar columnas auxiliares (_NUM, _TOP, _NA) al final
cols_auxiliares = [col for col in df.columns 
                   if col.endswith('_NUM') or col.endswith('_TOP') or col.endswith('_NA')]
cols_auxiliares = [c for c in cols_auxiliares if c not in orden_columnas]

orden_final = orden_columnas + cols_auxiliares

df_final = df[orden_final].copy()
print(f"✅ Columnas reordenadas: {len(orden_columnas)} principales + {len(cols_auxiliares)} auxiliares")

# ==========================================
# 13. GUARDADO
# ==========================================
ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
df_final.to_csv(ARCHIVO_SALIDA, index=False, encoding='utf-8-sig')

print(f"\n✅ Script completado!")
print(f"📊 Total de registros: {len(df_final):,}")
print(f"📊 Columnas generadas: {len(df_final.columns)}")
print(f"📂 Archivo guardado: {ARCHIVO_SALIDA}")

# ==========================================
# 14. VALIDACIÓN Y REPORTE
# ==========================================
print("\n" + "="*60)
print("📊 RESUMEN DE VALIDACIÓN")
print("="*60)

print(f"\n🔍 Distribución de población:")
for tipo in ['PEA_F', 'PEA_M', 'NPEA_F', 'NPEA_M']:
    total = df_final[tipo].sum()
    pct = total / len(df_final) * 100
    print(f"   - {tipo}: {total:,} ({pct:.1f}%)")

print(f"\n🔍 Calidad de datos (códigos NA detectados):")
na_cols = [c for c in df_final.columns if c.endswith('_NA') and df_final[c].sum() > 0]
for col in na_cols[:10]:
    print(f"   - {col}: {df_final[col].sum():,} registros")

print(f"\n🔍 Top-coded detectados (valores extremos):")
top_cols = [c for c in df_final.columns if c.endswith('_TOP') and df_final[c].sum() > 0]
for col in top_cols:
    print(f"   - {col}: {df_final[col].sum():,} registros")

print(f"\n🔍 Oferta de cuidado intrahogar (banderas):")
for tipo_pob in tipos_poblacion:
    for ambito, tipo, _ in tipos_cuidado:
        if ambito == 'INT':
            col = f'OFERTA_CUID_{ambito}_{tipo_pob}_{tipo}'
            if col in df_final.columns:
                total = df_final[col].sum()
                print(f"   - {tipo_pob} {tipo}: {total:,}")

print(f"\n🔍 Horas totales de cuidado:")
for tipo_pob in tipos_poblacion:
    for ambito, tipo, _ in tipos_cuidado:
        col = f'OFERTA_HRSCUID_{ambito}_{tipo_pob}_{tipo}'
        if col in df_final.columns:
            total_horas = df_final[col].sum()
            print(f"   - {tipo_pob} {ambito} {tipo}: {total_horas:,.2f} horas")

if 'FAC_PER_NUM' in df_final.columns:
    fac = pd.to_numeric(df_final['FAC_PER_NUM'], errors='coerce')
    print(f"\n📋 Factor de expansión:")
    print(f"   - FAC_PER promedio: {fac.mean():.2f}")
    print(f"   - Población estimada: {fac.sum():,.0f}")

print("="*60)